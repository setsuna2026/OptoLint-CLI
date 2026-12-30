"""scripts/demo_e2e.sh 可选真板模式 (REAL_BOARD) 测试。

提供模式用仓内自建板目录作本地路径替身, 只验流水线接线 (validate+lint+
HTML/SVG/patch 产物与打印口径), 不宣称第三方真板结果; 第三方文件不入仓。
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def run_demo(out, real_board=None):
    env = {k: v for k, v in os.environ.items() if k != "REAL_BOARD"}
    env["PYTHON"] = sys.executable
    if real_board is not None:
        env["REAL_BOARD"] = str(real_board)
    return subprocess.run(["bash", str(REPO / "scripts/demo_e2e.sh"), str(out)],
                          capture_output=True, text=True, env=env, timeout=120)


class TestDemoE2ERealBoard(unittest.TestCase):
    def test_unset_skips_with_reason_and_passes(self):
        with tempfile.TemporaryDirectory() as d:
            r = run_demo(d)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("SKIP 未提供 REAL_BOARD", r.stdout)
            self.assertIn("skipped≠clean", r.stdout)
            self.assertIn("E2E PASS", r.stdout)
            self.assertFalse((Path(d) / "real.html").exists())

    def test_provided_runs_full_pipeline(self):
        board = REPO / "samples/real_eprj3/normal_ldo_demo"
        with tempfile.TemporaryDirectory() as d:
            r = run_demo(d, board)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("真板模式:", r.stdout)
            self.assertNotIn("SKIP 未提供 REAL_BOARD", r.stdout)
            self.assertIn("skipped≠clean", r.stdout)  # summary 三态口径保留
            self.assertIn("E2E PASS", r.stdout)
            for f in ("real-validate.json", "real-lint.json", "real.html",
                      "real.svg", "real.patch.json"):
                self.assertGreater((Path(d) / f).stat().st_size, 0, f)

    def test_provided_but_missing_fails_not_silent_skip(self):
        with tempfile.TemporaryDirectory() as d:
            r = run_demo(d, Path(d) / "no-such-board")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("FAIL REAL_BOARD 路径不存在", r.stdout)
            self.assertIn("E2E FAIL", r.stdout)


if __name__ == "__main__":
    unittest.main()
