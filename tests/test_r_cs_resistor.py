"""好/坏对照:目标350mA、采样电压0.1V -> 需R=0.2857Ω,功耗约0.035W。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rules.r_cs_resistor import check  # noqa: E402

PARAMS = {"target_current_a": 0.35, "sense_voltage_v": 0.1}
KELVIN = {"LED_K": [("RCS1", "1"), ("D1", "K")], "GND_PWR": [("RCS1", "2"), ("Q1", "S")],
          "CS_P_SENSE": [("RCS1", "1"), ("U1", "CS+")], "CS_N_SENSE": [("RCS1", "2"), ("U1", "CS-")]}
NO_KELVIN = {"LED_K": [("RCS1", "1"), ("D1", "K"), ("U1", "CS+")],
             "GND_PWR": [("RCS1", "2"), ("Q1", "S"), ("U1", "CS-")]}


def codes(alarms):
    return {a["code"]: a for a in alarms}


def test_good_no_alarms():
    comps = [{"refdes": "RCS1", "value_ohm": 0.286, "rated_power_w": 0.25}]
    assert check(comps, KELVIN, PARAMS) == []


def test_good_string_value_and_package_power():
    # '286mΩ'解析、1206封装推额定0.25W,均不应误报
    comps = [{"refdes": "R9", "role": "恒流检测电阻", "value": "286mΩ",
              "attrs": {"Package": "1206"}}]
    nets = {k.replace("RCS1", "R9"): [(r.replace("RCS1", "R9"), p) for r, p in v]
            for k, v in KELVIN.items()}
    assert check(comps, nets, PARAMS) == []


def test_bad_value_mismatch():
    comps = [{"refdes": "RCS1", "value_ohm": 0.5, "rated_power_w": 1.0}]  # 偏差75%
    alarms = check(comps, KELVIN, PARAMS)
    assert codes(alarms)["CS_VALUE_MISMATCH"]["level"] == "error"
    assert codes(alarms)["CS_VALUE_MISMATCH"]["refdes"] == "RCS1"


def test_bad_power_derating_and_over_rated():
    base = {"refdes": "RCS1", "value_ohm": 0.286}
    warn = check([{**base, "rated_power_w": 0.05}], KELVIN, PARAMS)  # 0.035>50%*0.05
    assert codes(warn)["CS_POWER_DERATING"]["level"] == "warning"
    err = check([{**base, "rated_power_w": 0.02}], KELVIN, PARAMS)  # 0.035>0.02
    assert codes(err)["CS_POWER_OVER_RATED"]["level"] == "error"
    miss = check([base], KELVIN, PARAMS)
    assert "CS_POWER_RATING_MISSING" in codes(miss)


def test_bad_kelvin_missing():
    comps = [{"refdes": "RCS1", "value_ohm": 0.286, "rated_power_w": 0.25}]
    alarms = check(comps, NO_KELVIN, PARAMS)
    assert codes(alarms)["CS_KELVIN_MISSING"]["level"] == "warning"
    assert codes(alarms)["CS_KELVIN_MISSING"]["net"] == "LED_K"
    # 只接一端采样同样算缺失
    one = {**NO_KELVIN, "CS_P_SENSE": [("RCS1", "1"), ("U1", "CS+")]}
    assert "CS_KELVIN_MISSING" in codes(check(comps, one, PARAMS))


def test_not_found_and_explicit_refdes():
    assert check([{"refdes": "R1", "value_ohm": 10}], KELVIN, PARAMS)[0]["code"] \
        == "CS_RESISTOR_NOT_FOUND"
    comps = [{"refdes": "R1", "value_ohm": 0.286, "rated_power_w": 0.25}]
    nets = {k: [(r.replace("RCS1", "R1"), p) for r, p in v] for k, v in KELVIN.items()}
    assert check(comps, nets, {**PARAMS, "refdes": "R1"}) == []
