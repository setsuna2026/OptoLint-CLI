"""子进程黑盒测cli/optolint.py:calc正例/坏输入、lint报告与exit码。"""
import json, subprocess, sys
from pathlib import Path
import pytest
CLI = Path(__file__).resolve().parents[1] / "cli" / "optolint.py"
SPEC = {"link": {"tx_power_mw": 1.0, "distance_km": 0.0, "coupling_loss_db": 0.0,
                 "transmission_loss_db_per_km": 0.0, "responsivity_a_per_w": 0.5},
        "tia": {"cin_f": 10e-12, "gbw_hz": 100e6, "target_gain_ohm": 10e3,
                "target_bandwidth_hz": 10e6},
        "noise": {"rf_ohm": 10e3, "bandwidth_hz": 1e6, "i_signal_a": 5e-4}}
def run(*args, stdin=""):
    return subprocess.run([sys.executable, str(CLI), *args], input=stdin,
                          capture_output=True, text=True, timeout=30)
def test_calc_stdin_positive():
    p = run("calc", stdin=json.dumps(SPEC))
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout); assert out["ok"] is True
    link, tia, noise = (out["result"][k] for k in ("link", "tia", "noise"))
    assert link["rx_power_mw"] == pytest.approx(1.0)
    assert link["rx_power_dbm"] == pytest.approx(0.0, abs=1e-9)
    assert link["photocurrent_a"] == pytest.approx(5e-4)
    assert tia["rf_ohm"] == pytest.approx(10e3) and tia["meets_bandwidth"] is True
    assert noise["v_signal"] == pytest.approx(5.0) and noise["snr_db"] > 0
def test_calc_file_positive(tmp_path):
    f = tmp_path / "spec.json"; f.write_text(json.dumps({"link": SPEC["link"]}))
    p = run("calc", str(f)); assert p.returncode == 0, p.stderr
    assert json.loads(p.stdout)["result"]["link"]["total_loss_db"] == 0.0
@pytest.mark.parametrize("bad", ["不是JSON", "{}", '{"link": {"tx_power_mw": -1}}',
                                 '{"unknown": {}}', '{"tia": {"cin_f": 1e-11}}'])
def test_calc_bad_input_structured_error(bad):
    p = run("calc", stdin=bad); assert p.returncode == 2
    out = json.loads(p.stdout)
    assert out["ok"] is False and out["error"]["code"] == "INVALID_INPUT" and out["error"]["message"]
@pytest.mark.parametrize("level,status,code", [(None, "pass", 0),
                                                ("warning", "warn", 1), ("error", "fail", 2)])
def test_lint_project_json_exit_by_status(tmp_path, level, status, code):
    rules = tmp_path / "rules"; rules.mkdir()
    warn = "[]" if level is None else f'[{{"level": "{level}", "code": "FAKE_RULE", "message": "假告警"}}]'
    (rules / "r_fake.py").write_text(f"def check(components, nets, params):\n    return {warn}\n")
    proj = tmp_path / "project.json"
    proj.write_text(json.dumps({"components": [{"refdes": "U1"}], "nets": [], "params": {}}))  # WO-ASTRA1:空工程不得pass,正例须非空
    p = run("lint", str(proj), "--rules-dir", str(rules))
    assert p.returncode == code, p.stderr
    out = json.loads(p.stdout)
    assert out["conclusion"]["status"] == status
    assert len(out["warnings"]) == (0 if level is None else 1)
def test_lint_project_dir_real_rules():
    p = run("lint", str(CLI.parents[1] / "samples" / "synth_tia"))
    out = json.loads(p.stdout)
    assert p.returncode == {"pass": 0, "warn": 1, "fail": 2, "incomplete": 2}[out["conclusion"]["status"]]
    assert {x["name"]: x["value"] for x in out["parameters"]}["components"] == 3
def test_lint_bad_path_structured_error():
    p = run("lint", "some/nonexistent/project.json"); assert p.returncode == 3
    out = json.loads(p.stdout)
    assert out["ok"] is False and out["error"]["code"] == "INVALID_INPUT"
def test_lint_dir_feeds_nets_to_rules(tmp_path):  # 目录模式nets喂runner
    rules = tmp_path / "rules"; rules.mkdir()
    (rules / "r_nets.py").write_text("def check(components, nets, params):\n    net = next((n for n in nets if n.get('name') == 'TIA_IN'), {})\n    ok = net.get('trace_length_mm', 0) > 0 and len(net.get('pins') or []) == 3\n    return [{'level': 'warning', 'code': 'NETS_OK', 'net': 'TIA_IN', 'message': 'nets已喂入'}] if ok else []\n")
    p = run("lint", str(CLI.parents[1] / "samples" / "synth_tia"), "--rules-dir", str(rules))
    assert p.returncode == 1, p.stderr; assert json.loads(p.stdout)["warnings"][0]["code"] == "NETS_OK"
