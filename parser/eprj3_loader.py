"""解析 .eprj3 工程目录输出元件表（格式见 research/03-eprj3-api.md）。
两遍扫描先收 COMPONENT 再挂 ATTR；同 id 合并 attrs；坏行/坏 attrs
计数跳过；目录不存在抛 FileNotFoundError。"""
import json, sys
from pathlib import Path
SOURCE_SUFFIXES = {".esch2", ".epcb2", ".epan2"}
REFDES_KEYS = ("Designator", "位号", "Reference", "RefDes")
MODEL_KEYS = ("Manufacturer Part", "型号", "MPN", "Value", "值")

def parse_record_line(line):
    line = line.rstrip("\r\n")
    if not line.endswith("|") or "||" not in line:
        return None
    try:
        head, payload = (json.loads(s) for s in line[:-1].split("||", 1))
    except json.JSONDecodeError:
        return None
    ok = isinstance(head, dict) and isinstance(payload, dict)
    return (head, payload) if ok and "type" in head and "id" in head else None

def _merge(comps, cid, payload, source, stats):
    attrs = payload.get("attrs")
    if attrs is not None and not isinstance(attrs, dict):
        stats["bad_attrs"] += 1; attrs = {}
    comp = comps.setdefault(cid, {"id": cid, "partId": None, "x": None,
        "y": None, "rotation": None, "attrs": {}, "source_file": source})
    for f in ("partId", "x", "y", "rotation"):
        if payload.get(f) is not None: comp[f] = payload[f]
    comp["attrs"].update(attrs or {})

def load_components(project_dir):
    root = Path(project_dir)
    if not root.is_dir(): raise FileNotFoundError(f"工程目录不存在: {root}")
    comps, pending = {}, []
    stats = dict(files=0, records=0, bad_lines=0, bad_attrs=0, orphan_attrs=0)
    for path in sorted(root.rglob("*")):
        if path.suffix not in SOURCE_SUFFIXES or not path.is_file(): continue
        stats["files"] += 1
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip(): continue
            rec = parse_record_line(line)
            if rec is None: stats["bad_lines"] += 1; continue
            stats["records"] += 1; head, payload = rec
            if head["type"] == "COMPONENT":
                _merge(comps, head["id"], payload, str(path.relative_to(root)), stats)
            elif head["type"] == "ATTR" and "key" in payload:
                pending.append((payload.get("parentId"), payload["key"], payload.get("value")))
    for pid, key, value in pending:
        if pid in comps: comps[pid]["attrs"][key] = value
        else: stats["orphan_attrs"] += 1
    out = list(comps.values())
    for comp in out:
        a = comp["attrs"]
        comp["refdes"] = next((a[k] for k in REFDES_KEYS if a.get(k)), None)
        comp["model"] = next((a[k] for k in MODEL_KEYS if a.get(k)), comp["partId"])
    out.sort(key=lambda c: (c["refdes"] is None, c["refdes"] or ""))
    return {"components": out, "stats": stats}

if __name__ == "__main__":
    print(json.dumps(load_components(sys.argv[1]), ensure_ascii=False, indent=2))
