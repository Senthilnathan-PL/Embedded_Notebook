#!/usr/bin/env python3
"""
Embedded Notebook main launcher.
"""
from __future__ import annotations

import sys
from pathlib import Path
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from scripts.console_logger import setup_console_logger
from scripts.main_window import MainWindow


def _get_app_icon() -> QIcon | None:
    root = Path(__file__).resolve().parent.parent
    candidates = [
        root / "Windows" / "embeddednotebook.ico",
        root / "Linux" / "embeddednotebook.png",
        root / "embeddednotebook.ico",
        root / "embeddednotebook.png",
    ]
    for p in candidates:
        if p.is_file():
            return QIcon(str(p))
    return None


def main():
    session = setup_console_logger(argv=sys.argv[1:])
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.aboutToQuit.connect(session.close)
    icon = _get_app_icon()
    if icon:
        app.setWindowIcon(icon)
    win = MainWindow(prompt_setup=False)
    if icon:
        win.setWindowIcon(icon)
    win.show()
    if len(sys.argv) > 1:
        win.load_path(sys.argv[1])
    try:
        return app.exec()
    finally:
        session.close()


if __name__ == "__main__":
    sys.exit(main())
