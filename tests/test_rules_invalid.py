"""逐条验证异常值的处理，特别是不能漏掉同一输入里的其他违规。"""
import pytest

from rules import r_cs_resistor, r_decouple, r_guard_ring, r_hv_clearance
from rules import r_keepout, r_led_current, r_pd_dist, r_tia_polarity


@pytest.mark.parametrize("value", ["0Ω", 0, -1, float("nan"), float("inf"), 10 ** 400])
def test_led_invalid_resistance(value):
    comps = [{"refdes": "LED1"}, {"refdes": "R1", "model": value}]
    params = {"supply_voltage_v": 5, "led_vf_v": 2, "led_if_max_a": .02}
    alerts = r_led_current.check(comps, {"N": ["LED1", "R1"]}, params)
    assert [(a["level"], a["code"]) for a in alerts] == [("warning", "LED_PARAMS_MISSING")]


@pytest.mark.parametrize("value", ["1.2.3Ω", ".", "9" * 400 + "k", 10 ** 400])
def test_cs_invalid_value(value):
    alerts = r_cs_resistor.check([{"refdes": "RCS1", "value": value}], {}, {})
    assert alerts[0]["code"] == "CS_VALUE_MISSING"


@pytest.mark.parametrize("key", ["target_current_a", "sense_voltage_v"])
def test_cs_power_overflow_keeps_kelvin_check(key):
    params = {key: 1e200, "expected_resistance_ohm": 1}
    alerts = r_cs_resistor.check([{"refdes": "RCS1", "value": 1}], {}, params)
    assert [(a["level"], a["code"]) for a in alerts] == [
        ("warning", "CS_POWER_OUT_OF_RANGE"), ("warning", "CS_KELVIN_MISSING")]


def test_decouple_bad_power_pins():
    cap = {"refdes": "C1", "x": -6, "y": 0}
    params = {"power_pins": [{"x": 1}, {"x": "?", "y": 0}, {"x": 0, "y": 0, "refdes": "U1"}]}
    alert, = r_decouple.check([cap], {}, params)
    assert (alert["code"], alert["level"]) == ("DECOUPLE_FAR", "warning")


def test_guard_ignores_missing_refdes():
    comps = [{"pins": {"K": "TIA_IN"}}]
    alert, = r_guard_ring.check(comps, {"TIA_IN": [{}, "U1.2"]}, {})
    assert (alert["code"], alert["refdes"]) == ("NO_GUARD_RING", "U1")


def test_hv_invalid_voltage_and_coordinate():
    comps = [{"refdes": "Q1", "x": 0, "y": 0, "voltage_v": "?"},
             {"refdes": "OP1", "x": "?", "y": 0, "side": "hv"},
             {"refdes": "R1", "x": 1, "y": 0, "side": "lv"}]
    assert r_hv_clearance.check(comps, [{"name": "N", "voltage_v": "?"}]) == []


def test_keepout_broken_segments():
    # 不跨过坏点连接两端。仅最后一段确实经过光窗。
    segments = [{"start": [0, 0]}, {"x1": 0}, {"points": [[-1, 0], [], [2, 0]]},
                {"points": [[-1, 0], [2, 0]]}]
    alerts = r_keepout.check([], {"N": {"segments": segments}}, {"keepout": {"x": 0, "y": 0, "w": 1, "h": 1}})
    assert [(a["code"], a["net"]) for a in alerts] == [("KEEPOUT_TRACE", "N")]


def test_keepout_overflowing_span():
    # 两端都能转浮点，但相减超出范围。仍需处理下一条走线。
    x = 10 ** 308
    nets = {"A": {"segments": [{"start": [-x, 3], "end": [x, 3]}]},
            "B": {"segments": [{"start": [-1, 0], "end": [1, 0]}]}}
    alerts = r_keepout.check([], nets, {"keepout": {"x": 0, "y": 0, "w": 1, "h": 1}})
    assert [(a["code"], a["net"]) for a in alerts] == [("KEEPOUT_TRACE", "B")]


@pytest.mark.parametrize("x", [float("nan"), float("inf"), 10 ** 400])
def test_pd_invalid_position(x):
    pd = {"refdes": "D1", "model": "PD", "x": x, "y": 0}
    alert, = r_pd_dist.check([pd, {"refdes": "U1", "x": 0, "y": 0}], [], {})
    assert (alert["code"], alert["level"]) == ("PD_DIST_NO_COORD", "info")


def test_tia_invalid_length_keeps_feedback_check():
    amp = {"refdes": "U1", "pins": {"IN-": "TIA_IN", "OUT": "OUT"}}
    alerts = r_tia_polarity.check([amp], {"TIA_IN": 10 ** 400}, {})
    assert [a["code"] for a in alerts] == ["TIA_FEEDBACK_MISSING"]
