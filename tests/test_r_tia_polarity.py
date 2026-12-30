"""好例:PD接反相端+Rf/Cf负反馈+高阻走线2mm无告警;坏例:三错齐发。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rules.r_tia_polarity import check  # noqa: E402


def _circuit(pd_net, fb_net):
    return [
        {"refdes": "D1", "kind": "photodiode",
         "pins": {"K": pd_net, "A": "GND"}},
        {"refdes": "U1", "kind": "opamp",
         "pins": {"IN-": "TIA_IN", "IN+": "VREF", "OUT": "VOUT"}},
        {"refdes": "R1", "kind": "resistor", "pins": {"1": "VOUT", "2": fb_net}},
        {"refdes": "C1", "kind": "capacitor", "pins": {"1": "VOUT", "2": fb_net}},
    ]


def test_good_tia_no_alerts():
    nets = {"TIA_IN": {"length_mm": 2.0}, "VOUT": {"length_mm": 30.0}}
    assert check(_circuit("TIA_IN", "TIA_IN"), nets, {}) == []


def test_bad_tia_polarity_feedback_and_long_hiz():
    nets = {"TIA_IN": {"length_mm": 18.0}}
    alerts = check(_circuit("VREF", "VREF"), nets, {"max_hiz_trace_mm": 5.0})
    assert {a["code"] for a in alerts} == {
        "TIA_PD_ON_NONINVERTING", "TIA_FEEDBACK_TO_NONINVERTING",
        "TIA_HIZ_TRACE_TOO_LONG"}
    assert all(set(a) == {"level", "code", "refdes", "net", "message"}
               for a in alerts)
    by_code = {a["code"]: a for a in alerts}
    assert by_code["TIA_PD_ON_NONINVERTING"]["refdes"] == "D1"
    assert by_code["TIA_HIZ_TRACE_TOO_LONG"]["level"] == "warning"


def _tia(pd, in_p="VREF"):
    return [pd,
            {"refdes": "U1", "kind": "opamp",
             "pins": {"IN-": "TIA_IN", "IN+": in_p, "OUT": "VOUT"}},
            {"refdes": "R1", "kind": "resistor",
             "pins": {"1": "VOUT", "2": "TIA_IN"}}]


def test_pd_only_on_noninverting_still_error():
    # 真误接:PD 两端均不接 in-,信号端落 in+ 网 -> 仍报 error
    pd = {"refdes": "D1", "kind": "photodiode", "pins": {"C": "VREF", "A": "GND"}}
    alerts = check(_tia(pd), {"TIA_IN": {"length_mm": 2.0}}, {})
    assert [(a["code"], a["refdes"], a["level"]) for a in alerts] == [
        ("TIA_PD_ON_NONINVERTING", "D1", "error")]


def test_pd_reverse_bias_to_gnd_in_plus_no_alert():
    # 反偏/零偏正常:阴极接 in- 求和节点,阳极接 GND(=in+ 网)作偏置参考
    pd = {"refdes": "D1", "model": "BPW34", "pins": {"C": "TIA_IN", "A": "GND"}}
    assert check(_tia(pd, in_p="GND"), {"TIA_IN": {"length_mm": 2.0}}, {}) == []


def test_led_touching_in_plus_net_not_pd():
    # LED 发光器件非 PD:阴极接 GND(=in+ 网)不得认作 PD 误接
    led = {"refdes": "D2", "model": "贴片LED_C9900008255",
           "pins": {"K": "GND", "A": "LED_A"}}
    pd = {"refdes": "D1", "model": "BPW34", "pins": {"C": "TIA_IN", "A": "GND"}}
    assert check(_tia(pd, in_p="GND") + [led],
                 {"TIA_IN": {"length_mm": 2.0}}, {}) == []


def test_real_pd_on_inverting_normal_no_alert():
    # 真 PD 阴极接 in-、阳极接独立偏置网,in+ 接 VREF -> 无告警
    pd = {"refdes": "D1", "kind": "photodiode",
          "pins": {"C": "TIA_IN", "A": "VBIAS"}}
    assert check(_tia(pd), {"TIA_IN": {"length_mm": 2.0}}, {}) == []
