#!/usr/bin/env python3
"""外部真板基准管线(零再分发,第三方文件不入仓):板单scripts/external_boards.json(§6归档8板+盲测池2板 上游【缺口】),逐板核sha256(期望值现解析docs/真实样本清单.md§6表格49条)后跑inspect-schema与lint;
本地克隆优先,缺失才fetch到/tmp/ext_eprj3;单板失败顺延;skipped≠clean。"""
import argparse, hashlib, json, re, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
KEYS = ("id","name","category","repo","commit","subpath","local_clone","manifest_heading")
BOARDS = [tuple(b[k] for k in KEYS) for b in json.loads((Path(__file__).parent/"external_boards.json").read_text(encoding="utf-8"))["boards"]]
def parse_manifest(doc):
    out, cur = {}, None
    for line in Path(doc).read_text(encoding="utf-8").splitlines():
        if line.startswith("### "): cur = line[4:].strip(); out[cur] = []
        m = re.match(r"\| `([^`]+)` \| \d+ \| `([0-9a-f]{64})` \|", line)
        if m and cur: out[cur].append((m.group(1), m.group(2)))
    return {k: v for k, v in out.items() if v}
def sha256(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def cli_json(*args):
    p = subprocess.run([sys.executable, str(ROOT/"cli/optolint.py"), *args], capture_output=True, text=True, timeout=600)
    try: return p.returncode, json.loads(p.stdout)
    except ValueError: return p.returncode, {"parse_error": p.stdout[-500:], "stderr": p.stderr[-500:]}
def run_board(board, data_root, manifest, fetch_dir, allow_fetch):
    bid, name, cat, repo, commit, sub, clone_rel, heading = board
    clone, origin = Path(data_root)/clone_rel, "local_clone"
    if not (clone/sub).is_dir() and allow_fetch and repo:
        clone, origin = Path(fetch_dir)/bid, "fetched_to_tmp"
        if not clone.exists():
            subprocess.run(["git","clone","--quiet",repo,str(clone)], check=True, timeout=600)
            subprocess.run(["git","-C",str(clone),"checkout","--quiet",commit], check=True, timeout=120)
    rec = {"id":bid,"name":name,"category":cat,"result":"failed_board_skipped", "source":{"repo":repo,"commit":commit,"subpath":sub,"local_clone":clone_rel,"origin":origin, "fetchable":bool(repo),"provenance":"docs/真实样本清单.md §6引用归档" if heading else "本地盲测池,上游来源【缺口】未记录"}}
    try:
        expected = manifest.get(heading, []) if heading else []
        files = [{"path":r,"expected_sha256":e,"actual_sha256":sha256(clone/r) if (clone/r).is_file() else None, "match":(clone/r).is_file() and sha256(clone/r)==e} for r, e in expected]
        if not expected:
            files = [{"path":p.relative_to(clone).as_posix(),"expected_sha256":None,"actual_sha256":sha256(p),"match":None} for p in sorted((clone/sub).rglob("*")) if p.suffix in (".eprj3",".esch2",".epcb2")]
        rec["sha256"] = {"expected_files":len(expected),"files":files,"verified":sum(f["match"] is True for f in files), "mismatched":[f["path"] for f in files if f["match"] is False], "missing":[f["path"] for f in files if f["actual_sha256"] is None]}
        if not (clone/sub).is_dir(): rec["error"] = f"板目录不存在: {clone/sub}"; return rec
        icode, insp = cli_json("inspect-schema", str(clone/sub)); lcode, lint = cli_json("lint", str(clone/sub))
        types, rules = insp.get("record_types",{}), lint.get("rules",[])
        rec["inspect_schema"] = {"exit_code":icode,"records":insp.get("stats",{}).get("records"),"bad_lines":insp.get("stats",{}).get("bad_lines"), "component_records":types.get("COMPONENT",0),"nets_net_records":types.get("NET",0)}
        rec["lint"] = {"exit_code":lcode,"status":lint.get("conclusion",{}).get("status"),"score":lint.get("conclusion",{}).get("score"), "nets":types.get("NET",0),"alerts_detail":lint.get("warnings",[]), "components":next((p["value"] for p in lint.get("parameters",[]) if p.get("name")=="components"),None), "three_state":{s:sum(r.get("state")==s for r in rules) for s in ("triggered","skipped","clean")}, "rules":[{"rule":r.get("rule"),"state":r.get("state"),"findings":r.get("findings"),"skip_reasons":r.get("skip_reasons",[])} for r in rules]}
        rec["result"] = "ran" if "conclusion" in lint else "failed_board_skipped"
        if rec["result"] != "ran": rec["error"] = str(lint)[:500]
    except Exception as e: rec["error"] = f"{type(e).__name__}: {e}"
    return rec
def main(argv=None):
    ap = argparse.ArgumentParser(description="外部真板基准(零再分发,第三方文件不入仓)")
    ap.add_argument("--data-root", default="."); ap.add_argument("--manifest-doc", default=str(ROOT/"docs/真实样本清单.md"))
    ap.add_argument("--fetch-dir", default="/tmp/ext_eprj3"); ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--only", default=""); ap.add_argument("--out", required=True)
    a = ap.parse_args(argv); manifest = parse_manifest(a.manifest_doc)
    results = [run_board(b, a.data_root, manifest, a.fetch_dir, not a.no_fetch) for b in BOARDS if not a.only or b[0] in a.only.split(",")]
    ran = [r for r in results if r["result"]=="ran"]; S = lambda k: sum(r["sha256"][k] for r in results)
    out = {"generated_at":datetime.now(timezone.utc).isoformat(),"tool":"scripts/run_external_benchmark.py", "note":"第三方工程文件不入仓(零再分发);skipped≠clean;盲测池2板上游来源【缺口】未记录、仅现算sha256", "summary":{"boards_total":len(results),"boards_ran":len(ran),"boards_failed_skipped":len(results)-len(ran), "sha256_expected_files":S("expected_files"),"sha256_verified":S("verified"), "sha256_mismatched":sum(len(r["sha256"]["mismatched"]) for r in results), "opto_led_analog_boards_ran":[r["id"] for r in ran if r["category"] in ("LED/光电","显示/光电","模拟前端")], "gaps":["easyeda官方example许可【缺口】(清单§6)","盲测池2板上游来源/commit/许可【缺口】未记录", "期望sha256表格49条,另2条LICENSE在清单正文未入表故本管线未核"]},"boards":results}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(out["summary"], ensure_ascii=False)); return 0 if ran else 1
if __name__ == "__main__": sys.exit(main())
