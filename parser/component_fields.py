"""元件属性解码、数值保护和跨文件合并；PCB 放置坐标优先。"""
import json
try: from .geometry_fields import number
except ImportError: from geometry_fields import number


def decode_attrs(attrs):
    out = {}
    for key, value in attrs.items():
        if isinstance(value, str) and value[:1] in "[{\"":
            try: value = json.loads(value)
            except json.JSONDecodeError: pass
        out[key] = value
    return out


def text(attrs, keys):
    for key in keys:
        value = attrs.get(key)
        if isinstance(value, dict): value = value.get("name")
        if isinstance(value, str) and value: return value
    return None


def merge(comps, cid, payload, source, stats):
    attrs = payload.get("attrs")
    if attrs is not None and not isinstance(attrs, dict): stats["bad_attrs"] += 1; attrs = {}
    comp = comps.setdefault(cid, {"id": cid, "partId": None, "x": None, "y": None,
                                 "rotation": None, "attrs": {}, "source_file": source})
    pid = payload.get("partId")
    if isinstance(pid, str) and pid: comp["partId"] = pid
    elif pid is not None: stats["bad_part_id"] = stats.get("bad_part_id", 0) + 1
    prefer = source.lower().endswith(".epcb2") or not comp["source_file"].lower().endswith(".epcb2")
    for field in ("x", "y", "rotation"):
        value = payload.get(field)
        if field == "rotation" and value is None: value = payload.get("angle")
        value = number(value)
        if value is not None and (prefer or comp[field] is None): comp[field] = value
    if prefer: comp["source_file"] = source
    comp["attrs"].update(decode_attrs(attrs or {}))


def part_model(comp, parts):
    pid, symbol = comp["partId"], comp["attrs"].get("Symbol")
    if isinstance(symbol, str) and (symbol, pid) in parts: return parts[symbol, pid]
    titles = {title for (_, part), title in parts.items() if part == pid and title}
    return next(iter(titles)) if len(titles) == 1 else pid
