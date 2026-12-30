"""WO-J42: 按 MIT eprj3.js / Apache-2.0 format-skill 参考格式的解析测试。"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "parser"))
from eprj3_loader import load_components, parse_record_line  # noqa: E402
from net_geom import extract_net_geometry  # noqa: E402

def test_dochead_without_id_and_pipe_in_payload():
    head, payload = parse_record_line(
        '{"type":"DOCHEAD","ticket":1}||{"docType":"PCB","name":"a||b"}|')
    assert head["type"] == "DOCHEAD" and payload["name"] == "a||b"

def test_three_segment_frame():
    head, payload = parse_record_line(
        '{"type":"TEXT","ticket":2,"id":"x1"}||{"text":"hi"}||{"extra":1}|')
    assert payload == {"extra": 1} or payload.get("text") == "hi"

def _write(tmp_path, lines):
    page = tmp_path / "pcb" / "b.epcb2"; page.parent.mkdir(parents=True)
    page.write_text("\n".join(lines) + "\n", encoding="utf-8")

def test_component_attrs_json_strings_decoded(tmp_path):
    _write(tmp_path, [
        '{"type":"DOCHEAD","ticket":1}||{"docType":"PCB"}|',
        '{"type":"COMPONENT","ticket":2,"id":"c1"}||{"partId":"P.1","x":0,"y":0,'
        '"attrs":{"DeviceName":"\\"OPA333\\"","Devices":"[\\"d1\\"]"}}|',
        '{"type":"ATTR","ticket":3,"id":"a1"}||{"parentId":"c1","key":"Designator","value":"U1"}|'])
    (comp,) = load_components(tmp_path)["components"]
    assert comp["refdes"] == "U1" and comp["model"] == "OPA333"
    assert comp["attrs"]["Devices"] == ["d1"]

def test_pad_net_keyed_id_and_padnet(tmp_path):
    _write(tmp_path, [
        '{"type":"COMPONENT","ticket":1,"id":"c1"}||{"partId":"P.1","x":0,"y":0}|',
        '{"type":"ATTR","ticket":2,"id":"a1"}||{"parentId":"c1","key":"Designator","value":"U1"}|',
        '{"type":"PAD_NET","ticket":3,"id":"[\\"PAD_NET\\",\\"c1\\",\\"2\\",\\"p2\\"]"}'
        '||{"padNet":"TIA_IN","padLen":20}|',
        '{"type":"FILL","ticket":4,"id":"f1"}||{"netName":"TIA_IN",'
        '"points":[[0,0],[100,0],[100,10],[0,10]]}|'])
    r = extract_net_geometry(tmp_path)
    (pin,) = r["pin_nets"]
    assert (pin["refdes"], pin["pin"], pin["net"], pin["pad_id"]) == ("U1", "2", "TIA_IN", "p2")
    assert r["nets"]["TIA_IN"]["pins"] == [pin]
    assert r["copper_regions"][0]["net"] == "TIA_IN"
