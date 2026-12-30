"""八条规则直接调用 check，避免由 runner 捕获异常后误判为通过。"""
import re

import pytest

from rules import r_cs_resistor, r_decouple, r_guard_ring, r_hv_clearance
from rules import r_keepout, r_led_current, r_pd_dist, r_tia_polarity


def board(case):
    if case == "empty":
        return [], [], {}
    # 全板在负坐标区，每条规则都能检出一处已知问题，光窗恰好压住 D1 的边界。
    comps = [
        {"refdes": "U1", "model": "TIA", "side": "lv", "x": -2, "y": -2,
         "pins": {"IN-": "TIA_IN", "OUT": "OUT"}},
        {"refdes": "D1", "model": "PD", "x": -18, "y": -2},
        {"refdes": "C1", "x": -13, "y": -2},
        {"refdes": "OP1", "side": "hv", "x": -3, "y": -2},
        {"refdes": "RCS1", "value_ohm": 1}, {"refdes": "LED1"}, {"refdes": "R1", "model": "10Ω"},
    ]
    nets = [{"name": "VCC", "pins": ["U1", "C1"]}, {"name": "TIA_IN", "pins": ["U1", "D1"]},
            {"name": "LED_A", "pins": ["LED1", "R1"]}]
    params = {"supply_voltage_v": 5, "led_vf_v": 2, "led_if_max_a": .02,
              "expected_resistance_ohm": .1, "keepout": [{"x": -18, "y": -2, "w": 1, "h": 1}]}
    if case == "missing":
        comps.extend([{}, {"pins": {"K": "TIA_IN"}}, {"refdes": "C2", "x": 0}])
        nets.append({"name": "SIG", "pins": [[], {}], "segments": [{"start": [0, 0]}]})
        params["power_pins"] = [{"refdes": "U1"}]
        params["keepout"].insert(0, {"x": 0})
    elif case == "extreme":
        huge = 10 ** 400  # 超出浮点范围，仍是有效的 JSON 整数
        comps.extend([{"refdes": "U2", "model": "TIA", "side": "lv", "x": huge, "y": 0},
                      {"refdes": "C2", "x": huge, "y": 0}, {"refdes": "RCS2", "value": huge}])
        comps[0]["attrs"] = {"value": 10 ** 5000}  # 超过 Python 默认整数转字符串长度限制
        nets[1].update(length_mm=huge, pins=["U1", "U2", "D1"])
        params.update(target_current_a=1e200, resistor_power_w=huge)
    elif case == "malformed":
        comps += [None, {"refdes": []}, {"refdes": "X1", "attrs": "坏数据", "pins": {"1": ["N"]},
                                         "x": "?", "y": 0, "voltage_v": "?"}]
        nets += [None, {"name": "N", "pins": 1}, {"name": "SIG", "segments": [None, {}]}, {"net": [], "pins": ["U1"]}]
    elif case == "duplicate":
        comps += [c.copy() for c in comps]
    return comps, nets, params


@pytest.mark.parametrize("case", ["empty", "missing", "negative", "extreme", "duplicate", "malformed"])
@pytest.mark.parametrize("rule,code", [
    (r_cs_resistor, "CS_VALUE_MISMATCH"), (r_decouple, "DECOUPLE_FAR"),
    (r_guard_ring, "NO_GUARD_RING"), (r_hv_clearance, "HV_CLEARANCE"),
    (r_keepout, "KEEPOUT_COMPONENT"), (r_led_current, "LED_CURRENT_OVER"),
    (r_pd_dist, "PD_OPAMP_DIST_EXCEEDED"), (r_tia_polarity, "TIA_FEEDBACK_MISSING"),
])
def test_rule_edges(rule, code, case):
    alerts = rule.check(*board(case))
    assert isinstance(alerts, list)
    for a in alerts:
        assert set(a) == {"level", "code", "refdes", "net", "message"}
        assert a["level"] in {"info", "warning", "error"}
        assert re.fullmatch(r"[A-Z][A-Z0-9_]{2,31}", a["code"]) and a["code"] != "RULE_CRASH"
        assert isinstance(a["message"], str) and a["message"].strip()
        assert all(a[k] is None or isinstance(a[k], str) for k in ("refdes", "net"))
    codes = {a["code"] for a in alerts}
    if case == "empty":
        assert codes == ({"CS_RESISTOR_NOT_FOUND"} if rule is r_cs_resistor else set())
    else:
        assert code in codes  # 坏记录不能阻止同批有效记录的检查
