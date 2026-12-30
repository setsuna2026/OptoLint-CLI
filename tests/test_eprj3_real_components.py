"""真实格式的最小合成放置记录；不依赖公开工程或其代码。"""
import json
import pytest
from parser.eprj3_loader import load_components


def write(root, name, records):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(h) + "||" + json.dumps(p) + "|" for h, p in records))


@pytest.mark.parametrize("device", [json.dumps({"uuid": "d1", "name": "OPA333", "source": ""}),
                                    {"name": "OPA333"}, json.dumps("OPA333"), "OPA333"])
def test_device_name_and_out_of_order_encoded_attr(tmp_path, device):
    write(tmp_path, "sch/main/P1.esch2", [
        ({"type": "DOCHEAD"}, {"docType": "SCH_PAGE"}),
        ({"type": "ATTR", "id": "a1"}, {"parentId": "c1", "key": "Designator", "value": '"U1"'}),
        ({"type": "COMPONENT", "id": "c1"}, {"partId": "amp.1", "x": 10, "y": 20,
                                                "attrs": {"DeviceName": device}})])
    comp, = load_components(tmp_path)["components"]
    assert (comp["refdes"], comp["model"], comp["x"], comp["y"]) == ("U1", "OPA333", 10, 20)


def test_pcb_angle_and_placement_survive_schematic_merge(tmp_path):
    write(tmp_path, "pcb/board.epcb2", [
        ({"type": "COMPONENT", "id": "c1"}, {"x": "100", "y": "200", "rotation": None, "angle": "90",
                                                "attrs": {"DeviceName": '{"name":"OPA333"}'}})])
    write(tmp_path, "sch/main/P1.esch2", [
        ({"type": "COMPONENT", "id": "c1"}, {"partId": "amp.1", "x": 1, "y": 2, "rotation": 0}),
        ({"type": "ATTR", "id": "a1"}, {"parentId": "c1", "key": "Designator", "value": "U1"})])
    comp, = load_components(tmp_path)["components"]
    assert (comp["x"], comp["y"], comp["rotation"]) == (100, 200, 90)
    assert (comp["refdes"], comp["model"], comp["partId"]) == ("U1", "OPA333", "amp.1")
    assert comp["source_file"] == "pcb/board.epcb2"


@pytest.mark.parametrize("bad", ["R", "CIRCLE", "nan", "inf", None, True, [], {}, 10 ** 400])
def test_component_bad_numeric_fields_do_not_throw(tmp_path, bad):
    write(tmp_path, "P1.esch2", [
        ({"type": "COMPONENT", "id": "c1"}, {"x": bad, "y": bad, "rotation": bad,
                                                "attrs": {"MPN": "OPA333"}})])
    comp, = load_components(tmp_path)["components"]
    assert (comp["x"], comp["y"], comp["rotation"]) == (None, None, None)
    assert comp["model"] == "OPA333"
