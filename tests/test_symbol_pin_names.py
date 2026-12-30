"""WO-B45 SYMBOL Pin Name/Number 抽取回归：opto U1 引脚名正确、r_tia_polarity
不再 skip（结果如实冻结，含疑似规则误报【缺口】）、normal 不误判、跨文档同
pin id 不串脚、冲突丢弃。自建双板 [REAL_ENGINE_SELF_BUILT]，非第三方盲测。"""
import json
from pathlib import Path

from cli.project_load import load_project
from parser.eprj3_loader import load_components
from rules.r_tia_polarity import check_with_state

ROOT = Path(__file__).resolve().parents[1]
OPTO = ROOT / "samples/real_eprj3/opto_tia_demo"
NORMAL = ROOT / "samples/real_eprj3/normal_ldo_demo"


def _by_ref(comps):
    return {c["refdes"]: c for c in comps}


def test_opto_pin_names_extracted_without_crossing():
    comps = _by_ref(load_components(OPTO)["components"])
    assert comps["U1"]["pin_names"] == {"1": "NC", "2": "-In", "3": "+In", "4": "V-",
                                        "5": "NC", "6": "Out", "7": "V+", "8": "NC"}
    assert comps["U2"]["pin_names"] == {"1": "AN", "2": "CAT", "3": "EM", "4": "COL"}
    # D1(BPW34) 与 D2(LED) 符号不同、pin id 重名，不得串脚
    assert comps["D1"]["pin_names"] == {"1": "A", "2": "C"}
    assert comps["D2"]["pin_names"] == {"1": "K", "2": "A"}


def test_opto_tia_unlocked_result_as_is():
    proj = load_project(str(OPTO))
    u1 = _by_ref(proj["components"])["U1"]
    assert u1["pins"]["-In"] == "PD_IN_N" and u1["pins"]["+In"] == "GND"
    assert u1["pins"]["Out"] == "TIA_OUT" and u1["pins"]["2"] == "PD_IN_N"
    alerts, skips = check_with_state(proj["components"], proj["nets"], proj["params"])
    assert skips == []  # 不再 TIA_NO_CANDIDATE
    # 如实冻结：PD_IN_N 段长求和 29.4mm>5mm 触发走线告警；D1/D2 被判接同相端
    # 【缺口】疑似规则误报：D1 阳极接 GND(=+In 网)本是反偏正常拓扑、D2 是 LED
    # 非 PD，规则 _is_pd 仅凭 D 位号+碰 GND 即认 PD，待裁决修规则，本单不改。
    assert sorted((a["code"], a["refdes"]) for a in alerts) == [
        ("TIA_HIZ_TRACE_TOO_LONG", "U1"), ("TIA_PD_ON_NONINVERTING", "D1"),
        ("TIA_PD_ON_NONINVERTING", "D2")]


def test_normal_ldo_no_false_tia():
    comps = _by_ref(load_components(NORMAL)["components"])
    assert comps["U1"]["pin_names"] == {"1": "ADJ/GND", "2": "OUT", "3": "IN", "4": "OUT"}
    proj = load_project(str(NORMAL))
    u1 = _by_ref(proj["components"])["U1"]
    assert u1["pins"]["OUT"] == "VOUT_3V3" and u1["pins"]["IN"] == "VIN_5V"
    alerts, skips = check_with_state(proj["components"], proj["nets"], proj["params"])
    assert alerts == [] and [s["code"] for s in skips] == ["TIA_NO_CANDIDATE"]


def _rec(kind, rid, payload):
    return json.dumps({"type": kind, "id": rid}) + "||" + json.dumps(payload) + "|\n"


def test_cross_doc_same_pin_id_and_conflicts(tmp_path):
    lines = []
    for uuid, name in (("s1", "-In"), ("s2", "OUT")):  # 两符号同 pin id e8
        lines.append(_rec("DOCHEAD", "h", {"docType": "SYMBOL", "uuid": uuid}))
        lines.append(_rec("ATTR", "a", {"parentId": "e8", "key": "Pin Name", "value": name}))
        lines.append(_rec("ATTR", "b", {"parentId": "e8", "key": "Pin Number", "value": "2"}))
    # s1 内同号 2 又出现另一脚名 -> 整号冲突丢弃后 U1 只剩空；改挂 s2 验证不串
    lines.append(_rec("DOCHEAD", "h", {"docType": "SYMBOL", "uuid": "s1"}))
    lines.append(_rec("ATTR", "c", {"parentId": "e9", "key": "Pin Name", "value": "V-"}))
    lines.append(_rec("ATTR", "d", {"parentId": "e9", "key": "Pin Number", "value": "2"}))
    lines.append(_rec("DOCHEAD", "h", {"docType": "SCH_PAGE"}))
    for cid, ref, sym in (("c1", "U1", "s1"), ("c2", "U2", "s2")):
        lines.append(_rec("COMPONENT", cid, {"x": 0, "y": 0}))
        lines.append(_rec("ATTR", cid + "r", {"parentId": cid, "key": "Designator", "value": ref}))
        lines.append(_rec("ATTR", cid + "s", {"parentId": cid, "key": "Symbol", "value": sym}))
    (tmp_path / "P1.esch2").write_text("".join(lines), encoding="utf-8")
    comps = _by_ref(load_components(tmp_path)["components"])
    assert comps["U1"]["pin_names"] == {}  # 同号冲突丢弃，不猜
    assert comps["U2"]["pin_names"] == {"2": "OUT"}  # 同 pin id e8 未串到 -In
