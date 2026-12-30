"""led_power 手工解析解对比：期望值由公式手算写死，容差 0.5%。"""
import math, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.led_power import led_string  # noqa: E402

TOL = 0.005

# (入参, V_R, R理想Ω, I实A, P W, 降额比, 判定)
CASES = [
    # 5V单颗红光：V_R=3，R=3/0.02=150，P=3×0.02=0.06，比=0.06/0.25=0.24
    ((5.0, 1, 2.0, 0.02, 0.25), 3.0, 150.0, 0.02, 0.06, 0.24, "绿"),
    # 12V三颗白光实选6.8Ω：V_R=2.4，R=2.4/0.35≈6.857，
    # I实=2.4/6.8≈0.352941，P=2.4×I实≈0.847059，比=0.847059/2≈0.423529
    ((12.0, 3, 3.2, 0.35, 2.0, 6.8), 2.4, 6.857142857,
     0.352941176, 0.847058824, 0.423529412, "绿"),
    # 24V六颗大功率：V_R=6，R=6/0.7≈8.571，P=6×0.7=4.2，比=4.2/5=0.84
    ((24.0, 6, 3.0, 0.7, 5.0), 6.0, 8.571428571, 0.7, 4.2, 0.84, "红"),
]


def _rel(got, want):
    return abs(got - want) / abs(want) if want else abs(got - want)


@pytest.mark.parametrize("args,vr,r,i,p,ratio,verdict", CASES)
def test_led_string_analytic(args, vr, r, i, p, ratio, verdict):
    got = led_string(*args)
    for g, w in zip(got[:5], (vr, r, i, p, ratio)):
        assert _rel(g, w) <= TOL
    assert got.verdict == verdict


def test_derating_boundaries():
    # V_R=2，P=2×0.1=0.2：额定0.4时比=0.5恰绿，额定0.25时比=0.8恰黄
    assert led_string(5.0, 1, 3.0, 0.1, 0.4).verdict == "绿"
    assert led_string(5.0, 1, 3.0, 0.1, 0.25).verdict == "黄"
    assert led_string(5.0, 1, 3.0, 0.1, 0.24).verdict == "红"


@pytest.mark.parametrize("args", [
    (3.0, 1, 3.0, 0.02),        # V_R=0 无压降
    (5.0, 2, 3.0, 0.02),        # V_R<0 供电不足
    (0.0, 1, 2.0, 0.02), (-5.0, 1, 2.0, 0.02),
    (5.0, 0, 2.0, 0.02), (5.0, 1, 0.0, 0.02),
    (5.0, 1, 2.0, 0.0), (5.0, 1, 2.0, -0.02),
    (math.inf, 1, 2.0, 0.02), (5.0, 1, math.nan, 0.02),
    (5.0, 1, 2.0, 0.02, 0.0), (5.0, 1, 2.0, 0.02, 0.25, 0.0),
])
def test_rejects_invalid(args):
    with pytest.raises(ValueError):
        led_string(*args)


@pytest.mark.parametrize("count", [1.5, True, "2"])
def test_rejects_bad_count(count):
    with pytest.raises(TypeError):
        led_string(5.0, count, 2.0, 0.02)
