"""HTML导出的同次告警对应、离线结构、确定性与通过分支（均为合成输入）。"""
import json
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "cli" / "optolint.py"


class Table(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.rows, self.cell, self.text = [], False, ""
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        assert tag not in {"script", "link", "img", "iframe", "object"}
        assert not {"src", "href", "xlink:href"} & dict(attrs).keys()
        if tag == "tr": self.row = []
        if tag == "td": self.cell, self.text = True, ""

    def handle_data(self, data):
        if self.cell: self.text += data

    def handle_endtag(self, tag):
        if tag == "td": self.row.append(self.text); self.cell = False
        if tag == "tr" and self.row: self.rows.append(self.row)


def test_bad_html_matches_same_run_json_and_is_deterministic(tmp_path):
    contents = []
    for name in ("first.html", "second.html"):
        dest = tmp_path / name
        proc = subprocess.run([sys.executable, str(CLI), "lint", str(ROOT / "samples/bad"), "--html", str(dest)],
                              capture_output=True, text=True, timeout=30)
        assert proc.returncode == 2 and proc.stderr == ""
        report, html = json.loads(proc.stdout), dest.read_text(encoding="utf-8")
        assert html.startswith("<!DOCTYPE html>") and html.endswith("</html>\n")
        assert '<meta charset="utf-8">' in html and "@import" not in html and "url(" not in html
        svg = html[html.index("<svg"):html.index("</svg>") + len("</svg>")]
        assert ElementTree.fromstring(svg).tag == "{http://www.w3.org/2000/svg}svg"
        rows = Table(html).rows
        assert len(rows) == len(report["warnings"]) > 0
        for row, warning in zip(rows, report["warnings"]):
            assert row[:4] == [warning["level"], warning["code"], warning.get("refdes") or "—", warning.get("net") or "—"]
            assert row[5] == warning["message"]
        contents.append(dest.read_bytes())
    assert contents[0] == contents[1]


def test_html_export_without_warnings(tmp_path):
    rules = tmp_path / "rules"; rules.mkdir()
    project = tmp_path / "project.json"; project.write_text('{"components": []}', encoding="utf-8")
    dest = tmp_path / "pass.html"
    proc = subprocess.run([sys.executable, str(CLI), "lint", str(project), "--rules-dir", str(rules), "--html", str(dest)],
                          capture_output=True, text=True, timeout=30)
    out = json.loads(proc.stdout)  # WO-ASTRA1:空工程+零规则=incomplete EXIT2,HTML不得写通过
    assert proc.returncode == 2 and out["conclusion"]["status"] == "incomplete" and out["conclusion"]["score"] == 0
    assert "签核通过" not in dest.read_text(encoding="utf-8")
