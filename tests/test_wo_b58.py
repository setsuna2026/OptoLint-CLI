"""WO-B58 hv 隔离域低压侧推断:ISO网名/光耦输出侧网域判低压侧,跨域不判侧。
口径:光耦仍按高压侧隔离器件计,间距中心距近似;无用户间距表仍 UNSOLVED,
不靠推断变绿。真板 opto_tia_demo[REAL_ENGINE_SELF_BUILT] R4 全脚在隔离域。"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from rules._hv_domain import iso_lv_map  # noqa: E402
from rules.r_hv_clearance import OPTO, check_with_state  # noqa: E402
U2 = {"refdes": "U2", "model": "PC817C", "x": 0, "y": 0,
      "pins": {"AN": "OPTO_ANODE", "CAT": "GND", "COL": "ISO_OUT", "EM": "GND_ISO"}}
J1 = {"refdes": "J1", "model": "HDR", "x": 1, "y": 0,  # 跨域连接器:不判侧
      "pins": {"1": "VCC_3V3", "2": "GND", "3": "TIA_OUT", "4": "ISO_OUT"}}
def r4(x): return {"refdes": "R4", "model": "10k", "x": x, "y": 0, "pins": {"1": "VCC_ISO", "2": "ISO_OUT"}}
TABLE = {"clearance_table_mm": {250: 5.0}, "voltage_v": 250}
def test_wo_b58_close_iso_lv_still_reported():
    # 真间距不足仍报:R4 全脚隔离域判低压侧,距光耦3mm<5mm;J1跨域不入低压侧
    alerts, skips = check_with_state([U2, J1, r4(3)], [], {"voltage_v": 250})
    assert [a["code"] for a in alerts] == ["HV_CLEARANCE_UNSOLVED", "HV_CLEARANCE"] and skips == []
    assert "R4" in alerts[1]["message"] and "J1" not in alerts[1]["message"]
    assert iso_lv_map([U2, J1, r4(3)], [], OPTO) == {"R4": "ISO_OUT"}
def test_wo_b58_normal_isolation_no_false_positive():
    # 正常隔离不误报:距10mm达标;给用户表 clean,无表仅 UNSOLVED 明示非安规通过
    assert check_with_state([U2, J1, r4(10)], [], TABLE) == ([], [])
    alerts, skips = check_with_state([U2, J1, r4(10)], [], {"voltage_v": 250})
    assert [a["code"] for a in alerts] == ["HV_CLEARANCE_UNSOLVED"] and skips == []
def test_wo_b58_no_hv_object_still_skipped():
    # 无高压对象仍 skip:只有隔离域元件+普通元件,低压侧1/高压侧0不签核
    comps = [r4(10), {"refdes": "R1", "x": 0, "y": 0, "pins": {"1": "VCC_3V3", "2": "GND"}}]
    alerts, skips = check_with_state(comps, [], TABLE)
    assert alerts == [] and [s["code"] for s in skips] == ["HV_NO_HV_LV_PAIR"]
    assert "高压侧0/低压侧1" in skips[0]["reason"]
def test_wo_b58_output_net_domain_without_iso_name():
    # 光耦两侧推断:输出网名无 ISO(SIG_OUT)也成隔离域,全脚在域内判低压侧;
    # nets 侧引脚写法同样成立(元件无 pins,靠 nets 的 COL/EM 脚号)
    u2 = {"refdes": "U2", "model": "PC817C", "x": 0, "y": 0}
    r = {"refdes": "R4", "x": 3, "y": 0}
    nets = [{"name": "SIG_OUT", "pins": [{"refdes": "U2", "pin": "COL"}, {"refdes": "R4", "pin": "2"}]},
            {"name": "GND_ISO", "pins": [{"refdes": "U2", "pin": "EM"}]},
            {"name": "VCC_ISO", "pins": [{"refdes": "R4", "pin": "1"}]},
            {"name": "GND", "pins": [{"refdes": "U2", "pin": "CAT"}]}]
    alerts, skips = check_with_state([u2, r], nets, TABLE)
    assert [a["code"] for a in alerts] == ["HV_CLEARANCE"] and skips == []
def test_wo_b58_real_opto_board_hv_judged():
    # 自建真板:PC817 高压侧1 + R4 隔离域低压侧1,hv 不再 skipped;
    # 中心距约10.93mm>5mm 无 error,缺封装参数只报 UNSOLVED(score 85->80)
    from cli.project_load import load_project
    from lint.runner import run_normalized
    p = load_project(ROOT / "samples/real_eprj3/opto_tia_demo")
    assert iso_lv_map(p["components"], p["nets"], OPTO) == {"R4": "ISO_OUT"}
    report = run_normalized(p); hv = next(r for r in report["rules"] if r["rule"] == "r_hv_clearance")
    assert hv["state"] == "triggered" and hv["findings"] == 1 and hv["skipped"] == []
    codes = [w["code"] for w in report["warnings"]]
    assert codes.count("HV_CLEARANCE_UNSOLVED") == 1 and "HV_CLEARANCE" not in codes
    assert report["conclusion"]["score"] == 80
    assert "triggered 4/skipped 3/clean 1" in report["conclusion"]["summary"]
