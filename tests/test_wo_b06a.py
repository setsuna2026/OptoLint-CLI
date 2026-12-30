"""WO-B06a:规则SKIP三态/bad_ratio质量门/Q5 LED显式skip/decouple heuristic标注。"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from lint.runner import run_lint  # noqa: E402
from rules.r_decouple import check_with_state as decouple_state  # noqa: E402
from rules.r_led_current import check_with_state as led_state  # noqa: E402

def _rule(rep, name): return next(r for r in rep["rules"] if r["rule"] == name)

def test_led_group_without_params_is_skipped_not_clean():
    alerts, skips = led_state([{"refdes": "LED1", "model": "LED-RED"}], {}, {})
    assert alerts == [] and skips[0]["code"] == "LED_NO_SIGNOFF_PARAMS"
    rep = run_lint({"components": [{"refdes": "LED1", "model": "LED-RED"}], "nets": {}, "params": {}})
    led = _rule(rep, "r_led_current")
    assert led["state"] == "skipped" and led["skip_reasons"] and "skipped≠clean" in rep["conclusion"]["summary"]

def test_cs_and_decouple_skip_and_heuristic_label():
    rep = run_lint({"components": [{"refdes": "U1", "x": 0, "y": 0}, {"refdes": "R9", "x": 9, "y": 0},
                                   {"refdes": "C1", "x": 30, "y": 0}],
                    "nets": {"3V3": [{"refdes": r} for r in ("U1", "R9", "C1")]}, "params": {}})
    assert _rule(rep, "r_cs_resistor")["state"] == "skipped"
    dec = _rule(rep, "r_decouple")
    assert dec["state"] == "triggered" and "R9" in dec["skip_reasons"][0] and "去重3->3" in dec["skip_reasons"][0]
    assert "heuristic_no_standard" in rep["warnings"][0]["message"]
    _, skips = decouple_state([{"refdes": "U1", "x": 0, "y": 0}], {}, {})
    assert skips[0]["code"] == "DECOUPLE_NO_CAPS_JUDGED"

def test_bad_ratio_over_20pct_forbids_pass():
    base = {"components": [{"refdes": "U1"}], "nets": {}, "params": {}}
    rep = run_lint({**base, "stats": {"bad_lines": 5789, "records": 11922}})  # Q3量级32.7%
    assert rep["conclusion"]["status"] == "warn"
    assert [w["code"] for w in rep["warnings"]] == ["PARSE_DEGRADED"]
    ok = run_lint({**base, "stats": {"bad_lines": 20, "records": 80}})  # 恰20%不触发
    assert "PARSE_DEGRADED" not in [w["code"] for w in ok["warnings"]]
    assert {r["state"] for r in rep["rules"]} <= {"triggered", "skipped", "clean"}
