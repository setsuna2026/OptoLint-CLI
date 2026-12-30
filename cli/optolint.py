#!/usr/bin/env python3
"""OptoLint统一CLI。calc:读JSON(文件或stdin)调物理核输出JSON设计参数;
lint:占位,结构化报未实现,不假装实现。输入{"link":{...},"tia":{...},
"noise":{...}}至少一段,参数名与core三模块签名一致。exit:成功0/坏输入2/lint未实现3。"""
import argparse, json, math, sys
from dataclasses import asdict, is_dataclass
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core.link_budget import link_budget  # noqa: E402
from core.tia_calc import design_tia  # noqa: E402
from core.tia_noise import tia_noise  # noqa: E402
SECTIONS = {"link": link_budget, "tia": design_tia, "noise": tia_noise}

def emit(payload, code):
    print(json.dumps(payload, ensure_ascii=False)); return code

def clean(value):  # 非有限浮点(如SNR=-inf)转None,保证输出是合法JSON
    if isinstance(value, float) and not math.isfinite(value): return None
    if isinstance(value, dict): return {k: clean(v) for k, v in value.items()}
    return value

def run_calc(source):
    try:
        raw = sys.stdin.read() if source in (None, "-") else Path(source).read_text(encoding="utf-8")
        spec = json.loads(raw)
        if not isinstance(spec, dict) or not (set(spec) & set(SECTIONS)):
            raise ValueError("输入须为JSON对象且至少含link/tia/noise一段")
        if set(spec) - set(SECTIONS):
            raise ValueError(f"未知字段:{sorted(set(spec) - set(SECTIONS))}")
        result = {}
        for name, fn in SECTIONS.items():
            if name in spec:
                if not isinstance(spec[name], dict): raise ValueError(f"{name}段须为JSON对象")
                out = fn(**spec[name])
                result[name] = clean(asdict(out) if is_dataclass(out)
                                     else dict(out._asdict()) if hasattr(out, "_asdict") else out)
    except (OSError, ValueError, TypeError) as exc:  # JSONDecodeError是ValueError子类
        return emit({"ok": False, "error": {"code": "INVALID_INPUT", "message": str(exc)}}, 2)
    return emit({"ok": True, "result": result}, 0)

def main(argv=None):
    parser = argparse.ArgumentParser(prog="optolint", description="光电前端设计参数计算与工程检查")
    sub = parser.add_subparsers(dest="command", required=True)
    calc = sub.add_parser("calc", help="读JSON输入,输出JSON设计参数")
    calc.add_argument("input", nargs="?", help="输入JSON文件路径,省略或-则读stdin")
    lint = sub.add_parser("lint", help="工程检查(未实现)")
    lint.add_argument("path", nargs="?", help="待检查工程路径")
    args = parser.parse_args(argv)
    if args.command == "lint":
        return emit({"ok": False, "error": {"code": "NOT_IMPLEMENTED",
                     "message": "lint子命令尚未实现,当前仅calc可用"}}, 3)
    return run_calc(args.input)

if __name__ == "__main__":
    sys.exit(main())
