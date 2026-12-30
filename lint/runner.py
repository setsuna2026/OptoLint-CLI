"""WO-J14c: 动态加载 rules/r_*.py 的 check(project)/(components,nets,params)，汇总为 report.json 结构；单规则崩溃只记 error 不拖垮全场。"""
import importlib.util, inspect, json, re, sys
from datetime import datetime, timezone
from pathlib import Path
DEFAULT_RULES = Path(__file__).resolve().parents[1] / "rules"; CODE_RE = re.compile(r"^[A-Z][A-Z0-9_]{2,31}$"); REFDES_RE = re.compile(r"^[A-Za-z]{1,4}[0-9]{1,5}$")
def _load(rules_dir):
    out = []
    for path in sorted(Path(rules_dir).glob("r_*.py")):
        try:
            spec = importlib.util.spec_from_file_location(f"optolint_rule_{path.stem}", path)
            mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            if not callable(getattr(mod, "check", None)): raise AttributeError("缺少可调用的 check 函数")
            out.append((path.stem, mod.check, None))
        except Exception as e: out.append((path.stem, None, f"{type(e).__name__}: {e}"))  # 加载失败隔离
    return out
def _norm(raw, rule):
    raw = raw if isinstance(raw, dict) else {"message": str(raw)}
    code = str(raw.get("code") or rule.upper())
    w = {"level": raw.get("level") if raw.get("level") in ("info", "warning", "error") else "warning",
         "code": code if CODE_RE.match(code) else "RULE_WARNING",
         "message": str(raw.get("message") or f"{rule} 告警")[:2000]}
    if isinstance(raw.get("refdes"), str) and REFDES_RE.match(raw["refdes"]): w["refdes"] = raw["refdes"]
    if isinstance(raw.get("net"), str) and raw["net"]: w["net"] = raw["net"][:128]
    if isinstance((pos := raw.get("position")), dict) and all(isinstance(pos.get(k), (int, float)) for k in ("x_mm", "y_mm")):
        w["position"] = {"x_mm": pos["x_mm"], "y_mm": pos["y_mm"], **({"layer": pos["layer"]} if pos.get("layer") in ("top", "bottom", "inner") else {})}
    return w
def _call(check, project):
    """按规则签名喂参：check(project)/(components,nets,params) 或 check(components, nets, params)。"""
    pool = {"project": project, "components": project.get("components") or [], "nets": project.get("nets") or [],
            "params": project.get("params") or project.get("spec") or {}}
    pool["spec"] = pool["parameters"] = pool["params"]
    names = [n for n, q in inspect.signature(check).parameters.items() if q.POSITIONAL_ONLY <= q.kind <= q.POSITIONAL_OR_KEYWORD]
    return check(*[pool.get(n, project) for n in names]) if names else check()
def run_lint(project, rules_dir=None, parameters=None):
    if isinstance(project, list): project = {"components": project}
    warnings, suggestions, rules = [], [], _load(rules_dir or DEFAULT_RULES)
    for name, check, err in rules:
        try:
            if err: raise RuntimeError(f"规则加载失败 {err}")
            found = _call(check, project) or []
            for raw in [found] if isinstance(found, dict) else found:
                warnings.append(_norm(raw, name))
                if isinstance(raw, dict) and (raw.get("suggestion") or raw.get("action")):
                    s = {"priority": "high" if warnings[-1]["level"] == "error" else "medium",
                         "action": str(raw.get("suggestion") or raw["action"])[:2000]}
                    if "refdes" in warnings[-1]: s["refdes"] = warnings[-1]["refdes"]
                    suggestions.append(s)
        except Exception as e:  # 单规则崩溃隔离，记 error 继续
            warnings.append({"level": "error", "code": "RULE_CRASH", "message": f"{name}: {type(e).__name__}: {e}"[:2000]})
    n = {lv: sum(w["level"] == lv for w in warnings) for lv in ("info", "warning", "error")}
    return {"generated_at": datetime.now(timezone.utc).isoformat(),
            "conclusion": {"status": "fail" if n["error"] else "warn" if n["warning"] else "pass",
                           "score": max(0, 100 - 20 * n["error"] - 5 * n["warning"] - n["info"]),
                           "summary": f"共跑 {len(rules)} 条规则：error {n['error']}、warning {n['warning']}、info {n['info']}。"},
            "parameters": parameters or [{"name": "rules_loaded", "value": len(rules), "unit": "count", "status": "ok"},
                {"name": "components", "value": len(project.get("components") or []), "unit": "count", "status": "ok"}],
            "warnings": warnings, "suggestions": suggestions}
if __name__ == "__main__":  # 用法: runner.py project.json [rules_dir]
    print(json.dumps(run_lint(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")),
          sys.argv[2] if len(sys.argv) > 2 else None), ensure_ascii=False, indent=2))
