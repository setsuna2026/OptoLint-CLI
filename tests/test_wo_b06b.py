"""WO-B06b:其余5规则coverage上报skip原因,8规则全reported。"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from lint.runner import run_lint  # noqa: E402

def _rules(rep): return {r["rule"]: r for r in rep["rules"]}

def test_all_eight_rules_report_coverage_and_empty_board_skips():
    rep = run_lint({"components": [{"refdes": "U1", "x": 0, "y": 0}], "nets": {}, "params": {}})
    rules = _rules(rep)
    assert len(rules) == 8 and {r["coverage"] for r in rules.values()} == {"reported"}
    codes = {name: r["skipped"][0]["code"] for name, r in rules.items()}
    assert codes["r_guard_ring"] == "GUARD_NO_HIZ_NETS"
    assert codes["r_hv_clearance"] == "HV_NO_HV_LV_PAIR"
    assert codes["r_keepout"] == "KEEPOUT_NO_RECT"
    assert codes["r_pd_dist"] == "PD_NO_PD"
    assert codes["r_tia_polarity"] == "TIA_NO_CANDIDATE"
    assert {r["state"] for r in rules.values()} == {"skipped"}

def test_judged_rules_are_clean_not_skipped():
    comps = [{"refdes": "D1", "model": "photodiode BPW34", "x": 0, "y": 0,
              "pins": {"A": "TIA_IN", "K": "VBIAS"}},
             {"refdes": "U1", "model": "opamp TIA", "x": 3, "y": 0,
              "pins": {"IN-": "TIA_IN", "IN+": "VREF", "OUT": "VOUT"}},
             {"refdes": "R1", "x": 5, "y": 0, "pins": {"1": "VOUT", "2": "TIA_IN"}}]
    rep = run_lint({"components": comps, "nets": {"TIA_IN": [{"refdes": "D1"}, {"refdes": "U1"}]},
                    "params": {"guard_ring_nets": ["TIA_IN"],
                               "keepout": {"x_min": 50, "y_min": 50, "x_max": 60, "y_max": 60}}})
    rules = _rules(rep)
    for name in ("r_guard_ring", "r_keepout", "r_pd_dist", "r_tia_polarity"):
        assert rules[name]["state"] == "clean" and rules[name]["skipped"] == [], name

def test_keepout_rect_without_geometry_and_hv_pair_skip_reasons():
    rep = run_lint({"components": [{"refdes": "U2", "model": "PC817"}],
                    "nets": {}, "params": {"keepout": {"x": 0, "y": 0, "w": 5, "h": 5}}})
    rules = _rules(rep)
    assert rules["r_keepout"]["skipped"][0]["code"] == "KEEPOUT_NO_GEOMETRY"
    assert "高压侧0/低压侧0" in rules["r_hv_clearance"]["skip_reasons"][0]
