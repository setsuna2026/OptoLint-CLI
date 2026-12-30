"""WO-J14a: 保护环/铺铜挖空 与 PD-运放间距 两规则好/坏测试。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "rules"))
import r_guard_ring  # noqa: E402
import r_pd_dist  # noqa: E402

COMPS = [
    {"refdes": "D1", "model": "SYNTH-PHOTODIODE", "x": 0, "y": 0},
    {"refdes": "U1", "model": "SYNTH-TIA-AMP", "x": 3, "y": 4},
]
NETS = [{"name": "TIA_IN", "pins": ["D1.1", "U1.2"]}]


def test_guard_good_no_warning():
    nets = [{**NETS[0], "guard_ring": True, "pour": True, "keepout": True}]
    assert r_guard_ring.check(COMPS, nets, {}) == []


def test_guard_bad_no_ring_and_pour_not_kept_out():
    nets = [{**NETS[0], "pour": True, "keepout": False}]
    out = r_guard_ring.check(COMPS, nets, {})
    assert [w["code"] for w in out] == ["NO_GUARD_RING", "POUR_NOT_KEPT_OUT"]
    assert all(w["level"] == "warning" and w["net"] == "TIA_IN" for w in out)
    assert all(set(w) == {"level", "code", "refdes", "net", "message"} for w in out)


def test_guard_net_counts_as_protection():
    nets = NETS + [{"name": "GUARD_TIA", "pins": ["U1.3"]}]
    assert r_guard_ring.check(COMPS, nets, {}) == []


def test_pd_dist_good_within_limit():
    # D1(0,0)-U1(3,4) 距离 5mm ≤ 默认上限 10mm
    assert r_pd_dist.check(COMPS, NETS, {}) == []


def test_pd_dist_bad_over_limit():
    comps = [COMPS[0], {**COMPS[1], "x": 30, "y": 40}]  # 距离 50mm
    out = r_pd_dist.check(comps, NETS, {})
    assert len(out) == 1
    assert out[0]["code"] == "PD_OPAMP_DIST_EXCEEDED"
    assert out[0]["level"] == "warning" and out[0]["refdes"] == "D1"
    assert out[0]["net"] == "TIA_IN" and "50.0mm" in out[0]["message"]


def test_pd_dist_custom_limit_and_missing_coord():
    out = r_pd_dist.check(COMPS, NETS, {"max_pd_opamp_dist_mm": 4})
    assert [w["code"] for w in out] == ["PD_OPAMP_DIST_EXCEEDED"]  # 5mm > 4mm
    no_xy = [{"refdes": "D1", "model": "PHOTODIODE"}, COMPS[1]]
    out = r_pd_dist.check(no_xy, NETS, {})
    assert [w["code"] for w in out] == ["PD_DIST_NO_COORD"]
    assert out[0]["level"] == "info"
