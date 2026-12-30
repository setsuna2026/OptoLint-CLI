"""WO-J30: eprj3_loader 边界测试（ATTR 乱序/跨文件合并/坏 attrs/缺目录）。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "parser"))
from eprj3_loader import load_components  # noqa: E402


def _write(tmp_path, name, text):
    page = tmp_path / name
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(text, encoding="utf-8")
    return page


def test_attr_before_component_not_dropped(tmp_path):
    _write(tmp_path, "p.esch2",
        '{"type":"ATTR","ticket":1,"id":"a1"}'
        '||{"parentId":"c1","key":"Designator","value":"U7"}|\n'
        '{"type":"ATTR","ticket":2,"id":"a2"}'
        '||{"parentId":"c1","key":"MPN","value":"OPA1"}|\n'
        '{"type":"COMPONENT","ticket":3,"id":"c1"}'
        '||{"partId":"X.1","x":1,"y":2}|\n')
    comp = load_components(tmp_path)["components"][0]
    assert comp["refdes"] == "U7" and comp["model"] == "OPA1"


def test_same_id_across_files_merges_attrs(tmp_path):
    _write(tmp_path, "a.esch2",
        '{"type":"COMPONENT","ticket":1,"id":"c1"}'
        '||{"partId":"X.1","x":1,"attrs":{"Designator":"U8"}}|\n')
    _write(tmp_path, "b.epcb2",
        '{"type":"COMPONENT","ticket":1,"id":"c1"}'
        '||{"y":9,"attrs":{"MPN":"OPA2"}}|\n')
    result = load_components(tmp_path)
    assert len(result["components"]) == 1
    comp = result["components"][0]
    assert comp["refdes"] == "U8" and comp["model"] == "OPA2"
    assert (comp["x"], comp["y"]) == (1, 9)


def test_bad_attrs_counted_not_raised(tmp_path):
    _write(tmp_path, "p.esch2",
        '{"type":"COMPONENT","ticket":1,"id":"c1"}'
        '||{"partId":"X.1","attrs":"oops"}|\n'
        '{"type":"COMPONENT","ticket":2,"id":"c2"}'
        '||{"partId":"Y.1","attrs":[1,2]}|\n')
    result = load_components(tmp_path)
    assert result["stats"]["bad_attrs"] == 2
    assert len(result["components"]) == 2


def test_missing_dir_raises(tmp_path):
    try:
        load_components(tmp_path / "nope")
    except FileNotFoundError:
        pass
    else:
        raise AssertionError("目录不存在应抛 FileNotFoundError")
