"""把同一工程的原始坐标统一为毫米，保留已有的毫米字段。"""
import math

UNIT_MM = {"mm": 1, "mil": 0.0254, "in": 25.4, "inch": 25.4}
RECT_KEYS = ("keepout", "keepouts", "optical_window", "keepout_rect")


def unit_scale_mm(params, assumptions=None):
    unit = params.get("coord_unit")
    if unit:
        scale = UNIT_MM.get(str(unit).lower())
        if scale is None:
            raise ValueError(f"未知坐标单位 {unit}")
        return scale
    return (assumptions or {}).get("unit_scale_mm", 1)


def _mm(value, scale):
    # 毫米整数保持整数，避免改变包含原坐标的告警文本。
    if type(value) is int and scale == 1:
        return value
    try:
        result = float(value) * scale
    except (ValueError, TypeError, OverflowError):
        return None
    return result if math.isfinite(result) and not isinstance(value, bool) else None


def xy(item, scale):
    out = dict(item)
    for k in ("x", "y"):
        if k + "_mm" in item:
            out[k] = _mm(item[k + "_mm"], 1)
        elif k in item:
            out[k] = _mm(item[k], scale)
    return out


def _rectangle(r, scale):
    bounds = ("x_min", "y_min", "x_max", "y_max")
    keys = bounds if "x_min" in r else ("x", "y", "w", "h")
    values = [_mm(r.get(k), scale) for k in keys]
    if None in values:
        raise ValueError("光窗矩形缺少有效的坐标或尺寸")
    if keys == bounds:
        return dict(zip(keys, values))
    x, y, w, h = values
    return {"x_min": x, "y_min": y, "x_max": x + w, "y_max": y + h}


def normalize_windows(params, scale):
    rects = next((params[k] for k in RECT_KEYS if params.get(k)), None)
    if rects:
        for k in RECT_KEYS:
            params.pop(k, None)
        params["keepout"] = [_rectangle(r, scale) for r in (rects if isinstance(rects, list) else [rects])]


def segments(raw, scale):
    for segment in raw or []:
        if not isinstance(segment, dict):
            continue
        s = dict(segment)
        if "points" in s:
            points = s["points"]
        elif "start" in s:
            points = [s.pop("start"), s.pop("end", None)]
        else:
            points = [[s.pop("x" + i, None), s.pop("y" + i, None)] for i in "12"]
        # 不跨过无效点拼接线段，避免凭空产生穿越光窗的走线。
        if not points or not all(isinstance(p, (list, tuple)) and len(p) >= 2 for p in points):
            continue
        s["points"] = [[_mm(x, scale), _mm(y, scale)] for x, y, *_ in points]
        if len(points) > 1 and all(None not in point for point in s["points"]):
            yield s
