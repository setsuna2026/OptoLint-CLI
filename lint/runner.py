"""动态加载 rules/r_*.py 的 check(project)/(components,nets,params)，汇总为 report.json 结构；单规则崩溃只记 error 不拖垮全场。"""
import importlib.util, inspect, json, sys
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
if not __package__: sys.path.insert(0, str(ROOT))  # 兼容直接执行本文件
from lint.normalize import normalize_project, normalize_warning
from lint.rule_state import entry, incomplete_gate, parse_gate

DEFAULT_RULES = ROOT / "rules"

def _load(rules_dir):
    out = []
    for path in sorted(Path(rules_dir).glob("r_*.py")):
        try:
            spec = importlib.util.spec_from_file_location(f"optolint_rule_{path.stem}", path)
            mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            if not callable(getattr(mod, "check", None)): raise AttributeError("缺少可调用的 check 函数")
            out.append((path.stem, mod, None))
        except RecursionError: raise
        except Exception as e: out.append((path.stem, None, f"{type(e).__name__}: {e}"))
    return out

def _call(check, project):
    """两种签名共享同一份规范化工程。"""
    pool = {k: project[k] for k in ("components", "nets", "params")}; pool["spec"] = pool["parameters"] = pool["params"]
    names = [n for n, q in inspect.signature(check).parameters.items() if q.POSITIONAL_ONLY <= q.kind <= q.POSITIONAL_OR_KEYWORD]
    return check(*[pool.get(n, project) for n in names]) if names else check()

def run_lint(project, rules_dir=None, parameters=None): return run_normalized(normalize_project(project), rules_dir, parameters)
def run_normalized(project, rules_dir=None, parameters=None):
    """供已规范化的 CLI 工程复用，确保规则、SVG 和修正建议使用相同坐标。"""
    warnings, suggestions, states, rules = [], [], [], _load(rules_dir or DEFAULT_RULES)
    stats = project.get("stats") if isinstance(project.get("stats"), dict) else {}
    if (gate := parse_gate(stats)): warnings.append(gate)  # bad_ratio>0.20禁pass/exit0
    for key, code, label in (("bad_part_id", "BAD_PART_ID", "partId无效被丢弃"), ("dropped_pad_net", "PAD_NET_DROPPED", "PAD_NET无效被丢网")):
        if type(stats.get(key)) is int and stats[key] > 0: warnings.append({"level": "warning", "code": code, "message": f"{label} {stats[key]} 条"})
    for name, mod, err in rules:
        before, skips, cov = len(warnings), [], "unreported"
        try:
            if err: raise RuntimeError(f"规则加载失败 {err}")
            fn = getattr(mod, "check_with_state", None)
            found, skips, cov = (*_call(fn, project), "reported") if fn else (_call(mod.check, project) or [], [], cov)
            for raw in [found] if isinstance(found, (dict, str)) else found:
                warnings.append(normalize_warning(raw, name))
                if isinstance(raw, dict) and (raw.get("suggestion") or raw.get("action")):
                    s = {"priority": "high" if warnings[-1]["level"] == "error" else "medium", "action": str(raw.get("suggestion") or raw["action"])[:2000]}
                    if "refdes" in warnings[-1]: s["refdes"] = warnings[-1]["refdes"]
                    suggestions.append(s)
        except RecursionError: raise
        except Exception as e:  # 单规则崩溃隔离，记 error 继续
            warnings.append({"level": "error", "code": "RULE_CRASH", "message": f"{name}: {type(e).__name__}: {e}"[:2000]})
        states.append(entry(name, len(warnings) - before, skips, cov))
    tri = {k: sum(r["state"] == k for r in states) for k in ("triggered", "skipped", "clean")}; why, gate_warn = incomplete_gate(len(project["components"]), len(rules), tri)
    if gate_warn and not any(w["level"] in ("error", "warning") for w in warnings): warnings.append(gate_warn)
    else: why = []
    n = {lv: sum(w["level"] == lv for w in warnings) for lv in ("info", "warning", "error")}
    status = "fail" if n["error"] else "incomplete" if why else "warn" if n["warning"] else "pass"
    return {"generated_at": datetime.now(timezone.utc).isoformat(), "conclusion": {"status": status,
                           "score": 0 if status == "incomplete" else max(0, 100 - 20 * n["error"] - 5 * n["warning"] - n["info"]),
                           "summary": f"共跑 {len(rules)} 条规则：error {n['error']}、warning {n['warning']}、info {n['info']}。" + (f"三态triggered {tri['triggered']}/skipped {tri['skipped']}/clean {tri['clean']}(skipped≠clean)。" if rules else "") + (f"签核未完成({'/'.join(why)}),status=incomplete。" if why else "")},
            "parameters": parameters or [{"name": "rules_loaded", "value": len(rules), "unit": "count", "status": "ok"}, {"name": "components", "value": len(project["components"]), "unit": "count", "status": "ok"}], "warnings": warnings, "suggestions": suggestions, "rules": states}
if __name__ == "__main__":  # 用法: runner.py project.json [rules_dir]
    print(json.dumps(run_lint(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), sys.argv[2] if len(sys.argv) > 2 else None), ensure_ascii=False, indent=2))
