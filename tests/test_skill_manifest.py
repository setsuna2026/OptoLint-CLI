"""校验skill/manifest.json合法字段齐,SKILL.md声明与manifest一致,示例可跑。"""
import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "skill" / "manifest.json"
SKILL = ROOT / "skill" / "SKILL.md"

def load():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))

def test_manifest_fields():
    m = load()
    for k in ("name", "version", "description", "hosts", "entrypoint",
              "commands", "schemas", "examples"):
        assert m.get(k), f"缺字段{k}"
    assert (ROOT / m["entrypoint"]).is_file()
    for p in m["schemas"].values():
        assert (ROOT / p).is_file(), p
    names = [c["name"] for c in m["commands"]]
    assert names == ["calc", "lint"]
    for c in m["commands"]:
        assert c["invoke"] and c["output"] and c["exit_codes"]

def test_skill_md_matches():
    text = SKILL.read_text(encoding="utf-8")
    assert text.startswith("---\n")
    front = text.split("---", 2)[1]
    assert f"name: {load()['name']}" in front
    assert "description:" in front
    for word in ("calc", "lint", "INVALID_INPUT", "manifest.json",
                 "--params", "--svg", "--patch", "canonical", "毫米",
                 "docs/INTERFACE.md"):
        assert word in text, word
    lint = [c for c in load()["commands"] if c["name"] == "lint"][0]
    for opt in ("--params", "--svg", "--patch"):
        assert opt in lint["invoke"], opt
    assert "canonical" in lint["description"]
    assert load()["schemas"]["interface"] == "docs/INTERFACE.md"

def test_examples_run():
    for ex in load()["examples"]:
        args = [sys.executable, str(ROOT / "cli" / "optolint.py"), ex["command"]]
        stdin = None
        if ex["command"] == "lint":
            args.append(ex["input"])
        else:
            stdin = json.dumps(ex["input"])
        r = subprocess.run(args, input=stdin, capture_output=True, text=True, cwd=ROOT)
        assert r.returncode == ex["expect_exit"], (ex, r.stdout, r.stderr)
        payload = json.loads(r.stdout)
        if ex["command"] == "calc":
            assert payload["ok"] is True and payload["result"], payload
        else:
            assert payload["conclusion"]["status"] == "warn", payload  # WO-L13门控后synth_tia仅保护环warning
            assert payload["warnings"], payload
