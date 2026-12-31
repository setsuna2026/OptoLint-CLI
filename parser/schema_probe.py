"""inspect-schema 的确定性字段差异报告。坏行跳过计数，未知内容仅观察，不进入工程规范化或规则。"""
from parser.schema_fields import ATTRIBUTE_KEYS, HEADER_FIELDS, PAYLOAD_FIELDS, bump, fields
from parser.schema_observations import observe
from parser.project_records import parse_tombstone_line
from parser.schema_sources import parse_probe_line, source_lines


def _record(out, head, frames):
    kind = head["type"]
    bump(out["record_types"], kind)
    if kind not in PAYLOAD_FIELDS: bump(out["unknown_record_types"], kind)
    keys = out["field_keys"].setdefault(kind, {})
    for section, value in {"header": head, **frames}.items():
        known = HEADER_FIELDS if section == "header" else PAYLOAD_FIELDS.get(kind, set()) if section == "payload" else set()
        for path, _, _ in fields(value):
            bump(keys.setdefault(section, {}), path)
            # attrs 内部键由属性统计负责，避免双计；attrs 对象本身仍统计。
            if path not in known and not (section == "payload" and path.startswith("attrs.")):
                bump(out["unknown_fields"], f"{kind}.{section}.{path}")
    for payload in frames.values():
        attrs = payload.get("attrs")
        attributes = list(attrs) if isinstance(attrs, dict) else []
        if attrs is not None and not isinstance(attrs, dict): out["stats"]["bad_attrs"] += 1
        if kind == "ATTR":
            if isinstance(payload.get("key"), str): attributes.append(payload["key"])
            else: out["stats"]["bad_attrs"] += 1
        for key in attributes:
            bump(out["attribute_keys"], key)
            if key not in ATTRIBUTE_KEYS: bump(out["unknown_attribute_keys"], key)
        if kind == "DOCHEAD" and isinstance(payload.get("docType"), str): bump(out["document_types"], payload["docType"])
    observe(out, kind, head, frames)


def inspect_schema(path):
    """计数均为出现次数；成功观察（即使有坏行/未知类型）退出0，文件读取失败由CLI返回3。"""
    out = {"ok": True, "schema_version": 1, "baseline": "OptoLint parser vocabulary; not a complete or real-sample-verified eprj3 specification",
           "known_record_types": sorted(PAYLOAD_FIELDS), "stats": {"files": 0, "lines": 0, "records": 0, "bad_lines": 0, "blank_lines": 0, "bad_attrs": 0, "tombstone_records": 0},
           "files": [], "record_types": {}, "document_types": {}, "field_keys": {}, "attribute_keys": {},
           "unknown_record_types": {}, "unknown_fields": {}, "unknown_attribute_keys": {},
           "netlist": {"record_types": {}, "field_keys": {}, "names": {}, "invalid_names": 0, "keyed_pad_ids": 0},
           "coordinates": {"policy": "Raw observations only; missing units remain unknown; no conversion or inference",
                           "fields": {}, "point_fields": {}, "unit_declarations": {}}}
    for name, lines in source_lines(path):
        stats = {"path": name, "lines": 0, "records": 0, "bad_lines": 0, "blank_lines": 0, "tombstone_records": 0}
        for line in lines:
            stats["lines"] += 1
            if not line.strip(): stats["blank_lines"] += 1; continue
            if parse_tombstone_line(line) is not None: stats["tombstone_records"] += 1; continue
            try: rec = parse_probe_line(line)
            except RecursionError: rec = None  # 深嵌套JSON在批量探针层计坏行,不中断整批扫描
            if rec is None:
                stats["bad_lines"] += 1; continue
            stats["records"] += 1
            _record(out, *rec)
        out["files"].append(stats)
        out["stats"]["files"] += 1
        for key in ("lines", "records", "bad_lines", "blank_lines", "tombstone_records"): out["stats"][key] += stats[key]
    out["unknown_record_count"] = sum(out["unknown_record_types"].values())
    out["unknown_field_count"] = sum(out["unknown_fields"].values())
    out["unknown_attribute_count"] = sum(out["unknown_attribute_keys"].values())
    return out
