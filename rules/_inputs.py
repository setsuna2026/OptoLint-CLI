"""规则可直接接收未规范化的数据。只过滤坏记录，保留原顺序和重复位号。"""
import math
import re


def number(value, default=None, *, scale=1):
    # 超大整数转浮点可能溢出，单位换算也可能产生无穷大。
    if isinstance(value, bool) or value is None:
        return default
    try:
        result = float(value) * scale
    except (TypeError, ValueError, OverflowError):
        return default
    return result if math.isfinite(result) else default


def coordinate(value):
    # 验证范围后保留原整数，避免告警坐标多出小数位。
    n = number(value)
    return value if n is not None and type(value) is int else n


def mapping(value):
    return value if isinstance(value, dict) else {}


def part_text(comp, *keys, attr_keys=False):
    # 关键词只可能出现在文本里。不要把含超大整数的整个属性字典转成字符串。
    attrs = mapping(comp.get("attrs"))
    values = [comp.get(k) for k in keys] + list(attrs.values())
    if attr_keys:
        values.extend(attrs)
    return " ".join(v for v in values if isinstance(v, str))


def as_text(value):
    # 脚号、封装等允许数字，超出 Python 整数转字符串限制时按缺失处理。
    try:
        return str(value)
    except ValueError:
        return ""


def items(value):
    if isinstance(value, (str, dict)) and value:
        return [value]
    return value if isinstance(value, (list, tuple, set)) else []


def names(value):
    return {s for s in items(value) if isinstance(s, str) and s}


def component_list(raw):
    rows = raw.values() if isinstance(raw, dict) else items(raw)
    return [c for c in rows if isinstance(c, dict)
            and (c.get("refdes") is None or isinstance(c["refdes"], str))]


def net_list(raw):
    if isinstance(raw, dict):
        return [dict(v, name=k) if isinstance(v, dict) else {"name": k, "pins": items(v)}
                for k, v in raw.items() if isinstance(k, str) and k]
    return [n for n in items(raw) if isinstance(n, dict)
            and all(n.get(k) is None or isinstance(n[k], str) for k in ("name", "net"))]


def pin_map(comp):
    # 元件侧只保留可用的网名，未知引脚不能作为反馈或保护环的证据。
    pins = comp.get("pins")
    pairs = pins.items() if isinstance(pins, dict) else (
        (p.get("name") or p.get("pin"), p.get("net")) for p in items(pins) if isinstance(p, dict))
    return {as_text(k): v for k, v in pairs if isinstance(v, str) and v}


def net_pins(net):
    # 网络侧兼容引脚对象、二元组及 U1.2 等写法。无位号的引脚不能用于关联。
    raw = next((net[k] for k in ("pins", "nodes", "connections", "refdes", "components", "members")
                if net.get(k)), [])
    for p in items(raw):
        if isinstance(p, str):
            p = re.split(r"[.-]", p, maxsplit=1)
        if isinstance(p, (list, tuple)) and p:
            p = {"refdes": p[0], "pin": p[1] if len(p) > 1 else ""}
        if isinstance(p, dict) and isinstance(p.get("refdes"), str) and p["refdes"]:
            yield p


def net_refs(net):
    return {p["refdes"] for p in net_pins(net)}
