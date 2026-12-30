"""WO-B68 LED分隔/裸位号入LED组评估修复:LED_1/LED-1/裸LED单独入组。

背景:WO-B66观察项,三变体修前须LED文本证据才入组,与PD/APD变体排除侧
不对称。裁决:同为设计者明示LED类,对称单独入组;漏认走LED_NO_GROUPS
skipped是覆盖损失。LED后跟字母(LEDX1/LED_A)非该器件类位号,不入组;
驱动IC风险与既有LED\\d单独入组/型号含led文本入组同类,不新增误伤类,
U位号驱动仍排除,PD文本矛盾仍排除走skipped非clean。
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "rules"))
from r_led_current import check_with_state  # noqa: E402
PARAMS = {"supply_voltage_v": 5.0, "led_vf_v": 2.0, "led_if_max_a": 0.02}
def comp(refdes, model, **attrs):
    return {"refdes": refdes, "model": model, "attrs": attrs}
def run(led, ohms="330Ω"):
    # pins dict格式:连字符位号(LED-1)在dict网表里会被解析成位号-引脚
    comps = [led, comp("R1", "330", Value=ohms)]
    nets = [{"name": n, "pins": [{"refdes": r} for r in refs]} for n, refs in
            (("VCC", ["R1"]), ("N1", ["R1", led["refdes"]]), ("GND", [led["refdes"]]))]
    return check_with_state(comps, nets, PARAMS)
def test_wo_b68_led_variants_in_group():
    # 中性型号无LED文本:位号单独成立,I=(5-2)/330≈9.1mA<20mA clean
    for ref in ("LED1", "LED_1", "LED-1", "LED", "led_2", "LED_12"):
        assert run(comp(ref, "KT-0603G")) == ([], []), ref
    # 入组后超流仍报,防假绿:I=(5-2)/10=300mA>20mA
    for ref in ("LED_1", "LED-1", "LED"):
        alerts, _ = run(comp(ref, "KT-0603G"), ohms="10Ω")
        assert [(a["level"], a["code"], a["refdes"]) for a in alerts] == [
            ("error", "LED_CURRENT_OVER", ref)], ref
def test_wo_b68_non_led_refdes_not_hurt():
    # LED后跟字母非LED器件类位号,中性型号不入组走skipped非clean
    for ref in ("LEDX1", "LEDA1", "LED_A", "LED_RED1"):
        alerts, skips = run(comp(ref, "KT-0603G"))
        assert alerts == [] and [s["code"] for s in skips] == ["LED_NO_GROUPS"], ref
    # U位号LED驱动IC仍排除;LED变体+PD文本矛盾仍排除,不替设计者签核
    for led in (comp("U1", "XYZ123 LED driver IC"),
                comp("LED_1", "KT-0603G", Description="photodiode"),
                comp("PD_1", "KT-0603G", DeviceName={"name": "LED0603"})):
        alerts, skips = run(led)
        assert alerts == [] and [s["code"] for s in skips] == ["LED_NO_GROUPS"], led
