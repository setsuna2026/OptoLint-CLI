"""WO-L12：components 只计 PCB、R 命令路径与 ploys/pourFill 铜皮对齐。"""
import math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "parser"))
from eprj3_loader import load_components  # noqa: E402
from geometry_fields import area, points  # noqa: E402
from net_geom import extract_net_geometry  # noqa: E402


def test_components_pcb_only_dedup_no_refdes(tmp_path):
    (tmp_path / "a.esch2").write_text(
        '{"type":"DOCHEAD","id":"d1"}||{"docType":"SCH_PAGE"}|\n'
        '{"type":"COMPONENT","id":"s1"}||{"attrs":{"Designator":"R1"}}|\n'
        '{"type":"COMPONENT","id":"s2"}||{"attrs":{"DeviceName":"Power-VCC"}}|\n')
    (tmp_path / "b.epcb2").write_text(
        '{"type":"DOCHEAD","id":"d2"}||{"docType":"PCB"}|\n'
        '{"type":"COMPONENT","id":"p1"}||{"x":0,"y":0,"attrs":{"Designator":"R1"}}|\n'
        '{"type":"COMPONENT","id":"p2"}||{"x":9,"y":9,"attrs":{"Designator":"R1"}}|\n'
        '{"type":"COMPONENT","id":"p3"}||{"x":5,"y":5}|\n')
    result = load_components(tmp_path)
    assert [c["id"] for c in result["components"]] == ["p1"]
    assert result["stats"]["filtered_components"] == 4


def test_r_command_and_pourfill_ploys_points():
    # R=[x1,y_top,x2,height]：(0,0)-(1600,1000) 板框
    assert area(points({"path": ["R", 0, 1000, 1600, 1000, 0, 0]})) == 1600 * 1000
    assert area(points({"path": [["R", -25, 960, 1535, 985, 0, 0]]})) == 1560 * 985
    poured = {"pourFill": [{"fill": True, "path": [[0, 0, "L", 10, 0, 10, 5, "ARC", 90, 0, 5]]}]}
    assert area(points(poured)) == 50
    panel = {"ploys": [["R", 0, 0, 1, 1, 0, 0]], "matrix": [100, 0, 7, 0, 50, 9]}
    assert points(panel) == [(7, -41), (107, -41), (107, 9), (7, 9)]


def test_copper_regions_from_r_and_poured(tmp_path):
    (tmp_path / "b.epcb2").write_text(
        '{"type":"DOCHEAD","id":"d"}||{"docType":"PCB"}|\n'
        '{"type":"POLY","id":"g1"}||{"netName":"","layerId":11,"path":["R",0,100,200,100,0,0]}|\n'
        '{"type":"POURED","id":"g2"}||{"layerId":1,"pourFill":[{"fill":true,'
        '"path":[[0,0,"L",10,0,10,5,0,5]]}]}|\n')
    copper = extract_net_geometry(tmp_path)["copper_regions"]
    assert len(copper) == 2
    assert math.isclose(copper[0]["area_mm2"], 200 * 100 * 0.0254 ** 2)
