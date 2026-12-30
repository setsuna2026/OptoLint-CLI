"""安全读取坐标；命令路径及坏点整体跳过，避免跨坏点拼接几何。"""
import math


def get(payload, *keys):
    return next((payload[k] for k in keys if payload.get(k) is not None), None)


def number(value):
    if isinstance(value, bool): return None
    try: result = float(value)
    except (ValueError, TypeError, OverflowError): return None
    if not math.isfinite(result): return None
    return value if type(value) is int else result


def points(payload):
    raw = get(payload, "points", "polygon", "vertices", "path")
    if raw is None or raw == []:
        raw = [[get(payload, "x1", "startX"), get(payload, "y1", "startY")],
               [get(payload, "x2", "endX"), get(payload, "y2", "endY")]]
    if not isinstance(raw, (list, tuple)): return []
    out = []
    for point in raw:
        if isinstance(point, dict): pair = (point.get("x"), point.get("y"))
        elif isinstance(point, (list, tuple)) and len(point) == 2: pair = point
        else: return []  # R/CIRCLE/L/ARC 等命令数组不按点坐标解释
        pair = tuple(number(value) for value in pair)
        if None in pair: return []
        out.append(pair)
    return out


def length(points):
    return sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(points, points[1:]))


def area(points):
    if len(points) < 3: return None
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))) / 2
