"""WO-J06a: eprj3_loader 解析/容错测试（合成样本，非真实工程）。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "parser"))
from eprj3_loader import load_components, parse_record_line  # noqa: E402

SAMPLE = ROOT / "samples" / "synth_tia"


def test_synth_sample_components():
    result = load_components(SAMPLE)
    by_ref = {c["refdes"]: c for c in result["components"]}
    assert set(by_ref) == {"U1", "D1", "R1"}
    assert by_ref["U1"]["model"] == "SYNTH-TIA-AMP"
    assert by_ref["D1"]["model"] == "SYNTH-PHOTODIODE"
    assert by_ref["R1"]["model"] == "100k"
    assert (by_ref["U1"]["x"], by_ref["U1"]["y"]) == (100, 200)
    assert by_ref["D1"]["rotation"] == 90
    assert result["stats"]["files"] == 1
    assert result["stats"]["bad_lines"] == 1  # 样本内故意放的坏行


def test_parse_record_line_rejects_garbage():
    assert parse_record_line("not json at all") is None
    assert parse_record_line('{"type":"COMPONENT"}||{}|') is None  # 缺 id
    assert parse_record_line('{"type":"X","ticket":1,"id":"abc"}||{}') is None
    head, payload = parse_record_line(
        '{"type":"COMPONENT","ticket":1,"id":"abc"}||{"partId":"P.1"}|')
    assert head["type"] == "COMPONENT" and payload["partId"] == "P.1"


def test_bad_lines_counted_not_raised(tmp_path):
    page = tmp_path / "sch" / "p.esch2"
    page.parent.mkdir(parents=True)
    page.write_text(
        '{"type":"COMPONENT","ticket":1,"id":"0000000000000001"}'
        '||{"partId":"X.1","x":1,"y":2}|\n'
        "{broken json||{}|\n"
        "\n"
        '{"type":"ATTR","ticket":2,"id":"0000000000000002"}'
        '||{"parentId":"0000000000000001","key":"Designator","value":"U9"}|\n',
        encoding="utf-8")
    result = load_components(tmp_path)
    assert result["stats"]["bad_lines"] == 1
    assert result["stats"]["records"] == 2
    assert result["components"][0]["refdes"] == "U9"
    assert result["components"][0]["model"] == "X.1"  # 无型号 ATTR 时回退 partId
