"""tia_noise解析解对比与边界用例。"""
import math, os, sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from core.tia_noise import K_B, Q_E, tia_noise  # noqa: E402

RF, B, T = 1e5, 1e6, 300.0


def test_analytic_each_term():
    r = tia_noise(RF, B, i_signal_a=1e-6, i_dark_a=1e-9, en_v_sqrt_hz=5e-9,
                  in_a_sqrt_hz=1e-15, c_in_f=10e-12, temp_k=T)
    assert r["v_rf_thermal"] == pytest.approx(math.sqrt(4 * K_B * T * RF * B))
    assert r["v_shot"] == pytest.approx(RF * math.sqrt(2 * Q_E * 1.001e-6 * B))
    assert r["v_opamp_current"] == pytest.approx(RF * 1e-15 * math.sqrt(B))
    x = 2 * math.pi * 10e-12 * RF * B
    assert r["v_opamp_voltage"] == pytest.approx(
        5e-9 * math.sqrt(B) * math.sqrt(1 + x * x / 3))
    keys=("v_rf_thermal","v_shot","v_opamp_current","v_opamp_voltage")
    rss = math.sqrt(sum(r[k] ** 2 for k in keys))
    assert r["v_total_noise"] == pytest.approx(rss)
    assert r["v_signal"] == pytest.approx(0.1)
    assert r["snr_db"] == pytest.approx(20 * math.log10(0.1 / rss))
    assert r["i_noise_rms"] == pytest.approx(rss / RF)


def test_zero_capacitance():
    r = tia_noise(RF, B, en_v_sqrt_hz=5e-9, c_in_f=0.0)
    assert r["v_opamp_voltage"] == pytest.approx(5e-9 * math.sqrt(B))
    assert math.isfinite(r["v_total_noise"])


def test_extreme_rf_no_crash():
    for rf in (1e9, 1e12, 1e15):
        r = tia_noise(rf, B, i_signal_a=1e-9, en_v_sqrt_hz=5e-9, c_in_f=10e-12)
        assert all(math.isfinite(v) for v in r.values())


@pytest.mark.parametrize("bandwidth", [0.0, -1.0])
@pytest.mark.parametrize("signal", [0.0, 1e-6])
def test_nonpositive_bandwidth_rejected(bandwidth, signal):
    with pytest.raises(ValueError, match="bandwidth_hz"):
        tia_noise(RF, bandwidth, i_signal_a=signal, en_v_sqrt_hz=5e-9)


def test_zero_signal():
    assert tia_noise(RF, B)["snr_db"] == -math.inf


def test_bandwidth_scaling():
    a = tia_noise(RF, B)["v_rf_thermal"]
    assert tia_noise(RF, 4 * B)["v_rf_thermal"] == pytest.approx(2 * a)


@pytest.mark.parametrize("kw", [{"rf_ohm": 0}, {"rf_ohm": -1},
                                {"rf_ohm": RF, "bandwidth_hz": -1},
                                {"rf_ohm": RF, "c_in_f": -1e-12},
                                {"rf_ohm": math.inf}])
def test_invalid(kw):
    kw.setdefault("bandwidth_hz", B)
    with pytest.raises(ValueError):
        tia_noise(**kw)
