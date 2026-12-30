"""WO-B12b:电源脚距/bulk豁免/锚点校验/guard收紧回归。"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rules.r_decouple import check_with_state as decouple  # noqa: E402
from rules.r_guard_ring import check as guard  # noqa: E402


def _board(cap_model="CC0603KRX7R9BB104", anchor_model="OPA380AIDR", extra=()):
    comps = [{"refdes": "U1", "x": 0, "y": 0, "model": anchor_model},
             {"refdes": "C1", "x": 7, "y": 0, "model": cap_model}, *extra]
    nets = [{"name": "VCC_3V3", "pins": [
        {"refdes": "U1", "pin": "7", "x": 2.5, "y": 0},
        {"refdes": "C1", "pin": "1", "x": 6.3, "y": 0},
        *[{"refdes": c["refdes"], "pin": "1", "x": c["x"], "y": c["y"]} for c in extra]]}]
    return comps, nets


def test_pin_distance_not_center():
    alerts, _ = decouple(*_board())  # 中心距7mm,电源脚距3.8mm
    assert alerts == []


def test_bulk_threshold_doubled():
    comps, nets = _board("CL21A226MAQNNNE")  # 22uF bulk
    nets[0]["pins"][0]["x"] = -2.5  # 脚距8.8mm<10mm放宽阈值
    assert decouple(comps, nets)[0] == []


def test_rf_cap_and_module_and_connector_skipped():
    alerts, skips = decouple(*_board("GRM0335C1H330JA01D"))  # 33pF
    assert alerts == [] and any(s["code"] == "DECOUPLE_RF_CAP_SKIPPED" for s in skips)
    comps, nets = _board(anchor_model="ESP32-C3-MINI-1-N4")
    nets[0]["pins"][0]["x"] = -8
    alerts, skips = decouple(comps, nets)
    assert alerts == [] and any(s["code"] == "DECOUPLE_MODULE_ANCHOR_SKIPPED" for s in skips)
    comps, nets = _board(extra=[{"refdes": "J1", "x": 6.0, "y": 0}])
    nets[0]["pins"][0]["x"] = -8
    alerts, skips = decouple(comps, nets)
    assert alerts == [] and any(s["code"] == "DECOUPLE_ANCHOR_AMBIGUOUS" for s in skips)


def test_guard_power_ground_nets_not_hiz():
    comps = [{"refdes": "D1", "model": "photodiode"}, {"refdes": "U1"}]
    nets = [{"name": n, "pins": [{"refdes": "D1"}, {"refdes": "U1"}]}
            for n in ("GND", "VIN_5V", "PD_IN_N")]
    assert [a["net"] for a in guard(comps, nets)] == ["PD_IN_N"]
