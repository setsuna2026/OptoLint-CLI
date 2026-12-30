"""WO-B56 LED分组与阻值抽取回归:PD不误分/VCC_3V3不并组/Description阻值/超流仍报。"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "rules"))
from r_led_current import check, check_with_state  # noqa: E402
PARAMS = {"supply_voltage_v": 5.0, "led_vf_v": 2.0, "led_if_max_a": 0.02}
def comp(refdes, model, **attrs):
    return {"refdes": refdes, "model": model, "attrs": attrs}
def test_wo_b56_pd_not_led_and_description_ohms():
    # WO-B56:BPW34 PD(D1)不入LED组;VCC_3V3电源网不并组;阻值只在Description
    # "Resistance:330Ω"须抽出。真LED支路 I=(3.3-2.0)/330≈3.9mA<20mA 应clean,
    # 且PD支路的100k反馈电阻不得混入限流电阻求和。
    comps = [comp("D1", "BPW34", Description="Peak Wavelength:900nm Dark Current:2nA"),
             comp("D2", "贴片LED_C9900008255"),
             comp("R1", "0603WAF1003T5E", Description="Type:Thick Film Resistor Resistance:100kΩ Tolerance:±1%"),
             comp("R2", "CH0603-330RJFW", Description="Type:Thin Film Resistor Resistance:330Ω Tolerance:±5% Power(Watts):125mW"),
             comp("U1", "OPA380AIDR")]
    nets = {"VCC_3V3": ["R2", "U1"], "LED_A": ["R2", "D2"], "GND": ["D2", "D1"],
            "PD_IN_N": ["D1", "R1", "U1"], "TIA_OUT": ["R1", "U1"]}
    params = {"supply_voltage_v": 3.3, "led_vf_v": 2.0, "led_if_max_a": 0.02,
              "resistor_power_w": 0.1}
    alerts, skips = check_with_state(comps, nets, params)
    assert alerts == [] and skips == []
    # 无签核参数时skip理由只列真LED D2,PD不冒充LED组
    _, skips = check_with_state(comps, nets, {})
    assert [s["code"] for s in skips] == ["LED_NO_SIGNOFF_PARAMS"]
    assert skips[0]["refdes"] == "D2" and "D1" not in skips[0]["reason"]
def test_wo_b56_overcurrent_still_reported():
    # 超流仍报:Description阻值10Ω,I=(3.3-2.0)/10=130mA>20mA
    comps = [comp("D2", "贴片LED"), comp("R2", "CH0603-10RJFW",
             Description="Resistance:10Ω Tolerance:±5%")]
    nets = {"VCC_3V3": ["R2"], "LED_A": ["R2", "D2"], "GND_ISO": ["D2"]}
    params = {"supply_voltage_v": 3.3, "led_vf_v": 2.0, "led_if_max_a": 0.02}
    alerts = check(comps, nets, params)
    assert [(a["level"], a["code"], a["refdes"]) for a in alerts] == [
        ("error", "LED_CURRENT_OVER", "D2")]
    assert "130.0mA" in alerts[0]["message"]
def test_wo_b56_generic_diode_not_led():
    # 仅D位号+普通二极管型号不足以认LED(B48口径):无LED组走skipped非clean
    comps = [comp("D1", "1N4148W"), comp("R1", "330", Value="330Ω")]
    nets = {"VCC_3V3": ["R1"], "N1": ["R1", "D1"], "GND": ["D1"]}
    alerts, skips = check_with_state(comps, nets, PARAMS)
    assert alerts == [] and [s["code"] for s in skips] == ["LED_NO_GROUPS"]
