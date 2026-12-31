"""WO-B100:空载荷墓碑/拼接JSON/索引口径,合成数据(源:外部10板PARSE_DEGRADED诊断)。"""
import json
import sys
from pathlib import Path
from zipfile import ZipFile
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from parser.eprj3_loader import load_components
from parser.project_records import parse_record_line, parse_tombstone_line
from parser.schema_probe import inspect_schema

TOMB = '{"type":"LINE","ticket":5,"id":"abc123"}|||\n'
COMP = '{"type":"COMPONENT","ticket":1,"id":"c1"}||{"partId":"X.1","x":1,"y":2}|\n'


def test_tombstone_shape_strict():
    assert parse_tombstone_line(TOMB)["type"] == "LINE"
    assert parse_tombstone_line('{"type":"LINE","ticket":5}|||') is None  # 无id
    assert parse_tombstone_line('{"type":"LINE","ticket":"5","id":"a"}|||') is None
    assert parse_tombstone_line('{"type":"LINE","ticket":5,"id":"a"}||{}|') is None
    assert parse_tombstone_line("{broken|||") is None
    assert parse_record_line(TOMB) is None  # 墓碑不产出记录


def test_tombstones_not_bad_lines_loader_and_inspect(tmp_path):
    page = tmp_path / "sch" / "p.esch2"
    page.parent.mkdir(parents=True)
    page.write_text(COMP + TOMB * 30 + "{broken||{}|\n", encoding="utf-8")
    loaded = load_components(tmp_path)
    assert loaded["stats"]["bad_lines"] == 1
    assert loaded["stats"]["tombstone_records"] == 30
    assert loaded["stats"]["records"] == 1
    out = inspect_schema(tmp_path)
    assert out["stats"]["bad_lines"] == 1 and out["stats"]["tombstone_records"] == 30
    assert out["stats"]["records"] == 1 and "LINE" not in out["record_types"]


def test_concatenated_json_not_silently_accepted():
    # 载荷后无分隔拼接第二对象:旧回退末段误收,现与inspect同口径计坏行
    line = '{"type":"ATTR","ticket":1,"id":"a1"}||{"key":"k"}{"type":"PART"}||{"title":"t"}|'
    assert parse_record_line(line) is None
    # 三段帧与字符串内||仍正常,取末帧
    head, payload = parse_record_line(
        '{"type":"DOCHEAD"}||{"name":"a||b"}||{"docType":"PCB"}|')
    assert payload == {"docType": "PCB"}
    head, payload = parse_record_line(
        '{"type":"ATTR","ticket":2,"id":"a2"}||{"key":"Note","value":"x||y"}|')
    assert payload["value"] == "x||y"


def test_eprj3_index_not_counted_when_record_files_present(tmp_path):
    (tmp_path / "proj.eprj3").write_text(
        json.dumps({"name": "p", "boards": [1, 2]}, indent=2), encoding="utf-8")
    (tmp_path / "p.esch2").write_text(COMP + TOMB, encoding="utf-8")
    out = inspect_schema(tmp_path)
    assert out["stats"]["files"] == 1 and out["stats"]["bad_lines"] == 0
    assert out["stats"]["tombstone_records"] == 1
    # 单独传.eprj3文件仍按记录文件探针(旧契约不变)
    single = inspect_schema(tmp_path / "proj.eprj3")
    assert single["stats"]["files"] == 1 and single["stats"]["bad_lines"] > 0
    # ZIP内同口径:索引成员跳过
    packed = tmp_path / "packed.eprj3"
    with ZipFile(packed, "w") as archive:
        archive.writestr("proj.eprj3", json.dumps({"name": "p"}, indent=2))
        archive.writestr("sch/p.esch2", COMP + TOMB)
    out = inspect_schema(packed)
    assert out["stats"]["files"] == 1 and out["stats"]["bad_lines"] == 0
