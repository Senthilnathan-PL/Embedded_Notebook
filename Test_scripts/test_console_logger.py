"""Tests for scripts.console_logger."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import scripts.console_logger as cl


class TestConsoleLogger(unittest.TestCase):
    def test_setup_and_tee_writes_session_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with mock.patch.dict(os.environ, {"EMBEDDED_NOTEBOOK_NO_TERMINAL": "1"}):
                session = cl.setup_console_logger(app_root=root, argv=[])
                try:
                    cl.log_event("USAGE", "Test opened")
                    cl.log_event("EXEC", "Test verify cell 1")
                finally:
                    session.close()

            log_path = root / ".embedded" / "logs" / "session.log"
            self.assertTrue(log_path.is_file())
            content = log_path.read_text(encoding="utf-8")
            self.assertIn("Embedded Notebook - Console Logger", content)
            self.assertIn("[USAGE] Test opened", content)
            self.assertIn("[EXEC] Test verify cell 1", content)

    def test_should_open_terminal_respects_tty_and_flags(self):
        with mock.patch.object(cl, "has_terminal", return_value=True):
            self.assertFalse(cl.should_open_terminal([]))

        with mock.patch.object(cl, "has_terminal", return_value=False):
            self.assertFalse(cl.should_open_terminal(["--no-terminal"]))
            with mock.patch.dict(os.environ, {"EMBEDDED_NOTEBOOK_NO_TERMINAL": "1"}):
                self.assertFalse(cl.should_open_terminal([]))
            with mock.patch.dict(
                os.environ,
                {"DISPLAY": ":0"},
                clear=True,
            ):
                if sys.platform.startswith("linux"):
                    self.assertTrue(cl.should_open_terminal([]))

    def test_linux_terminal_command_prefers_available_emulator(self):
        log_path = Path("/tmp/session.log")
        with mock.patch("scripts.console_logger.shutil.which") as mock_which:
            mock_which.side_effect = lambda name: "/usr/bin/gnome-terminal" if name == "gnome-terminal" else None
            cmd = cl._linux_terminal_command(log_path, 12345)
        self.assertIsNotNone(cmd)
        self.assertEqual(cmd[0], "/usr/bin/gnome-terminal")
        self.assertIn("--pid=12345", " ".join(cmd))


if __name__ == "__main__":
    unittest.main()
