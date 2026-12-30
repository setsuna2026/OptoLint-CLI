""".patch.json 坐标/对象ID 与真板 .epcb2 原始记录映射核验（WO-B05 红灯单测）。
真板已入仓 samples/real_eprj3/ [REAL_ENGINE_SELF_BUILT]（WO-B07a），缺板才 skip。
.epcb2 本文件独立解析（不经 parser，避免同源自证）：COMPONENT 头 id + ATTR
Designator parentId 绑定 refdes，坐标 mil，毫米 = mil * 0.0254。"""
import json, os, subprocess, sys
from pathlib import Path
import pytest  # noqa
ROOT = Path(__file__).resolve().parents[1]
BOARDS = {"opto_tia_demo": os.environ.get("OPTO_BOARD"), "normal_ldo_demo": os.environ.get("NORMAL_BOARD")}

def board_dir(name):
    p = Path(BOARDS[name]) if BOARDS[name] else ROOT / "samples/real_eprj3" / name
    if not p.is_dir(): pytest.skip(f"真板不在仓内，跳过: {p}")
    return p

def raw_epcb2(board):  # 独立解析 -> {refdes: (object_id, x_mm, y_mm)}
    comps, designators = {}, {}
    for f in sorted(board.rglob("*.epcb2")):
        for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
            if "||" not in line: continue
            head_s, _, payload_s = line.partition("||")
            try: head, payload = json.loads(head_s), json.loads(payload_s.rstrip("|") or "{}")
            except json.JSONDecodeError: continue
            if head.get("type") == "COMPONENT": comps[head["id"]] = payload
            elif head.get("type") == "ATTR" and payload.get("key") == "Designator":
                designators[payload.get("parentId")] = payload.get("value")
    return {ref: (cid, comps[cid]["x"] * 0.0254, comps[cid]["y"] * 0.0254)
            for cid, ref in designators.items() if cid in comps and ref}

def patches(board, tmp_path):
    out = tmp_path / "board.patch.json"
    r = subprocess.run([sys.executable, str(ROOT / "cli/optolint.py"), "lint", str(board), "--patch", str(out)], capture_output=True, text=True)
    assert r.returncode < 3, f"lint 解析崩溃 EXIT={r.returncode}: {r.stderr[-500:]}"
    return json.loads(out.read_text(encoding="utf-8"))["patches"]

@pytest.mark.parametrize("name", sorted(BOARDS))
def test_patch_refdes_and_position_coords_map_to_epcb2(name, tmp_path):
    board = board_dir(name); raw = raw_epcb2(board); entries = patches(board, tmp_path)
    assert raw, "真板应有原始器件"
    if name == "opto_tia_demo": assert entries, "光电板应有 patch 条目"  # normal板WO-B12b后告警清零,patch可为空
    positioned = 0
    for e in entries:
        assert e["refdes"] in raw, f"patch refdes {e['refdes']} 不在 .epcb2 原始器件中"
        if isinstance(e.get("current"), dict) and "x_mm" in e["current"]:
            positioned += 1; _, x_mm, y_mm = raw[e["refdes"]]
            assert e["current"]["x_mm"] == pytest.approx(x_mm, abs=0.01)
            assert e["current"]["y_mm"] == pytest.approx(y_mm, abs=0.01)
    assert positioned >= 1 or not entries, "有 patch 时至少一条位置类应带可核坐标"

@pytest.mark.parametrize("name", sorted(BOARDS))
def test_patch_entries_carry_epcb2_object_id(name, tmp_path):
    board = board_dir(name); raw = raw_epcb2(board)
    for e in patches(board, tmp_path):
        oid = e.get("object_id") or e.get("id")
        assert oid == raw[e["refdes"]][0], f"{e['refdes']} 对象ID {oid!r} != .epcb2 {raw[e['refdes']][0]}"

@pytest.mark.parametrize("name", sorted(BOARDS))
def test_patch_entries_all_carry_current_coords(name, tmp_path):
    board = board_dir(name); raw = raw_epcb2(board)
    for e in patches(board, tmp_path):
        _, x_mm, y_mm = raw[e["refdes"]]
        assert isinstance(e.get("current"), dict), f"{e['refdes']}/{e['code']} current无坐标: {e.get('current')!r}"
        assert e["current"]["x_mm"] == pytest.approx(x_mm, abs=0.01)
        assert e["current"]["y_mm"] == pytest.approx(y_mm, abs=0.01)
