"""统一网络、引脚和走线的容器形态，保留规则使用的网络属性。"""
import re

from lint._geometry import segments, xy

MEMBERS = ("pins", "nodes", "connections", "refdes", "components", "members")
LENGTHS = ("length_mm", "trace_length_mm", "routed_length_mm", "length")


def _pin(item, scale, refs):
    if isinstance(item, str):
        item = re.split(r"[.-]", item, maxsplit=1)
    if isinstance(item, (tuple, list)) and item:
        item = {"refdes": item[0], "pin": item[1] if len(item) > 1 else ""}
    if not isinstance(item, dict):
        return None
    ref = item.get("refdes") or item.get("ref") or refs.get(item.get("component_id"))
    if not ref:
        return None
    pin = next((item[k] for k in ("pin", "name", "pinName", "pinNumber") if item.get(k) is not None), "")
    return dict(xy(item, scale), refdes=str(ref), pin=str(pin))


def _records(nets):
    if isinstance(nets, dict):
        for name, value in nets.items():
            if isinstance(value, dict):
                yield {**value, "name": name}
            elif type(value) in (int, float):
                yield {"name": name, "length_mm": value}
            else:
                yield {"name": name, "pins": value}
    else:
        yield from (n for n in nets or [] if isinstance(n, dict))


def normalize_nets(nets, scale=1, refs=None):
    out = []
    refs = refs or {}
    for raw in _records(nets):
        name = raw.get("name") or raw.get("net") or raw.get("netName")
        if not name:
            continue
        members = next((raw[k] for k in MEMBERS if raw.get(k)), [])
        if isinstance(members, (str, dict)):
            members = [members]
        # 去掉旧成员字段，防止高压规则优先读取旧的 refdes/components。
        net = {k: v for k, v in raw.items() if k not in MEMBERS and k not in ("traces", "net", "netName", "length_mm")}
        net["name"] = str(name)
        net["pins"] = [p for m in members if (p := _pin(m, scale, refs))]
        net["segments"] = list(segments(raw.get("segments") or raw.get("traces"), scale))
        # 显式声明的 0 也是有效长度。保留解析器的 trace_length_mm 供插件使用。
        length = next((raw[k] for k in LENGTHS if type(raw.get(k)) in (int, float)), None)
        if length is not None:
            net["length_mm"] = length
        out.append(net)
    return out


def flat_pins(rows, scale, refs):
    for row in rows or []:
        p = _pin(row, scale, refs)
        if p and p.get("net"):
            yield str(p["net"]), p
