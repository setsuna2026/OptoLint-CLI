"""WO-B53:decouple部分判定——已判距+未知子项发info,不整条skipped亦非全clean。"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from lint.runner import run_lint  # noqa: E402
from rules.r_decouple import check_with_state as decouple  # noqa: E402

CAP = "CC0603KRX7R9BB104"  # 100nF


def _board(extra_comps=(), cap_x=1):
    comps = [{"refdes": "U1", "x": 0, "y": 0, "model": "OPA380AIDR"},
             {"refdes": "C1", "x": cap_x, "y": 0, "model": CAP}, *extra_comps]
    nets = [{"name": "VCC_3V3", "pins": [
        {"refdes": c["refdes"], "pin": "1", "x": c["x"], "y": c["y"]} for c in comps]}]
    return comps, nets


def _state(comps, nets):
    rep = run_lint({"components": comps, "nets": nets, "params": {}})
    return next(r for r in rep["rules"] if r["rule"] == "r_decouple")


MODULE = ({"refdes": "U2", "x": 50, "y": 0, "model": "ESP32-C3-MINI-1-N4"},
          {"refdes": "C3", "x": 60, "y": 0, "model": CAP})  # WO-B109后:远距模组仍未知,阈内改判通过


def test_partial_module_unknown_surfaces_judged_pass():
    comps, nets = _board(MODULE)  # C1已判距通过,C3模组锚点未知(ESP32板同型)
    alerts, skips = decouple(comps, nets)
    assert [a["code"] for a in alerts] == ["DECOUPLE_PARTIAL_JUDGED"]
    assert alerts[0]["level"] == "info" and "已判距电容1个" in alerts[0]["message"]
    assert "C3" in alerts[0]["message"] and "非全clean" in alerts[0]["message"]
    assert any(s["code"] == "DECOUPLE_MODULE_ANCHOR_SKIPPED" for s in skips)
    assert _state(comps, nets)["state"] == "triggered"  # 非skipped掩盖,亦非clean


def test_partial_with_far_keeps_both():
    comps, nets = _board(MODULE, cap_x=-30)  # 已判距部分远距告警+未知子项并存
    codes = [a["code"] for a in decouple(comps, nets)[0]]
    assert "DECOUPLE_FAR" in codes and "DECOUPLE_PARTIAL_JUDGED" in codes


def test_partial_connector_ambiguous_unknown():
    extra = ({"refdes": "J1", "x": 20.5, "y": 0}, {"refdes": "C2", "x": 20, "y": 0, "model": CAP})
    alerts, skips = decouple(*_board(extra))
    assert [a["code"] for a in alerts] == ["DECOUPLE_PARTIAL_JUDGED"]
    assert "C2" in alerts[0]["message"]
    assert any(s["code"] == "DECOUPLE_ANCHOR_AMBIGUOUS" for s in skips)


def test_all_unknown_still_skipped_no_partial():
    comps = [{"refdes": "U2", "x": 50, "y": 0, "model": "ESP32-C3-MINI-1-N4"},
             {"refdes": "C3", "x": 60, "y": 0, "model": CAP}]
    nets = [{"name": "VCC_3V3", "pins": [
        {"refdes": c["refdes"], "pin": "1", "x": c["x"], "y": c["y"]} for c in comps]}]
    alerts, skips = decouple(comps, nets)
    assert alerts == [] and any(s["code"] == "DECOUPLE_NO_CAPS_JUDGED" for s in skips)
    assert _state(comps, nets)["state"] == "skipped"


def test_all_known_unchanged_clean():
    comps, nets = _board()
    assert decouple(comps, nets) == ([], [])
    assert _state(comps, nets)["state"] == "clean"


def test_non_u_only_exclusion_unchanged_skipped():
    # non-U/RF为启发式排除非真未知:保守口径不变,仍skipped不发partial(good样本同型)
    comps, nets = _board(({"refdes": "R1", "x": 2, "y": 2},))
    alerts, skips = decouple(comps, nets)
    assert alerts == [] and [s["code"] for s in skips] == ["DECOUPLE_NON_U_ANCHOR_SKIPPED"]
    assert _state(comps, nets)["state"] == "skipped"
