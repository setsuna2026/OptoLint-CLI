"""WO-ASTRA1假通过P0:空工程/零规则/全skipped/零clean不得EXIT0满分pass。"""
import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from lint.runner import run_lint  # noqa: E402
CLI = ROOT / "cli" / "optolint.py"

def _rules(tmp_path, src):
    d = tmp_path / "rules"; d.mkdir(); (d / "r_x.py").write_text(src); return d

def test_all_skipped_incomplete(tmp_path):
    d = _rules(tmp_path, "def check(p):\n return []\ndef check_with_state(p):\n return [], [{'code':'X_SKIPPED','reason':'缺参数'}]\n")
    rep = run_lint({"components": [{"refdes": "U1"}]}, rules_dir=d)
    assert rep["conclusion"]["status"] == "incomplete" and rep["conclusion"]["score"] == 0
    assert rep["rules"][0]["state"] == "skipped"

def test_zero_clean_info_only_incomplete(tmp_path):
    d = _rules(tmp_path, "def check(p):\n return [{'level':'info','code':'PARTIAL_NOTE','message':'部分判定'}]\n")
    rep = run_lint({"components": [{"refdes": "U1"}]}, rules_dir=d)
    assert rep["conclusion"]["status"] == "incomplete" and rep["conclusion"]["score"] == 0

def test_real_clean_still_passes(tmp_path):
    d = _rules(tmp_path, "def check(p):\n return []\n")
    rep = run_lint({"components": [{"refdes": "U1"}]}, rules_dir=d)
    assert rep["conclusion"] == {"status": "pass", "score": 100, "summary": rep["conclusion"]["summary"]}

def test_cli_third_party_all_skipped_exit2():
    p = subprocess.run([sys.executable, str(CLI), "lint", str(ROOT / "samples/third_party/robolink_matrix64")],
                       capture_output=True, text=True, timeout=30)
    out = json.loads(p.stdout)
    assert p.returncode == 2 and out["conclusion"]["status"] == "incomplete" and out["conclusion"]["score"] == 0
