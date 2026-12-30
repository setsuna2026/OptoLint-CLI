"""run_external_benchmark: 清单解析、板单口径、sha核对与单板失败顺延(不联网、不入仓第三方文件)。"""
import hashlib, importlib.util, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("bench", ROOT / "scripts/run_external_benchmark.py")
bench = importlib.util.module_from_spec(spec); spec.loader.exec_module(bench)


def test_manifest_parses_49_rows_8_boards():
    man = bench.parse_manifest(ROOT / "docs/真实样本清单.md")
    assert len(man) == 8 and sum(len(v) for v in man.values()) == 49
    assert all(len(sha) == 64 for rows in man.values() for _, sha in rows)


def test_board_registry_10_with_opto_led_analog():
    assert len(bench.BOARDS) == 10
    cats = [b[2] for b in bench.BOARDS]
    assert sum(c in ("LED/光电", "显示/光电", "模拟前端") for c in cats) >= 3
    archived = [b for b in bench.BOARDS if b[7]]
    assert len(archived) == 8 and all(b[3] and b[4] for b in archived)
    blind = [b for b in bench.BOARDS if not b[7]]
    assert len(blind) == 2 and all(b[3] is None for b in blind)  # 上游【缺口】不编造


def test_missing_board_skipped_not_crash(tmp_path):
    board = ("x", "缺失板", "通用MCU", None, None, "sub", "data/none", None)
    rec = bench.run_board(board, tmp_path, {}, tmp_path / "fetch", False)
    assert rec["result"] == "failed_board_skipped" and "不存在" in rec["error"]
    assert rec["source"]["fetchable"] is False


def test_sha_mismatch_and_match(tmp_path):
    clone = tmp_path / "data/clone"; (clone / "board").mkdir(parents=True)
    f = clone / "board/a.eprj3"; f.write_text('{"format":"folder"}', encoding="utf-8")
    good = hashlib.sha256(f.read_bytes()).hexdigest()
    board = ("y", "合成板", "通用MCU", None, None, "board", "data/clone", "小节")
    man = {"小节": [("board/a.eprj3", good), ("board/b.eprj3", "0" * 64)]}
    rec = bench.run_board(board, tmp_path, man, tmp_path / "fetch", False)
    assert rec["sha256"]["verified"] == 1 and rec["sha256"]["missing"] == ["board/b.eprj3"]
    assert rec["sha256"]["mismatched"] == ["board/b.eprj3"]
    assert "three_state" in rec["lint"] and set(rec["lint"]["three_state"]) == {"triggered", "skipped", "clean"}


def test_boards_json_no_third_party_files():
    data = json.loads((ROOT / "scripts/external_boards.json").read_text(encoding="utf-8"))
    assert len(data["boards"]) == 10
    assert not list((ROOT / "scripts").glob("*.eprj3"))
