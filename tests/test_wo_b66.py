"""WO-B66 APD/PD变体位号入LED组评估修复:APD与PD分隔/裸位号一律排除。

背景:WO-B65观察项,APD1+嵌套LED0603、PD_1/PD-1/裸PD修前均入LED组假clean。
裁决:APD/PD位号(含_/-分隔与裸位号)同为明示接收器件,与LED位号对称排除,
矛盾证据走LED_NO_GROUPS skipped非clean。仅锚定位号,不扩文本APD排除:
型号含APD子串的真LED不误伤;avalanche photodiode/雪崩光电二极管文本
已被_PD覆盖。PD/APD后跟字母(PDX1)非该器件类位号,不排除。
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
    # pins dict格式:连字符位号(PD-1)在dict网表里会被解析成位号-引脚
    comps = [led, comp("R1", "330", Value=ohms)]
    nets = [{"name": n, "pins": [{"refdes": r} for r in refs]} for n, refs in
            (("VCC", ["R1"]), ("N1", ["R1", led["refdes"]]), ("GND", [led["refdes"]]))]
    return check_with_state(comps, nets, PARAMS)
def test_wo_b66_apd_pd_variants_not_led():
    refs = ["APD1", "APD12", "apd1", "APD_1", "APD-1", "APD",
            "PD1", "PD_1", "PD-1", "PD"]
    for ref in refs:  # 嵌套LED0603只是封装证据,不盖过位号明示
        alerts, skips = run(comp(ref, "KT-0603G", DeviceName={"name": "LED0603"}))
        assert alerts == [] and [s["code"] for s in skips] == ["LED_NO_GROUPS"], ref
    # 真LED型号明示与APD位号矛盾:仍排除走skipped,不替设计者裁决去签核
    alerts, skips = run(comp("APD2", "LED-RED-0603"))
    assert alerts == [] and [s["code"] for s in skips] == ["LED_NO_GROUPS"]
    # 文本明示APD全称已被_PD覆盖,不回退
    for led in (comp("D1", "S12060", Description="avalanche photodiode"),
                comp("D1", "KT-0603G", Description="雪崩光电二极管",
                     DeviceName={"name": "LED0603"})):
        alerts, skips = run(led)
        assert alerts == [] and [s["code"] for s in skips] == ["LED_NO_GROUPS"], led
def test_wo_b66_true_led_not_hurt():
    # LED位号/真LED明示不回退;型号含APD子串的真LED不误伤(未扩文本排除);
    # PDX1非PD器件类位号,不被新正则误伤
    for led in (comp("LED1", "KT-0603G"),
                comp("LED1", "LED-APD0603-RED"),
                comp("D1", "LED-APD0603-RED"),
                comp("D1", "KT-0603G", DeviceName={"name": "LED0603"}),
                comp("PDX1", "LED-RED-0603")):
        assert run(led) == ([], []), led  # I=(5-2)/330≈9.1mA<20mA clean
    alerts, _ = run(comp("LED1", "KT-0603G"), ohms="10Ω")  # 防假绿
    assert [(a["level"], a["code"], a["refdes"]) for a in alerts] == [
        ("error", "LED_CURRENT_OVER", "LED1")]
def test_wo_b66_apd_not_polluting_group():
    # APD1与LED1同网:LED组只列LED1,APD不污染串联只数n
    comps = [comp("APD1", "KT-0603G", DeviceName={"name": "LED0603"}),
             comp("LED1", "KT-0603G"), comp("R1", "330", Value="330Ω")]
    nets = [{"name": n, "pins": [{"refdes": r} for r in refs]} for n, refs in
            (("VCC", ["R1"]), ("N1", ["R1", "APD1", "LED1"]),
             ("GND", ["APD1", "LED1"]))]
    _, skips = check_with_state(comps, nets, {})
    assert [s["code"] for s in skips] == ["LED_NO_SIGNOFF_PARAMS"]
    assert "LED1" in skips[0]["reason"] and "APD1" not in skips[0]["reason"]
    assert check(comps, nets, PARAMS) == []
