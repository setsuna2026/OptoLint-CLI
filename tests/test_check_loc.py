"""scripts/check_loc.py 的测试（unittest 写法，pytest 可直接收集）。"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import check_loc


def write(root, name, lines):
    p = Path(root) / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


class TestCheckLoc(unittest.TestCase):
    def test_counts_excluding_blank_and_comment(self):
        with tempfile.TemporaryDirectory() as d:
            p = write(d, "a.py", ["x = 1", "", "   ", "# 注释",
                                  "  # 缩进注释", "y = 2  # 行尾注释计入"])
            self.assertEqual(check_loc.logical_lines(p), 2)

    def test_exactly_60_passes_61_fails(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "ok.py", [f"v{i} = {i}" for i in range(60)])
            self.assertEqual(check_loc.main([d]), 0)
            write(d, "big.py", [f"v{i} = {i}" for i in range(61)])
            self.assertEqual(check_loc.main([d]), 1)
            violations = check_loc.find_violations(d)
            self.assertEqual([(p.name, n) for p, n in violations],
                             [("big.py", 61)])

    def test_nested_scanned_and_pycache_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "sub/deep.py", ["x = 1"] * 61)
            write(d, "__pycache__/cached.py", ["x = 1"] * 100)
            names = [p.name for p, _ in check_loc.find_violations(d)]
            self.assertEqual(names, ["deep.py"])

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            write(d, "big.py", ["x = 1"] * 61)
            r = subprocess.run(
                [sys.executable, str(REPO / "scripts/check_loc.py"), d],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("big.py", r.stdout)
            self.assertIn("61", r.stdout)


if __name__ == "__main__":
    unittest.main()
