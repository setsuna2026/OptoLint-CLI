"""WO-B17b:电源模块IN+/IN-误判TIA、光敏电阻分压误判高阻节点回归。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rules.r_guard_ring import check as guard  # noqa: E402
from rules.r_guard_ring import check_with_state as guard_state  # noqa: E402
from rules.r_tia_polarity import check_with_state as tia_state  # noqa: E402

MP = {"refdes": "U5", "model": "MP1584EN",
      "pins": {"IN+": "SYS_IN", "IN-": "GND", "OUT": "5V_OUT"}}
BULK = {"refdes": "C24", "model": "22uF", "pins": {"1": "5V_OUT", "2": "SYS_IN"}}


def test_power_module_not_tia_candidate():
    alerts, skips = tia_state([MP, BULK], {"GND": {"length_mm": 99.0}}, {})
    assert alerts == []
    assert [s["code"] for s in skips] == ["TIA_POWER_MODULE_SKIPPED"]


def test_inverting_on_gnd_not_tia_even_without_model():
    comp = {"refdes": "U6", "pins": {"IN+": "SYS_IN", "IN-": "GND", "OUT": "VOUT"}}
    alerts, skips = tia_state([comp, BULK], {"GND": {"length_mm": 99.0}}, {})
    assert alerts == [] and skips[0]["code"] == "TIA_POWER_MODULE_SKIPPED"


def test_real_tia_still_judged():
    comps = [{"refdes": "U1", "kind": "opamp",
              "pins": {"IN-": "TIA_IN", "IN+": "GND", "OUT": "VOUT"}},
             {"refdes": "R1", "pins": {"1": "VOUT", "2": "TIA_IN"}}]
    alerts, skips = tia_state(comps, {"TIA_IN": {"length_mm": 2.0}}, {})
    assert alerts == [] and skips == []


def test_photoresistor_divider_not_hiz():
    nets = [{"name": "PHOTORESISTOR", "pins": ["J1.1", "R11.1"]}]
    assert guard([], nets, {}) == []
    _, skips = guard_state([], nets, {})
    assert skips[0]["code"] == "GUARD_NO_HIZ_NETS"  # skipped非clean


def test_photoresistor_explicit_high_z_still_judged():
    nets = [{"name": "PHOTORESISTOR", "pins": ["J1.1", "R11.1"]}]
    out = guard([], nets, {"high_z_nets": ["PHOTORESISTOR"]})
    assert [w["code"] for w in out] == ["NO_GUARD_RING"]


def test_photo_net_still_hiz():
    out = guard([], [{"name": "PHOTO_IN", "pins": ["D1.1", "U1.2"]}], {})
    assert [w["code"] for w in out] == ["NO_GUARD_RING"]
