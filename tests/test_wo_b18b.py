"""WO-B18b:HV无高压域不报(PHV超级电容子串误判)+CS恒流证据逐器件匹配(跨器件拼接误触发)。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rules.r_cs_resistor import check as cs_check, check_with_state as cs_state  # noqa: E402
from rules.r_hv_clearance import check as hv_check, check_with_state as hv_state  # noqa: E402

LV = {"refdes": "R5", "side": "lv", "x": 3, "y": 0}


def test_hv_supercap_phv_model_not_hv_domain():
    # TinyGate C8=PHV-5R4H474-R 5.4V超级电容:型号含hv子串,全板无高压域/光耦,不报UNSOLVED
    comps = [{"refdes": "C8", "model": "PHV-5R4H474-R", "x": 0, "y": 0}, LV]
    alerts, skips = hv_state(comps, [{"name": "SYS_5V", "refdes": ["C8"]}], {})
    assert alerts == [] and skips[0]["code"] == "HV_NO_HV_LV_PAIR"
    assert "高压侧0" in skips[0]["reason"]


def test_hv_model_text_hv_token_alone_not_evidence():
    # 型号文本即使独立hv词元也不是高压域证据;显式side/光耦/高压网名才是
    comps = [{"refdes": "C8", "model": "HV-5R4 supercap", "x": 0, "y": 0}, LV]
    assert hv_check(comps, [], {}) == []
    assert hv_check([{"refdes": "U1", "model": "PC817", "x": 0, "y": 0}, LV], [], {})[0]["code"] == "HV_CLEARANCE_UNSOLVED"
    assert hv_check([{"refdes": "Q1", "side": "hv", "x": 0, "y": 0}, LV], [], {})[0]["code"] == "HV_CLEARANCE_UNSOLVED"


def test_hv_net_name_domain_evidence_still_reports():
    comps = [{"refdes": "Q1", "x": 0, "y": 0}, {"refdes": "R6", "x": 2, "y": 0}]
    nets = [{"name": "MAINS_L", "refdes": ["Q1"]}, {"name": "LV_OUT", "refdes": ["R6"]}]
    codes = [a["code"] for a in hv_check(comps, nets, {})]
    assert codes == ["HV_CLEARANCE_UNSOLVED", "HV_CLEARANCE"]


def test_hv_opto_across_hv_lv_nets_still_hv():
    # 光耦同时接HV/LV网名:跨域网不判侧覆盖,光耦本身仍高压侧隔离器件
    comps = [{"refdes": "OP1", "model": "PC817", "x": 0, "y": 0}, LV]
    nets = [{"name": "HV_SIG", "refdes": ["OP1"]}, {"name": "LV_SIG", "refdes": ["OP1", "R5"]}]
    assert hv_check(comps, nets, {})[0]["code"] == "HV_CLEARANCE_UNSOLVED"


def test_cs_cross_component_text_no_evidence():
    # Balance-Car:LED指示灯型号与MOTOR-DRIVER相邻,拼接曾误触发led.?driver;逐器件无恒流证据
    comps = [{"refdes": "LED1", "model": "LED-RED"}, {"refdes": "U3", "name": "MOTOR-DRIVER"}]
    alerts, skips = cs_state(comps, {}, {})
    assert alerts == [] and skips[0]["code"] == "CS_NO_CONSTANT_CURRENT_EVIDENCE"


def test_cs_same_component_driver_still_evidence():
    assert cs_check([{"refdes": "U1", "model": "LED driver"}], {}, {})[0]["code"] == "CS_RESISTOR_NOT_FOUND"
    assert cs_check([{"refdes": "U1", "model": "恒流驱动芯片"}], {}, {})[0]["code"] in ("CS_RESISTOR_NOT_FOUND", "CS_VALUE_MISSING")
    assert cs_check([{"refdes": "U1", "description": "constant current source"}], {}, {})[0]["code"] == "CS_RESISTOR_NOT_FOUND"
