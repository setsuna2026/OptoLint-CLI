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
                                 "rotation": None, "layerId": None,
                                 "attrs": {}, "source_file": source})
    pid = payload.get("partId")
    if isinstance(pid, str) and pid: comp["partId"] = pid
    elif pid is not None: stats["bad_part_id"] = stats.get("bad_part_id", 0) + 1
    prefer = source.lower().endswith(".epcb2") or not comp["source_file"].lower().endswith(".epcb2")
    for field in ("x", "y", "rotation", "layerId"):
        value = payload.get(field)
        if field == "rotation" and value is None: value = payload.get("angle")
        value = number(value)
        if value is not None and (prefer or comp[field] is None): comp[field] = value
    if prefer: comp["source_file"] = source
    comp["attrs"].update(decode_attrs(attrs or {}))


def collect_device_tags(store, document, payload):
    # DEVICE 定义 META 的分类 tags 是库件类别证据(如发光二极管/LED、光电二极管),
    # 放置实例 attrs 常只有型号+Device uuid,类别只在定义里(WO-B99 Q5 正例板漏检)。
    # 只收 tags:attributes/description 自由文本含封装别名/参数,噪声大不入证据。
    uuid, tags = document.get("uuid"), payload.get("tags")
    if isinstance(uuid, str) and uuid and isinstance(tags, list):
        clean = [t.strip() for t in tags if isinstance(t, str) and t.strip()]
        if clean: store[uuid] = clean


def attach_device_tags(comps, store):
    # 按 Device uuid(或 DeviceName.uuid)把类别 tags 挂回实例 attrs.DeviceTags,
    # 供规则 part_text 读取;实例已有同名属性不覆盖。
    for comp in comps:
        attrs, name = comp["attrs"], comp["attrs"].get("DeviceName")
        cands = [attrs.get("Device"), name.get("uuid") if isinstance(name, dict) else None]
        tags = next((store[u] for u in cands if isinstance(u, str) and u in store), None)
        if tags: attrs.setdefault("DeviceTags", "; ".join(tags))


def part_model(comp, parts):
    pid, symbol = comp["partId"], comp["attrs"].get("Symbol")
    if isinstance(symbol, str) and (symbol, pid) in parts: return parts[symbol, pid]
    titles = {title for (_, part), title in parts.items() if part == pid and title}
    return next(iter(titles)) if len(titles) == 1 else pid
