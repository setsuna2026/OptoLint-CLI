"""矩阵运行：四状态判定与逐厂商逐题执行。"""
import math
import os

import mm_cases
from mm_request import _request_case, http_transport


def _vendor_status(cells):
    statuses = [cells[c["id"]]["status"] for c in mm_cases.CASES]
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
    digest = mm_cases.verify_frozen_cases()  # 无论有无 key，必须先校验，失败时绝不请求。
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
        for case in mm_cases.CASES:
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
