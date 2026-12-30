"""WO-J07a: spec/report JSON Schema 正反例校验(每schema正2反2)。"""
import copy, json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, ValidationError

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / "schemas/spec.json").read_text(encoding="utf-8"))
REPORT = json.loads((ROOT / "schemas/report.json").read_text(encoding="utf-8"))
SPEC_OK = [
    {"scene": "free_space_optical", "distance_m": 5, "ambient_light_lux": 500,
     "target_snr_db": 20, "bandwidth_hz": 1_000_000,
     "pd_responsivity_a_per_w": 0.55, "wavelength_nm": 850},
    {"scene": "pulse_oximetry", "distance_m": 0.02, "ambient_light_lux": 100,
     "target_snr_db": 30, "bandwidth_hz": 100, "pd_responsivity_a_per_w": 0.4,
     "wavelength_nm": 660, "supply_voltage_v": 3.3, "modulation": "pwm",
     "operating_temp_c": {"min": 0, "max": 50}}]
REPORT_OK = [
    {"conclusion": {"status": "pass", "summary": "链路预算满足", "score": 92},
     "parameters": [{"name": "snr", "value": 24.5, "unit": "dB",
                     "expected": 20, "status": "ok"}],
     "warnings": [], "suggestions": []},
    {"conclusion": {"status": "warn", "summary": "环境光裕量不足"},
     "parameters": [{"name": "bandwidth", "value": "1M", "unit": "Hz",
                     "status": "marginal"}],
     "warnings": [{"level": "warning", "code": "AMBIENT_SAT",
                   "message": "PD近饱和", "refdes": "D1", "net": "PD_ANODE",
                   "position": {"x_mm": 12.5, "y_mm": -3.0, "layer": "top"}}],
     "suggestions": [{"priority": "high", "action": "加850nm窄带滤光片",
                      "refdes": "D1"}]}]

def _bad(schema, good, mutate):
    doc = copy.deepcopy(good)
    mutate(doc)
    with pytest.raises(ValidationError):
        Draft202012Validator(schema).validate(doc)

def test_schemas_are_valid():
    [Draft202012Validator.check_schema(s) for s in (SPEC, REPORT)]


@pytest.mark.parametrize("doc", SPEC_OK)
def test_spec_positive(doc):
    Draft202012Validator(SPEC).validate(doc)


@pytest.mark.parametrize("doc", REPORT_OK)
def test_report_positive(doc):
    Draft202012Validator(REPORT).validate(doc)

def test_spec_negative():
    _bad(SPEC, SPEC_OK[0], lambda d: d.update(scene="underwater"))
    _bad(SPEC, SPEC_OK[0], lambda d: d.update(distance_m=-1))

def test_report_negative():
    _bad(REPORT, REPORT_OK[1], lambda d: d["warnings"][0].update(refdes="位号?"))
    _bad(REPORT, REPORT_OK[0], lambda d: d["conclusion"].update(status="maybe"))
