"""C版教学包3模板入仓验收:文件齐全且核查命令指向真实样本。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = {"template_ppg.md": "case_ppg", "template_led.md": "case_led",
         "template_optocoupler.md": "case_optocoupler"}


def test_templates_complete():
    for name, case in CASES.items():
        text = (ROOT / "docs/teaching" / name).read_text(encoding="utf-8")
        for section in ("参数表", "BOM", "任务书", "数据记录", "仪器清单"):
            assert section in text, (name, section)
        assert f"lint samples/{case}" in text
        assert (ROOT / "samples" / case / "params.json").exists()


def test_index_lists_three():
    text = (ROOT / "docs/teaching/README.md").read_text(encoding="utf-8")
    for name in CASES:
        assert name in text
    assert "skipped≠clean" in text
