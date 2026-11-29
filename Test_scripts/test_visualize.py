"""Tests for HTML visualization launcher in MainWindow."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QApplication

from scripts.main_window import MainWindow


class TestVisualizeHtml(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_open_visualize_dialog_uses_html_filter_and_opens_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            vis_dir = root / "Visualize"
            vis_dir.mkdir()
            html_file = vis_dir / "demo.html"
            html_file.write_text("<html><body>Hi</body></html>", encoding="utf-8")

            win = MainWindow(app_root=root, prompt_setup=False)
            try:
                with mock.patch(
                    "scripts.main_window.QFileDialog.getOpenFileName",
                    return_value=(str(html_file), "HTML Files (*.html *.htm)"),
                ) as mock_dlg, mock.patch(
                    "scripts.main_window.QDesktopServices.openUrl",
                    return_value=True,
                ) as mock_open:
                    win.open_visualize_dialog()

                mock_dlg.assert_called_once()
                args = mock_dlg.call_args[0]
                self.assertEqual(args[2], str(vis_dir))
                self.assertIn("*.html", args[3])
                self.assertNotIn("*.py", args[3])

                mock_open.assert_called_once()
                opened_url = mock_open.call_args[0][0]
                self.assertIsInstance(opened_url, QUrl)
                self.assertEqual(Path(opened_url.toLocalFile()), html_file.resolve())
            finally:
                win.close()

    def test_open_visualize_dialog_falls_back_to_webbrowser(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            html_file = root / "fallback.htm"
            html_file.write_text("<html></html>", encoding="utf-8")

            win = MainWindow(app_root=root, prompt_setup=False)
            try:
                with mock.patch(
                    "scripts.main_window.QFileDialog.getOpenFileName",
                    return_value=(str(html_file), "HTML Files (*.html *.htm)"),
                ), mock.patch(
                    "scripts.main_window.QDesktopServices.openUrl",
                    return_value=False,
                ), mock.patch(
                    "scripts.main_window.webbrowser.open",
                    return_value=True,
                ) as mock_wb:
                    win.open_visualize_dialog()

                mock_wb.assert_called_once_with(html_file.resolve().as_uri())
            finally:
                win.close()


if __name__ == "__main__":
    unittest.main()
