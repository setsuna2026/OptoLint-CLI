"""解析 .eprj3 输出元件表。帧格式参考 MIT eprj3.js 与 Apache-2.0 easyeda-format-skill 自行实现：{type,id,ticket}||{载荷}|，DOCHEAD 无 id，载荷可含 ||，三段帧回拼。两遍扫描挂 ATTR，同 id 合并，坏行计数跳过。"""
import json, sys; from pathlib import Path
SOURCE_SUFFIXES = {".esch2", ".epcb2", ".epan2"}; REFDES_KEYS = ("Designator", "位号", "Reference", "RefDes")
MODEL_KEYS = ("Manufacturer Part", "型号", "MPN", "DeviceName", "Value", "值")

def parse_record_line(line):
    line = line.rstrip("\r\n")
    if not line.endswith("|") or "||" not in line: return None
    parts = line[:-1].split("||")
    try: head = json.loads(parts[0])
    except json.JSONDecodeError: return None
    if not isinstance(head, dict) or "type" not in head: return None
    if "id" not in head and head["type"] != "DOCHEAD": return None  # DOCHEAD 无 id
    for i in range(1, len(parts)):  # 载荷内 || 或三段帧：逐段回拼找可解析载荷
        try: payload = json.loads("||".join(parts[i:]))
        except json.JSONDecodeError: continue
        if isinstance(payload, dict): return head, payload
    return None

def _decode_attrs(attrs):  # format-skill: attrs 固定键为逐键 JSON 字符串
    out = {}
    for k, v in attrs.items():  # 逐键解码
        if isinstance(v, str) and v[:1] in "[{\"":
            try: v = json.loads(v)
            except json.JSONDecodeError: pass
        out[k] = v
    return out

def _merge(comps, cid, payload, source, stats):
    attrs = payload.get("attrs")
    if attrs is not None and not isinstance(attrs, dict): stats["bad_attrs"] += 1; attrs = {}
    comp = comps.setdefault(cid, {"id": cid, "partId": None, "x": None, "y": None, "rotation": None, "attrs": {}, "source_file": source})
    for f in ("partId", "x", "y", "rotation"):
        if payload.get(f) is not None: comp[f] = payload[f]
    comp["attrs"].update(_decode_attrs(attrs or {}))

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
        comp["refdes"] = next((a[k] for k in REFDES_KEYS if isinstance(a.get(k), str) and a[k]), None)
        comp["model"] = next((a[k] for k in MODEL_KEYS if isinstance(a.get(k), str) and a[k]), comp["partId"])
    out.sort(key=lambda c: (c["refdes"] is None, c["refdes"] or ""))
    return {"components": out, "stats": stats}

if __name__ == "__main__": print(json.dumps(load_components(sys.argv[1]), ensure_ascii=False, indent=2))
