"""WO-J35: 三套真实场景合成案例经 lint/runner 全 8 规则签核，断言精确告警集。"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lint.runner import run_lint
from parser.eprj3_loader import load_components, parse_record_line

def load_project(name):
    d = ROOT / "samples" / name
    comps = load_components(d)["components"]
    by_id = {c["id"]: c for c in comps}
    nets = {}
    for path in sorted(d.rglob("*.esch2")):
        for line in path.read_text(encoding="utf-8").splitlines():
            rec = parse_record_line(line)
            if not rec:
                continue
            head, p = rec
            if head["type"] == "PAD_NET":
                comp = by_id[p["componentId"]]
                comp.setdefault("pins", {})[p["pinName"]] = p["netName"]
                nets.setdefault(p["netName"], {"name": p["netName"], "pins": []})
                nets[p["netName"]]["pins"].append(
                    {"refdes": comp["refdes"], "pin": p["pinName"]})
            elif head["type"] == "NET":
                nets.setdefault(p["netName"], {"name": p["netName"], "pins": []})
                nets[p["netName"]]["length_mm"] = p.get("length_mm")
    params = json.loads((d / "params.json").read_text(encoding="utf-8"))
    return {"components": comps, "nets": list(nets.values()), "params": params}

def check_case(name, expected_codes, expected_score):
    readme = (ROOT / "samples" / name / "README_SYNTHETIC.md").read_text(encoding="utf-8")
    assert "合成" in readme and "非真实工程" in readme  # 合成标注不得丢
    report = run_lint(load_project(name))
    found = {w["code"] for w in report["warnings"]}
    assert found == expected_codes, (name, found, report["warnings"])
    assert report["conclusion"]["status"] == "fail"
    assert report["conclusion"]["score"] == expected_score
    return {w["code"]: w.get("refdes") for w in report["warnings"]}

def test_case_ppg_tia_layout_faults():
    refs = check_case("case_ppg", {"NO_GUARD_RING", "TIA_HIZ_TRACE_TOO_LONG",
                      "PD_OPAMP_DIST_EXCEEDED", "KEEPOUT_COMPONENT"}, 65)
    assert refs["PD_OPAMP_DIST_EXCEEDED"] == "D1"
    assert refs["KEEPOUT_COMPONENT"] == "C3"

def test_case_led_string_and_kelvin_faults():
    refs = check_case("case_led", {"LED_CURRENT_OVER",
                      "RESISTOR_POWER_OVER_DERATING", "CS_KELVIN_MISSING"}, 55)
    assert refs["LED_CURRENT_OVER"] == "LED21"  # 第 2 串镇流误装 10Ω
    assert refs["RESISTOR_POWER_OVER_DERATING"] == "R20"
    assert refs["CS_KELVIN_MISSING"] == "RCS1"

def test_case_optocoupler_clearance_and_decouple_faults():
    refs = check_case("case_optocoupler", {"HV_CLEARANCE", "DECOUPLE_FAR"}, 60)
    assert refs["HV_CLEARANCE"] == "OP1"  # 与低压 R2 间距 6mm < 400V 要求 8mm
    assert refs["DECOUPLE_FAR"] == "C4"
