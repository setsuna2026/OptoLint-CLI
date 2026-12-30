"""安全读取坐标；解析 R/L/ARC 命令路径与 ploys/pourFill 字段，坏点整体跳过。"""
import math


def get(payload, *keys):
    return next((payload[k] for k in keys if payload.get(k) is not None), None)


def number(value):
    if isinstance(value, bool): return None
    try: result = float(value)
    except (ValueError, TypeError, OverflowError): return None
    if not math.isfinite(result): return None
    return value if type(value) is int else result


def _nums(values):
    out = [number(v) for v in values]
    return None if None in out else out


def _command(raw):
    """命令路径→点列：R/ELLIPSE 矩形、L 直线段、ARC 只取终点（弦近似）。"""
    if isinstance(raw, (list, tuple)) and len(raw) == 1 and isinstance(raw[0], (list, tuple)):
        raw = raw[0]  # POUR/ploys 的 [[\"R\",...]] 嵌套一层
    if not isinstance(raw, (list, tuple)) or not raw: return None
    if isinstance(raw[0], str):
        cmd, args = raw[0].upper(), _nums(raw[1:])
        if args is None: return None
        if cmd in ("R", "RECT", "ELLIPSE") and len(args) >= 4:
            x1, y1, x2, y2 = args[:4]
            return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
        if cmd == "CIRCLE" and len(args) >= 3:
            cx, cy, r = args[:3]
            return [(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)]
        return None
    # 扁平路径 [x,y,\"L\",x,y,...,\"ARC\",角度,x,y]（pourFill.path）
    out, i = [], 0
    while i < len(raw):
        token = raw[i]
        if isinstance(token, str):
            cmd = token.upper(); i += 1
            if cmd == "ARC": i += 1  # 跳过圆心角，只取终点
            elif cmd not in ("L", "M"): return None
            continue
        pair = _nums(raw[i:i + 2])
        if pair is None or len(pair) < 2: return None
        out.append(tuple(pair)); i += 2
    return out or None


def points(payload):
    raw = get(payload, "points", "polygon", "vertices", "path", "ploys")
    if raw is None and isinstance(payload.get("pourFill"), list):
        fills = [f for f in payload["pourFill"] if isinstance(f, dict) and f.get("path")]
        fill = next((f for f in fills if f.get("fill")), fills[0] if fills else None)
        paths = fill["path"] if fill else []
        raw = paths[0] if paths and isinstance(paths[0], (list, tuple)) else paths
    if raw is None or raw == []:
        raw = [[get(payload, "x1", "startX"), get(payload, "y1", "startY")],
               [get(payload, "x2", "endX"), get(payload, "y2", "endY")]]
    if not isinstance(raw, (list, tuple)): return []
    cmd = _command(raw)
    if cmd is not None:
        matrix = _nums(payload["matrix"]) if isinstance(payload.get("matrix"), (list, tuple)) else None
        if matrix and len(matrix) == 6:  # ploys 局部坐标 + [sx,0,tx,0,sy,ty]
            sx, _, tx, _, sy, ty = matrix
            cmd = [(x * sx + tx, y * sy + ty) for x, y in cmd]
        return cmd
    out = []
    for point in raw:
        if isinstance(point, dict): pair = (point.get("x"), point.get("y"))
        elif isinstance(point, (list, tuple)) and len(point) == 2: pair = point
        else: return []
        pair = tuple(number(value) for value in pair)
        if None in pair: return []
        out.append(pair)
    return out


def length(points):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:]))


def area(points):
    if len(points) < 3: return None
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))) / 2
