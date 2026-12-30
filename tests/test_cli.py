"""子进程黑盒测cli/optolint.py:calc正例(stdin+文件)、坏输入、lint占位。"""
import json, subprocess, sys
from pathlib import Path
import pytest

CLI = Path(__file__).resolve().parents[1] / "cli" / "optolint.py"
SPEC = {
    "link": {"tx_power_mw": 1.0, "distance_km": 0.0, "coupling_loss_db": 0.0,
             "transmission_loss_db_per_km": 0.0, "responsivity_a_per_w": 0.5},
    "tia": {"cin_f": 10e-12, "gbw_hz": 100e6, "target_gain_ohm": 10e3,
            "target_bandwidth_hz": 10e6},
    "noise": {"rf_ohm": 10e3, "bandwidth_hz": 1e6, "i_signal_a": 5e-4},
}


def run(*args, stdin=""):
    return subprocess.run([sys.executable, str(CLI), *args], input=stdin,
                          capture_output=True, text=True, timeout=30)


def test_calc_stdin_positive():
    p = run("calc", stdin=json.dumps(SPEC))
    assert p.returncode == 0, p.stderr
    out = json.loads(p.stdout)
    assert out["ok"] is True
    link, tia, noise = out["result"]["link"], out["result"]["tia"], out["result"]["noise"]
    assert link["rx_power_mw"] == pytest.approx(1.0)
    assert link["rx_power_dbm"] == pytest.approx(0.0, abs=1e-9)
    assert link["photocurrent_a"] == pytest.approx(5e-4)
    assert tia["rf_ohm"] == pytest.approx(10e3)
    assert tia["meets_bandwidth"] is True
    assert noise["v_signal"] == pytest.approx(5.0)
    assert noise["snr_db"] > 0


def test_calc_file_positive(tmp_path):
    f = tmp_path / "spec.json"
    f.write_text(json.dumps({"link": SPEC["link"]}), encoding="utf-8")
    p = run("calc", str(f))
    assert p.returncode == 0, p.stderr
    assert json.loads(p.stdout)["result"]["link"]["total_loss_db"] == 0.0


@pytest.mark.parametrize("bad", ["不是JSON", "{}", '{"link": {"tx_power_mw": -1}}',
                                 '{"unknown": {}}', '{"tia": {"cin_f": 1e-11}}'])
def test_calc_bad_input_structured_error(bad):
    p = run("calc", stdin=bad)
    assert p.returncode == 2
    out = json.loads(p.stdout)
    assert out["ok"] is False and out["error"]["code"] == "INVALID_INPUT"
    assert out["error"]["message"]


def test_lint_not_implemented_honest():
    p = run("lint", "some/project.eprj3")
    assert p.returncode == 3
    out = json.loads(p.stdout)
    assert out["ok"] is False and out["error"]["code"] == "NOT_IMPLEMENTED"
