"""从大模型脏输出提取 JSON 并校验必填字段，失败返回结构化错误供重试。"""
import json, re
_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S | re.I)

def _err(code, message, missing=None):
    return {"ok": False, "data": None, "error": {
        "code": code, "message": message, "missing": missing or [],
        "retry_hint": "只输出一个合法JSON对象，不要围栏和解释"
        + (f"，必须包含字段: {', '.join(missing)}" if missing else "")}}

def _scan(s):
    """逐字扫描，yield (下标, 字符, 是否在字符串外)；正确处理转义引号。"""
    in_str = esc = False
    for i, c in enumerate(s):
        yield i, c, not in_str
        if in_str:
            esc, in_str = (False, True) if esc else (c == "\\", c != '"')
        elif c == '"':
            in_str = True

def _balanced(text, start):
    """从 start 处的 { 起找配对的 }，跳过字符串内的括号；找不到返回 -1。"""
    depth = 0
    for i, c, outside in _scan(text[start:]):
        if outside and c in "{[":
            depth += 1
        elif outside and c in "}]":
            depth -= 1
            if depth == 0:
                return start + i
    return -1

def _fix_trailing_commas(s):
    """删掉 } 或 ] 前的尾逗号，不动字符串内部。"""
    return "".join(c for i, c, outside in _scan(s)
                   if not (outside and c == "," and re.match(r"\s*[}\]]", s[i + 1:])))

def extract_json(text, required=()):
    """返回 {ok, data, error}；ok 时 data 为 dict，失败时 error 含 code/missing/retry_hint。"""
    if not text or not text.strip():
        return _err("empty_input", "模型输出为空")
    m = _FENCE.search(text)
    body = m.group(1) if m else text
    last_exc = None
    for start in (i for i, c in enumerate(body) if c == "{"):
        end = _balanced(body, start)
        if end < 0:
            continue
        try:
            data = json.loads(_fix_trailing_commas(body[start:end + 1]))
        except json.JSONDecodeError as e:
            last_exc = e
            continue
        missing = [f for f in required if f not in data]
        if missing:
            return _err("missing_fields", f"缺少必填字段: {missing}", missing)
        return {"ok": True, "data": data, "error": None}
    if last_exc is not None:
        return _err("invalid_json", f"JSON 解析失败: {last_exc}")
    return _err("no_json_found", "输出中没有找到 JSON 对象")
