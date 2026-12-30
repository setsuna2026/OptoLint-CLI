"""PART 是库定义；重复 partId 由 Symbol 文档标识定位，不能污染放置属性。"""
from parser.eprj3_loader import load_components
from parser.net_geom import extract_net_geometry


def test_scoped_parts_and_library_records(tmp_path):
    (tmp_path / "P1.esch2").write_text(
        '{"type":"DOCHEAD"}||{"docType":"SYMBOL","uuid":"s1"}|\n'
        '{"type":"PART","id":"pid1"}||{"title":"Resistor.1","BBOX":[-10,-5,10,5]}|\n'
        '{"type":"ATTR","id":"a1"}||{"parentId":"c1","key":"Designator","value":"WRONG"}|\n'
        '{"type":"POLY","id":"g1"}||{"netName":"LIB","points":[{"x":0,"y":0},{"x":3,"y":4}]}|\n'
        '{"type":"COMPONENT","id":"lib"}||{"x":0,"y":0}|\n'
        '{"type":"DOCHEAD"}||{"docType":"SYMBOL","uuid":"s2"}|\n'
        '{"type":"PART","id":"pid1"}||{"title":"Capacitor.1"}|\n'
        '{"type":"DOCHEAD"}||{"docType":"SCH_PAGE"}|\n'
        '{"type":"COMPONENT","id":"c1"}||{"partId":"pid1","x":0,"y":0}|\n'
        '{"type":"ATTR","id":"a2"}||{"parentId":"c1","key":"Symbol","value":"s1"}|\n'
        '{"type":"COMPONENT","id":"c2"}||{"partId":"pid1","attrs":{"Symbol":"s2"}}|\n'
        '{"type":"COMPONENT","id":"c3"}||{"partId":"pid1"}|\n')
    result = load_components(tmp_path)
    by_id = {c["id"]: c for c in result["components"]}
    assert set(by_id) == {"c1", "c2", "c3"}
    assert [by_id[k]["model"] for k in ("c1", "c2", "c3")] == ["Resistor.1", "Capacitor.1", "pid1"]
    assert by_id["c1"]["refdes"] is None
    assert result["stats"]["skipped_records"]["ATTR"] == 1
    geom = extract_net_geometry(tmp_path)
    assert geom["copper_regions"] == [] and "LIB" not in geom["nets"]
    assert geom["stats"]["skipped_records"]["POLY"] == 1


def test_part_without_dochead_and_file_context_reset(tmp_path):
    (tmp_path / "a.esch2").write_text(
        '{"type":"PART","id":"amp.1"}||{"title":"OPA333"}|\n'
        '{"type":"DOCHEAD"}||{"docType":"SYMBOL","uuid":"other"}|\n')
    (tmp_path / "b.epcb2").write_text(
        '{"type":"COMPONENT","id":"c1"}||{"partId":"amp.1","x":0,"y":0}|\n'
        '{"type":"ATTR","id":"a1"}||{"parentId":"c1","key":"Designator","value":"U1"}|\n')
    comp, = load_components(tmp_path)["components"]
    assert comp["model"] == "OPA333" and comp["refdes"] == "U1"
