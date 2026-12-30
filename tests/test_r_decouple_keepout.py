"""r_decouple / r_keepout 好坏例（坐标 mm）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rules.r_decouple import check as decouple_check  # noqa: E402
from rules.r_keepout import check as keepout_check  # noqa: E402

NETS = {"VCC_3V3": [{"refdes": "U1"}, {"refdes": "C1"}],
        "GND": [{"refdes": "U1"}, {"refdes": "C1"}]}
KEEP = {"keepout": {"x_min": 10, "y_min": 10, "x_max": 20, "y_max": 20}}


def test_decouple_good_close_cap():
    comps = [{"refdes": "U1", "x": 0, "y": 0}, {"refdes": "C1", "x": 2, "y": 1}]
    assert decouple_check(comps, NETS, {}) == []  # 距约2.24mm ≤5mm


def test_decouple_bad_far_cap():
    comps = [{"refdes": "U1", "x": 0, "y": 0}, {"refdes": "C1", "x": 30, "y": 0}]
    alerts = decouple_check(comps, NETS, {})
    assert len(alerts) == 1
    a = alerts[0]
    assert (a["code"], a["refdes"], a["net"]) == ("DECOUPLE_FAR", "C1", "VCC_3V3")
    assert a["level"] == "error" and "30.00mm" in a["message"]
    assert "距最近IC器件中心 U1(VCC_3V3)" in a["message"] and "工程阈值" in a["message"] and "电源引脚" not in a["message"]


def test_decouple_explicit_power_pin_and_threshold():
    comps = [{"refdes": "C9", "x": 6, "y": 0}]
    params = {"max_dist_mm": 3.0,
              "power_pins": [{"refdes": "U2", "x": 0, "y": 0, "net": "AVDD"}]}
    alerts = decouple_check(comps, {}, params)
    assert [a["code"] for a in alerts] == ["DECOUPLE_FAR"]
    assert alerts[0]["level"] == "warning"  # 6mm ≤ 2×3mm
    assert "距最近电源引脚 U2(AVDD)" in alerts[0]["message"]  # 显式power_pins才称引脚距


def test_decouple_feedback_and_coupling_caps_skipped():
    comps = [{"refdes": "U1", "x": 0, "y": 0}, {"refdes": "C1", "x": 2, "y": 1},
             {"refdes": "C2", "x": 40, "y": 0}, {"refdes": "C3", "x": 50, "y": 0}]
    nets = {**NETS, "TIA_IN": [{"refdes": "U1"}, {"refdes": "C2"}],
            "TIA_OUT": [{"refdes": "U1"}, {"refdes": "C2"}],
            "SIG_IN": [{"refdes": "C3"}], "SIG_OUT": [{"refdes": "C3"}]}
    assert decouple_check(comps, nets, {}) == []  # C2反馈/C3耦合不误报


def test_decouple_power_cap_without_pin_still_info():
    comps = [{"refdes": "U1"}, {"refdes": "C1", "x": 2, "y": 1}]
    alerts = decouple_check(comps, NETS, {})
    assert [a["code"] for a in alerts] == ["DECOUPLE_NO_POWER_PIN"]


def test_decouple_vbus_variants_power_signal_nets_not():
    comps = [{"refdes": "U1", "x": 0, "y": 0}, {"refdes": "C1", "x": 30, "y": 0}]
    pins = [{"refdes": "U1"}, {"refdes": "C1"}]
    for net in ("VBUS", "VBUS_5V", "5V0", "VDD_3V3", "12V", "V3V3", "VSYS", "VUSB"):
        assert [(a["code"], a["net"]) for a in decouple_check(comps, {net: pins, "GND": pins}, {})] == [("DECOUPLE_FAR", net)], net
    for net in ("USB_DP", "USB_DM", "VBUS_DETECT", "VBUS_SENSE", "SDA", "ADC_IN"):
        assert decouple_check(comps, {net: pins, "GND": pins}, {}) == [], net  # 信号网电容跳过不误报


def test_keepout_good_outside_and_exempt():
    comps = [{"refdes": "R1", "x": 5, "y": 5}, {"refdes": "D1", "x": 15, "y": 15}]
    nets = [{"name": "SIG", "segments": [{"x1": 0, "y1": 0, "x2": 5, "y2": 5}]}]
    params = {**KEEP, "keepout_exempt": ["D1"]}  # D1 为光窗本体，豁免
    assert keepout_check(comps, nets, params) == []


def test_keepout_bad_component_and_crossing_trace():
    comps = [{"refdes": "R1", "x": 15, "y": 15}]
    nets = [{"name": "SIG", "segments": [{"start": [0, 15], "end": [30, 15]}]}]
    alerts = keepout_check(comps, nets, KEEP)
    assert [(a["code"], a["refdes"], a["net"]) for a in alerts] == [
        ("KEEPOUT_COMPONENT", "R1", None), ("KEEPOUT_TRACE", None, "SIG")]
    assert all(a["level"] == "error" for a in alerts)


def test_keepout_no_rect_no_alert():
    assert keepout_check([{"refdes": "R1", "x": 0, "y": 0}], [], {}) == []
