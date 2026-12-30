"""json_guard 五组脏输出测试：围栏/废话/缺字段/尾逗号/嵌套。"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from llm.json_guard import extract_json

REQ = ("name", "pins")


def test_markdown_fence():
    r = extract_json('```json\n{"name": "LED", "pins": 2}\n```', REQ)
    assert r["ok"] and r["data"] == {"name": "LED", "pins": 2} and r["error"] is None


def test_surrounding_chatter():
    text = '好的，这是结果：{"name": "R1", "pins": 2} 希望对你有帮助！'
    r = extract_json(text, REQ)
    assert r["ok"] and r["data"]["name"] == "R1"


def test_missing_fields_structured_error():
    r = extract_json('{"name": "C1"}', REQ)
    assert not r["ok"] and r["data"] is None
    assert r["error"]["code"] == "missing_fields"
    assert r["error"]["missing"] == ["pins"]
    assert "pins" in r["error"]["retry_hint"]


def test_trailing_commas_fixed():
    r = extract_json('{"name": "U1", "pins": [1, 2,],}', REQ)
    assert r["ok"] and r["data"] == {"name": "U1", "pins": [1, 2]}


def test_nested_and_braces_in_string():
    text = '前缀 {"name": "光耦{a}", "pins": {"a": [1, {"b": "x\\"y"}]}} 后缀'
    r = extract_json(text, REQ)
    assert r["ok"] and r["data"]["name"] == "光耦{a}"
    assert r["data"]["pins"]["a"][1]["b"] == 'x"y'


def test_no_json_error():
    r = extract_json("抱歉，我无法完成这个任务。", REQ)
    assert not r["ok"] and r["error"]["code"] == "no_json_found"
