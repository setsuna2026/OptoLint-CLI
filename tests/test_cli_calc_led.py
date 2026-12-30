"""LED calc 的字段、可选电阻参数和坏输入黑盒回归。"""
import json, subprocess, sys
from pathlib import Path
import pytest

CLI = Path(__file__).resolve().parents[1] / "cli" / "optolint.py"
LED = {"supply_v": 5, "led_count": 1, "vf_v": 2, "target_current_a": 0.02}


def calc(spec, *args):
    return subprocess.run([sys.executable, str(CLI), "calc", *args], input=json.dumps(spec),
                          capture_output=True, text=True, timeout=30)


@pytest.mark.parametrize("optional,current,power,ratio,verdict", [
    ({}, 0.02, 0.06, 0.24, "绿"),
    ({"resistor_rating_w": 0.1}, 0.02, 0.06, 0.6, "黄"),
    ({"chosen_resistor_ohm": 100}, 0.03, 0.09, 0.36, "绿"),
    ({"resistor_rating_w": 0.1, "chosen_resistor_ohm": 100}, 0.03, 0.09, 0.9, "红"),
])
def test_led_results(optional, current, power, ratio, verdict):
    p = calc({"led": {**LED, **optional}})
    assert p.returncode == 0 and p.stderr == ""
    out = json.loads(p.stdout)
    assert out["ok"] is True
    result = out["result"]["led"]
    assert result.pop("verdict") == verdict
    assert result == pytest.approx({"headroom_v": 3, "resistor_ohm": 150,
                                   "actual_current_a": current, "resistor_power_w": power,
                                   "derating_ratio": ratio})


def test_led_with_noise_from_file(tmp_path):
    spec = {"led": LED, "noise": {"rf_ohm": 1e5, "bandwidth_hz": 1e6}}
    source = tmp_path / "calc.json"
    source.write_text(json.dumps(spec), encoding="utf-8")
    p = calc({}, str(source))
    assert p.returncode == 0 and p.stderr == ""
    result = json.loads(p.stdout)["result"]
    assert result["led"]["headroom_v"] == 3 and result["noise"]["snr_db"] is None


@pytest.mark.parametrize("led", [None, [], {}, {**LED, "supply_v": 1},
                                 {**LED, "led_count": 0}, {**LED, "chosen_resistor_ohm": 0}])
def test_invalid_led_is_structured(led):
    p = calc({"led": led})
    assert p.returncode == 2 and p.stderr == ""
    out = json.loads(p.stdout)
    assert out["ok"] is False and out["error"]["code"] == "INVALID_INPUT"


@pytest.mark.parametrize("spec", [{"unknown": {}}, {"led": LED, "unknown": {}}])
def test_unknown_section_lists_led(spec):
    p = calc(spec)
    assert p.returncode == 2
    out = json.loads(p.stdout)
    assert out["ok"] is False
    assert "link/tia/noise/led" in out["error"]["message"]
