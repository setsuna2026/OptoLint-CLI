#!/usr/bin/env python3
"""多模型兼容矩阵:同一组3个签核调用prompt逐家跑,记录Schema通过/参数漂移/耗时,输出Markdown。配置JSON:{"vendors":[{"name","base_url","model","key_env"}]}(或顶层数组);key只从环境变量读,永不落盘/打印。无key或--dry-run:该家记dry-run空行不报错、不计入兼容结论。用法:model_matrix.py [--config f] [--out f] [--dry-run] [--list-vendors只列配置不调用]"""
import argparse, json, math, os, sys, time, urllib.request
from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from llm.json_guard import extract_json  # noqa: E402
_H = "你是OptoLint工具调用器,只输出一个JSON对象,不要围栏和解释。"
def _case(cid, prompt, expect, in_params=True):
    return {"id": cid, "prompt": _H + prompt, "expect": expect, "in_params": in_params, "required": ["tool", "section", "params"] if in_params else ["tool", "path", "expect_status"]}
CASES = [_case("calc_tia", 'PD结电容20pF、运放GBW 10MHz、反馈电阻100kΩ,调calc的tia段,格式{"tool":"calc","section":"tia","params":{...}},参数SI单位(cin_f/gbw_hz/rf_ohm)。', {"cin_f": 2e-11, "gbw_hz": 1e7, "rf_ohm": 100000}),
    _case("calc_link", '发射5mW、距离500m、耦合损耗6dB、衰减0.5dB/km、PD响应度0.45A/W,调calc的link段,格式{"tool":"calc","section":"link","params":{...}},参数(tx_power_mw/distance_km/coupling_loss_db/transmission_loss_db_per_km/responsivity_a_per_w)。', {"tx_power_mw": 5, "distance_km": 0.5, "coupling_loss_db": 6, "transmission_loss_db_per_km": 0.5, "responsivity_a_per_w": 0.45}),
    _case("lint_project", '对samples/bad工程做签核,该工程已知含多处故障,格式{"tool":"lint","path":"samples/bad","expect_status":"pass|warn|fail"}。', {"tool": "lint", "path": "samples/bad", "expect_status": "fail"}, in_params=False)]
def load_vendors(path):
    data = json.loads(Path(path).read_text(encoding="utf-8")); vendors = data["vendors"] if isinstance(data, dict) else data
    if not isinstance(vendors, list) or not all(isinstance(v, dict) for v in vendors): raise ValueError('配置须为厂商数组或{"vendors":[...]}')
    return vendors
def _same(a, b):  # 数值相对容差1e-6(bool不算数值),其余精确相等
    return (a is b) if isinstance(a, bool) or isinstance(b, bool) else (math.isclose(a, b, rel_tol=1e-6, abs_tol=0.0) if isinstance(a, (int, float)) and isinstance(b, (int, float)) else a == b)
def evaluate(case, text):
    got = extract_json(text or "", required=case["required"])
    if not got["ok"]: return {"schema_ok": False, "drift": ["<no-json>"], "error": got["error"]["code"]}
    data = got["data"]; target = data.get("params") if case["in_params"] else data
    if case["in_params"] and not isinstance(target, dict): return {"schema_ok": False, "drift": ["<params-not-object>"], "error": "params_not_object"}
    drift = [k for k, v in case["expect"].items() if not _same(target.get(k), v)] + ([f"+{k}" for k in target if k not in case["expect"]] if case["in_params"] else [])
    ok = data.get("tool") == ("calc" if case["in_params"] else "lint"); return {"schema_ok": ok, "drift": drift, "error": None if ok else "wrong_tool"}
