"""WO-B103:DECOUPLE_FAR 三板复算——Q1/Q2 真远,Q4 为容值误读假阳性。

Q4 C95 型号 HGC0402R5105K500NTEJ 真容值 105=1uF,旧 _model_cap 因
介质段 R5 以数字结尾漏检 105,反把电压码 500 读成 50pF,近端 bulk
被当 <1nF RF 跳过,U10 锚点服务信用丢失,远距 bulk C91 被误报 FAR。
修复:容值码+容差字母+三位电压码(105K500)优先识别。
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rules._decouple_caps import cap_f  # noqa: E402
from rules.r_decouple import check_with_state as decouple  # noqa: E402


def test_dielectric_digit_cap_code_not_voltage_code():
    assert abs(cap_f({"model": "HGC0402R5105K500NTEJ"}) - 1e-6) < 1e-12
    assert abs(cap_f({"model": "HGC0805R7475K500NSLJ"}) - 4.7e-6) < 1e-12
    # 同形态既有正确解析不回归。
    assert abs(cap_f({"model": "FCC0402B104K160AT"}) - 100e-9) < 1e-12
    assert abs(cap_f({"model": "CGA0402X5R475M250GT"}) - 4.7e-6) < 1e-12
    assert abs(cap_f({"model": "C1608X7R1E104K080AC"}) - 100e-9) < 1e-12
    # 尺寸段/RF 真容值不被新优先规则误杀(WO-B47)。
    assert abs(cap_f({"model": "UMK105CG181JV-F"}) - 180e-12) < 1e-15
    assert abs(cap_f({"model": "GRM188R71H105KA12D"}) - 1e-6) < 1e-12
    assert cap_f({"model": "UMK105CG"}) is None


def _board(with_near_bulk):
    comps = [{"refdes": "U10", "x": 0, "y": 0, "model": "TLV75533PDBVR"},
             {"refdes": "C91", "x": 12, "y": 0, "model": "CGA0402X5R475M250GT"}]
    pins = [{"refdes": "U10", "pin": "3", "x": 0, "y": 0},
            {"refdes": "C91", "pin": "2", "x": 12, "y": 0}]
    if with_near_bulk:
        comps.append({"refdes": "C95", "x": 1.5, "y": 0,
                      "model": "HGC0402R5105K500NTEJ"})
        pins.append({"refdes": "C95", "pin": "1", "x": 1.5, "y": 0})
    return comps, [{"name": "VCC_4V2", "pins": pins}]


def test_near_bulk_credits_anchor_far_bulk_redundant():
    alerts, skips = decouple(*_board(with_near_bulk=True))
    assert [a["code"] for a in alerts] == []
    assert not any(s["code"] == "DECOUPLE_RF_CAP_SKIPPED" for s in skips)
    assert any(s["code"] == "DECOUPLE_REDUNDANT_SUPPRESSED" for s in skips)


def test_unique_far_bulk_still_reports():
    alerts, _ = decouple(*_board(with_near_bulk=False))
    assert [(a["code"], a["refdes"]) for a in alerts] == [("DECOUPLE_FAR", "C91")]


def test_marginal_pad_distance_still_reports():
    # Q2 型边际超阈:焊盘距 5.11mm>5.00mm 如实报,不因复算放宽。
    comps = [{"refdes": "U7", "x": 5.11, "y": 0, "model": "TPS22919DCKR"},
             {"refdes": "C22", "x": 0, "y": 0, "model": "CC0603KRX7R9BB104"}]
    nets = [{"name": "E_VCC", "pins": [{"refdes": "U7", "pin": "5", "x": 5.11, "y": 0},
                                       {"refdes": "C22", "pin": "1", "x": 0, "y": 0}]}]
    alerts, _ = decouple(comps, nets)
    assert [(a["code"], a["refdes"]) for a in alerts] == [("DECOUPLE_FAR", "C22")]
    assert "5.11mm > 5.00mm" in alerts[0]["message"]
