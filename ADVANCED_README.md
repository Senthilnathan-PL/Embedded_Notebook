# Embedded Notebook — Architecture & Developer Guide

This document provides a detailed technical reference for **Embedded Notebook**: its module architecture, data flows, cross-platform toolchain isolation, UI/editor internals, and automated test suite.

For end-user installation, usage, and troubleshooting, see [Readme.md](Readme.md).

---

## 1. System Architecture Overview

Embedded Notebook is a **PySide6** desktop IDE that treats microcontroller firmware as an ordered graph of C++ cells (`.icpnb` / `.ipynb`), compiles/uploads them through an **isolated local `arduino-cli`** under `.embedded/`, and streams live usage/execution logs to an OS-native console terminal.

```text
┌─────────────────────────────────────────────────────────────────────────┐
│  embedded_notebook2.py  (facade + sys.path bootstrap)                   │
│         └─► scripts/main.py :: main()                                   │
│                ├─► scripts/console_logger.py (Tee stdout/stderr + term) │
│                └─► scripts/main_window.py :: MainWindow                 │
└──────┬───────────────────────────┬──────────────────────────┬───────────┘
       │                           │                          │
       ▼                           ▼                          ▼
┌─────────────────┐      ┌───────────────────┐      ┌─────────────────────┐
│ Notebook / UI   │      │ Build & Toolchain │      │ Hardware / I/O      │
│ • cells.py      │      │ • sketch_builder  │      │ • serial_worker.py  │
│ • editor.py     │      │ • toolchain.py    │      │ • QProcess (CLI)    │
│ • media.py      │      │ • notebook_format │      │ • QDesktopServices  │
│ • dialogs.py    │      └───────────────────┘      └─────────────────────┘
│ • theme.py      │
└─────────────────┘
```

---

## 2. Repository Layout

```text
Embedded_Notebook/
├── Linux/
│   ├── install.sh             # Creates .venv + XDG .desktop entry (Terminal=true)
│   ├── run.sh                 # Terminal-titled launcher
│   └── uninstall.sh           # Removes .desktop, ~/.config/EmbeddedNotebook, project dir
├── Windows/
│   ├── install.bat            # Creates .venv + Desktop .lnk shortcut
│   ├── run.bat                # Console-titled cmd launcher
│   └── uninstall.bat          # Removes .lnk, %APPDATA%\EmbeddedNotebook, project dir
├── Mac/
│   ├── install.sh             # Creates .venv, Rosetta 2 check, .app bundle, Desktop link
│   ├── run.sh                 # Terminal-titled launcher
│   └── uninstall.sh           # Unregisters .app, removes ~/Library residues, project dir
├── scripts/
│   ├── main.py                # QApplication lifecycle + ConsoleSession setup/teardown
│   ├── console_logger.py      # Stream teeing, session.log, auto-terminal spawner
│   ├── main_window.py         # MainWindow IDE, menus, toolbar, QProcess & serial control
│   ├── cells.py               # Notebook (QScrollArea), CellBase, CodeCell, MarkdownCell
│   ├── editor.py              # CodeEditor, AutoEditor, LineNumberArea, CppHighlighter
│   ├── common.py              # Comment/string masking, bracket matching, UTF-16 mapping
│   ├── sketch_builder.py      # Dependency resolution & .ino sketch assembly
│   ├── notebook_format.py     # .icpnb / .ipynb (nbformat 4.5) parser & serializer
│   ├── toolchain.py           # EnvironmentManager, BoardRegistry, CLI/Platform managers
│   ├── dialogs.py             # FindBar, SourceDialog, Boards/Library/Toolchain managers
│   ├── media.py               # MarkdownDocument, GifPlayer, VideoPlayerWidget, Popout
│   ├── serial_worker.py       # QThread-based serial port reader/writer
│   └── theme.py               # Auto/Light/Dark QPalette, QSS tokens, vector QIcon factory
├── Visualize/                 # Standalone interactive HTML visualizations
├── Example Notebooks/         # Bundled .ipynb / .icpnb lessons and hardware labs
├── Test_scripts/              # Unit and offscreen GUI tests
└── .embedded/                 # Isolated runtime data (gitignored, auto-created)
```

---

## 3. Startup & Console Logging (`scripts/main.py`, `scripts/console_logger.py`)

### Entry & Facade
- `embedded_notebook2.py` inserts the repository root into `sys.path`, re-exports public symbols from `scripts/*` (including lazy `__getattr__`/`__dir__` delegation to `scripts.theme`), and calls `scripts.main.main()`.
- `scripts/main.py` initializes `setup_console_logger()`, constructs `QApplication` with `"Fusion"` style, connects `app.aboutToQuit.connect(session.close)`, instantiates `MainWindow(prompt_setup=False)`, optionally calls `win.load_path(sys.argv[1])`, and ensures `session.close()` runs in a `finally` block.

