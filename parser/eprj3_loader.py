"""解析 .eprj3 目录元件；两遍挂 ATTR，PART 只补定义信息，不当作放置实例。"""
import json, sys
from pathlib import Path
try:
    from .project_records import SOURCE_SUFFIXES, iter_records, parse_record_line, skip_record
    from .component_fields import attach_device_tags as _attach_tags, collect_device_tags as _collect_tags, decode_attrs as _decode_attrs, merge as _merge, part_model, text
    from .symbol_pins import attach_pin_names, collect_symbol_pin, pin_name_aliases, symbol_pin_names  # noqa: F401  pin_name_aliases 转供 lint
except ImportError:
    from project_records import SOURCE_SUFFIXES, iter_records, parse_record_line, skip_record
    from component_fields import attach_device_tags as _attach_tags, collect_device_tags as _collect_tags, decode_attrs as _decode_attrs, merge as _merge, part_model, text
    from symbol_pins import attach_pin_names, collect_symbol_pin, pin_name_aliases, symbol_pin_names  # noqa: F401
REFDES_KEYS = ("Designator", "位号", "Reference", "RefDes")
MODEL_KEYS = ("Manufacturer Part", "型号", "MPN", "DeviceName", "Value", "值")


def load_components(project_dir):
    root = Path(project_dir)
    if not root.is_dir(): raise FileNotFoundError(f"工程目录不存在: {root}")
    comps, pending, parts, doc_types, pin_store, device_tags = {}, [], {}, {}, {}, {}
    stats = dict(files=0, records=0, bad_lines=0, bad_attrs=0, orphan_attrs=0, bad_part_id=0, dropped_pad_net=0, skipped_records={})
    for head, payload, source, document in iter_records(root, stats):
        kind = head["type"]
        if kind == "PART":
            symbol, title = document.get("uuid", ""), payload.get("title")
            if isinstance(symbol, str) and isinstance(title, str) and title:
                parts[symbol, head["id"]] = title
        elif kind == "ATTR" and document.get("docType") == "SYMBOL":
            collect_symbol_pin(pin_store, document, payload); skip_record(stats, kind)
        elif kind == "META" and document.get("docType") == "DEVICE":
            _collect_tags(device_tags, document, payload); skip_record(stats, kind)
        elif document.get("docType") in ("SYMBOL", "FOOTPRINT", "DEVICE"):
            skip_record(stats, kind)
        elif kind == "COMPONENT":
            _merge(comps, head["id"], payload, source, stats)
            doc_types.setdefault(head["id"], set()).add(document.get("docType"))
        elif kind == "ATTR" and isinstance(payload.get("key"), str):
            pending.append((payload.get("parentId"), payload["key"], payload.get("value")))
        else: skip_record(stats, kind)
    for pid, key, value in pending:
        if type(pid) in (str, int) and pid in comps:
            comps[pid]["attrs"].update(_decode_attrs({key: value}))
        else: stats["orphan_attrs"] += 1
    _attach_tags(comps.values(), device_tags)
    out = list(comps.values())
    for comp in out:
        comp["refdes"] = text(comp["attrs"], REFDES_KEYS)
        comp["model"] = text(comp["attrs"], MODEL_KEYS) or part_model(comp, parts)
    attach_pin_names(out, symbol_pin_names(pin_store))  # PCB 过滤前挂，靠位号/Device 对应
    # 有 PCB 放置时只计 PCB（SCH/SIM 同器件与图框/电源地符号不虚增 BOM）；
    # 无 PCB 的纯原理图工程保留原行为。PCB 内按 refdes 去重、过滤无位号。
    pcb = [c for c in out if "PCB" in doc_types.get(c["id"], ())]
    if pcb:
        seen, kept = set(), []
        for comp in pcb:
            if comp["refdes"] is None or comp["refdes"] in seen: continue
            seen.add(comp["refdes"]); kept.append(comp)
        stats["filtered_components"] = len(out) - len(kept)
        out = kept
    out.sort(key=lambda c: (c["refdes"] is None, c["refdes"] or ""))
    return {"components": out, "stats": stats}


if __name__ == "__main__": print(json.dumps(load_components(sys.argv[1]), ensure_ascii=False, indent=2))
