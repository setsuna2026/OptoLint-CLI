"""WO-B60:guard 铺铜子检可达 + PD 识别排除功耗 Pd 语境。

背景 ops/skipped根因诊断:opto_tia_demo 的 BPW34 靠 Description 里
「Pd - Power Dissipation:215mW」撞 \\bPD\\b 被认 PD(功耗缩写误认);
guard 铺铜子检读网 pour 标志,但 eprj3 路径 copper_regions 被丢弃,
POUR_NOT_KEPT_OUT 经真板路径不可达。阈值未动。
"""
from cli.project_load import load_project
from rules import r_guard_ring, r_pd_dist
from rules._pd import is_photodiode

AMP = {"refdes": "U1", "model": "OPA380AIDR", "x": 3, "y": 4}
NETS = [{"name": "SIG", "pins": ["D1.1", "U1.2"]}]  # 非高阻网名,靠 PD+U 才判


def _comp(desc, model="GENERIC"):
    return {"refdes": "D1", "model": model, "x": 0, "y": 0, "attrs": {"Description": desc}}


def test_power_dissipation_pd_not_photodiode():
    for desc in ("Pd - Power Dissipation:215mW", "Pd:215mW", "Power Dissipation (Pd): 0.5W",
                 "USB PD controller", "Pd功耗 215mW"):
        comp = _comp(desc)
        assert not is_photodiode(comp), desc
        # 不认 PD:pd_dist 走 skipped 非 clean,guard 不因 PD+U 同网误判高阻
        _, skips = r_pd_dist.check_with_state([comp, AMP], NETS, {})
        assert [s["code"] for s in skips] == ["PD_NO_PD"], desc
        _, skips = r_guard_ring.check_with_state([comp, AMP], NETS, {})
        assert [s["code"] for s in skips] == ["GUARD_NO_HIZ_NETS"], desc


def test_true_pd_still_recognized():
    # 真 PD:BPW34 即使 Description 带功耗句也靠型号认(真板 opto 口径)
    bpw = _comp("Peak Wavelength:900nm Pd - Power Dissipation:215mW", "BPW34")
    for comp in (bpw, _comp("", "SYNTH-PHOTODIODE"), _comp("", "PD"),
                 {"refdes": "D1", "kind": "光电二极管", "x": 0, "y": 0}):
        assert is_photodiode(comp), comp
        assert r_pd_dist.check([comp, AMP], NETS, {}) == []  # 5mm 内 clean
    far = {**bpw, "x": 30, "y": 40}
    out = r_pd_dist.check([far, AMP], NETS, {})
    assert [w["code"] for w in out] == ["PD_OPAMP_DIST_EXCEEDED"]  # 超距仍报


def test_guard_pour_judged_both_ways():
    hi = {"name": "TIA_IN", "pins": ["D1.1", "U1.2"], "guard_ring": True}
    assert r_guard_ring.check([AMP], [hi], {}) == []  # 无铺铜:不报挖空
    out = r_guard_ring.check([AMP], [{**hi, "pour": True}], {})
    assert [w["code"] for w in out] == ["POUR_NOT_KEPT_OUT"]  # 有铺铜未挖空
    assert r_guard_ring.check([AMP], [{**hi, "pour": True, "keepout": True}], {}) == []
    assert r_guard_ring.check([AMP], [{**hi, "pour": True}], {"pour_keepout_nets": ["TIA_IN"]}) == []


def _board(tmp_path, extra):
    (tmp_path / "b.epcb2").write_text(
        '{"type":"DOCHEAD","id":"d"}||{"docType":"PCB"}|\n'
        '{"type":"LINE","id":"l1"}||{"netName":"TIA_IN","layerId":1,"points":[[0,0],[100,0]]}|\n' + extra)
    return load_project(tmp_path)


def test_guard_pour_reachable_via_eprj3(tmp_path):
    # POUR 铜皮同名网回填 pour,子检经 eprj3 路径触发;无 POUR 不报
    pour = ('{"type":"POUR","id":"g1"}||{"netName":"TIA_IN","layerId":1,'
            '"points":[[0,0],[100,0],[100,10],[0,10]]}|\n')
    proj = _board(tmp_path, pour)
    net = next(n for n in proj["nets"] if n["name"] == "TIA_IN")
    assert net.get("pour") is True
    out = r_guard_ring.check([], proj["nets"], {"guard_ring_nets": ["TIA_IN"]})
    assert [w["code"] for w in out] == ["POUR_NOT_KEPT_OUT"]
    proj = _board(tmp_path, "")
    out = r_guard_ring.check([], proj["nets"], {"guard_ring_nets": ["TIA_IN"]})
    assert out == []
    # POLY 板框不算铺铜,不造新网
    poly = ('{"type":"POLY","id":"g2"}||{"netName":"TIA_IN","layerId":11,'
            '"points":[[0,0],[100,0],[100,10],[0,10]]}|\n')
    proj = _board(tmp_path, poly)
    net = next(n for n in proj["nets"] if n["name"] == "TIA_IN")
    assert not net.get("pour")
