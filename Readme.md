# Embedded Notebook

**Embedded Notebook** is a cross-platform desktop notebook environment for programming microcontrollers (ESP8266, ESP32, Arduino, RP2040) using Arduino-style C/C++. Break firmware into modular cells, link dependencies between them, compile and upload directly to your board, and monitor serial output in real time.

> **Developers & Contributors:** See [ADVANCED_README.md](ADVANCED_README.md) for the full Python architecture, module breakdown, and automated test suite.

---

## System Requirements

- **Python 3.10+** installed on your system.
- **Supported Boards**: ESP8266 (NodeMCU), ESP32, Arduino AVR (Uno/Nano/Mega), RP2040 (Raspberry Pi Pico), or any board with an Arduino core index URL.
- **USB Data Cable**: Ensure your USB cable supports data transfer (not charging-only).
- **OS Notes**:
  - **Linux**: `bash`, `python3-venv` (`sudo apt install python3 python3-venv` on Debian/Ubuntu).
  - **Windows**: Windows 10/11 with PowerShell enabled.
  - **macOS**: macOS 11+ (Apple Silicon Macs need Rosetta 2 for `x86_64` board toolchains like ESP8266).

---

## Installation & Setup

### Linux
1. Run the installer in the project directory:
   ```bash
   bash Linux/install.sh
   ```
2. Launch **Embedded Notebook** from your system application drawer (or run `bash Linux/run.sh`).
   A console terminal opens alongside the app to stream live usage and build logs.

### Windows
1. Double-click **`Windows\install.bat`** (or run it from Command Prompt).
2. Launch **Embedded Notebook** from the **Desktop shortcut** (or `Windows\run.bat`).
   A console window opens alongside the app to stream live usage and build logs.

### macOS
1. Run the installer in the project directory:
   ```bash
   bash Mac/install.sh
   ```
   This sets up `.venv`, creates `~/Applications/Embedded Notebook.app` (for Launchpad/Spotlight), adds a shortcut on your Desktop, and installs Rosetta 2 on Apple Silicon if needed.
2. Launch **Embedded Notebook** from **Desktop**, **Launchpad/Spotlight**, or `bash Mac/run.sh`.
   A **Terminal** window opens automatically to stream live usage and build logs.

---

## Quick Start

1. **Install a Board Core**: Open **Tools → Boards Manager**, search for your board family (`esp8266`, `esp32`, `avr`), and click **Install**.
2. **Select Board & Port**: Plug in your board via USB, click **Refresh** in the toolbar, and choose your **Board** and **Port**.
3. **Verify & Upload**:
   - Click **Verify** (`Ctrl+R`) to compile the selected cell and its dependencies.
   - Click **Upload** (`Ctrl+U`) to compile and flash to the board.
4. **Serial Monitor**: Open **Tools → Serial Monitor** (`Ctrl+Shift+M`), pick the baud rate (e.g. `115200`), and click **Connect**.
5. **Examples & Visualizations**:
   - Open **File → Examples** for built-in lessons, board examples, and library examples.
   - Click the **Visualize** button (`Ctrl+Shift+V`) to open interactive HTML visualizations from `Visualize/` in your browser.

---

## Essential Shortcuts

| Shortcut | Action |
| :--- | :--- |
| `Ctrl+R` | Verify / compile selected cell |
| `Ctrl+U` | Compile and upload to board |
| `Ctrl+Shift+G` | Show generated `.ino` sketch |
| `Ctrl+Shift+M` | Toggle Serial Monitor |
| `Ctrl+Shift+V` | Open HTML visualization |
| `Ctrl+/` | Toggle comment / uncomment |
| `Ctrl+F` / `Ctrl+H` | Find / Replace across cells |
| `Ctrl+=` / `Ctrl+-` / `Ctrl+0` | Increase / Decrease / Reset code font size |
| `Ctrl+N` / `Ctrl+O` / `Ctrl+S` | New / Open / Save notebook |

---

## Common Errors & Solutions

### All Platforms

| Error / Symptom | Possible Cause & Solution |
| :--- | :--- |
| **No port appears in Port dropdown** | You may be using a charge-only USB cable. Switch to a **data-capable USB cable**, try another USB port, install the board's USB-UART driver (CH340, CP2102, or FTDI), and click **Refresh**. |
| **`Platform not ready` / `arduino-cli missing`** | Open **Tools → Boards Manager** and install the core package for your selected board. Make sure the board selected in the toolbar matches your hardware. |
| **Broken or incomplete toolchain** | Close the app, delete the `.embedded/` folder inside the project directory, and reopen Embedded Notebook to re-initialize cleanly. |

### Linux

| Error / Symptom | Possible Cause & Solution |
| :--- | :--- |
| **`Permission denied` on `/dev/ttyUSB0` or `/dev/ttyACM0`** | Add your user to the serial group and log out/in:<br>`sudo usermod -aG dialout $USER` *(or `uucp` on Arch Linux)*. |
| **`ensurepip` / `python3-venv` error during install** | Install the venv package: `sudo apt update && sudo apt install python3-venv`. |
| **App does not appear in application drawer** | Re-run `bash Linux/install.sh` and log out/in if your desktop environment caches `.desktop` entries. |

### Windows

| Error / Symptom | Possible Cause & Solution |
| :--- | :--- |
| **`bits/c++config.h: No such file or directory`** or **`cpp_bits.h: No such file`** | Windows' 260-character `MAX_PATH` limit blocked ESP8266/ESP32 GCC headers. Embedded Notebook now routes toolchain paths through a short directory junction automatically. If your core was installed *before* this fix, remove and reinstall it in **Tools → Boards Manager** (or move the project to a shorter path like `C:\Embedded_Notebook`). |
| **Desktop shortcut or `.bat` blocked by SmartScreen / PowerShell policy** | Right-click the `.bat` file → **Properties** → check **Unblock**, or click **More info → Run anyway**. |

### macOS

| Error / Symptom | Possible Cause & Solution |
| :--- | :--- |
| **`bad CPU type in executable`** when compiling on Apple Silicon (M1/M2/M3/M4) | Many Arduino cores (like `esp8266` 3.1.2) ship `x86_64` compiler binaries. Install Rosetta 2:<br>`softwareupdate --install-rosetta --agree-to-license`<br>*(Bundled `python3` tools are wrapped to run natively automatically).* |
| **`"Embedded Notebook.app"` cannot be opened (unidentified developer)** | Right-click `Embedded Notebook.app` → **Open**, or run:<br>`xattr -dr com.apple.quarantine ~/Applications/"Embedded Notebook.app"` |
| **Serial port missing (`/dev/cu.usbserial-*`)** | Install the macOS CH340 or CP2102 USB-to-Serial driver if your board uses a third-party UART chip. |

---

## Uninstallation

Each platform includes an uninstaller that removes the virtual environment, `.embedded/` toolchains, desktop shortcuts, and saved user preferences:

- **Linux**: `bash Linux/uninstall.sh` *(add `--yes` to skip confirmation)*
- **Windows**: `Windows\uninstall.bat` *(add `/y` to skip confirmation)*
- **macOS**: `bash Mac/uninstall.sh` *(add `--yes` to skip confirmation)*
