"""r_hv_clearance 好/坏例:默认工程估算表250V->5mm,非爬电/电气间隙。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rules.r_hv_clearance import check  # noqa: E402

OPTO = {"refdes": "U1", "model": "PC817", "x": 0, "y": 0}


def lv(refdes, x, y=0, **kw):
    return {"refdes": refdes, "side": "lv", "x": x, "y": y, **kw}


def test_good_opto_far_from_lv():  # 距离达标但缺封装参数:仅 UNSOLVED warning,不静默通过
    alerts = check([OPTO, lv("R5", 8)], [], {"voltage_v": 250})
    assert [(a["level"], a["code"]) for a in alerts] == [("warning", "HV_CLEARANCE_UNSOLVED")]
    assert "UNSOLVED" in alerts[0]["message"] and "DEFAULT_TABLE" in alerts[0]["message"]


def test_good_boundary_equal_required():
    alerts = check([OPTO, lv("R5", 5)], [], {"voltage_v": 250})
    assert [a["code"] for a in alerts] == ["HV_CLEARANCE_UNSOLVED"]  # 等距不报 error,仍 UNSOLVED


def test_bad_opto_too_close_to_lv():
    alerts = check([OPTO, lv("R5", 3)], [], {"voltage_v": 250})
    assert [a["code"] for a in alerts] == ["HV_CLEARANCE_UNSOLVED", "HV_CLEARANCE"]
    a = alerts[1]
    assert (a["level"], a["code"], a["refdes"]) == ("error", "HV_CLEARANCE", "U1")
    assert "R5" in a["message"] and "3.00mm" in a["message"] and "5.00mm" in a["message"]
    assert "UNSOLVED(缺封装爬电/开槽参数,来源=DEFAULT_TABLE)默认工程估算间距(未按IEC 60664认证)" in a["message"]
    assert all(word in a["message"] for word in ("中心距", "元件间距", "近似", "非爬电距离", "非电气间隙"))
    assert "爬电要求" not in a["message"]


def test_bad_side_from_net_voltage():
    comps = [{"refdes": "Q1", "x": 0, "y": 0}, {"refdes": "R6", "x": 2, "y": 0}]
    nets = [{"name": "HV_BUS", "voltage_v": 220, "refdes": ["Q1"]},
            {"name": "VCC_3V3", "voltage_v": 3.3, "refdes": ["R6"]}]
    alerts = check(comps, nets, {"clearance_table_mm": {250: 5.0}, "voltage_v": 220})
    assert len(alerts) == 1 and alerts[0]["net"] == "HV_BUS"
    assert all(word in alerts[0]["message"] for word in ("近似", "非爬电距离", "非电气间隙"))


def test_custom_table_and_override():
    comps = [OPTO, lv("R5", 3)]
    assert check(comps, [], {"voltage_v": 100,
                             "clearance_table_mm": [[100, 2.0]]}) == []
    alerts = check(comps, [], {"min_clearance_mm": 4.0})
    assert len(alerts) == 1
    assert "用户给定间距要求(未按IEC 60664认证)4.00mm" in alerts[0]["message"]
    assert all(word in alerts[0]["message"] for word in ("近似", "非爬电距离", "非电气间隙"))


def test_mil_unit_and_package_size():
    comps = [OPTO, lv("R5", 100)]  # 100mil=2.54mm<5mm
    assert [a["code"] for a in check(comps, [], {"coord_unit": "mil"})] == ["HV_CLEARANCE_UNSOLVED", "HV_CLEARANCE"]
    big = [dict(OPTO, width_mm=4, height_mm=3), lv("R5", 6, width_mm=4, height_mm=3)]
    alerts = check(big, [], {"voltage_v": 250})
    assert len(alerts) == 2 and "1.00mm" in alerts[1]["message"]  # 中心6-半径2.5*2=1mm
    assert all(word in alerts[1]["message"] for word in ("近似", "非爬电距离", "非电气间隙"))


def test_unknown_side_or_missing_xy_skipped():
    comps = [{"refdes": "U1", "model": "PC817"},  # 无坐标
             {"refdes": "R7", "x": 1, "y": 0}, lv("R8", 1)]  # R7侧别不明
    assert check(comps, [], {"voltage_v": 250}) == []