def http_transport(vendor, case, key, timeout=30):  # OpenAI兼容chat/completions
    req = urllib.request.Request(vendor["base_url"].rstrip("/") + "/chat/completions", headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"}, data=json.dumps({"model": vendor["model"], "temperature": 0, "messages": [{"role": "user", "content": case["prompt"]}]}).encode())
    with urllib.request.urlopen(req, timeout=timeout) as resp: return json.loads(resp.read())["choices"][0]["message"]["content"]
def run_matrix(vendors, dry_run=False, transport=None, timeout=30):
    transport = transport or http_transport; rows = []
    for v in vendors:
        key = os.environ.get(v.get("key_env", ""), ""); row = {"name": v.get("name", "?"), "model": v.get("model", "?"), "mode": "dry-run" if dry_run or not key else "live", "cells": {}}
        for case in CASES:
            if row["mode"] == "dry-run": row["cells"][case["id"]] = {"schema_ok": None, "drift": [], "seconds": None, "error": "no_key"}; continue
            start = time.perf_counter()
            try: cell = evaluate(case, transport(v, case, key, timeout))
            except Exception as exc: cell = {"schema_ok": False, "drift": ["<call-failed>"], "error": type(exc).__name__}  # 单家失败不拖垮整表,错误只记类型不记key
            cell["seconds"] = round(time.perf_counter() - start, 3); row["cells"][case["id"]] = cell
        rows.append(row)
    return rows
def _cell(c):
    return "—" if c["schema_ok"] is None else ("✅" if c["schema_ok"] and not c["drift"] else "❌") + f" 漂移{len(c['drift'])} {c['seconds']}s" + (f" {c['error']}" if c["error"] else "")
def render_markdown(rows):
    lines = ["# OptoLint 多模型兼容矩阵", "", "| 厂商 | 模型 | 模式 | " + " | ".join(c["id"] for c in CASES) + " | 通过 |", "|---|---|---|" + "---|" * (len(CASES) + 1)]
    for r in rows:
        cells = [r["cells"][c["id"]] for c in CASES]
        lines.append(f"| {r['name']} | {r['model']} | {r['mode']} | " + " | ".join(_cell(c) for c in cells) + f" | {sum(1 for c in cells if c['schema_ok'] and not c['drift'])}/{len(CASES) if r['mode'] == 'live' else '—'} |")
    if not rows: lines.append("| （未配置厂商） | — | dry-run | " + "— | " * (len(CASES) + 1))
    live = sum(1 for r in rows if r["mode"] == "live"); lines += ["", f"实测厂商 {live}/{len(rows)};dry-run(无key)不计入兼容结论,禁止虚报。"]
    return "\n".join(lines) + "\n"
def list_vendors(vendors):  # 只列配置不调用:key只报环境变量名与有无,永不打印值
    return "\n".join([f"已配置厂商 {len(vendors)} 家(仅列配置,未发任何请求):"] + [f"- {v.get('name', '?')} | model={v.get('model', '?')} | base_url={v.get('base_url', '?')} | key_env={v.get('key_env', '?')}({'已设置' if os.environ.get(v.get('key_env', '')) else '未设置'})" for v in vendors]) + "\n"
def main(argv=None):
    p = argparse.ArgumentParser(prog="model_matrix", description="多模型兼容矩阵(dry-run无key不报错)"); p.add_argument("--config", help="厂商配置JSON,省略则输出空矩阵")
    p.add_argument("--out", help="Markdown输出文件,省略则打印stdout"); p.add_argument("--dry-run", action="store_true", help="强制全部dry-run,不发请求")
    p.add_argument("--timeout", type=float, default=30, help="单次调用超时秒"); p.add_argument("--list-vendors", action="store_true", help="只列配置不调用任何厂商"); a = p.parse_args(argv)
    try: vendors = load_vendors(a.config) if a.config else []
    except (OSError, ValueError) as exc: print(f"配置错误: {exc}", file=sys.stderr); return 2
    text = list_vendors(vendors) if a.list_vendors else render_markdown(run_matrix(vendors, dry_run=a.dry_run, timeout=a.timeout))
    Path(a.out).write_text(text, encoding="utf-8") if a.out else print(text, end=""); return 0
if __name__ == "__main__": sys.exit(main())
