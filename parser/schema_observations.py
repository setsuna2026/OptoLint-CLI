"""记录网表字段、原始坐标范围和显式单位；不按坐标大小推断单位或换算。"""
import json
import math
from parser.schema_fields import COORD_FIELDS, NET_FIELDS, NET_NAMES, NET_RECORD_TYPES, POINT_FIELDS, bump, fields


def numeric(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def coordinate(stats, path, value):
    item = stats.setdefault(path, {"count": 0, "numeric_count": 0, "invalid_count": 0, "min": None, "max": None})
    item["count"] += 1
    if numeric(value):
        item["numeric_count"] += 1
        item["min"] = value if item["min"] is None else min(item["min"], value)
        item["max"] = value if item["max"] is None else max(item["max"], value)
    else:
        item["invalid_count"] += 1


def _observe_fields(netlist, coords, kind, prefix, payload):
    for path, key, value in fields(payload):
        label = f"{prefix}.{path}"
        net_name = key in NET_NAMES or (kind in NET_RECORD_TYPES and key == "name")
        if key in NET_FIELDS or net_name:
            bump(netlist["field_keys"], label)
        if net_name:
            if isinstance(value, str): bump(netlist["names"], value)
            else: netlist["invalid_names"] += 1
        if key in COORD_FIELDS:
            coordinate(coords["fields"], label, value)
        if key in POINT_FIELDS:
            points = coords["point_fields"].setdefault(label, {"count": 0, "valid_points": 0, "invalid_points": 0})
            points["count"] += 1
            for point in value if isinstance(value, list) else [value]:
                valid = isinstance(point, list) and len(point) >= 2 and all(numeric(v) for v in point[:2])
                points["valid_points" if valid else "invalid_points"] += 1
                if valid:
                    for axis, v in zip(("x", "y"), point): coordinate(coords["fields"], f"{label}[].{axis}", v)
        if "unit" in key.lower() or key == "yAxisDirection":
            values = coords["unit_declarations"].setdefault(label, {})
            bump(values, json.dumps(value, ensure_ascii=False, sort_keys=True))


def observe(out, kind, head, frames):
    netlist, coords = out["netlist"], out["coordinates"]
    if kind in NET_RECORD_TYPES: bump(netlist["record_types"], kind)
    if kind == "PAD_NET" and isinstance(head.get("id"), str):
        try: keyed = json.loads(head["id"])
        except (ValueError, RecursionError): keyed = None
        if isinstance(keyed, list) and len(keyed) >= 4 and keyed[0] == "PAD_NET": netlist["keyed_pad_ids"] += 1
    for section, payload in {"header": head, **frames}.items():
        prefix = kind if section == "payload" else f"{kind}.{section}"
        _observe_fields(netlist, coords, kind, prefix, payload)
        if kind == "ATTR" and section != "header" and isinstance(payload.get("key"), str):
            key, value = payload["key"], payload.get("value")
            if key in {"NET", "netName", "padNet"} and isinstance(value, str): bump(netlist["names"], value)
            if "unit" in key.lower() or key == "yAxisDirection":
                values = coords["unit_declarations"].setdefault(f"{prefix}.{key}", {})
                bump(values, json.dumps(value, ensure_ascii=False, sort_keys=True))
