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
