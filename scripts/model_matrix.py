#!/usr/bin/env python3
"""六题冻结集多模型评测；key 仅从显式配置的环境变量读取。

仅 429 和超时按请求重试，使用有上限的指数退避与 jitter。
无 key、配置不完整或 --dry-run 均记 NOT_TESTED，不计入申报数。
实现拆分：mm_cases 冻结集 / mm_eval 评估 / mm_request 请求重试 /
mm_runner 矩阵运行 / mm_render 渲染；本文件为 CLI 入口与兼容门面。
"""
import argparse
import random
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mm_cases import CASES, FROZEN_SHA256, STATUSES, FrozenSetError, frozen_sha256, load_vendors, verify_frozen_cases  # noqa: E402,F401
from mm_eval import evaluate  # noqa: E402,F401
from mm_render import list_vendors, render_markdown  # noqa: E402,F401
from mm_request import http_transport  # noqa: E402,F401
from mm_runner import run_matrix  # noqa: E402,F401


def main(argv=None):
    parser = argparse.ArgumentParser(prog="model_matrix", description="六题冻结集多模型评测（无 key 记 NOT_TESTED）")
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
