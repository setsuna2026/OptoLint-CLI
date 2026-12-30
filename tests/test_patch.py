""".patch.json 修正建议测试——字段齐全、当前值实读、只读不改原工程。"""
import copy, json, sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "report"))
from patch import build_patch, write_patch  # noqa: E402

COMPS = [{"refdes": "R2", "x": 10, "y": 20, "attrs": {"value": "5Ω", "power": "0.25W"}},
         {"refdes": "C1", "x_mm": 30, "y_mm": 40}, {"refdes": "U1", "x": 50, "y": 20}]
WARNS = [{"level": "error", "code": "LED_CURRENT_OVER", "refdes": "R2", "net": "LED_A",
          "message": "串电流 0.98A 超额定 0.02A"},
         {"level": "warning", "code": "DECOUPLE_FAR", "refdes": "C1", "message": "距电源脚 12mm"},
         {"level": "error", "code": "SOME_NEW_CODE", "refdes": "U1", "message": "未知告警"},
         {"level": "info", "code": "CS_PARAMS_MISSING", "refdes": None, "message": "缺参数"}]


def test_patch_entries_complete_and_current_read_from_components():
    data = build_patch(WARNS, COMPS, project="demo")
    assert data["format"] == "optolint.patch/1" and data["readonly"] is True
    assert len(data["patches"]) == 4  # 未知 code 也不丢
    for p in data["patches"]:
        assert {"refdes", "field", "current", "suggested", "reason", "code", "level"} <= set(p)
        assert p["suggested"] and p["reason"]
    r2, c1, u1, miss = data["patches"]
    assert r2["current"] == "5Ω" and r2["net"] == "LED_A" and "限流" in r2["field"]
    assert c1["current"] == {"x_mm": 30, "y_mm": 40}
    assert u1["field"] == "待人工确认" and miss["current"] is None  # 读不到标 null 不编造


def test_warning_carried_values_win_and_duplicates_deduped():
    warns = [dict(WARNS[0], current="5Ω", suggested="330Ω", field="阻值"), WARNS[0], WARNS[0]]
    patches = build_patch(warns, COMPS)["patches"]
    assert len(patches) == 1  # 同位号同code同消息视为同一条告警，只保留先到的带建议值版
    assert patches[0]["suggested"] == "330Ω" and patches[0]["field"] == "阻值"


def test_readonly_inputs_unchanged_and_only_patch_file_written(tmp_path):
    warns, comps = copy.deepcopy(WARNS), copy.deepcopy(COMPS)
    project_file = tmp_path / "board.eprj3"
    project_file.write_text("ORIGINAL", encoding="utf-8")
    out = write_patch(warns, comps, tmp_path / "board.patch.json", project="board")
    assert (warns, comps) == (WARNS, COMPS)  # 入参未被修改
    assert project_file.read_text(encoding="utf-8") == "ORIGINAL"  # 原工程未动
    data = json.loads(out.read_text(encoding="utf-8"))
    assert len(data["patches"]) == 4 and data["project"] == "board"
    with pytest.raises(ValueError):
        write_patch(warns, comps, tmp_path / "board.json")  # 非 .patch.json 拒绝写
    assert not (tmp_path / "board.json").exists()


def test_empty_and_dict_components():
    assert build_patch([], [])["patches"] == []
    data = build_patch(WARNS[:1], {"R2": COMPS[0]})
    assert data["patches"][0]["current"] == "5Ω"


def test_hv_spacing_advice_requires_safety_review():
    from rules.r_hv_clearance import check
    comps = [{"refdes": "U1", "model": "PC817", "x": 0, "y": 0},
             {"refdes": "R1", "side": "lv", "x": 3, "y": 0}]
    patch = build_patch(check(comps, [], {"min_clearance_mm": 5.0}), comps)["patches"][0]
    assert "近似" in patch["reason"] and "非爬电" in patch["reason"]
    assert "间距要求" in patch["suggested"] and "按适用安规复核" in patch["suggested"]
    assert "爬电要求" not in patch["suggested"]


def test_object_id_and_coords_fallback_for_non_position_patch():
    comps = [{"refdes": "U1", "id": "abc123", "x": 24.13, "y": -10.16}]
    warns = [{"level": "warning", "code": "NO_GUARD_RING", "refdes": "U1", "message": "无保护环"}]
    entry = build_patch(warns, comps)["patches"][0]
    assert entry["object_id"] == "abc123"
    assert entry["current"] == {"x_mm": 24.13, "y_mm": -10.16} == entry["position"]
