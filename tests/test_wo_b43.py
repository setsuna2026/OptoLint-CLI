"""WO-B43:cap_f 不得把 attrs 里 uuid 尾部 0f/数字+f 误读为容值。

根因(WO-B41):part_text 拼入 Device/Footprint 等十六进制 uuid,
容值正则命中 uuid 尾部 0f → 0.0F,easyeda 三电容被判 RF 跳过。
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rules._decouple_caps import cap_f  # noqa: E402
from rules.r_decouple import check_with_state as decouple  # noqa: E402


def test_uuid_tail_not_capacitance():
    # easyeda 实测 uuid:尾部 0f 曾误读 0.0F,尾部数字+f 曾误读 12F。
    assert cap_f({"attrs": {"Device": "7cf31eb62fb61f0f"}}) is None
    assert cap_f({"attrs": {"Device": "aabbccddeeff12f"}}) is None
    assert cap_f({"attrs": {"Footprint": "2528ce62a9cc5483"}}) is None
    # 连字符标准 uuid:段尾 0f 同样不参与。
    assert cap_f({"attrs": {"Unique ID": "7cf31eb6-2fb6-41f0-8f0f-1234567890ab"}}) is None
    # 短字母数字 ID 尾部数字+f:容值数字锚定前置非字母数字。
    assert cap_f({"attrs": {"Channel ID": "gge123f"}}) is None


def test_easyeda_cap_not_zero_farad():
    # easyeda C1-C3 实况:型号 + uuid attrs,修复前 cap_f=0.0 被判 RF 跳过。
    comp = {"refdes": "C1", "model": "UMK105CG181JV-F",
            "attrs": {"Device": "7cf31eb62fb61f0f", "Footprint": "2528ce62a9cc5483"}}
    assert cap_f(comp) != 0.0


def test_true_values_still_parse():
    assert abs(cap_f({"value": "100nF"}) - 1e-7) < 1e-12
    assert abs(cap_f({"value": "10uF"}) - 1e-5) < 1e-12
    assert abs(cap_f({"value": "10pF"}) - 1e-11) < 1e-15
    assert abs(cap_f({"value": "0.1uF"}) - 1e-7) < 1e-12
    assert abs(cap_f({"attrs": {"Description": "Capacitance:100nF 50V"}}) - 1e-7) < 1e-12
    # uuid 与真容值共存:真容值胜出,不被 uuid 尾部抢先命中。
    comp = {"attrs": {"Device": "7cf31eb62fb61f0f", "Value": "100nF"}}
    assert abs(cap_f(comp) - 1e-7) < 1e-12
    # 型号三位码路径不受影响(226=22uF)。
    assert abs(cap_f({"model": "CL21A226MAQNNNE"}) - 22e-6) < 1e-12


def test_decouple_cap_with_uuid_attrs_not_rf_skipped():
    comps = [{"refdes": "U1", "x": 0, "y": 0, "model": "OPA380AIDR"},
             {"refdes": "C1", "x": 1, "y": 0, "value": "100nF",
              "attrs": {"Device": "7cf31eb62fb61f0f"}}]
    nets = [{"name": "VCC_3V3", "pins": [{"refdes": "U1", "pin": "7", "x": 0, "y": 0},
                                         {"refdes": "C1", "pin": "1", "x": 1, "y": 0}]}]
    alerts, skips = decouple(comps, nets)
    assert alerts == []
    assert not any(s["code"] == "DECOUPLE_RF_CAP_SKIPPED" for s in skips)
