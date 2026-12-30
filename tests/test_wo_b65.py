"""WO-B65 PD位号入LED组评估修复:PD\\d位号一律排除LED组。

背景:WO-B64观察项,PD1/KT-0603G+嵌套DeviceName LED0603带签核参数入LED组
且clean(I≈9.1mA)。裁决:LED\\d位号单独可入组,PD\\d位号对称地为明示PD;
PD借LED0603封装/库件时嵌套name是封装证据而非发光证据,误认会假clean签核
接收器件电流。证据矛盾(PD位号+LED明示)走LED_NO_GROUPS skipped非clean,
与BPW34+LED0603既有口径一致。仅锚定位号前缀,不扩文本PD排除。
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "rules"))
from r_led_current import check, check_with_state  # noqa: E402
PARAMS = {"supply_voltage_v": 5.0, "led_vf_v": 2.0, "led_if_max_a": 0.02}
def comp(refdes, model, **attrs):
    return {"refdes": refdes, "model": model, "attrs": attrs}
def run(led, ohms="330Ω"):
    comps = [led, comp("R1", "330", Value=ohms)]
    nets = {"VCC": ["R1"], "N1": ["R1", led["refdes"]], "GND": [led["refdes"]]}
    return check_with_state(comps, nets, PARAMS)
def test_wo_b65_pd_refdes_not_led():
    # PD位号+嵌套LED0603/真LED型号明示均不入组:矛盾证据skipped非clean
    for led in (comp("PD1", "KT-0603G", DeviceName={"name": "LED0603"}),
                comp("PD2", "LED-RED-0603"),
                comp("PD12", "KT-0603G", Vf="2.0")):
        alerts, skips = run(led)
        assert alerts == [] and [s["code"] for s in skips] == ["LED_NO_GROUPS"], led
def test_wo_b65_led_refdes_and_true_led_still_recognized():
    # LED1正常入组(位号单独成立);D1真LED明示(嵌套/型号)不回退;
    # 型号含PD子串的真LED不误伤(未把PD扩进文本排除)
    for led in (comp("LED1", "KT-0603G"),
                comp("LED1", "KT-0603G", DeviceName={"name": "LED0603"}),
                comp("D1", "KT-0603G", DeviceName={"name": "LED0603"}),
                comp("D1", "LED-PD0603-RED")):
        assert run(led) == ([], []), led  # I=(5-2)/330≈9.1mA<20mA clean
    # 认出LED后超流仍报,防假绿:I=(5-2)/10=300mA>20mA
    alerts, _ = run(comp("LED1", "KT-0603G"), ohms="10Ω")
    assert [(a["level"], a["code"], a["refdes"]) for a in alerts] == [
        ("error", "LED_CURRENT_OVER", "LED1")]
def test_wo_b65_bpw_still_excluded_and_pd_not_polluting_group():
    # BPW34明示PD仍排除(B48/B56/B63不回退)
    alerts, skips = run(comp("D1", "BPW34", DeviceName={"name": "LED0603"}))
    assert alerts == [] and [s["code"] for s in skips] == ["LED_NO_GROUPS"]
    # PD1与LED1同网:LED组只列LED1,PD不污染串联只数n
    comps = [comp("PD1", "KT-0603G", DeviceName={"name": "LED0603"}),
             comp("LED1", "KT-0603G"), comp("R1", "330", Value="330Ω")]
    nets = {"VCC": ["R1"], "N1": ["R1", "PD1", "LED1"], "GND": ["PD1", "LED1"]}
    _, skips = check_with_state(comps, nets, {})
    assert [s["code"] for s in skips] == ["LED_NO_SIGNOFF_PARAMS"]
    assert "LED1" in skips[0]["reason"] and "PD1" not in skips[0]["reason"]
    assert check(comps, nets, PARAMS) == []
