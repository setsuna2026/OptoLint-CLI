"""WO-B13b:DECOUPLE锚点归属/电容组只报最近/冗余边际/非IC锚回归。

盲测Q6-Q8原FP8:bulk轨电容锚点归属错、电容组逐颗重复、冗余第三颗、
非IC位号误标作锚;金标Q1C5/Q2C22真阳性不得被单颗bulk误抑制。
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rules.r_decouple import check_with_state as decouple  # noqa: E402

NF = "CC0603KRX7R9BB104"   # 100nF
UF = "CL21A226MAQNNNE"     # 22uF bulk


def _board(caps, anchor_model="TPS54302DDCR"):
    """U1电源脚在原点;caps=[(refdes,x,model)]同挂VCC网。"""
    comps = [{"refdes": "U1", "x": 0, "y": 0, "model": anchor_model},
             *[{"refdes": r, "x": x, "y": 0, "model": m} for r, x, m in caps]]
    nets = [{"name": "VCC_3V3", "pins": [
        {"refdes": "U1", "pin": "1", "x": 0, "y": 0},
        *[{"refdes": r, "pin": "1", "x": x, "y": 0} for r, x, _ in caps]]}]
    return comps, nets


def _far(comps, nets):
    alerts, skips = decouple(comps, nets)
    return [a["refdes"] for a in alerts if a["code"] == "DECOUPLE_FAR"], skips


def test_served_anchor_redundant_bulk_not_reported():
    # 锚点已有100nF在2mm且同网另有bulk,20mm外22uF轨电容不报(Q7 C11型)
    far, skips = _far(*_board([("C1", 2, NF), ("C2", 20, UF), ("C3", 3, UF)]))
    assert far == []
    assert any(s["code"] == "DECOUPLE_REDUNDANT_SUPPRESSED" for s in skips)


def test_cap_group_only_nearest_reported():
    # 同锚点电容组全远:只报最近一颗(Q7 C24/C25型)
    far, _ = _far(*_board([("C1", 17, NF), ("C2", 20, UF), ("C3", 25, UF)]))
    assert far == ["C1"]


def test_single_bulk_does_not_substitute_100nf():
    # 单颗bulk在7.5mm(bulk阈内)不替代100nF:远距100nF仍报(金标Q1 C5型)
    far, _ = _far(*_board([("C1", 7.5, UF), ("C2", -6, NF)]))
    assert far == ["C2"]


def test_two_bulk_input_group_redundant_third():
    # 锚点已有2颗bulk在阈内,边际超阈第三颗100nF不报(Q7 C14型)
    far, _ = _far(*_board([("C1", 2.7, UF), ("C2", 3.8, UF), ("C3", -5.5, NF)]))
    assert far == []


def test_non_ic_anchor_excluded():
    # U位号误标10uH电感不作锚(Q8 U3型):无其他锚点则info未判+skip明示
    alerts, skips = decouple(*_board([("C1", 10, UF)], anchor_model="10uH"))
    assert [a["code"] for a in alerts] == ["DECOUPLE_NO_POWER_PIN"]
    assert any(s["code"] == "DECOUPLE_NON_IC_ANCHOR_SKIPPED" for s in skips)


def test_unserved_anchor_still_reported():
    far, _ = _far(*_board([("C1", 9, NF)]))  # Q8 C39型真阳性保留
    assert far == ["C1"]
