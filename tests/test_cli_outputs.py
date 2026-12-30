"""lint --svg/--html/--patch 输出接通黑盒测试。"""
import json, subprocess, sys
from pathlib import Path
CLI = Path(__file__).resolve().parents[1] / "cli" / "optolint.py"
def run(*args):
    return subprocess.run([sys.executable, str(CLI), *args],
                          capture_output=True, text=True, timeout=30)
def test_lint_svg_and_patch_outputs(tmp_path):
    rules = tmp_path / "rules"; rules.mkdir()
    (rules / "r_fake.py").write_text(
        "def check(components, nets, params):\n"
        "    return [{'level': 'error', 'code': 'LED_CURRENT_OVER',"
        " 'refdes': 'LED1', 'message': '串电流超额定'}]\n")
    proj = tmp_path / "project.json"
    proj.write_text(json.dumps({"components": [{"refdes": "LED1", "x": 10, "y": 20}],
                                "nets": [], "params": {}}))
    svg, patch, html = tmp_path / "out.svg", tmp_path / "out.patch.json", tmp_path / "out.html"
    p = run("lint", str(proj), "--rules-dir", str(rules),
            "--svg", str(svg), "--patch", str(patch), "--html", str(html))
    assert p.returncode == 2, p.stderr
    svg_text = svg.read_text(encoding="utf-8")
    assert "<svg" in svg_text and "LED1" in svg_text
    data = json.loads(patch.read_text(encoding="utf-8"))
    assert data["readonly"] is True
    assert data["patches"][0]["refdes"] == "LED1"
    assert data["patches"][0]["code"] == "LED_CURRENT_OVER"
    assert "LED_CURRENT_OVER" in html.read_text(encoding="utf-8")
def test_lint_patch_bad_suffix_rejected(tmp_path):
    proj = tmp_path / "project.json"
    proj.write_text(json.dumps({"components": [], "nets": [], "params": {}}))
    p = run("lint", str(proj), "--patch", str(tmp_path / "out.json"))
    assert p.returncode == 3
    out = json.loads(p.stdout)
    assert out["ok"] is False and out["error"]["code"] == "INVALID_INPUT"
def test_lint_html_write_error_is_structured(tmp_path):
    p = run("lint", str(CLI.parents[1] / "samples" / "bad"), "--html", str(tmp_path / "missing" / "out.html"))
    assert p.returncode == 3 and p.stderr == ""
    assert json.loads(p.stdout)["error"]["code"] == "INVALID_INPUT"
