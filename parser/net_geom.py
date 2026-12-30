"""提取网络几何；坐标默认 PCB mil，库图形与未支持的命令路径计数跳过。"""
import math
from itertools import combinations
from pathlib import Path
try:
    from .eprj3_loader import load_components
    from .project_records import iter_records, skip_record
    from .geometry_fields import get as _g, points as _pts, length as _len, area as _area
    from .net_fields import pad_pin
    from .pad_fields import collect_pad, pin_xy
except ImportError:
    from eprj3_loader import load_components
    from project_records import iter_records, skip_record
    from geometry_fields import get as _g, points as _pts, length as _len, area as _area
    from net_fields import pad_pin
    from pad_fields import collect_pad, pin_xy


def extract_net_geometry(project_dir, unit_scale_mm=0.0254):
    """返回 {assumptions,pin_nets,nets,component_spacing,copper_regions,stats}。"""
    root = Path(project_dir)
    loaded = load_components(root) if root.is_dir() else {"components": [], "stats": {}}
    comps = loaded["components"]
    by_id = {c["id"]: c for c in comps}; pin_nets, nets, copper, pads = [], {}, [], {}
    stats = dict(files=0, records=0, bad_lines=0, bad_part_id=loaded["stats"].get("bad_part_id", 0), dropped_pad_net=0, skipped_records={})
    def net(name):
        return nets.setdefault(name or "?", {"pins": [], "segments": [], "trace_length_mm": 0.0})
    for head, p, source, document in iter_records(root, stats) if root.is_dir() else []:
        kind, name = head["type"], _g(p, "padNet", "netName", "name", "net")
        if not isinstance(name, str): name = None
        if document.get("docType") in ("SYMBOL", "FOOTPRINT", "DEVICE", "PANEL"):
            if kind == "PAD": collect_pad(pads, document, p)
            skip_record(stats, kind); continue
        if kind == "PAD_NET":
            pin = pad_pin(head, p, by_id, stats)
            if pin is None: skip_record(stats, kind); continue
            pin["net"] = name
            pin_nets.append(pin); net(name)["pins"].append(pin)
        elif kind == "NET": net(name)
        elif kind in ("LINE", "WIRE", "POLY", "FILL", "POUR", "POURED"):
            pts = _pts(p)
            if not pts or (kind in ("LINE", "WIRE") and len(pts) < 2):
                skip_record(stats, kind); continue
            if kind in ("LINE", "WIRE"):
                length, n = _len(pts) * unit_scale_mm, net(name)
                n["trace_length_mm"] += length
                n["segments"].append({"layerId": p.get("layerId"), "points": pts,
                                      "length_mm": length, "source_file": source})
            else:
                area = _area(pts)
                copper.append({"id": head["id"], "kind": kind, "net": name, "layerId": p.get("layerId"), "points": pts,
                               "area_mm2": None if area is None else area * unit_scale_mm ** 2,
                               "placeholder": True, "note": "仅轮廓占位，未算实际铺铜填充/挖空/避让"})
        else: skip_record(stats, kind)
    for pin in pin_nets:  # 封装文档可能后出现，遍历完回填焊盘绝对坐标
        xy = pin_xy(pads, by_id.get(pin["component_id"]), pin["pin"]); pin.update(zip(("x", "y"), xy)) if xy else None
    placed = [c for c in comps if c.get("x") is not None and c.get("y") is not None]
    spacing = [{"a": a["refdes"] or a["id"], "b": b["refdes"] or b["id"], "distance_mm": math.hypot(a["x"] - b["x"], a["y"] - b["y"]) * unit_scale_mm} for a, b in combinations(placed, 2)]
    spacing.sort(key=lambda s: s["distance_mm"])
    return {"assumptions": {"coordinate_unit": "mil (assumed)", "unit_scale_mm": unit_scale_mm},
            "pin_nets": pin_nets, "nets": nets, "component_spacing": spacing,
            "copper_regions": copper, "stats": stats}
