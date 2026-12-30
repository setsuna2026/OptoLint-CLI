"""解析 .eprj3 工程目录，输出元件表 JSON（格式见 research/03-eprj3-api.md）。
记录行 {"type":..,"ticket":..,"id":"16位hex"}||{载荷}|；COMPONENT 含
partId/x/y/rotation，位号/型号是 ATTR 行（key/value/parentId）。坏行跳过计数。"""
import json, sys
from pathlib import Path
SOURCE_SUFFIXES = {".esch2", ".epcb2", ".epan2"}
REFDES_KEYS = ("Designator", "位号", "Reference", "RefDes")
MODEL_KEYS = ("Manufacturer Part", "型号", "MPN", "Value", "值")

def parse_record_line(line):
    """一行 -> (head, payload)；格式不对返回 None。"""
    line = line.rstrip("\r\n")
    if not line.endswith("|") or "||" not in line:
        return None
    try:
        head, payload = (json.loads(s) for s in line[:-1].split("||", 1))
    except json.JSONDecodeError:
        return None
    ok = isinstance(head, dict) and isinstance(payload, dict)
    return (head, payload) if ok and "type" in head and "id" in head else None

def load_components(project_dir):
    """遍历工程目录下源码文件，返回 {components, stats}。"""
    root, comps = Path(project_dir), {}
    stats = {"files": 0, "records": 0, "bad_lines": 0}
    for path in sorted(root.rglob("*")):
        if path.suffix not in SOURCE_SUFFIXES or not path.is_file():
            continue
        stats["files"] += 1
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            rec = parse_record_line(line)
            if rec is None:
                stats["bad_lines"] += 1
                continue
            stats["records"] += 1
            head, payload = rec
            if head["type"] == "COMPONENT":
                comps[head["id"]] = {"id": head["id"],
                    "partId": payload.get("partId"), "x": payload.get("x"),
                    "y": payload.get("y"), "rotation": payload.get("rotation"),
                    "attrs": dict(payload.get("attrs") or {}),
                    "source_file": str(path.relative_to(root))}
            elif head["type"] == "ATTR" and "key" in payload:
                comp = comps.get(payload.get("parentId"))
                if comp is not None:
                    comp["attrs"][payload["key"]] = payload.get("value")
    out = []
    for comp in comps.values():
        attrs = comp["attrs"]
        comp["refdes"] = next((attrs[k] for k in REFDES_KEYS if attrs.get(k)), None)
        comp["model"] = next((attrs[k] for k in MODEL_KEYS if attrs.get(k)),
                              comp["partId"])
        out.append(comp)
    out.sort(key=lambda c: (c["refdes"] is None, c["refdes"] or ""))
    return {"components": out, "stats": stats}

if __name__ == "__main__":
    print(json.dumps(load_components(sys.argv[1]), ensure_ascii=False, indent=2))
