"""WO-J54: lint 目录模式自动读同目录 params.json(经 params_guard 校验)，--params 优先。"""
import collections, json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "cli" / "optolint.py"


def run(*args):
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, timeout=30)


def counts(out):
    return collections.Counter(w["level"] for w in out["warnings"])


def test_bad_dir_auto_params_7error_4warning():
    p = run("lint", str(ROOT / "samples" / "bad"))
    assert p.returncode == 2, p.stderr
    out = json.loads(p.stdout)
    assert counts(out) == {"error": 7, "warning": 4}, out["warnings"]
    assert out["conclusion"]["status"] == "fail"


def test_good_dir_auto_params_pass():
    p = run("lint", str(ROOT / "samples" / "good"))
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout)
    assert out["warnings"] == [] and out["conclusion"]["score"] == 100


def test_explicit_params_overrides_dir_params(tmp_path):
    empty = tmp_path / "empty.json"
    empty.write_text("{}")
    p = run("lint", str(ROOT / "samples" / "bad"), "--params", str(empty))
    assert p.returncode == 2, p.stderr
    assert counts(json.loads(p.stdout)) != {"error": 7, "warning": 4}


def test_explicit_params_bad_value_rejected(tmp_path):
    bad = tmp_path / "params.json"
    bad.write_text(json.dumps({"supply_voltage_v": -5}))
    p = run("lint", str(ROOT / "samples" / "good"), "--params", str(bad))
    assert p.returncode == 3, p.stderr
    out = json.loads(p.stdout)
    assert out["ok"] is False and out["error"]["code"] == "INVALID_INPUT"
    assert "params" in out["error"]["message"]


def test_auto_params_bad_json_rejected(tmp_path):
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "params.json").write_text("不是JSON")
    p = run("lint", str(proj))
    assert p.returncode == 3, p.stderr
    assert json.loads(p.stdout)["error"]["code"] == "INVALID_INPUT"


def test_explicit_params_unknown_key_cleaned_not_rejected(tmp_path):
    params = tmp_path / "params.json"
    params.write_text(json.dumps({"unknown_key": 1, "supply_voltage_v": 5}))
    p = run("lint", str(ROOT / "samples" / "synth_tia"), "--params", str(params))
    assert p.returncode in (0, 1, 2), p.stderr  # 未知键剔除后照常签核，不报坏输入
    assert "conclusion" in json.loads(p.stdout)
