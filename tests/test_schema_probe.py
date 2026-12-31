"""探针计数和差异报告：全部使用合成记录，不代表真实工程已验证。"""
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from parser.schema_probe import inspect_schema


def record(kind, payload, **header):
    return json.dumps({"type": kind, "id": "c1", **header}) + "||" + json.dumps(payload) + "|\n"


def test_synthetic_sample_counts_and_missing_units():
    out = inspect_schema(ROOT / "samples/synth_tia")
    assert out["stats"] == {"files": 1, "lines": 22, "records": 21, "bad_lines": 1, "blank_lines": 0, "bad_attrs": 0, "tombstone_records": 0}
    assert out["record_types"]["COMPONENT"] == out["attribute_keys"]["Designator"] == 3
    assert out["field_keys"]["COMPONENT"]["payload"]["x"] == 3
    assert out["document_types"] == {"SCH_PAGE": 1}
    assert out["netlist"]["record_types"]["PAD_NET"] == 5
    assert out["netlist"]["names"]["TIA_IN"] == 6
    assert out["coordinates"]["fields"]["COMPONENT.x"]["min"] == 100
    assert out["coordinates"]["point_fields"]["LINE.points"]["valid_points"] == 2
    assert out["coordinates"]["unit_declarations"] == {}
    assert out["unknown_fields"] == {"COMPONENT.payload.isMirror": 3, "LINE.payload.width": 3}
    assert out["unknown_field_count"] == 6 and out["unknown_record_count"] == 0


def test_unknown_nested_fields_attributes_and_units(tmp_path):
    project = tmp_path / "probe.eprj3"
    project.write_text(record("DOCHEAD", {"coordUnit": "10mil", "yAxisDirection": "up"})
        + record("COMPONENT", {"x": 1, "y": "bad", "attrs": {"Designator": "U1", "Future": [1]}, "extra": {"units": "mm"}}, future=True)
        + record("FUTURE", {"netName": ["bad"], "new": {"x": True}})
        + record("ATTR", {"key": "Future", "value": []})
        + record("ATTR", {"key": "coord_unit", "value": "mm"}), encoding="utf-8")
    out = inspect_schema(project)
    assert out["unknown_record_types"] == {"FUTURE": 1} and out["unknown_record_count"] == 1
    assert out["unknown_fields"]["COMPONENT.header.future"] == 1
    assert out["unknown_fields"]["FUTURE.payload.new.x"] == 1
    assert out["unknown_field_count"] == sum(out["unknown_fields"].values())
    assert out["attribute_keys"] == {"Designator": 1, "Future": 2, "coord_unit": 1}
    assert out["unknown_attribute_keys"] == {"Future": 2, "coord_unit": 1}
    assert out["unknown_attribute_count"] == 3
    assert out["coordinates"]["fields"]["COMPONENT.y"]["invalid_count"] == 1
    assert out["coordinates"]["fields"]["FUTURE.new.x"]["numeric_count"] == 0
    units = out["coordinates"]["unit_declarations"]
    assert units["DOCHEAD.coordUnit"] == {'"10mil"': 1}
    assert units["COMPONENT.extra.units"] == units["ATTR.coord_unit"] == {'"mm"': 1}
    assert out["netlist"]["invalid_names"] == 1


def test_directory_aggregates_files_in_sorted_order(tmp_path):
    (tmp_path / "b.epcb2").write_text(record("COMPONENT", {"x": 9}), encoding="utf-8")
    (tmp_path / "a.esch2").write_text(record("COMPONENT", {"x": 2}) + "broken\n\n", encoding="utf-8")
    (tmp_path / "params.json").write_text('{}', encoding="utf-8")
    out = inspect_schema(tmp_path)
    assert [f["path"] for f in out["files"]] == ["a.esch2", "b.epcb2"]
    assert out["stats"]["files"] == 2 and out["stats"]["records"] == 2
    assert out["stats"]["bad_lines"] == out["stats"]["blank_lines"] == 1
    assert out["coordinates"]["fields"]["COMPONENT.x"]["min"] == 2
    assert out["coordinates"]["fields"]["COMPONENT.x"]["max"] == 9
