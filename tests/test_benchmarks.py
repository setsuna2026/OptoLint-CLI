"""WO-J15R: good/bad/mutant 三套合成基准工程经 lint/runner 全规则签核。"""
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

def codes(name):
    report = run_lint(load_project(name))
    return report, {w["code"] for w in report["warnings"]}

def test_good_zero_warnings():
    report, found = codes("good")
    assert report["warnings"] == [], report["warnings"]
    assert report["conclusion"]["status"] == "pass" and found == set()

def test_bad_at_least_five_fault_classes():
    report, found = codes("bad")
    expected = {"LED_CURRENT_OVER", "TIA_PD_ON_NONINVERTING",
                "CS_VALUE_MISMATCH", "HV_CLEARANCE", "DECOUPLE_FAR",
                "KEEPOUT_COMPONENT", "NO_GUARD_RING"}
    assert expected <= found, found
    assert report["conclusion"]["status"] == "fail"

def test_mutant_single_device_precise():
    report, found = codes("mutant")
    assert "LED_CURRENT_OVER" in found
    assert {w["refdes"] for w in report["warnings"]} <= {"LED1", "R2"}
    assert found <= {"LED_CURRENT_OVER", "RESISTOR_POWER_OVER_DERATING"}
