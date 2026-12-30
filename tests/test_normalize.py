"""验证不同输入写法等价，规范化不修改输入，也不重复换算。"""
from copy import deepcopy

import pytest

from lint.normalize import normalize_nets, normalize_project, normalize_warning
from lint.runner import run_lint


@pytest.mark.parametrize("nets", [
    {"N": ["U1.IN-", "D1-1"]}, {"N": [("U1", "IN-"), ["D1", 1]]},
    [{"net": "N", "nodes": [{"refdes": "U1", "pin": "IN-"}, "D1.1"]}],
    {"N": {"connections": ["U1.IN-", "D1.1"]}}])
def test_pin_forms(nets):
    pins = [{"refdes": "U1", "pin": "IN-"}, {"refdes": "D1", "pin": "1"}]
    assert normalize_nets(nets) == [{"name": "N", "pins": pins, "segments": []}]


def test_cross_fill_and_metadata():
    raw = {"components": {"D1": {"id": "a"}, "U1": {"pins": [{"name": "OUT", "net": "OUT"}]}},
           "nets": {"N": {"pins": ["U1.IN-"], "pour": True, "guard_ring": True, "side": "hv"}, "OUT": 7},
           "pin_nets": [{"component_id": "a", "pin": 0, "net": "N"}], "stats": {"files": 3}}
    before = deepcopy(raw)
    project = normalize_project(raw)
    n, out = project["nets"]
    assert [c["pins"] for c in project["components"]] == [{"0": "N"}, {"OUT": "OUT", "IN-": "N"}]
    assert n["pour"] and n["guard_ring"] and n["side"] == "hv" and len(n["pins"]) == 2
    assert out["length_mm"] == 7 and out["pins"] == [{"refdes": "U1", "pin": "OUT"}]
    assert raw == before and project["stats"] == raw["stats"] and normalize_project(project) == project


@pytest.mark.parametrize("unit,x", [("MIL", 1000), ("inch", 1), ("mm", 25.4)])
def test_coordinates_share_one_unit(unit, x):
    raw = {"components": [{"attrs": {"Designator": "C1"}, "x": x, "y_mm": 1}],
           "nets": {"VDD": {"pins": [{"refdes": "U2", "x": x}], "trace_length_mm": 4,
                            "traces": [{"start": [0, 0], "end": [x, 0]}]}},
           "spec": {"coord_unit": unit, "max_dist_mm": 3, "pd_refdes": "D1", "vcc_v": 5,
                    "power_pins": [{"refdes": "U2", "x": 0, "y": x}],
                    "optical_window": {"x": 0, "y": 0, "w": x, "h": x}}}
    p = normalize_project(raw)
    c, n, params = p["components"][0], p["nets"][0], p["params"]
    assert (c["refdes"], c["x"], c["y"]) == ("C1", 25.4, 1)
    assert n["pins"][0]["x"] == 25.4 and n["segments"][0]["points"] == [[0, 0], [25.4, 0]]
    assert n["length_mm"] == 4 and params["max_dist_mm"] == 3 and params["coord_unit"] == "mm"
    assert params["keepout"][0]["x_max"] == params["power_pins"][0]["y"] == 25.4
    assert params["pd_refdes"] == ["D1"] and params["supply_voltage_v"] == 5
    assert normalize_project(p) == p


@pytest.mark.parametrize("x", [True, float("inf"), float("nan"), -1001])
def test_warning_schema_limits(x):
    w = normalize_warning({"code": "?", "position": {"x_mm": x, "y_mm": 0}, "net": "长" * 129,
                           "refdes": "U1", "message": "警" * 2001, "other": 1})
    assert w == {"code": "RULE_WARNING", "level": "warning", "refdes": "U1",
                 "message": "警" * 2000, "net": "长" * 128}


def test_runner_both_signatures(tmp_path):
    (tmp_path / "r_a.py").write_text(
        "def check(project):\n"
        "    assert project['components'][0]['pins'] == {'1': 'N'}\n"
        "    return '单条'\n", encoding="utf-8")
    (tmp_path / "r_b.py").write_text(
        "def check(components, nets, params):\n"
        "    assert nets[0]['name'] == 'N' and params['hv_refdes'] == ['U1']\n"
        "    return {'severity':'INFO', 'msg':'通过'}\n", encoding="utf-8")
    r = run_lint({"components": {"U1": {}}, "nets": {"N": ["U1.1"]}, "spec": {"hv_refdes": "U1"}}, tmp_path)
    assert [(w["level"], w["message"]) for w in r["warnings"]] == [("warning", "单条"), ("info", "通过")]