### Console Logger Internals (`scripts/console_logger.py`)
- **`_TeeStream`**: Wraps `sys.stdout` and `sys.stderr` so every `print()` and traceback is written and flushed immediately to both the original stream and `.embedded/logs/session.log`.
- **`should_open_terminal(argv)`**: Returns `True` only when `has_terminal()` (`isatty()`) is `False` and none of the suppression guards are active (`--no-terminal`, `EMBEDDED_NOTEBOOK_NO_TERMINAL=1`, `PYTEST_CURRENT_TEST`, `QT_QPA_PLATFORM=offscreen`, or missing `DISPLAY`/`WAYLAND_DISPLAY` on Linux).
- **`open_log_terminal(log_path)`**: Spawns a detached OS-native terminal streaming `session.log`:
  - **Linux**: Probes `x-terminal-emulator`, `gnome-terminal`, `konsole`, `xfce4-terminal`, `mate-terminal`, `lxterminal`, `alacritty`, `kitty`, `wezterm`, `xterm` running `tail --pid=<pid> -n +1 -f <log_path>` so the terminal exits automatically when the app exits.
  - **Windows**: Launches `powershell -NoProfile -Command "Get-Content -Path '...' -Wait -Tail 50"` with `CREATE_NEW_CONSOLE`.
  - **macOS**: Uses `osascript` to tell `Terminal.app` to run `tail -n +1 -f`.
- **`log_event(category, message)`**: Emits `[HH:MM:SS] [CATEGORY] message` lines (used for `[USAGE]` and `[EXEC]` lifecycle events).

---

## 4. Main Window & Execution Pipeline (`scripts/main_window.py`)

`MainWindow(QMainWindow)` coordinates the entire IDE:

### Persistent Settings (`QSettings("EmbeddedNotebook", "EmbeddedNotebook")`)
- `theme`: `"Auto"` (default), `"Light"`, or `"Dark"`. Responds live to `QApplication.styleHints().colorSchemeChanged` when set to `"Auto"`.
- `selected_board`: Last selected board name (defaults to `"NodeMCU 0.9"` on first session if installed).

### Compilation & Upload Pipeline
1. `verify_current()` / `upload_current()` resolve `current_cell()` and call `compile_cell(cell)` / `upload_cell(cell)`.
2. `generate(cell)` calls `sketch_builder.build_sketch([c.data() for c in code_cells], target)` and logs the resolved cell order.
3. `write_sketch(source)` writes `.embedded/build/sketches/notebook_cell/notebook_cell.ino` (Arduino requires the parent directory name to match the `.ino` filename).
4. For uploads, if `self.serial` is active, `upload_cell()` disconnects it before flashing and schedules `QTimer.singleShot(1500, self.connect_serial)` in the `on_done` callback so the board can reboot.
5. `run_sequence(cmds, on_done, busy_text)` queues `arduino-cli` invocations via `QProcess`:
   - `_next()` builds a `QProcessEnvironment` from `cli_mgr.process_env()` (stripping external `ARDUINO_*` variables), merges `stdout`/`stderr`, and starts `self.env._cli_path(Path(self.cli))` with `base_args() + args`.
   - `_on_proc_output()` streams decoded output to `self.log()` (both the Output tab and console) and surfaces a Rosetta 2 tip if `bad CPU type in executable` appears on macOS.
   - `_proc_finished(code)` logs `DONE` or `FAILED (exit code ...)` and invokes `on_done(code)`.

### Port Scanning & Background Setup
- A 3-second `QTimer` calls `refresh_ports()`, filtering out built-in `/dev/ttyS*` ports where `p.hwid == "n/a"`.
- `_check_default_platforms()` runs `InstallWorker` on startup if `arduino-cli` or default cores are not yet installed.
- `open_visualize_dialog()` opens `.html`/`.htm` files from `Visualize/` via `QDesktopServices.openUrl(QUrl.fromLocalFile(...))` with `webbrowser.open()` fallback.

---

## 5. Notebook, Cells & Media Engine (`scripts/cells.py`, `scripts/media.py`)

### `Notebook` & Cells (`scripts/cells.py`)
- **`Notebook(QScrollArea)`**: Holds an inner `QVBoxLayout` of `CodeCell` and `MarkdownCell` widgets (`setWidgetResizable(True)`), tracks `self.current`, emits `compile_req`, `upload_req`, `show_req`, `selection_changed`, and `modified`.
- **`CellBase(QFrame)`**: Shared base providing `up_req`, `down_req`, `del_req`, selection border styling, and `retheme()`.
- **`CodeCell(CellBase)`**: Contains `num_label`, `title_edit`, `deps_edit`, `AutoEditor` + `CppHighlighter`, and per-cell Verify/Upload/Show-Code/Move/Delete buttons.
- **`MarkdownCell(CellBase)`**: Toggles between raw Markdown editing (`QTextEdit`) and rendered preview (`MarkdownDocument` + embedded `GifPlayer` and `VideoPlayerWidget` instances). `_fit()` sizes preview mode from `doc.size().height()` and edit mode from `max(doc.size().height(), line_height * (blockCount + 2))`.

