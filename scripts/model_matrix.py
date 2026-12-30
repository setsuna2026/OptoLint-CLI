#!/usr/bin/env python3
"""三题冻结集多模型评测；key 仅从显式配置的环境变量读取。

仅 429 和超时按请求重试，使用有上限的指数退避与 jitter。
无 key、配置不完整或 --dry-run 均记 NOT_TESTED，不计入申报数。
"""
import argparse
import hashlib
import json
import math
import os
import random
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from llm.json_guard import extract_json  # noqa: E402

_H = "你是OptoLint工具调用器,只输出一个JSON对象,不要围栏和解释。"


def _case(cid, prompt, expect, in_params=True):
    return {
        "id": cid, "prompt": _H + prompt, "expect": expect,
        "in_params": in_params,
        "required": ["tool", "section", "params"] if in_params else ["tool", "path", "expect_status"],
    }


CASES = [
    _case("calc_tia", 'PD结电容20pF、运放GBW 10MHz、反馈电阻100kΩ,调calc的tia段,格式{"tool":"calc","section":"tia","params":{...}},参数SI单位(cin_f/gbw_hz/rf_ohm)。', {"cin_f": 2e-11, "gbw_hz": 1e7, "rf_ohm": 100000}),
    _case("calc_link", '发射5mW、距离500m、耦合损耗6dB、衰减0.5dB/km、PD响应度0.45A/W,调calc的link段,格式{"tool":"calc","section":"link","params":{...}},参数(tx_power_mw/distance_km/coupling_loss_db/transmission_loss_db_per_km/responsivity_a_per_w)。', {"tx_power_mw": 5, "distance_km": 0.5, "coupling_loss_db": 6, "transmission_loss_db_per_km": 0.5, "responsivity_a_per_w": 0.45}),
    _case("lint_project", '对samples/bad工程做签核,该工程已知含多处故障,格式{"tool":"lint","path":"samples/bad","expect_status":"pass|warn|fail"}。', {"tool": "lint", "path": "samples/bad", "expect_status": "fail"}, in_params=False),
]
# 基线为上述原始三题的完整定义（含 prompt、期望值、顺序及 schema 字段）。
# UTF-8 JSON：ensure_ascii=False, sort_keys=True, separators=(",", ":")。
# 不可在运行时用当前题目生成期望值，否则无法发现冻结集被篡改。
FROZEN_SHA256 = "43a25ce046b325e03a2448c3170124fdf736796a39a011a1005b28a7c09f0c0e"
STATUSES = ("PASS", "FAIL", "429_SKIP", "NOT_TESTED")


class FrozenSetError(ValueError):
    """冻结集或结果的 SHA256 与锁定基线不匹配。"""


