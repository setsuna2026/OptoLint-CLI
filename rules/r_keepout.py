"""光窗Keepout区内有元件/走线检出（坐标mm）。check(components,nets,params)->list[{level,code,refdes,net,message}]。
params keepout/keepouts/optical_window:{x_min,y_min,x_max,y_max}或{x,y,w,h}单个或列表，未给不检；keepout_exempt豁免位号（如D1）。
nets=[{name,segments:[{x1,y1,x2,y2}|{start,end}|{points}]}]或{网名:{segments}}。"""

def _rects(params):
    raw = (params.get("keepout") or params.get("keepouts")
           or params.get("optical_window") or params.get("keepout_rect"))
    out = []
    for r in (raw if isinstance(raw, list) else [raw] if raw else []):
        x0, y0, x1, y1 = (r["x_min"], r["y_min"], r["x_max"], r["y_max"]) \
            if "x_min" in r else (r["x"], r["y"], r["x"] + r["w"], r["y"] + r["h"])
        out.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
    return out

def _hits(x1, y1, x2, y2, rect):
    """Liang-Barsky：线段与矩形（含边界、穿过）相交。"""
    rx0, ry0, rx1, ry1 = rect
    dx, dy, t0, t1 = x2 - x1, y2 - y1, 0.0, 1.0
    for p, q in ((-dx, x1 - rx0), (dx, rx1 - x1), (-dy, y1 - ry0), (dy, ry1 - y1)):
        if p == 0:
            if q < 0:
                return False
        elif p < 0:
            t0 = max(t0, q / p)
        else:
            t1 = min(t1, q / p)
        if t0 > t1:
            return False
    return True

def _segments(nets):
    items = nets.items() if isinstance(nets, dict) else (
        (n.get("name") or n.get("net"), n) for n in (nets or [])
        if isinstance(n, dict))
    out = []
    for net, node in items:
        for s in (node.get("segments") or node.get("traces") or []) \
                if isinstance(node, dict) else []:
            if "points" in s:
                pts = s["points"]
                out += [(net, *pts[i], *pts[i + 1]) for i in range(len(pts) - 1)]
            elif "start" in s:
                out.append((net, *s["start"], *s["end"]))
            else:
                out.append((net, s["x1"], s["y1"], s["x2"], s["y2"]))
    return out

def check(components, nets, params=None):
    params = params or {}
    rects, exempt, alerts = _rects(params), set(params.get("keepout_exempt") or []), []
    for c in components or []:
        ref, x, y = c.get("refdes"), c.get("x"), c.get("y")
        if ref not in exempt and x is not None and y is not None and any(
                rx0 <= x <= rx1 and ry0 <= y <= ry1 for rx0, ry0, rx1, ry1 in rects):
            alerts.append({"level": "error", "code": "KEEPOUT_COMPONENT",
                           "refdes": ref, "net": None, "message":
                           f"元件 {ref} 位于光窗 Keepout 区内({x},{y})，会遮挡光路，请移出"})
    for net, x1, y1, x2, y2 in _segments(nets):
        if any(_hits(x1, y1, x2, y2, r) for r in rects):
            alerts.append({"level": "error", "code": "KEEPOUT_TRACE",
                           "refdes": None, "net": net, "message":
                           f"网络 {net} 走线穿过光窗 Keepout 区({x1},{y1})->({x2},{y2})，请绕行"})
    return alerts
