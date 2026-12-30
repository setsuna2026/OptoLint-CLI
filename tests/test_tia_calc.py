"""3组典型参数:期望值按tia_calc docstring同一二阶公式手工代入算得,容差1%。"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.tia_calc import design_tia  # noqa: E402

TOL = 0.01


def close(actual, expected):
    assert actual == pytest.approx(expected, rel=TOL)


def test_case1_gain_10k_cin_10pf_gbw_100mhz():
    r = design_tia(cin_f=10e-12, gbw_hz=100e6, target_gain_ohm=10e3,
                   target_bandwidth_hz=10e6)
    close(r.rf_ohm, 10e3)
    close(r.cf_f, 1.777011e-12)
    close(r.f_3db_hz, 1.162499e7)
    close(r.q, 0.707107)
    close(r.phase_margin_deg, 65.5302)
    assert r.meets_bandwidth is True


def test_case2_photocurrent_10ua_to_0v5_cin_2pf_gbw_1ghz():
    r = design_tia(cin_f=2e-12, gbw_hz=1e9, photocurrent_a=10e-6, vout_v=0.5,
                   target_bandwidth_hz=50e6)
    close(r.rf_ohm, 50e3)
    close(r.cf_f, 1.127930e-13)
    close(r.f_3db_hz, 3.881473e7)
    close(r.phase_margin_deg, 65.5302)
    assert r.meets_bandwidth is False


def test_case3_large_pd_cin_50pf_gbw_10mhz_critically_damped():
    r = design_tia(cin_f=50e-12, gbw_hz=10e6, rf_ohm=100e3, q_target=0.5)
    close(r.cf_f, 5.801051e-12)
    close(r.f0_hz, 5.340586e5)
    close(r.f_3db_hz, 3.437170e5)
    close(r.q, 0.5)
    close(r.phase_margin_deg, 76.3454)
    assert r.meets_bandwidth is None


@pytest.mark.parametrize("q_target", [0.1, 0.4, 0.5])
def test_returned_q_equals_target_low_q_regime(q_target):
    # s=wu*Rf*Cin=0.00628,Qmax≈0.502;旧不动点迭代在此区发散/抛math domain
    r = design_tia(cin_f=1e-12, gbw_hz=10e6, rf_ohm=100, q_target=q_target)
    assert r.q == pytest.approx(q_target, rel=1e-6)
    assert r.cf_f > 0


def test_unreachable_q_raises_clear_error():
    with pytest.raises(ValueError, match="exceeds Qmax"):
        design_tia(cin_f=1e-12, gbw_hz=10e6, rf_ohm=100, q_target=0.707)


def test_extreme_q_phase_margin_no_div_zero():
    r = design_tia(cin_f=10e-12, gbw_hz=100e6, rf_ohm=10e3, cf_f=1e-3)
    assert 0 < r.q < 1e-3
    assert r.phase_margin_deg == pytest.approx(90.0, abs=1e-3)


def test_validation():
    with pytest.raises(ValueError):
        design_tia(cin_f=0, gbw_hz=100e6, rf_ohm=10e3)
    with pytest.raises(ValueError):
        design_tia(cin_f=10e-12, gbw_hz=-1, rf_ohm=10e3)
    with pytest.raises(ValueError):
        design_tia(cin_f=10e-12, gbw_hz=100e6)  # 无增益来源
    with pytest.raises(ValueError):
        design_tia(cin_f=10e-12, gbw_hz=100e6, photocurrent_a=10e-6)  # 缺vout
