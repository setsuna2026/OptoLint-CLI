"""link 的米/公里单位等价和距离校验黑盒回归。"""
import json, math, subprocess, sys
from pathlib import Path
import pytest

CLI = Path(__file__).resolve().parents[1] / "cli" / "optolint.py"
LINK = {"tx_power_mw": 1, "coupling_loss_db": 1,
        "transmission_loss_db_per_km": 0.2, "responsivity_a_per_w": 0.5}


def calc(distance):
    return subprocess.run([sys.executable, str(CLI), "calc", "-"],
                          input=json.dumps({"link": {**LINK, **distance}}),
                          capture_output=True, text=True, timeout=30)


@pytest.mark.parametrize("meters,km", [(500, 0.5), (0, 0), (1000, 1)])
def test_distance_m_exactly_matches_km(meters, km):
    m, k = calc({"distance_m": meters}), calc({"distance_km": km})
    assert m.returncode == k.returncode == 0 and m.stderr == k.stderr == ""
    out = json.loads(m.stdout)
    assert out["ok"] is True and out == json.loads(k.stdout)
    assert out["result"]["link"]["total_loss_db"] == 1 + 0.2 * km


@pytest.mark.parametrize("km", [0, 0.5, None])
def test_rejects_both_distance_units(km):
    p = calc({"distance_m": 500, "distance_km": km})
    assert p.returncode == 2 and p.stderr == ""
    out = json.loads(p.stdout)
    assert out["ok"] is False and out["error"]["code"] == "INVALID_INPUT"
    assert "distance_m" in out["error"]["message"] and "distance_km" in out["error"]["message"]


@pytest.mark.parametrize("unit", ["distance_m", "distance_km"])
@pytest.mark.parametrize("value", [-1, -1e-300, math.inf, -math.inf, math.nan, True, "500", None])
def test_invalid_distance(unit, value):
    p = calc({unit: value})
    assert p.returncode == 2 and p.stderr == ""
    out = json.loads(p.stdout)
    assert out["ok"] is False and out["error"]["code"] == "INVALID_INPUT"
    assert unit in out["error"]["message"]


def test_distance_is_required():
    p = calc({})
    assert p.returncode == 2
    assert json.loads(p.stdout)["ok"] is False
