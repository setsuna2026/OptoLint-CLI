"""坏行、未知形状、三段帧、非有限坐标和ZIP均用合成数据测试。"""
import json
import sys
from pathlib import Path
from zipfile import ZipFile
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from parser.schema_probe import inspect_schema


@pytest.mark.parametrize("line", ["garbage", '{broken||{}|', '[]||{}|', '{}||{}|',
    '{"type":[]}||{}|', '{"type":{}}||{}|', '{"type":null}||{}|', '{"type":""}||{}|',
    '{"type":"X"}||[]|', '{"type":"X"}||{}', '{"type":"X"}||{}|||',
    '{"type":"X"}||' + '[' * 1100 + '0' + ']' * 1100 + '|'])
def test_bad_lines_are_counted_and_following_records_survive(tmp_path, line):
    path = tmp_path / "bad.eprj3"
    path.write_text(line + '\n{"type":"FUTURE"}||{"x":null}|\n', encoding="utf-8")
    out = inspect_schema(path)
    assert out["stats"]["bad_lines"] == 1 and out["stats"]["records"] == 1
    assert out["unknown_record_types"] == {"FUTURE": 1}


def test_three_frames_embedded_delimiters_and_bom(tmp_path):
    path = tmp_path / "frames.eprj3"
    path.write_text('\ufeff{"type":"DOCHEAD"}||{"name":"a||b","unit":"mil"}||{"docType":"PCB"}|\n', encoding="utf-8")
    out = inspect_schema(path)
    assert out["stats"]["records"] == 1 and out["stats"]["bad_lines"] == 0
    assert out["field_keys"]["DOCHEAD"]["frame_1"] == {"name": 1, "unit": 1}
    assert out["unknown_fields"]["DOCHEAD.frame_1.unit"] == 1
    assert out["coordinates"]["unit_declarations"]["DOCHEAD.frame_1.unit"] == {'"mil"': 1}


def test_bad_attrs_points_and_keyed_ids_do_not_crash(tmp_path):
    path = tmp_path / "shapes.eprj3"
    lines = [{"type": "COMPONENT", "id": []}, {"type": "ATTR"},
             {"type": "PAD_NET", "id": '["PAD_NET","c1","2","p2"]'}, {"type": "PAD_NET", "id": "{}"}]
    payloads = [{"attrs": [], "x": float("inf"), "y": float("nan")}, {"key": []},
                {"padNet": "N", "points": [[0, 1], [1, "bad"], "CIRCLE"]}, {"points": None}]
    path.write_text(''.join(json.dumps(h) + '||' + json.dumps(p) + '|\n' for h, p in zip(lines, payloads)), encoding="utf-8")
    out = inspect_schema(path)
    assert out["stats"]["bad_attrs"] == 2 and out["stats"]["bad_lines"] == 0
    assert out["netlist"]["keyed_pad_ids"] == 1 and out["netlist"]["names"] == {"N": 1}
    assert out["coordinates"]["fields"]["COMPONENT.x"]["invalid_count"] == 1
    assert out["coordinates"]["point_fields"]["PAD_NET.points"] == {"count": 2, "valid_points": 1, "invalid_points": 3}
    json.dumps(out, allow_nan=False)


def test_zip_matches_unpacked_sample_without_extracting(tmp_path):
    path = tmp_path / "synthetic.eprj3"
    with ZipFile(path, "w") as archive:
        archive.write(ROOT / "samples/synth_tia/sch/tia/page1.esch2", "sch/tia/page1.esch2")
        archive.writestr("params.json", "{}")
    packed, unpacked = inspect_schema(path), inspect_schema(ROOT / "samples/synth_tia")
    assert packed["files"][0]["path"] == "synthetic.eprj3!sch/tia/page1.esch2"
    assert {k: v for k, v in packed.items() if k != "files"} == {k: v for k, v in unpacked.items() if k != "files"}
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("kind", ["NET", "PAD_NET", "WIRE", "LINE", "POLY", "FILL", "POUR", "POURED"])
def test_existing_parser_net_name_alias_is_observed(tmp_path, kind):
    path = tmp_path / "alias.eprj3"
    path.write_text(json.dumps({"type": kind}) + '||{"name":"N"}|\n', encoding="utf-8")
    out = inspect_schema(path)
    assert out["netlist"]["names"] == {"N": 1} and out["unknown_field_count"] == 0
