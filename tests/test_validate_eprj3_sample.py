"""validate_eprj3_sample: 空壳样本判FAIL、完整结构判PASS、manifest落盘。"""
import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/validate_eprj3_sample.py"


def run(sample, manifest):
    return subprocess.run([sys.executable, str(SCRIPT), str(sample), "--manifest", str(manifest)],
                          capture_output=True, text=True, timeout=30)


def record(kind, ticket, payload):
    head = {"type": kind, "ticket": ticket, "id": f"{ticket:016x}"}
    return json.dumps(head) + "||" + json.dumps(payload) + "|\n"


def doc(kind, count):
    # 每行约200B,40行同时满足≥5KB与records≥30
    return "".join(record(kind, i + 1, {"x": i, "y": i, "pad": "x" * 120}) for i in range(count))


def make_shell(root):
    root.mkdir(parents=True)
    (root / "shell.eprj3").write_text('{"format":"folder"}', encoding="utf-8")
    return root


def make_complete(root):
    make_shell(root)
    (root / "sch/page").mkdir(parents=True)
    (root / "pcb/board").mkdir(parents=True)
    (root / "sch/page/page1.esch2").write_text(doc("COMPONENT", 40), encoding="utf-8")
    pcb = doc("COMPONENT", 37) + "".join(record("TRACK", 100 + i, {"pad": "x" * 120}) for i in range(3))
    (root / "pcb/board/board1.epcb2").write_text(pcb, encoding="utf-8")
    return root


def test_shell_sample_fails(tmp_path):
    manifest = tmp_path / "REAL_SAMPLES_MANIFEST.json"
    proc = run(make_shell(tmp_path / "shell"), manifest)
    assert proc.returncode == 1 and proc.stderr == ""
    out = json.loads(manifest.read_text(encoding="utf-8"))
    assert out["ok"] is False and out["samples"][0]["verdict"] == "FAIL"
    assert any("esch2" in r for r in out["samples"][0]["reasons"])


def test_complete_sample_passes(tmp_path):
    manifest = tmp_path / "REAL_SAMPLES_MANIFEST.json"
    proc = run(make_complete(tmp_path / "full"), manifest)
    assert proc.returncode == 0 and proc.stderr == ""
    out = json.loads(proc.stdout)
    sample = out["samples"][0]
    assert out["ok"] is True and sample["verdict"] == "PASS" and sample["reasons"] == []
    assert sample["format"] == "folder" and sample["components"] > 0 and sample["tracks"] >= 3
    assert all(d["bytes"] >= 5 * 1024 and d["records"] >= 30 for d in sample["esch2"] + sample["epcb2"])
    assert json.loads(manifest.read_text(encoding="utf-8")) == out