### Media Engine (`scripts/media.py`)
- **`MarkdownDocument(QTextDocument)`**: Resolves relative file paths, `attachment:` images, and video thumbnails in `loadResource()`.
- **`GifPlayer(QObject)`**: Drives `QMovie` frames into `QTextDocument` image resources and triggers viewport repaints.
- **`VideoPlayerWidget(QFrame)` & `VideoPopoutDialog(QDialog)`**: Uses `QtMultimedia` (`QMediaPlayer`, `QVideoWidget`, `QAudioOutput`) when available, caching `attachment:` video bytes into `tempfile.gettempdir() / "embedded_notebook_media"`, with a graceful fallback button to open in the system player.

---

## 6. Code Editor & Text Utilities (`scripts/editor.py`, `scripts/common.py`)

### `scripts/common.py`
- **`_mask(src)`**: Returns a same-length copy of C++ source with `//` comments, `/* ... */` comments, and string/char literals replaced by spaces (preserving `\n`).
- **`matching_bracket(src, index)`**: Finds matching `()`, `[]`, `{}` pairs using `_mask(src)` so brackets inside comments or strings are ignored.
- **`qt_pos_fn(text)`**: Maps Python `str` code-point indices to Qt UTF-16 code-unit offsets when astral Unicode characters (`> U+FFFF`) are present.

### `scripts/editor.py`
- **`CppHighlighter(QSyntaxHighlighter)`**: Regex-based C++/Arduino highlighter (types, control flow, `Serial`/`Wire`/`SPI`/`HIGH`/`LOW` constants, preprocessor directives, numbers, strings, comments).
- **`CodeEditor(QPlainTextEdit)`**:
  - `NoWrap` mode with `LineNumberArea` gutter (`gutter_width`, `paint_gutter`).
  - `paintEvent` draws high-contrast vertical indentation guides every 2 spaces.
  - `keyPressEvent` implements auto-indent (including `{ | }` expansion on Enter), bracket/quote auto-closing (`()[]{}` `""` `''`), closing-pair overtype, and paired-backspace deletion.
  - `toggle_comment()` implements `Ctrl+/` single-line and multi-line `// ` toggling starting from cursor/selection columns.
- **`AutoEditor(CodeEditor)`**:
  - Disables its vertical scrollbar (`ScrollBarAlwaysOff`) so the parent `Notebook` scrolls.
  - `_fit()` sums `blockBoundingRect(block).height()` across all blocks and adds `horizontalScrollBar().sizeHint().height()` when active, preventing clipped lines on large fonts or horizontal scrollbars.
  - Debounces refits with a single-shot `QTimer` (`_fit_timer`) on `textChanged`, `blockCountChanged`, `QEvent.FontChange` (`changeEvent`), and width-changing `resizeEvent`s.

---

## 7. Sketch Assembly & Notebook Format (`scripts/sketch_builder.py`, `scripts/notebook_format.py`)

### `scripts/sketch_builder.py`
- **`resolve_order(cells, target)`**: Parses comma-separated cell indices (`1`-based) or cell titles from `deps`, detects dependency cycles (`ValueError`), and returns a topological order ending at `target`.
- **`split_cell(code)`**: Uses `_mask(code)` and `_match_brace()` to extract `#include` lines, global declarations/functions, `setup()` body, and `loop()` body.
- **`build_sketch(cells, target)`**: Deduplicates `#include`s at the top, emits declarations in dependency order, merges all ancestor `setup()` bodies into `void setup()`, and places the target cell's `loop()` into `void loop()`.

### `scripts/notebook_format.py`
- Parses and serializes `.icpnb` and `.ipynb` (nbformat `4.5` JSON).
- Stores cell titles/dependencies under `cell.metadata.embedded_notebook` and board selection under `notebook.metadata.embedded_notebook`, preserving unknown fields in `extra` for lossless round-tripping.

---

## 8. Isolated Toolchain & Cross-Platform Mitigations (`scripts/toolchain.py`)

All toolchain files live inside `<APP_ROOT>/.embedded/` (`arduino-cli/`, `config/`, `data/packages/`, `data/libraries/`, `downloads/`, `build/`, `cache/`, `logs/`).

