"""WO-J50: params_guard 校验测试。坏参数结构化报错不崩，cleaned 只留合法已知键。"""
import json, math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lint"))
from params_guard import load_params, validate_params  # noqa: E402
def test_good_sample_params_all_pass():
    for name in ("good", "bad", "mutant", "case_ppg", "case_led", "case_optocoupler"):
        r = load_params(ROOT / "samples" / name / "params.json")
        assert r["ok"] and not r["errors"] and not r["warnings"], (name, r)
        assert r["params"] == json.loads((ROOT / "samples" / name / "params.json").read_text())
def test_unknown_key_warns_and_dropped_but_ok():
    r = validate_params({"supply_voltage_v": 5, "suppy_voltage_v": 5})
    assert r["ok"] and r["params"] == {"supply_voltage_v": 5}
    assert [(w["code"], w["key"]) for w in r["warnings"]] == [("PARAM_UNKNOWN_KEY", "suppy_voltage_v")]
def test_bad_type_and_range_structured_not_crash():
    r = validate_params({"supply_voltage_v": "5", "led_vf_v": -2.0, "led_if_max_a": 20000,
                         "derating_factor": 1.5, "target_current_a": True, "max_dist_mm": math.inf,
                         "sense_voltage_v": math.nan, "min_clearance_mm": 0})
    assert not r["ok"] and r["params"] == {"min_clearance_mm": 0}  # 等于下限可取的键保留
    codes = {e["key"]: e["code"] for e in r["errors"]}
    assert codes == {"supply_voltage_v": "PARAM_TYPE", "led_vf_v": "PARAM_RANGE",
                     "led_if_max_a": "PARAM_RANGE", "derating_factor": "PARAM_RANGE",
                     "target_current_a": "PARAM_TYPE", "max_dist_mm": "PARAM_TYPE",
                     "sense_voltage_v": "PARAM_TYPE"}
    json.dumps(r)  # 结构化结果可序列化（NaN/inf 不进 cleaned）
def test_non_object_and_none():
    assert validate_params(None) == {"ok": True, "errors": [], "warnings": [], "params": {}}
    for bad in ([1, 2], "x", 5):
        r = validate_params(bad)
        assert not r["ok"] and r["errors"][0]["code"] == "PARAMS_NOT_OBJECT" and r["params"] == {}
def test_enum_str_list_and_str():
    r = validate_params({"coord_unit": "MIL", "guard_ring_nets": "TIA_IN", "pd_refdes": "D1",
                         "decouple_caps": ["C1", 2], "cs_refdes": ""})
    assert r["params"] == {"coord_unit": "mil", "guard_ring_nets": ["TIA_IN"], "pd_refdes": "D1"}
    assert [w["code"] for w in r["warnings"]] == ["PARAM_COERCED"]
    assert {e["key"] for e in r["errors"]} == {"decouple_caps", "cs_refdes"}
    assert validate_params({"coord_unit": "cm"})["errors"][0]["code"] == "PARAM_ENUM"
def test_rect_table_pins():
    ok = validate_params({"keepout": {"x_min": 1, "y_min": 2, "x_max": 3, "y_max": 4},
                          "optical_window": [{"x": 0, "y": 0, "w": 2, "h": 2}],
                          "clearance_table_mm": {"250": 2.5}, "power_pins": [{"refdes": "U1", "x": 1, "y": 2}]})
    assert ok["ok"] and len(ok["params"]) == 4
    bad = validate_params({"keepout": {"x_min": 3, "y_min": 2, "x_max": 1, "y_max": 4},
                           "clearance_table_mm": {"250": -1}, "power_pins": [{"refdes": "U1", "x": "1", "y": 2}]})
    assert not bad["ok"] and bad["params"] == {}
    assert {e["code"] for e in bad["errors"]} == {"PARAM_BAD_RECT", "PARAM_BAD_TABLE", "PARAM_BAD_PINS"}
def test_load_params_missing_and_bad_json(tmp_path):
    r = load_params(tmp_path / "nope.json")
    assert not r["ok"] and r["errors"][0]["code"] == "PARAMS_FILE"
    p = tmp_path / "params.json"; p.write_text("{bad json", encoding="utf-8")
    r = load_params(p)
    assert not r["ok"] and r["errors"][0]["code"] == "PARAMS_JSON" and r["params"] == {}
    p.write_text('{"voltage_v": 250, "typo_key": 1}', encoding="utf-8")
    r = load_params(p)
    assert r["ok"] and r["params"] == {"voltage_v": 250} and r["warnings"][0]["code"] == "PARAM_UNKNOWN_KEY"
