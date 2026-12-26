import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class MarkdownOnly(unittest.TestCase):
    def test_demo_without_pandoc(self):
        repo = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "demo.md"
            cmd = [sys.executable, "-B", "tome-book/scripts/build_book.py", "--config",
                   "examples/mini-demo/book.json", "--md-only", "--md-out", str(dest),
                   "--pandoc", "intentionally-absent"]
            subprocess.run(cmd, cwd=repo, check=True)
            text = dest.read_text(encoding="utf8")
            self.assertIn("林舟", text)
            self.assertIn("一次失败的改版复盘", text)
            dest.write_text("keep", encoding="utf8")
            self.assertNotEqual(subprocess.run(cmd, cwd=repo, capture_output=True).returncode, 0)
            self.assertEqual(dest.read_text(encoding="utf8"), "keep")


if __name__ == "__main__":
    unittest.main()
