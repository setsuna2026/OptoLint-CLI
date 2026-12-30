"""WO-B47:型号尺寸码不得被三位码路径误读为容值。

UMK105CG181JV-F 的 105 是 0402 尺寸段,真容值码 181=180pF(<1nF,RF 跳过);
修复前 cap_f=1e-6,给 RF 电容虚假去耦信用。
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rules._decouple_caps import cap_f  # noqa: E402
from rules.r_decouple import check_with_state as decouple  # noqa: E402


def test_size_code_not_capacitance():
    assert abs(cap_f({"model": "UMK105CG181JV-F"}) - 180e-12) < 1e-15
    assert cap_f({"model": "UMK105CG181JV-F"}) < 1e-9  # RF 量级,应被跳过
    # 同类尺寸段:GRM155(0402)/TMK212(0805),真容值码在后。
    assert abs(cap_f({"model": "GRM155R71C104KA88D"}) - 100e-9) < 1e-12
    assert abs(cap_f({"model": "TMK212BJ106KG-T"}) - 10e-6) < 1e-12
    # 四位尺寸段不参与:1608/0805/0603/0402 后的真容值码正常解析。
    assert abs(cap_f({"model": "C1608X7R1E104K080AC"}) - 100e-9) < 1e-12
    assert abs(cap_f({"model": "C0805C104K5RACTU"}) - 100e-9) < 1e-12
    assert abs(cap_f({"model": "C0603C104K5RACTU"}) - 100e-9) < 1e-12
    # 只有尺寸段、无容值码:不虚构容值。
    assert cap_f({"model": "UMK105CG"}) is None
    assert cap_f({"attrs": {"Footprint": "C0402"}}) is None


def test_true_codes_not_regressed():
    assert abs(cap_f({"model": "CL21A226MAQNNNE"}) - 22e-6) < 1e-12
    # 非开头位置的 105 是真容值码(GRM188 尺寸段后 105=1uF),不得误杀。
    assert abs(cap_f({"model": "GRM188R71H105KA12D"}) - 1e-6) < 1e-12
    assert abs(cap_f({"value": "100nF"}) - 1e-7) < 1e-12
    comp = {"refdes": "C1", "model": "UMK105CG181JV-F",
            "attrs": {"Device": "7cf31eb62fb61f0f", "Footprint": "2528ce62a9cc5483"}}
    assert abs(cap_f(comp) - 180e-12) < 1e-15


def test_rf_cap_skipped_not_credited():
    comps = [{"refdes": "U1", "x": 0, "y": 0, "model": "OPA380AIDR"},
             {"refdes": "C1", "x": 1, "y": 0, "model": "UMK105CG181JV-F"}]
    nets = [{"name": "VCC_3V3", "pins": [{"refdes": "U1", "pin": "7", "x": 0, "y": 0},
                                         {"refdes": "C1", "pin": "1", "x": 1, "y": 0}]}]
    alerts, skips = decouple(comps, nets)
    assert any(s["code"] == "DECOUPLE_RF_CAP_SKIPPED" for s in skips)
    assert alerts == []