### Key Classes
- **`EnvironmentManager`**: Single source of truth for `.embedded/` paths, `arduino-cli.yaml` generation (`write_cli_config`), and atomic `environment.json` persistence (`save_state` via `.tmp` + `os.replace`).
- **`BoardRegistry`**: Holds built-in platforms (`arduino:avr`, `esp32:esp32`, `esp8266:esp8266`) and board definitions (`FQBN` + `platform_id` + index URL), plus custom package URLs.
- **`ArduinoCLIManager`**: Downloads `arduino-cli` for Windows (`Windows_*.zip`), Linux (`Linux_*.tar.gz`), and macOS (`macOS_*.tar.gz`), and runs commands with `--config-file` and overridden `ARDUINO_*` env vars.
- **`PlatformManager`**: Installs/removes cores, discovers boards from `boards.txt`, manages libraries (`install_library`, `remove_library`, `search_libraries`), and builds `compile_args()`.

### Cross-Platform Mitigations
1. **Windows `MAX_PATH` (260-char) Mitigation**:
   - `_short_path_win(path)` calls `kernel32.GetShortPathNameW`.
   - `_win_short_root(embedded_root)` creates a short NTFS directory junction (`C:\eb_<hash>`, or `%TEMP%\eb_<hash>` fallback, no admin rights required) whenever `EMBEDDED_ROOT` exceeds 35 characters.
   - `EnvironmentManager._cli_path()` maps `arduino-cli` paths through this short alias so `xtensa-lx106-elf-gcc` unnormalized relative header paths (`\bin\..\lib\gcc\...\..\..\..\..\`) stay well under 260 characters.
2. **macOS Apple Silicon (`arm64`) Mitigation**:
   - `PlatformManager._fix_macos_python3_tools()` replaces `x86_64`-only `packages/*/tools/python3/*/python3` binaries with an executable `#!/bin/sh` wrapper calling `sys.executable` natively.
   - `Mac/install.sh` checks `arch -x86_64 /usr/bin/true` and installs Rosetta 2 (`softwareupdate --install-rosetta --agree-to-license`) for `x86_64` compiler binaries.

---

## 9. Dialogs, Serial Monitor & Theming (`scripts/dialogs.py`, `scripts/serial_worker.py`, `scripts/theme.py`)

- **`scripts/dialogs.py`**:
  - `FindBar`: Live regex/plain-text search & replace across all `CodeCell` and `MarkdownCell` widgets with `QTextEdit.ExtraSelection` highlights.
  - `InstallWorker` / `LibraryWorker`: `QThread` workers for non-blocking package/library operations with cancellation support.
  - `BoardsManagerDialog` & `LibraryManagerDialog`: Non-modal, theme-aware windows with `PackageTaskPanel` progress bars, version selectors, and custom Package URL management.
- **`scripts/serial_worker.py`**: `SerialWorker(QThread)` opens `serial.Serial(port, baud, timeout=0.1)`, emits `line(str)` and `error(str)`, and supports thread-safe `send(text)` and `stop()`.
- **`scripts/theme.py`**: Defines `THEMES["light"]` and `THEMES["dark"]` color palettes, `build_stylesheet()` QSS template, `apply_theme()`, and `make_icon()` vector `QPainter` icons.

---

## 10. Extending Embedded Notebook

- **Add a built-in board**: Add a `Board(name, fqbn, platform_id)` entry in `default_platforms()` in `scripts/toolchain.py`.
- **Add a new example notebook**: Place a valid `.ipynb` or `.icpnb` file in `Example Notebooks/` (with `metadata.embedded_notebook.board` set). It is automatically discovered by `MainWindow.get_notebook_examples()`.
- **Add an HTML visualization**: Place any standalone `.html` / `.htm` file in `Visualize/` to make it selectable via **Tools → Visualize Concept** (`Ctrl+Shift+V`).
- **Add a vector toolbar icon**: Add a drawing branch in `make_icon(kind, color)` in `scripts/theme.py`.

---

## 11. Automated Test Suite

Run tests from the project root using `.venv/bin/python`:

```bash
# Toolchain isolation, BoardRegistry, CLI & package managers (59 checks)
.venv/bin/python Test_scripts/test_toolchain.py

# Console logger, stream teeing & auto-terminal logic (3 tests)
.venv/bin/python Test_scripts/test_console_logger.py -v

# HTML visualization launcher & webbrowser fallback (2 tests)
QT_QPA_PLATFORM=offscreen .venv/bin/python Test_scripts/test_visualize.py -v

# AutoEditor & MarkdownCell height fitting on font/content changes (2 tests)
QT_QPA_PLATFORM=offscreen .venv/bin/python Test_scripts/test_editor_fit.py -v

# Media, GIF & attachment rendering (9 checks)
QT_QPA_PLATFORM=offscreen .venv/bin/python Test_scripts/test_media_cells.py

# Full GUI, shortcuts, managers, themes & examples suite (81 checks)
QT_QPA_PLATFORM=offscreen .venv/bin/python Test_scripts/test_toolchain_gui.py
```
