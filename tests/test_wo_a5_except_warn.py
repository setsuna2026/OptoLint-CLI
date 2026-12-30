"""WO-A5: except收窄(RecursionError上抛) + PAD_NET/partId丢弃warn计数进stats/报告。"""
import sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from cli.project_load import load_project  # noqa: E402
from lint.runner import run_lint  # noqa: E402
from parser.component_fields import decode_attrs  # noqa: E402
from parser.eprj3_loader import load_components  # noqa: E402
from parser.net_fields import pad_pin  # noqa: E402
from parser.net_geom import extract_net_geometry  # noqa: E402
from parser.project_records import parse_record_line  # noqa: E402
from parser.schema_sources import parse_probe_line  # noqa: E402
DEEP = "[" * 10000 + "]" * 10000

def test_recursion_error_propagates_not_swallowed():
    with pytest.raises(RecursionError): decode_attrs({"a": DEEP})
    with pytest.raises(RecursionError): parse_record_line(DEEP + "||{}|")
    with pytest.raises(RecursionError): parse_probe_line(DEEP + "||{}|")
    with pytest.raises(RecursionError): pad_pin({"id": DEEP}, {}, {})

def test_bad_json_still_tolerated():
    assert decode_attrs({"a": "[bad"}) == {"a": "[bad"}
    assert parse_record_line("{bad||{}|") is None
    pin = pad_pin({"id": "[bad"}, {"componentId": "c1", "pin": "2"}, {})
    assert pin["component_id"] == "c1" and pin["pin"] == "2"

def test_runner_recursion_error_propagates(tmp_path):
    for name, src in (("r_a.py", "def check(p): raise RecursionError('x')\n"),
                      ("r_b.py", "raise RecursionError('x')\n")):
        d = tmp_path / name[:3]; d.mkdir(); (d / name).write_text(src, encoding="utf-8")
        with pytest.raises(RecursionError): run_lint({"components": [], "nets": []}, d)

def _project(tmp_path):
    (tmp_path / "a.epcb2").write_text(
        '{"type":"COMPONENT","id":"c1"}||{"partId":123,"x":0,"y":0}|\n'
        '{"type":"COMPONENT","id":"c2"}||{"partId":"","x":1,"y":0}|\n'
        '{"type":"COMPONENT","id":"c3"}||{"partId":"P.1","x":2,"y":0}|\n'
        '{"type":"PAD_NET","id":"p1"}||{"componentId":"c3","pin":["2"],"net":"N1"}|\n'
        '{"type":"PAD_NET","id":"p2"}||{"pin":"2","net":"N1"}|\n'
        '{"type":"PAD_NET","id":"p3"}||{"componentId":"c3","pin":"","net":"N1"}|\n'
        '{"type":"PAD_NET","id":"p4"}||{"componentId":"c3","pin":"2","net":"N1"}|\n',
        encoding="utf-8")
    return tmp_path

def test_bad_part_id_and_dropped_pad_net_counted(tmp_path):
    root = _project(tmp_path)
    loaded = load_components(root)
    assert loaded["stats"]["bad_part_id"] == 2
    assert [c["partId"] for c in loaded["components"]] == [None, None, "P.1"]
    geom = extract_net_geometry(root)
    assert geom["stats"]["bad_part_id"] == 2 and geom["stats"]["dropped_pad_net"] == 3
    assert len(geom["pin_nets"]) == 1 and geom["stats"]["skipped_records"]["PAD_NET"] == 3

def test_warn_counts_visible_in_project_stats_and_report(tmp_path):
    root = _project(tmp_path); empty = tmp_path / "rules"; empty.mkdir()
    project = load_project(root)
    assert project["stats"]["bad_part_id"] == 2 and project["stats"]["dropped_pad_net"] == 3
    report = run_lint(project, empty)
    codes = {w["code"]: w["message"] for w in report["warnings"]}
    assert "2 条" in codes["BAD_PART_ID"] and "3 条" in codes["PAD_NET_DROPPED"]
    assert report["conclusion"]["status"] == "warn"
