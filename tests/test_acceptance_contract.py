"""WO-A2验收契约:三真板金标/白名单全过exit0;样本缺失exit≠0并打印哪项。"""
import json, subprocess, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/acceptance_contract.py"


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True, timeout=60)


@pytest.mark.skipif(not Path("/tmp/wo-c03/official").is_dir(), reason="三真板样本不在/tmp/wo-c03")
def test_three_real_boards_contract():
    proc = run()
    assert proc.returncode == 0, proc.stdout[-2000:]
    out = json.loads(proc.stdout)
    assert out["ok"] and out["fails"] == []
    assert [b["components"] for b in out["boards"]] == [12, 10, 16]
    for board in out["boards"]:
        assert board["skip_geometry"] == board["whitelist"]
        assert board["pin_nets"] > 0 and board["copper_regions"] > 0 and board["nets"]
        assert len(board["bom"]) == board["components"]
        assert all(refdes and model for refdes, model in board["bom"])


def test_missing_samples_fail_loudly(tmp_path):
    proc = run(str(tmp_path))
    assert proc.returncode != 0
    assert proc.stdout.count("FAIL") >= 3 and "样本缺失" in proc.stdout
