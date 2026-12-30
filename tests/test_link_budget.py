"""link_budget 手工解析解对比：期望值均由公式手算写死，容差 0.5%。"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.link_budget import dbm_to_mw, link_budget, mw_to_dbm  # noqa: E402

TOL = 0.005  # 相对误差上限 0.5%

# (入参, 期望总损耗dB, 期望Prx mW, 期望Prx dBm, 期望Iph A)
CASES = [
    # 无损耗：Prx=Ptx=10mW=10dBm，Iph=0.8×0.010=0.008A
    ((10.0, 0.0, 0.0, 0.0, 0.8), 0.0, 10.0, 10.0, 0.008),
    # L=3+0.2×10=5dB，Prx=10^-0.5≈0.316228mW=-5dBm，Iph=0.9×3.16228e-4
    ((1.0, 10.0, 3.0, 0.2, 0.9), 5.0, 0.316227766, -5.0, 0.000284604989),
    # L=1.5+0.35×2=2.2dB，Prx=100×10^-0.22≈60.255959mW=17.8dBm，Iph=0.5×0.0602560
    ((100.0, 2.0, 1.5, 0.35, 0.5), 2.2, 60.2559586, 17.8, 0.0301279793),
]


def _rel(got, want):
    return abs(got - want) / abs(want) if want else abs(got - want)


@pytest.mark.parametrize("args,loss,rx_mw,rx_dbm,iph", CASES)
def test_link_budget_analytic(args, loss, rx_mw, rx_dbm, iph):
    r = link_budget(*args)
    assert _rel(r.total_loss_db, loss) <= TOL
    assert _rel(r.rx_power_mw, rx_mw) <= TOL
    assert _rel(r.rx_power_dbm, rx_dbm) <= TOL
    assert _rel(r.photocurrent_a, iph) <= TOL


def test_dbm_roundtrip():
    assert _rel(mw_to_dbm(1.0), 0.0) <= TOL
    assert _rel(dbm_to_mw(-10.0), 0.1) <= TOL
    assert _rel(dbm_to_mw(mw_to_dbm(3.7)), 3.7) <= TOL


@pytest.mark.parametrize("args", [
    (-1.0, 0.0, 0.0, 0.0, 0.8), (1.0, -1.0, 0.0, 0.0, 0.8),
    (1.0, 0.0, -0.1, 0.0, 0.8), (1.0, 0.0, 0.0, -0.1, 0.8),
    (1.0, 0.0, 0.0, 0.0, -0.8), (0.0, 0.0, 0.0, 0.0, 0.8),
])
def test_rejects_negative(args):
    with pytest.raises(ValueError):
        link_budget(*args)
