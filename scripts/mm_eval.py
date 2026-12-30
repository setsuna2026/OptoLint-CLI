"""单题响应评估：schema 与参数漂移判定。"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from llm.json_guard import extract_json  # noqa: E402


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
