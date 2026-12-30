"""WO-J16R-a: SVG 高亮图测试——全部告警位号出现、XML 可解析。"""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "report"))
from svg_overlay import render_svg  # noqa: E402

COMPS = [{"refdes": "U1", "x": 10, "y": 20}, {"refdes": "D1", "x": 30, "y": 20},
         {"refdes": "R1", "x_mm": 50, "y_mm": 40}, {"refdes": "C1", "x": 70, "y": 10}]
WARNS = [{"level": "error", "code": "TIA_POLARITY", "refdes": "D1", "message": "PD 接反 <同相端>"},
         {"level": "warning", "code": "DECOUPLE_FAR", "refdes": "R1", "message": "退耦太远"},
         {"level": "error", "code": "HV_CLEARANCE", "refdes": "X9", "message": "无坐标告警"},
         {"level": "info", "code": "KEEPOUT_TRACE", "refdes": "C1",
          "message": "走线进光窗", "position": {"x_mm": 60, "y_mm": 30}}]


def test_all_warning_refdes_present_and_xml_parses():
    svg = render_svg(COMPS, WARNS, board={"width_mm": 100, "height_mm": 80})
    ET.fromstring(svg)  # XML 可解析，含转义后的 <同相端>
    for ref in ("U1", "D1", "R1", "C1", "X9"):
        assert ref in svg, ref
    assert svg.count('stroke="#d00"') == 1  # D1 红圈；X9 无坐标进图例
    assert 'fill="#d00">X9' in svg
    assert 'stroke="#e80"' in svg and 'stroke="#08c"' in svg
    assert "&lt;同相端&gt;" in svg


def test_empty_inputs_still_valid_svg():
    svg = render_svg([], [])
    root = ET.fromstring(svg)
    assert root.tag.endswith("svg") and "<rect" in svg


def test_no_board_uses_component_bbox():
    svg = render_svg(COMPS, WARNS[:1])
    ET.fromstring(svg)
    assert "D1" in svg and 'stroke="#d00"' in svg
