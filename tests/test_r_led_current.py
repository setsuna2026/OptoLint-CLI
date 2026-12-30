"""WO-J13a: LED串电流/电阻降额规则好/坏检出率测试。"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "rules"))
from r_led_current import check  # noqa: E402
PARAMS = {"supply_voltage_v": 5.0, "led_vf_v": 2.0, "led_if_max_a": 0.02,
          "resistor_power_w": 0.25, "derating_factor": 0.5}
def comp(refdes, model, **attrs):
    return {"refdes": refdes, "model": model, "attrs": attrs}
def test_good_string_no_alerts():
    # I=(5-2)/330=9.1mA<20mA;P=I²R=27mW<降额允许125mW
    comps = [comp("LED1", "LED-RED-0603"), comp("R1", "330", Value="330Ω")]
    nets = {"VCC": ["R1"], "LED_A": ["R1", "LED1"], "GND": ["LED1"]}
    assert check(comps, nets, PARAMS) == []
def test_bad_string_detects_current_and_power():
    # 2串LED Vf=2V,R=5Ω:I=(5-4)/5=200mA>20mA;P=200mW>额定100mW
    comps = [comp("LED1", "LED-RED", Vf="2V", If_max="20mA"),
             comp("LED2", "LED-RED", Vf="2V", If_max="20mA"),
             comp("R1", "5", Value="5Ω", Power="100mW")]
    nets = {"VCC": ["R1"], "N1": ["R1", "LED1"], "N2": ["LED1", "LED2"], "GND": ["LED2"]}
    alerts = check(comps, nets, PARAMS)
    codes = {a["code"] for a in alerts}
    assert codes == {"LED_CURRENT_OVER", "RESISTOR_POWER_OVER_DERATING"}
    assert all(a["level"] == "error" for a in alerts)
    assert {a["refdes"] for a in alerts} == {"LED1", "R1"}
    assert all(set(a) == {"level", "code", "refdes", "net", "message"} for a in alerts)
    msg = next(a["message"] for a in alerts if a["code"] == "RESISTOR_POWER_OVER_DERATING")
    assert "工程阈值" in msg and "×50%" in msg and "默认50%非通用标准" in msg
    assert "EEE-INST-002" in msg and "贴片膜电阻0.6仅≤T1" in msg
def test_default_derating_is_engineering_threshold():
    comps = [comp("LED1", "LED-RED"), comp("R1", "10", Value="10Ω")]
    params = {"supply_voltage_v": 5.0, "led_vf_v": 2.0,
              "led_if_max_a": 1.0, "resistor_power_w": 1.0}
    alerts = check(comps, {"VCC": ["R1"], "N1": ["R1", "LED1"], "GND": ["LED1"]}, params)
    assert [(a["level"], a["code"]) for a in alerts] == [("warning", "RESISTOR_POWER_OVER_DERATING")]
    assert "工程阈值" in alerts[0]["message"] and "×50%" in alerts[0]["message"]
def test_parallel_branches_not_merged():
    # 两支路各330Ω单LED,共享VCC/GND不应并成一串误报
    comps = [comp("LED1", "LED-RED"), comp("R1", "330", Value="330"),
             comp("LED2", "LED-RED"), comp("R2", "330", Value="330")]
    nets = {"VCC": ["R1", "R2"], "N1": ["R1", "LED1"],
            "N2": ["R2", "LED2"], "GND": ["LED1", "LED2"]}
    assert check(comps, nets, PARAMS) == []
def test_missing_params_and_no_led():
    assert check([comp("U1", "SYNTH-TIA-AMP")], {}, PARAMS) == []
    alerts = check([comp("LED1", "LED-RED")], {}, {"supply_voltage_v": 5.0})
    assert [a["code"] for a in alerts] == ["LED_PARAMS_MISSING"]
