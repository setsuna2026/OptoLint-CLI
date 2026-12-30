"""使用解析器、CLI 加载器和全部八条真实规则，核对不同输入路径的结果。"""
import json
from pathlib import Path

import pytest

from cli.project_load import load_project
from lint.normalize import normalize_project
from lint.runner import run_lint
from parser.eprj3_loader import load_components
from parser.net_geom import extract_net_geometry

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def test_parser_geometry_and_cli_agree():
    src = SAMPLES / "synth_tia"
    raw = {**load_components(src), **extract_net_geometry(src)}
    normalized = normalize_project(raw)
    cli = load_project(src)
    for key in ("components", "nets", "params"):
        assert normalized[key] == cli[key]
    net = normalized["nets"][0]
    assert len(net["pins"]) == 3 and net["length_mm"] == pytest.approx(320 * .0254)
    assert net["segments"][0]["points"][0] == pytest.approx([7.62, 5.08])
    assert normalized["components"][0]["x"] == pytest.approx(7.62)


def test_directory_keeps_segments_and_declared_length(tmp_path):
    (tmp_path / "board.epcb2").write_text(
        '{"type":"LINE","id":"a"}||{"net":"SIG","x1":0,"y1":2,"x2":5,"y2":2}|\n'
        '{"type":"NET","id":"b"}||{"netName":"SIG","length_mm":0}|\n')
    params = {"coord_unit": "mm", "keepout": {"x": 1, "y": 1, "w": 2, "h": 2}}
    (tmp_path / "params.json").write_text(json.dumps(params))
    project = load_project(tmp_path)
    net, = project["nets"]
    assert net["trace_length_mm"] == 5 and net["length_mm"] == 0
    assert ("KEEPOUT_TRACE", "SIG") in [(w["code"], w.get("net")) for w in run_lint(project)["warnings"]]


@pytest.mark.parametrize("name", ["good", "bad", "mutant"])
def test_compact_project_reproduces_full_report(name):
    # 只给网络侧的引脚，要求补齐 TIA 需要的元件侧连接。对照固定快照，含告警顺序和评分。
    p = load_project(SAMPLES / name)
    components = {c["refdes"]: {k: v for k, v in c.items() if k != "pins"} for c in p["components"]}
    nets = {n["name"]: {"nodes": [(pin["refdes"], pin["pin"]) for pin in n["pins"]],
                        "routed_length_mm": n["length_mm"]} for n in p["nets"]}
    report = run_lint({"components": components, "nets": nets, "spec": p["params"]})
    report.pop("generated_at")
    assert report == json.loads((SAMPLES / "expected" / f"{name}.json").read_text(encoding="utf-8"))


def test_shared_kelvin_pins_keep_explicit_connections():
    pins = {"1": "PWR", "2": "GND"}
    raw = {"components": {"RCS1": {"pins": pins, "value_ohm": 0.1}},
           "nets": {"CS_P": ["RCS1.1"], "CS_N": ["RCS1.2"], "PWR": ["RCS1"], "GND": ["RCS1"]},
           "params": {"expected_resistance_ohm": 0.1}}
    p = normalize_project(raw)
    assert p["components"][0]["pins"] == pins
    assert [n["pins"] for n in p["nets"]] == [[{"refdes": "RCS1", "pin": i}] for i in "1212"]
    assert run_lint(p)["warnings"] == []
