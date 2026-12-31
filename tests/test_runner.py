"""runner 汇总/容错测试。用 tmp 假规则模块，不依赖真实 rules/。"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lint"))
from runner import run_lint  # noqa: E402

def _rules(tmp_path, files):
    d = tmp_path / "rules"; d.mkdir()
    for name, src in files.items(): (d / name).write_text(src, encoding="utf-8")
    return d

def test_aggregates_warnings_and_suggestions(tmp_path):
    d = _rules(tmp_path, {
        "r_a.py": "def check(p):\n return [{'level':'warning','code':'NO_DECOUPLE',"
                  "'message':'U1 缺去耦','refdes':'U1','suggestion':'加 100nF 去耦电容'}]\n",
        "r_b.py": "def check(p): return [{'level':'info','code':'OK_NOTE','message':'已检查'}]\n",
        "r_c.py": "def check(components, nets, params):\n assert components and nets == [] and params == {}\n"
                  " return [{'level':'info','code':'MULTI_ARG','message':'多参签名'}]\n",
        "helper.py": "def check(p): raise AssertionError('非 r_ 前缀不应被加载')\n"})
    rep = run_lint({"components": [{"refdes": "U1"}]}, rules_dir=d)
    assert [w["code"] for w in rep["warnings"]] == ["NO_DECOUPLE", "OK_NOTE", "MULTI_ARG"]
    assert rep["warnings"][0]["refdes"] == "U1"
    assert rep["suggestions"] == [{"priority": "medium", "action": "加 100nF 去耦电容", "refdes": "U1"}]
    assert rep["conclusion"]["status"] == "warn" and rep["conclusion"]["score"] == 93
    assert rep["parameters"][0] == {"name": "rules_loaded", "value": 3, "unit": "count", "status": "ok"}
    json.dumps(rep, ensure_ascii=False)  # 结构化 JSON 可序列化

def test_crash_and_load_error_isolated(tmp_path):
    d = _rules(tmp_path, {
        "r_boom.py": "def check(p): raise ValueError('炸了')\n",
        "r_broken.py": "def check(:\n",  # 语法错误，加载即崩
        "r_nocheck.py": "X = 1\n",
        "r_ok.py": "def check(p): return [{'level':'warning','code':'STILL_RUNS','message':'我还在'}]\n"})
    rep = run_lint([], rules_dir=d)  # list 入参自动包成 components
    codes = [w["code"] for w in rep["warnings"]]
    assert codes.count("RULE_CRASH") == 3 and "STILL_RUNS" in codes  # 崩溃不拖垮全场
    assert all(w["level"] == "error" for w in rep["warnings"] if w["code"] == "RULE_CRASH")
    assert any("r_boom" in w["message"] and "炸了" in w["message"] for w in rep["warnings"])
    assert rep["conclusion"]["status"] == "fail" and rep["conclusion"]["score"] == 35

def test_empty_rules_incomplete_and_bad_fields_cleaned(tmp_path):  # WO-ASTRA1:空工程+零规则不得pass满分
    rep = run_lint({"components": []}, rules_dir=_rules(tmp_path, {}))
    assert rep["conclusion"]["status"] == "incomplete" and rep["conclusion"]["score"] == 0
    assert "签核未完成" in rep["conclusion"]["summary"]
    assert [w["code"] for w in rep["warnings"]] == ["SIGNOFF_INCOMPLETE"]
    assert len(rep["parameters"]) >= 1  # schema minItems=1
    d2 = tmp_path / "r2"; d2.mkdir()
    (d2 / "r_x.py").write_text(
        "def check(p): return [{'level':'fatal','code':'bad code!','message':'x',"
        "'refdes':'不是位号','extra':1}]\n", encoding="utf-8")
    w = run_lint({}, rules_dir=d2)["warnings"][0]
    assert w == {"level": "warning", "code": "RULE_WARNING", "message": "x"}  # 非法字段修正/丢弃
