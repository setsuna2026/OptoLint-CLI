"""WO-B63 嵌套DeviceName LED识别回归:555板D1/D2型漏认修复,PD/裸D不回退。

背景:loader把DeviceName JSON串解码成dict({"name":"LED0603"}),part_text只拼
字符串,嵌套name对r_led_current不可见,555呼吸灯板D1(KT-0603G/GREEN)/
D2(KT-0603B/BLUE)自WO-B56后不再成LED组(LED_NO_GROUPS)。合成样本复刻该形态。
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "rules"))
from r_led_current import check, check_with_state  # noqa: E402
PARAMS = {"supply_voltage_v": 5.0, "led_vf_v": 2.0, "led_if_max_a": 0.02}
def comp(refdes, model, **attrs):
    return {"refdes": refdes, "model": model, "attrs": attrs}
def test_wo_b63_nested_devicename_led_recognized():
    # D位号+嵌套DeviceName name=LED0603为明示LED证据;I=(5-2)/330≈9.1mA<20mA clean
    comps = [comp("D1", "KT-0603G", Value="GREEN",
                  DeviceName={"name": "LED0603", "uuid": "x", "source": ""}),
             comp("D2", "KT-0603B", Value="BLUE",
                  DeviceName={"name": "LED0603", "uuid": "y", "source": ""}),
             comp("R4", "0603WAF3300T5E", Value="330Ω")]
    nets = {"VCC": ["R4"], "LED_A": ["R4", "D1", "D2"], "GND": ["D1", "D2"]}
    alerts, skips = check_with_state(comps, nets, PARAMS)
    assert alerts == [] and skips == []
    # 无签核参数时应报LED_NO_SIGNOFF_PARAMS(组存在)而非LED_NO_GROUPS(覆盖率0)
    _, skips = check_with_state(comps, nets, {})
    assert [s["code"] for s in skips] == ["LED_NO_SIGNOFF_PARAMS"]
    assert "D1" in skips[0]["reason"] and "D2" in skips[0]["reason"]
def test_wo_b63_nested_led_overcurrent_still_reported():
    # 认出LED后超流仍报,防假绿:I=(5-2)/10=300mA>20mA
    comps = [comp("D1", "KT-0603G", DeviceName={"name": "LED0603"}),
             comp("R1", "10", Value="10Ω")]
    nets = {"VCC": ["R1"], "LED_A": ["R1", "D1"], "GND": ["D1"]}
    assert [(a["level"], a["code"], a["refdes"]) for a in check(comps, nets, PARAMS)] == [
        ("error", "LED_CURRENT_OVER", "D1")]
def test_wo_b63_pd_and_bare_diode_not_led():
    # B48/B56口径不回退:明示PD(BPW系/嵌套photodiode)永不入组;
    # 裸D位号+颜色Value+非LED嵌套name仍不认LED,走LED_NO_GROUPS skipped非clean。
    cases = [
        comp("D1", "BPW34", DeviceName={"name": "LED0603"}),
        comp("D1", "KT-0603G", DeviceName={"name": "photodiode"}),
        comp("D1", "1N4148W", Value="GREEN", DeviceName={"name": "DIODE0603"}),
        comp("D1", "KT-0603G", Value="GREEN"),
    ]
    for led in cases:
        comps = [led, comp("R1", "330", Value="330Ω")]
        nets = {"VCC": ["R1"], "N1": ["R1", "D1"], "GND": ["D1"]}
        alerts, skips = check_with_state(comps, nets, PARAMS)
        assert alerts == [] and [s["code"] for s in skips] == ["LED_NO_GROUPS"], led
