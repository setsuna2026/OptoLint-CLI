"""WO-B99 DEVICE 定义 tags 挂回实例:Q5 正例板 LED 组漏检修复,PD/裸 D 不回退。

背景:Q5-led D1-D6 型号 XL-2012UWC-A,PCB 实例 attrs 只有型号+Device uuid,
LED 类别证据只在 DEVICE 定义 META tags[光电器件,发光二极管/LED] 里,loader
整段跳过 DEVICE 文档,r_led_current 报 LED_NO_GROUPS。合成样本复刻该形态:
型号/位号均无 LED 字样,类别只在 DEVICE tags。第三方工程文件不入仓。
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "rules"))
from parser.eprj3_loader import load_components  # noqa: E402
from r_led_current import check_with_state  # noqa: E402

PARAMS = {"supply_voltage_v": 5.0, "led_vf_v": 2.0, "led_if_max_a": 0.02}
NETS = {"VCC": ["R1"], "LED_A": ["R1", "D1", "D2"], "GND": ["D1", "D2"]}


def _rec(kind, rid, payload):
    return json.dumps({"type": kind, "id": rid}, ensure_ascii=False) + "||" + \
        json.dumps(payload, ensure_ascii=False) + "|"


def _project(tmp_path, led_tags):
    lines = [
        _rec("DOCHEAD", "h1", {"docType": "DEVICE", "uuid": "dev-diode"}),
        _rec("META", "META", {"title": "ABC-2012UWC", "tags": led_tags}),
        _rec("DOCHEAD", "h2", {"docType": "DEVICE", "uuid": "dev-res"}),
        _rec("META", "META", {"title": "0805W8F4701", "tags": ["电阻", "贴片电阻"]}),
        _rec("DOCHEAD", "h3", {"docType": "PCB", "uuid": "pcb1"}),
    ]
    for i, (ref, model, dev) in enumerate([
            ("D1", "ABC-2012UWC", "dev-diode"), ("D2", "ABC-2012UWC", "dev-diode"),
            ("R1", "0805W8F4701", "dev-res")]):
        cid = f"c{i}"
        lines.append(_rec("COMPONENT", cid, {"x": i * 100, "y": 0, "attrs": {
            "DeviceName": json.dumps({"name": model, "uuid": dev, "source": ""})}}))
        lines.append(_rec("ATTR", f"a{i}a", {"parentId": cid, "key": "Designator", "value": ref}))
        lines.append(_rec("ATTR", f"a{i}b", {"parentId": cid, "key": "Device", "value": dev}))
    lines.append(_rec("ATTR", "a9", {"parentId": "c2", "key": "Value", "value": "330Ω"}))
    page = tmp_path / "pcb" / "PCB1.epcb2"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return load_components(tmp_path)["components"]


def test_wo_b99_device_tags_led_recognized(tmp_path):
    comps = _project(tmp_path, ["光电器件", "发光二极管/LED"])
    by_ref = {c["refdes"]: c for c in comps}
    assert by_ref["D1"]["attrs"]["DeviceTags"] == "光电器件; 发光二极管/LED"
    assert by_ref["R1"]["attrs"]["DeviceTags"] == "电阻; 贴片电阻"
    # 无签核参数:组存在走 LED_NO_SIGNOFF_PARAMS,而非 LED_NO_GROUPS(覆盖率0)
    _, skips = check_with_state(comps, NETS, {})
    assert [s["code"] for s in skips] == ["LED_NO_SIGNOFF_PARAMS"]
    assert "D1" in skips[0]["reason"] and "D2" in skips[0]["reason"]
    # 有签核参数:I=(5-2-2)/330≈3mA<20mA,真 clean 不假绿也不误报
    alerts, skips = check_with_state(comps, NETS, PARAMS)
    assert alerts == [] and skips == []


def test_wo_b99_pd_tags_and_bare_diode_not_led(tmp_path):
    # 明示 PD 类别 tags 永不入 LED 组(B48/B56 口径);无类别 tags 的裸 D 仍不认
    for tags in (["光电器件", "光电二极管"], ["二极管"], []):
        comps = _project(tmp_path, tags)
        alerts, skips = check_with_state(comps, NETS, PARAMS)
        assert alerts == [] and [s["code"] for s in skips] == ["LED_NO_GROUPS"], tags