def frozen_sha256():
    payload = json.dumps(CASES, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def verify_frozen_cases():
    actual = frozen_sha256()
    if actual != FROZEN_SHA256:
        raise FrozenSetError(
            f"FROZEN_SET_MISMATCH: 冻结集 SHA256 校验失败; expected={FROZEN_SHA256}; actual={actual}"
        )
    return actual


def load_vendors(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    vendors = data.get("vendors") if isinstance(data, dict) else data
    if not isinstance(vendors, list) or not all(isinstance(v, dict) for v in vendors):
        raise ValueError('配置须为厂商数组或{"vendors":[...]}')
    return vendors


def _same(a, b):
    # 数值相对容差 1e-6（bool 不算数值），其余精确相等。
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(a, b, rel_tol=1e-6, abs_tol=0.0)
    return a == b


def evaluate(case, text):
    got = extract_json(text or "", required=case["required"])
    if not got["ok"]:
        return {"schema_ok": False, "drift": ["<no-json>"], "error": got["error"]["code"]}
    data = got["data"]
    target = data.get("params") if case["in_params"] else data
    if case["in_params"] and not isinstance(target, dict):
        return {"schema_ok": False, "drift": ["<params-not-object>"], "error": "params_not_object"}
    drift = [k for k, v in case["expect"].items() if not _same(target.get(k), v)]
    if case["in_params"]:
        drift += [f"+{k}" for k in target if k not in case["expect"]]
    error = None
    if data.get("tool") != ("calc" if case["in_params"] else "lint"):
        error = "wrong_tool"
    elif case["in_params"] and data.get("section") != case["id"].removeprefix("calc_"):
        error = "wrong_section"
    return {"schema_ok": error is None, "drift": drift, "error": error}


def http_transport(vendor, case, key, timeout=30):
    """OpenAI 兼容 chat/completions；不使用任何默认 key。"""
    req = urllib.request.Request(
        vendor["base_url"].rstrip("/") + "/chat/completions",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        data=json.dumps({
            "model": vendor["model"], "temperature": 0,
            "messages": [{"role": "user", "content": case["prompt"]}],
        }).encode(),
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())["choices"][0]["message"]["content"]


def _is_timeout(exc):
    # urllib 可能将 socket.timeout / TimeoutError 包装进 URLError.reason。
    return isinstance(exc, TimeoutError) or (
        isinstance(exc, urllib.error.URLError)
        and (isinstance(exc.reason, TimeoutError) or str(exc.reason).lower() in ("timed out", "timeout"))
    )


def _request_case(vendor, case, key, transport, timeout, max_retries, backoff_base, backoff_cap):
    start = time.perf_counter()
    window = min(backoff_base, backoff_cap)
    for attempt in range(1, max_retries + 2):
        try:
            cell = evaluate(case, transport(vendor, case, key, timeout))
            cell["status"] = "PASS" if cell["schema_ok"] and not cell["drift"] else "FAIL"
        except Exception as exc:
            is_429 = isinstance(exc, urllib.error.HTTPError) and exc.code == 429
            is_timeout = _is_timeout(exc)
            if (is_429 or is_timeout) and attempt <= max_retries:
                # Equal jitter：指数窗口的后半段随机取值，最终等待始终不超过 cap。
                time.sleep(random.uniform(window / 2, window))
                window = min(backoff_cap, window * 2)
                continue
            # 不记录异常文本（可能含 key、响应正文或请求头）。
            error = (f"HTTP_{exc.code}" if isinstance(exc, urllib.error.HTTPError)
                     else "TimeoutError" if is_timeout else type(exc).__name__)
            cell = {
                "schema_ok": False, "drift": ["<call-failed>"], "error": error,
                "status": "429_SKIP" if is_429 else "FAIL",
            }
        cell["attempts"] = attempt
        cell["seconds"] = round(time.perf_counter() - start, 3)
        return cell


def _vendor_status(cells):
    statuses = [cells[c["id"]]["status"] for c in CASES]
    # 已观察到的真实失败优先于限流跳过，避免 429 掩盖参数或 schema 错误。
    if "FAIL" in statuses:
        return "FAIL"
    if "429_SKIP" in statuses:
        return "429_SKIP"
    return "PASS" if all(s == "PASS" for s in statuses) else "NOT_TESTED"


def _not_tested_reason(vendor, dry_run):
    if dry_run:
        return "dry_run: --dry-run 禁止发送请求"
    missing = [field for field in ("base_url", "model", "key_env")
               if not isinstance(vendor.get(field), str) or not vendor[field].strip()]
    if missing:
        return "missing_config: 未配置 " + ", ".join(missing)
    if not os.environ.get(vendor["key_env"], "").strip():
        return f"no_key: 环境变量 {vendor['key_env']} 未设置或为空"
    return None


def run_matrix(vendors, dry_run=False, transport=None, timeout=30, max_retries=3,
               backoff_base=1.0, backoff_cap=30.0):
    digest = verify_frozen_cases()  # 无论有无 key，必须先校验，失败时绝不请求。
    if isinstance(max_retries, bool) or not isinstance(max_retries, int) or max_retries < 0:
        raise ValueError("max_retries 须为非负整数（首次请求之外的重试次数）")
    for name, value in (("timeout", timeout), ("backoff_base", backoff_base), ("backoff_cap", backoff_cap)):
        if not math.isfinite(value) or value <= 0:
            raise ValueError(f"{name} 须为有限正数")
    transport = transport or http_transport
    rows = []
    for vendor in vendors:
        reason = _not_tested_reason(vendor, dry_run)
        row = {
            "name": vendor.get("name", "?"), "model": vendor.get("model", "?"),
            "mode": "dry-run" if dry_run else "not-tested" if reason else "live",
            "frozen_sha256": digest, "reason": reason, "cells": {},
        }
        for case in CASES:
            if reason:
                cell = {
                    "status": "NOT_TESTED", "schema_ok": None, "drift": [],
                    "seconds": None, "attempts": 0, "error": reason,
                }
            else:
                cell = _request_case(
                    vendor, case, os.environ[vendor["key_env"]], transport,
                    timeout, max_retries, backoff_base, backoff_cap,
                )
            row["cells"][case["id"]] = cell
        row["status"] = _vendor_status(row["cells"])
        if not reason:
            row["reason"] = "; ".join(
                f"{cid}:{cell['error'] or 'parameter_drift'}"
                for cid, cell in row["cells"].items() if cell["status"] != "PASS"
            ) or "3/3 冻结题通过"
        rows.append(row)
    return rows


def _cell(cell):
    if cell["status"] == "NOT_TESTED":
        return "NOT_TESTED"
    mark = "✅" if cell["status"] == "PASS" else "❌"
    return (f"{mark} {cell['status']} 漂移{len(cell['drift'])} {cell['seconds']}s"
            f" 尝试{cell['attempts']}" + (f" {cell['error']}" if cell["error"] else ""))


def render_markdown(rows):
    digest = verify_frozen_cases()
    for row in rows:
        if row.get("frozen_sha256") != digest:
            raise FrozenSetError(
                f"FROZEN_SET_MISMATCH: 结果 SHA256 校验失败; expected={digest}; actual={row.get('frozen_sha256')}"
            )
    lines = [
        "# OptoLint 多模型兼容矩阵", "",
        f"冻结集 SHA256: `{digest}`（校验通过）", "",
        "| 厂商 | 模型 | 模式 | 状态 | " + " | ".join(c["id"] for c in CASES) + " | 通过 | 原因 |",
        "|---|---|---|---|" + "---|" * (len(CASES) + 2),
    ]
    counts = dict.fromkeys(STATUSES, 0)
    for row in rows:
        status = _vendor_status(row["cells"])
        counts[status] += 1
        cells = [row["cells"][c["id"]] for c in CASES]
        passed = sum(c["status"] == "PASS" for c in cells)
        lines.append(
            f"| {row['name']} | {row['model']} | {row['mode']} | {status} | "
            + " | ".join(_cell(c) for c in cells)
            + f" | {passed}/{len(CASES)} | {row['reason']} |"
        )
    if not rows:
        lines.append("| （未配置厂商） | — | not-tested | NOT_TESTED | "
                     + "NOT_TESTED | " * len(CASES) + "0/3 | missing_config: 未配置厂商 |")
    live = sum(row["mode"] == "live" for row in rows)
    lines += [
        "", f"实测厂商 {live}/{len(rows)}; " + "; ".join(f"{s}={counts[s]}" for s in STATUSES),
        f"申报数 = {counts['PASS']}（实测 PASS 家数；同 3 题全部通过才 PASS；429_SKIP 与 NOT_TESTED 不计入）",
    ]
    return "\n".join(lines) + "\n"


def list_vendors(vendors):
    # 只列配置：key 只报环境变量名与有无，永不打印值。
    lines = [f"已配置厂商 {len(vendors)} 家(仅列配置,未发任何请求):"]
    for vendor in vendors:
        key_env = vendor.get("key_env")
        has_key = isinstance(key_env, str) and bool(os.environ.get(key_env, "").strip())
        lines.append(
            f"- {vendor.get('name', '?')} | model={vendor.get('model', '?')}"
            f" | base_url={vendor.get('base_url', '?')} | key_env={key_env or '?'}"
            f"({'已设置' if has_key else '未设置'})"
        )
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(prog="model_matrix", description="三题冻结集多模型评测（无 key 记 NOT_TESTED）")
    parser.add_argument("--config", help="厂商配置 JSON，省略则输出空矩阵")
    parser.add_argument("--out", help="Markdown 输出文件，省略则打印 stdout")
    parser.add_argument("--dry-run", action="store_true", help="全部记 NOT_TESTED，不发请求")
    parser.add_argument("--timeout", type=float, default=30, help="单次调用超时秒")
    parser.add_argument("--max-retries", type=int, default=3, help="每题首次请求之外的重试次数（默认 3）")
    parser.add_argument("--backoff-base", type=float, default=1.0, help="指数退避初始窗口秒（默认 1）")
    parser.add_argument("--backoff-cap", type=float, default=30.0, help="退避等待上限秒（默认 30，含 jitter）")
    parser.add_argument("--list-vendors", action="store_true", help="只列配置不调用任何厂商")
    args = parser.parse_args(argv)
    try:
        vendors = load_vendors(args.config) if args.config else []
    except (OSError, ValueError) as exc:
        print(f"配置错误: {exc}", file=sys.stderr)
        return 2
    try:
        text = list_vendors(vendors) if args.list_vendors else render_markdown(run_matrix(
            vendors, dry_run=args.dry_run, timeout=args.timeout, max_retries=args.max_retries,
            backoff_base=args.backoff_base, backoff_cap=args.backoff_cap,
        ))
    except ValueError as exc:
        print(f"评测错误: {exc}", file=sys.stderr)
        return 2
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
