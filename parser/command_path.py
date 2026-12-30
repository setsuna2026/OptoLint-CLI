"""R/L/ARC 命令路径解析（真板 path/ploys/pourFill 字段）。"""
import math


def number(value):
    if isinstance(value, bool): return None
    try: result = float(value)
    except (ValueError, TypeError, OverflowError): return None
    return None if not math.isfinite(result) else (value if type(value) is int else result)


def _nums(values):
    out = [number(v) for v in values]
    return None if None in out else out


def command_points(raw):
    """命令路径→点列：R/ELLIPSE 矩形、L 直线段、ARC 只取终点（弦近似）。"""
    if isinstance(raw, (list, tuple)) and len(raw) == 1 and isinstance(raw[0], (list, tuple)):
        raw = raw[0]  # POUR/ploys 的 [["R",...]] 嵌套一层
    if not isinstance(raw, (list, tuple)) or not raw: return None
    if isinstance(raw[0], str):
        cmd, args = raw[0].upper(), _nums(raw[1:])
        if args is None or len(args) < 3: return None
        if cmd in ("R", "RECT", "ELLIPSE") and len(args) >= 4:
            x1, y_top, x2, height = args[:4]  # 真板语义 [x1,y_top,x2,height]
            return [(x1, y_top - height), (x2, y_top - height), (x2, y_top), (x1, y_top)]
        if cmd == "CIRCLE":
            cx, cy, r = args[:3]
            return [(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)]
        return None
    out, i = [], 0  # 扁平路径 [x,y,"L",x,y,...,"ARC",角度,x,y]（pourFill.path）
    while i < len(raw):
        if isinstance(raw[i], str):
            cmd = raw[i].upper(); i += 1
            if cmd == "ARC": i += 1  # 跳过圆心角，只取终点
            elif cmd not in ("L", "M"): return None
            continue
        pair = _nums(raw[i:i + 2])
        if pair is None or len(pair) < 2: return None
        out.append(tuple(pair)); i += 2
    return out or None


