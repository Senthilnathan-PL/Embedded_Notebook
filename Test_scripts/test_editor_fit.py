"""Tests for AutoEditor and MarkdownCell height fitting on font and content changes."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtWidgets import QApplication
from scripts.main_window import MainWindow


class TestEditorFit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_font_increase_grows_code_cell_and_shows_all_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            win = MainWindow(app_root=tmp, prompt_setup=False)
            try:
                win.show()
                cell = win.notebook.code_cells()[0]
                code = "\n".join(f"int var_{i} = {i};" for i in range(15))
                code += "\n// " + ("x" * 260)
                cell.editor.setPlainText(code)
                self.app.processEvents()

                h_before = cell.editor.height()
                cell_h_before = cell.height()

                for _ in range(6):
                    win.increase_code_font_size()
                self.app.processEvents()

                self.assertGreater(cell.editor.height(), h_before)
                self.assertGreater(cell.height(), cell_h_before)

                # Verify viewport height fits all blocks (nothing clipped)
                doc = cell.editor.document()
                total_block_h = 0.0
                b = doc.firstBlock()
                while b.isValid():
                    total_block_h += cell.editor.blockBoundingRect(b).height()
                    b = b.next()
                self.assertGreaterEqual(cell.editor.viewport().height(), int(total_block_h))
            finally:
                win.dirty = False
                win.close()

    def test_markdown_edit_mode_grows_with_wrapped_text_and_font(self):
        with tempfile.TemporaryDirectory() as tmp:
            win = MainWindow(app_root=tmp, prompt_setup=False)
            try:
                win.show()
                md = win.notebook.add_markdown("hello")
                md.toggle()  # switch to edit mode
                md.view.setPlainText(("word " * 120).strip())
                self.app.processEvents()

                h_before = md.view.height()
                for _ in range(5):
                    win.increase_code_font_size()
                self.app.processEvents()

                self.assertGreater(md.view.height(), h_before)
            finally:
                win.dirty = False
                win.close()


if __name__ == "__main__":
    unittest.main()
