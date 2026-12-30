"""封装焊盘局部坐标 -> 器件放置后的绝对坐标（与工程坐标同单位，PCB 为 mil）。

FOOTPRINT 文档内 PAD 记录给 centerX/centerY 局部坐标，器件 attrs.Footprint
为封装 uuid、rotation/angle 为放置角。无封装/焊盘数据时返回 None，不编造。
"""
import math
try: from .geometry_fields import number
except ImportError: from geometry_fields import number


def collect_pad(pads, document, payload):
    """pads={封装uuid:{焊盘号:(x,y)}}；仅 FOOTPRINT 文档的 PAD 记录。"""
    if document.get("docType") != "FOOTPRINT":
        return
    x, y = number(payload.get("centerX")), number(payload.get("centerY"))
    num = payload.get("num")
    if x is None or y is None or num is None or not document.get("uuid"):
        return
    pads.setdefault(document["uuid"], {})[str(num)] = (x, y)


def pin_xy(pads, comp, pin):
    """器件 comp 的 pin 焊盘绝对坐标；数据不全返回 None。"""
    if not comp or comp.get("x") is None or comp.get("y") is None:
        return None
    fp = (comp.get("attrs") or {}).get("Footprint")
    local = (pads.get(fp) or {}).get(str(pin))
    if local is None:
        return None
    ang = math.radians(number(comp.get("rotation")) or 0.0)
    lx, ly = local
    return (comp["x"] + lx * math.cos(ang) - ly * math.sin(ang),
            comp["y"] + lx * math.sin(ang) + ly * math.cos(ang))
