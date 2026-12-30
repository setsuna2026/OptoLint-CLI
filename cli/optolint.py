#!/usr/bin/env python3
"""OptoLint统一CLI。calc:读JSON(文件或stdin)调物理核输出设计参数;lint:读工程目录(.eprj3,含网表几何,同目录params.json自动读经params_guard校验,--params显式优先)或project.json,调lint/runner输出报告JSON,可选--svg故障高亮图/--patch修正建议,exit按status:pass0/warn1/fail2,坏输入3。"""
import argparse, json, math, sys
from dataclasses import asdict, is_dataclass; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.link_budget import link_budget; from core.tia_calc import design_tia  # noqa: E402
from cli.project_load import load_project; from core.tia_noise import tia_noise; from lint.runner import run_lint  # noqa: E402
from report.patch import write_patch; from report.svg_overlay import render_svg  # noqa: E402
SECTIONS = {"link": link_budget, "tia": design_tia, "noise": tia_noise}; STATUS_EXIT = {"pass": 0, "warn": 1, "fail": 2}
def emit(payload, code): print(json.dumps(payload, ensure_ascii=False)); return code
def clean(value):  # 非有限浮点(如SNR=-inf)转None,保证合法JSON
    return None if isinstance(value, float) and not math.isfinite(value) else {k: clean(v) for k, v in value.items()} if isinstance(value, dict) else value
def run_calc(source):
    try:
        raw = sys.stdin.read() if source in (None, "-") else Path(source).read_text(encoding="utf-8")
        spec = json.loads(raw)
        if not isinstance(spec, dict) or not (set(spec) & set(SECTIONS)) or set(spec) - set(SECTIONS):
            raise ValueError("输入须为JSON对象,至少含link/tia/noise一段且无未知字段")
        result = {}
        for name, fn in SECTIONS.items():
            if name in spec:
                if not isinstance(spec[name], dict): raise ValueError(f"{name}段须为JSON对象")
                out = fn(**spec[name])
                result[name] = clean(asdict(out) if is_dataclass(out)
                                     else dict(out._asdict()) if hasattr(out, "_asdict") else out)
    except (OSError, ValueError, TypeError) as exc:
        return emit({"ok": False, "error": {"code": "INVALID_INPUT", "message": str(exc)}}, 2)
    return emit({"ok": True, "result": result}, 0)
def run_lint_cmd(path, rules_dir=None, svg=None, patch=None, params=None):
    try:
        project = load_project(path, params); report = run_lint(project, rules_dir=rules_dir)
        comps = project if isinstance(project, list) else project.get("components") or []
        if svg: Path(svg).write_text(render_svg(comps, report["warnings"]), encoding="utf-8")
        if patch: write_patch(report["warnings"], comps, patch, project=str(path))
    except (OSError, ValueError, TypeError) as exc:
        return emit({"ok": False, "error": {"code": "INVALID_INPUT", "message": str(exc)}}, 3)
    return emit(clean(report), STATUS_EXIT[report["conclusion"]["status"]])
def main(argv=None):
    parser = argparse.ArgumentParser(prog="optolint", description="光电前端设计参数计算与工程检查")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("calc", help="读JSON输入,输出JSON设计参数").add_argument("input", nargs="?", help="输入JSON文件路径,省略或-则读stdin")
    lint = sub.add_parser("lint", help="读工程目录或project.json,输出签核报告JSON")
    lint.add_argument("path", help=".eprj3工程目录或project.json路径"); lint.add_argument("--rules-dir", help="规则目录,默认仓库rules/")
    lint.add_argument("--svg", help="输出SVG故障高亮图路径"); lint.add_argument("--patch", help="输出修正建议路径,须以.patch.json结尾"); lint.add_argument("--params", help="params.json路径,显式指定优先于工程目录内params.json")
    args = parser.parse_args(argv)
    return run_lint_cmd(args.path, args.rules_dir, args.svg, args.patch, args.params) if args.command == "lint" else run_calc(args.input)
if __name__ == "__main__":
    sys.exit(main())
