"""从大模型脏输出提取 JSON 并校验必填字段，失败返回结构化错误供重试。"""
import json, re
_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S | re.I)
def _err(code, message, missing=None):
    return {"ok": False, "data": None, "error": {"code": code, "message": message,
        "missing": missing or [], "retry_hint": "只输出一个合法JSON对象，不要围栏和解释"
        + (f"，必须包含字段: {', '.join(missing)}" if missing else "")}}
def _scan(s):  # yield (下标,字符,是否字符串外)，处理转义引号
    in_str = esc = False
    for i, c in enumerate(s):
        yield i, c, not in_str
        if in_str: esc, in_str = (False, True) if esc else (c == "\\", c != '"')
        elif c == '"': in_str = True
def _balanced(text, start):  # 从 { 或 [ 找配对闭合，找不到 -1
    depth = 0
    for i, c, outside in _scan(text[start:]):
        if outside and c in "{[": depth += 1
        elif outside and c in "}]":
            depth -= 1
            if depth == 0: return start + i
    return -1
def _parse(span):  # 删尾逗号后解析，返回 (数据, 异常)
    clean = "".join(c for i, c, out in _scan(span)
                    if not (out and c == "," and re.match(r"\s*[}\]]", span[i + 1:])))
    try: return json.loads(clean), None
    except json.JSONDecodeError as e: return None, e
def extract_json(text, required=()):
    """遍历所有围栏与候选对象，返回第一个字段齐全的 dict；顶层数组明确报错。"""
    if not text or not text.strip(): return _err("empty_input", "模型输出为空")
    best_missing, last_exc, saw_array = None, None, False
    for body in _FENCE.findall(text) or [text]:
        skip_until, stripped = -1, body.lstrip()
        if stripped.startswith("["):
            start = len(body) - len(stripped)
            if (end := _balanced(body, start)) >= 0:
                data, exc = _parse(body[start:end + 1])
                if isinstance(data, list): saw_array, skip_until = True, end
                elif exc: last_exc = exc
        for start in (i for i, c in enumerate(body) if c == "{"):
            if start <= skip_until or (end := _balanced(body, start)) < 0: continue
            data, exc = _parse(body[start:end + 1])
            if exc or not isinstance(data, dict):
                last_exc = exc or last_exc; continue
            skip_until = end  # 已解析对象内的嵌套对象不再当候选
            if not (missing := [f for f in required if f not in data]):
                return {"ok": True, "data": data, "error": None}
            if best_missing is None or len(missing) < len(best_missing):
                best_missing = missing
    if best_missing is not None:
        return _err("missing_fields", f"缺少必填字段: {best_missing}", best_missing)
    if saw_array:
        return _err("top_level_array", "顶层是JSON数组，需要单个JSON对象，未静默截取元素")
    if last_exc is not None: return _err("invalid_json", f"JSON 解析失败: {last_exc}")
    return _err("no_json_found", "输出中没有找到 JSON 对象")
