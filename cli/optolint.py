#!/usr/bin/env python3
"""OptoLint统一CLI。calc计算参数；lint输出报告JSON及可选--svg/--html/--patch，exit按pass0/warn1/fail或incomplete2，坏输入3；inspect-schema只读探测工程字段，输出JSON。"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cli.calc import clean, emit, run_calc  # noqa: E402
from cli.project_load import load_project; from lint.runner import run_normalized  # noqa: E402
from report.patch import write_patch; from report.svg_overlay import render_svg  # noqa: E402
from report.html_report import render_html; from parser.schema_probe import inspect_schema  # noqa: E402
STATUS_EXIT = {"pass": 0, "warn": 1, "fail": 2, "incomplete": 2}
def run_lint_cmd(path, rules_dir=None, svg=None, patch=None, params=None, html=None):
    try:
        project = load_project(path, params)
        report = run_normalized(project, rules_dir=rules_dir)
        comps = project["components"]
        if svg: Path(svg).write_text(render_svg(comps, report["warnings"]), encoding="utf-8")
        if html: Path(html).write_text(render_html(comps, report["warnings"], status=report["conclusion"]["status"]), encoding="utf-8")
        if patch: write_patch(report["warnings"], comps, patch, project=str(path))
    except (OSError, ValueError, TypeError) as exc:
        return emit({"ok": False, "error": {"code": "INVALID_INPUT", "message": str(exc)}}, 3)
    return emit(clean(report), STATUS_EXIT[report["conclusion"]["status"]])
def run_inspect_cmd(path):
    try: result = inspect_schema(path)
    except (OSError, ValueError, TypeError) as exc:
        return emit({"ok": False, "error": {"code": "INVALID_INPUT", "message": str(exc)}}, 3)
    return emit(result, 0)
def main(argv=None):
    parser = argparse.ArgumentParser(prog="optolint", description="光电前端设计参数计算与工程检查")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("calc", help="读JSON输入,输出JSON设计参数").add_argument("input", nargs="?", help="输入JSON文件路径,省略或-则读stdin")
    lint = sub.add_parser("lint", help="读工程目录或project.json,输出签核报告JSON")
    lint.add_argument("path", help=".eprj3工程目录或project.json路径"); lint.add_argument("--rules-dir", help="规则目录,默认仓库rules/")
    lint.add_argument("--svg", help="输出SVG故障高亮图路径"); lint.add_argument("--patch", help="输出修正建议路径,须以.patch.json结尾"); lint.add_argument("--params", help="params.json路径,显式指定优先于工程目录内params.json")
    lint.add_argument("--html", help="输出单文件离线HTML签核报告路径")
    sub.add_parser("inspect-schema", help="只读统计工程记录、字段及未知内容，输出JSON").add_argument("path", help=".eprj3文本/ZIP文件、工程目录或单个.esch2/.epcb2/.epan2文件")
    args = parser.parse_args(argv)
    if args.command == "inspect-schema": return run_inspect_cmd(args.path)
    return run_lint_cmd(args.path, args.rules_dir, args.svg, args.patch, args.params, args.html) if args.command == "lint" else run_calc(args.input)
if __name__ == "__main__":
    sys.exit(main())
