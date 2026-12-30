"""提取 .eprj3 网络几何。坐标默认 PCB mil。PAD_NET 参考 Apache-2.0 format-skill：componentId/padNum/padId 只在 keyed id 里，载荷 padNet；合成别名兼容。"""
import json, math; from itertools import combinations; from pathlib import Path
try: from .eprj3_loader import SOURCE_SUFFIXES, load_components, parse_record_line
except ImportError: from eprj3_loader import SOURCE_SUFFIXES, load_components, parse_record_line
def _g(p, *keys): return next((p[k] for k in keys if p.get(k) is not None), None)
def _pts(p):
    raw = _g(p, "points", "polygon", "vertices", "path") or []
    pts = [(float(q[0]), float(q[1])) for q in raw if isinstance(q, (list, tuple)) and len(q) >= 2]
    if not pts and _g(p, "x1", "startX") is not None:
        pts = [(float(_g(p, "x1", "startX")), float(_g(p, "y1", "startY"))), (float(_g(p, "x2", "endX")), float(_g(p, "y2", "endY")))]
    return pts
def _len(pts): return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:]))
def _area(pts): return None if len(pts) < 3 else abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) / 2.0
def extract_net_geometry(project_dir, unit_scale_mm=0.0254):
    """返回 {assumptions,pin_nets,nets,component_spacing,copper_regions,stats}。"""
    root = Path(project_dir); comps = load_components(root)["components"] if root.is_dir() else []
    by_id = {c["id"]: c for c in comps}; pin_nets, nets, copper = [], {}, []
    stats = {"files": 0, "records": 0, "bad_lines": 0}
    def net(name):
        return nets.setdefault(name or "?", {"pins": [], "segments": [], "trace_length_mm": 0.0})
    for path in sorted(root.rglob("*")) if root.is_dir() else []:
        if path.suffix not in SOURCE_SUFFIXES or not path.is_file(): continue
        stats["files"] += 1
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip(): continue
            rec = parse_record_line(line)
            if rec is None:
                stats["bad_lines"] += 1; continue
            stats["records"] += 1; head, p = rec
            kind, name = head["type"], _g(p, "padNet", "netName", "name", "net")
            if kind == "PAD_NET":
                cid = _g(p, "componentId", "parentId", "component_id")
                pad_num, pad_id = _g(p, "pinNumber", "pin", "padNumber", "pad", "padNum"), head.get("id")
                if cid is None and isinstance(pad_id, str) and pad_id.startswith("["):
                    try: seg = json.loads(pad_id)
                    except json.JSONDecodeError: seg = []
                    if len(seg) >= 3 and seg[0] == "PAD_NET": cid, pad_num = seg[1], seg[2]
                    if len(seg) >= 4: pad_id = seg[3]
                pin = {"component_id": cid, "refdes": (by_id.get(cid) or {}).get("refdes"),
                       "pin": pad_num, "net": name, "pad_id": pad_id}
                pin_nets.append(pin); net(name)["pins"].append(pin)
            elif kind == "NET": net(name)
            elif kind in ("LINE", "WIRE"):
                pts = _pts(p)
                if len(pts) >= 2:
                    length, n = _len(pts) * unit_scale_mm, net(name)
                    n["trace_length_mm"] += length
                    n["segments"].append({"layerId": p.get("layerId"), "points": pts, "length_mm": length,
                                          "source_file": str(path.relative_to(root))})
            elif kind in ("POLY", "FILL", "POUR", "POURED"):  # PCB 走线=FILL 闭合薄多边形，铺铜=POUR/POURED
                pts, area = _pts(p), _area(_pts(p))
                copper.append({"id": head["id"], "net": name, "layerId": p.get("layerId"), "points": pts,
                               "area_mm2": None if area is None else area * unit_scale_mm ** 2,
                               "placeholder": True, "note": "仅轮廓占位，未算实际铺铜填充/挖空/避让"})
    placed = [c for c in comps if isinstance(c.get("x"), (int, float)) and isinstance(c.get("y"), (int, float))]
    spacing = [{"a": a["refdes"] or a["id"], "b": b["refdes"] or b["id"], "distance_mm": math.hypot(a["x"] - b["x"], a["y"] - b["y"]) * unit_scale_mm} for a, b in combinations(placed, 2)]
    spacing.sort(key=lambda s: s["distance_mm"])
    return {"assumptions": {"coordinate_unit": "mil (assumed)", "unit_scale_mm": unit_scale_mm},
            "pin_nets": pin_nets, "nets": nets, "component_spacing": spacing,
            "copper_regions": copper, "stats": stats}
