"""光窗Keepout区内有元件/走线检出（坐标mm）。check(components,nets,params)->list[{level,code,refdes,net,message}]。
params keepout/keepouts/optical_window:{x_min,y_min,x_max,y_max}或{x,y,w,h}单个或列表，未给不检；keepout_exempt豁免位号（如D1）。
nets=[{name,segments:[{x1,y1,x2,y2}|{start,end}|{points}]}]或{网名:{segments}}。"""
from rules._inputs import component_list, coordinate, items, mapping, names, net_list, number


def _rects(params):
    raw = (params.get("keepout") or params.get("keepouts")
           or params.get("optical_window") or params.get("keepout_rect"))
    out = []
    for r in items(raw):
        if not isinstance(r, dict): continue
        keys = ("x_min", "y_min", "x_max", "y_max") if "x_min" in r else ("x", "y", "w", "h")
        x0, y0, x1, y1 = (number(r.get(k)) for k in keys)
        if None in (x0, y0, x1, y1): continue
        if "x_min" not in r: x1, y1 = number(x0 + x1), number(y0 + y1)
        if x1 is None or y1 is None: continue
        out.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
    return out

def _hits(x1, y1, x2, y2, rect):
    """Liang-Barsky：线段与矩形（含边界、穿过）相交。"""
    rx0, ry0, rx1, ry1 = rect; dx, dy, t0, t1 = x2 - x1, y2 - y1, 0.0, 1.0
    if number(dx) is None or number(dy) is None: return False
    for p, q in ((-dx, x1 - rx0), (dx, rx1 - x1), (-dy, y1 - ry0), (dy, ry1 - y1)):
        if p == 0:
            if q < 0: return False
        elif p < 0:
            t0 = max(t0, q / p)
        else:
            t1 = min(t1, q / p)
        if t0 > t1: return False
    return True

def _segments(nets):
    for node in net_list(nets):
        for s in items(node.get("segments") or node.get("traces")):
            if not isinstance(s, dict): continue
            if "points" in s: pts = s["points"]
            elif "start" in s: pts = [s["start"], s.get("end")]
            else: pts = [(s.get("x" + i), s.get("y" + i)) for i in "12"]
            if not isinstance(pts, (list, tuple)): continue
            # 只连接原本相邻的有效点，不能越过坏点拼出新的走线。
            for a, b in zip(pts, pts[1:]):
                if not all(isinstance(p, (list, tuple)) and len(p) == 2 for p in (a, b)): continue
                coords = tuple(map(coordinate, (*a, *b)))
                if None not in coords: yield node.get("name") or node.get("net"), *coords

def check_with_state(components, nets, params=None):
    params = mapping(params); rects, exempt, alerts = _rects(params), names(params.get("keepout_exempt")), []; judged = 0
    if not rects: return [], [{"code": "KEEPOUT_NO_RECT", "reason": "未给keepout/optical_window矩形,光窗未签核(skipped非clean)"}]
    for c in component_list(components):
        ref, x, y = c.get("refdes"), coordinate(c.get("x")), coordinate(c.get("y")); judged += x is not None and y is not None
        if ref not in exempt and x is not None and y is not None and any(
                rx0 <= x <= rx1 and ry0 <= y <= ry1 for rx0, ry0, rx1, ry1 in rects):
            alerts.append({"level": "error", "code": "KEEPOUT_COMPONENT",
                           "refdes": ref, "net": None, "message":
                           f"元件 {ref} 位于光窗 Keepout 区内({x},{y})，会遮挡光路，请移出"})
    for net, x1, y1, x2, y2 in _segments(nets):
        judged += 1
        if any(_hits(x1, y1, x2, y2, r) for r in rects):
            alerts.append({"level": "error", "code": "KEEPOUT_TRACE",
                           "refdes": None, "net": net, "message":
                           f"网络 {net} 走线穿过光窗 Keepout 区({x1},{y1})->({x2},{y2})，请绕行"})
    return alerts, ([] if judged else [{"code": "KEEPOUT_NO_GEOMETRY", "reason": "有keepout矩形但无元件坐标/走线段可判,未签核(skipped非clean)"}])
def check(components, nets, params=None): return check_with_state(components, nets, params)[0]
