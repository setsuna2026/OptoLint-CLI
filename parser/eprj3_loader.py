"""解析 .eprj3 目录元件；两遍挂 ATTR，PART 只补定义信息，不当作放置实例。"""
import json, sys
from pathlib import Path
try:
    from .project_records import SOURCE_SUFFIXES, iter_records, parse_record_line, skip_record
    from .component_fields import decode_attrs as _decode_attrs, merge as _merge, part_model, text
except ImportError:
    from project_records import SOURCE_SUFFIXES, iter_records, parse_record_line, skip_record
    from component_fields import decode_attrs as _decode_attrs, merge as _merge, part_model, text
REFDES_KEYS = ("Designator", "位号", "Reference", "RefDes")
MODEL_KEYS = ("Manufacturer Part", "型号", "MPN", "DeviceName", "Value", "值")


def load_components(project_dir):
    root = Path(project_dir)
    if not root.is_dir(): raise FileNotFoundError(f"工程目录不存在: {root}")
    comps, pending, parts = {}, [], {}
    stats = dict(files=0, records=0, bad_lines=0, bad_attrs=0, orphan_attrs=0, skipped_records={})
    for head, payload, source, document in iter_records(root, stats):
        kind = head["type"]
        if kind == "PART":
            symbol, title = document.get("uuid", ""), payload.get("title")
            if isinstance(symbol, str) and isinstance(title, str) and title:
                parts[symbol, head["id"]] = title
        elif document.get("docType") in ("SYMBOL", "FOOTPRINT", "DEVICE"):
            skip_record(stats, kind)
        elif kind == "COMPONENT":
            _merge(comps, head["id"], payload, source, stats)
        elif kind == "ATTR" and isinstance(payload.get("key"), str):
            pending.append((payload.get("parentId"), payload["key"], payload.get("value")))
        else: skip_record(stats, kind)
    for pid, key, value in pending:
        if type(pid) in (str, int) and pid in comps:
            comps[pid]["attrs"].update(_decode_attrs({key: value}))
        else: stats["orphan_attrs"] += 1
    out = list(comps.values())
    for comp in out:
        comp["refdes"] = text(comp["attrs"], REFDES_KEYS)
        comp["model"] = text(comp["attrs"], MODEL_KEYS) or part_model(comp, parts)
    out.sort(key=lambda c: (c["refdes"] is None, c["refdes"] or ""))
    return {"components": out, "stats": stats}


if __name__ == "__main__": print(json.dumps(load_components(sys.argv[1]), ensure_ascii=False, indent=2))
