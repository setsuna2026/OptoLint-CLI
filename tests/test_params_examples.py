"""WO-B54 自建双板 params 示例契约:params.example.json 不自动加载(保基线),
--params 显式指定后 r_keepout/r_led_current 从 skipped 进入判定;示例值是假设/典型值,
见 samples/real_eprj3/PARAMS_EXAMPLE.md。WO-B56 修复 PD 误分组/电源网并组/阻值
未抽取后,opto LED 带假设典型参数(3.3V/Vf2.0/If20mA,R2=330Ω,I≈3.9mA)判 clean;
参数仍是假设典型,不得靠调 Vf/If 凑 clean。"""
import json
from pathlib import Path
from cli.project_load import load_project
from lint.params_guard import load_params
from lint.runner import run_normalized
ROOT = Path(__file__).resolve().parents[1]
BOARDS = ROOT / "samples/real_eprj3"
def _states(board, params=None):
    report = run_normalized(load_project(BOARDS / board, params))
    return {r["rule"]: r for r in report["rules"]}, report
def test_params_examples_unlock_keepout_and_led_gates(tmp_path):
    for board in ("opto_tia_demo", "normal_ldo_demo"):
        example = BOARDS / board / "params.example.json"
        checked = load_params(example)
        assert checked["ok"] and not checked["warnings"], checked
        assert checked["params"]["coord_unit"] == "mil"  # 真板原始坐标 mil,写 mm 放大39.37倍
        assert not (BOARDS / board / "params.json").exists()  # 示例不自动加载,基线不变
    base, _ = _states("opto_tia_demo")
    assert base["r_keepout"]["state"] == base["r_led_current"]["state"] == "skipped"
    opto, report = _states("opto_tia_demo", str(BOARDS / "opto_tia_demo/params.example.json"))
    assert opto["r_keepout"]["state"] == "triggered" and opto["r_keepout"]["findings"] == 7
    codes = [w["code"] for w in report["warnings"]]
    assert codes.count("KEEPOUT_TRACE") == 7 and "KEEPOUT_COMPONENT" not in codes  # D1已豁免
    assert opto["r_led_current"]["state"] == "clean" and "LED_PARAMS_MISSING" not in codes  # WO-B56
    normal, _ = _states("normal_ldo_demo", str(BOARDS / "normal_ldo_demo/params.example.json"))
    assert normal["r_keepout"]["state"] == "clean"  # 假设区无侵入
    assert normal["r_led_current"]["state"] == "skipped"  # 无LED,合理不适用
    assert normal["r_led_current"]["skipped"][0]["code"] == "LED_NO_GROUPS"
    # 灵敏度:把 normal 假设矩形移到 U1 上须触发,证明 clean 非空转
    moved = json.loads((BOARDS / "normal_ldo_demo/params.example.json").read_text())
    moved["keepout"] = {"x_min": 600, "y_min": -400, "x_max": 800, "y_max": -200}
    probe = tmp_path / "moved.json"; probe.write_text(json.dumps(moved))
    hit, hit_report = _states("normal_ldo_demo", str(probe))
    assert hit["r_keepout"]["state"] == "triggered"
    assert any(w["code"] == "KEEPOUT_COMPONENT" and w.get("refdes") == "U1"
               for w in hit_report["warnings"])
