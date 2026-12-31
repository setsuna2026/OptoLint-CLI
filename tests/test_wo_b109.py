"""WO-B109:未判电容逐颗核后通用抽取——阈内模组/连接器电容判距通过、
DeviceTags明示IC类别的非U位号作锚点、词尾容值码解析;远距归属不确定仍未知。"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from rules.r_decouple import check_with_state as decouple  # noqa: E402
from rules._decouple_caps import cap_f  # noqa: E402

CAP = "CC0603KRX7R9BB104"  # 100nF,词尾容值码


def _board(comps):
    nets = [{"name": "VCC_3V3", "pins": [
        {"refdes": c["refdes"], "pin": "1", "x": c["x"], "y": c["y"]} for c in comps]}]
    return comps, nets


def test_word_final_cap_code_parsed():
    assert abs(cap_f({"model": CAP}) - 100e-9) < 1e-12
    assert cap_f({"model": "UMK105CG"}) is None  # 尺寸码不当容值(B47不变)
    assert cap_f({"attrs": {"Footprint": "C0402"}}) is None


def test_cap_near_module_power_pin_judged_pass():
    comps, nets = _board([{"refdes": "U1", "x": 0, "y": 0, "model": "ESP32-C3-MINI-1-N4"},
                          {"refdes": "C1", "x": 3, "y": 0, "model": CAP}])
    alerts, skips = decouple(comps, nets)
    assert alerts == [] and not any(s["code"] == "DECOUPLE_MODULE_ANCHOR_SKIPPED" for s in skips)


def test_cap_far_from_module_pin_still_unknown():
    comps, nets = _board([{"refdes": "U1", "x": 0, "y": 0, "model": "ESP32-C3-MINI-1-N4"},
                          {"refdes": "C1", "x": 9, "y": 0, "model": CAP}])
    alerts, skips = decouple(comps, nets)
    assert alerts == [] and any(s["code"] == "DECOUPLE_MODULE_ANCHOR_SKIPPED" for s in skips)


def test_cap_within_ic_limit_connector_closer_still_judged():
    comps, nets = _board([{"refdes": "U1", "x": 0, "y": 0, "model": "OPA380AIDR"},
                          {"refdes": "J1", "x": 3.5, "y": 0},
                          {"refdes": "C1", "x": 4, "y": 0, "model": CAP}])
    alerts, skips = decouple(comps, nets)
    assert alerts == [] and not any(s["code"] == "DECOUPLE_ANCHOR_AMBIGUOUS" for s in skips)


def test_non_u_ic_by_device_tags_is_anchor():
    bq = {"refdes": "BQ", "x": 0, "y": 0, "model": "BQ25185DLHR",
          "attrs": {"DeviceTags": "Power Management (PMIC); Battery Management"}}
    comps, nets = _board([bq, {"refdes": "C1", "x": 2, "y": 0, "model": "CL10A105KB8NNNC"}])
    alerts, skips = decouple(comps, nets)
    assert alerts == []  # 不再DECOUPLE_NO_POWER_PIN
    assert not any("BQ" in s["reason"] for s in skips if s["code"] == "DECOUPLE_NON_U_ANCHOR_SKIPPED")


def test_non_u_without_ic_tags_not_anchor():
    comps, nets = _board([{"refdes": "BQ", "x": 0, "y": 0, "model": "BQ25185DLHR"},
                          {"refdes": "C1", "x": 2, "y": 0, "model": CAP}])
    alerts, _ = decouple(comps, nets)
    assert [a["code"] for a in alerts] == ["DECOUPLE_NO_POWER_PIN"]  # 无标签不猜


def test_non_u_connector_tags_not_anchor():
    hdr = {"refdes": "HDR", "x": 0, "y": 0, "model": "HDR-4P",
           "attrs": {"DeviceTags": "Connectors; Pin Headers"}}
    comps, nets = _board([hdr, {"refdes": "C1", "x": 2, "y": 0, "model": CAP}])
    alerts, _ = decouple(comps, nets)
    assert [a["code"] for a in alerts] == ["DECOUPLE_NO_POWER_PIN"]
