"""单文件 HTML 报告测试——SVG 内嵌、告警全列、无外部资源、转义。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "report"))
from html_report import render_html  # noqa: E402

COMPS = [{"refdes": "U1", "x": 10, "y": 20}, {"refdes": "D1", "x": 30, "y": 20}]
WARNS = [{"level": "error", "code": "TIA_POLARITY", "refdes": "D1",
          "net": "PD_IN", "message": "PD 接反 <script>alert(1)</script>",
          "position": {"x_mm": 30, "y_mm": 20}},
         {"level": "warning", "code": "DECOUPLE_FAR", "refdes": "U1",
          "message": "退耦太远"},
         {"level": "info", "code": "KEEPOUT_TRACE", "refdes": "X9",
          "message": "无坐标告警"}]


def test_html_embeds_svg_and_all_warnings():
    html = render_html(COMPS, WARNS, board={"width_mm": 100, "height_mm": 80})
    assert html.startswith("<!DOCTYPE html>") and "<svg" in html
    assert 'stroke="#d00"' in html  # D1 故障红圈来自内嵌 SVG
    for text in ("TIA_POLARITY", "DECOUPLE_FAR", "KEEPOUT_TRACE",
                 "D1", "U1", "X9", "PD_IN", "(30, 20) mm"):
        assert text in html, text
    assert "共 3 条告警" in html and "error 1" in html


def test_no_external_resources_and_escaping():
    html = render_html(COMPS, WARNS)
    for bad in ("<link", "<script", "src=", "href=", "@import", "url("):
        assert bad not in html, bad
    assert "&lt;script&gt;" in html and "<script>alert" not in html
    assert "<style>" in html  # CSS 内联


def test_empty_warnings_not_pass_without_status():  # WO-ASTRA1:无status不得写签核通过
    html = render_html([], [], title="空板 <b>报告</b>")
    assert "签核通过" not in html and "签核未完成" in html and "共 0 条告警" in html
    assert "无告警，签核通过" in render_html(COMPS, [], status="pass")
    assert "<svg" in html and "&lt;b&gt;" in html
