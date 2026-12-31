"""封装焊盘局部坐标 -> 器件放置后的绝对坐标（与工程坐标同单位，PCB 为 mil）。

FOOTPRINT 文档内 PAD 记录给 centerX/centerY 局部坐标，器件 attrs.Footprint
为封装 uuid、rotation/angle 为放置角。无封装/焊盘数据时返回 None，不编造。

底层件（layerId=2）镜像约定（WO-B105 实测）：先对局部 y 取负再按放置角
旋转，即 R(θ)(lx,-ly)。证据：外部 10 板 5 板有底层件共 13 个、45 脚，
其中与现行无镜像公式预测差 >5mil 的判别脚 21 个（Q4 CN3 pin2 θ=90°、
R2 JP1/JP2 20 脚 θ=180°），同网走线端点距 R(θ)(lx,-ly) 预测均
≤0.04mil，无镜像公式差 42.77-100.04mil；其余候选（R(-θ)(lx,-ly) 只在
θ=180° 与之重合、R(-θ)(-lx,ly)/R(-θ)(lx,ly) 只在 θ=90° lx≈0 时重合）
均不能同时解释两板。ly=0 的底层脚（Q3/Q5/S1 电池座等）镜像前后同点。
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
    if number(comp.get("layerId")) == 2:  # 底层镜像:局部 y 取负后再旋转
        ly = -ly
    return (comp["x"] + lx * math.cos(ang) - ly * math.sin(ang),
            comp["y"] + lx * math.sin(ang) + ly * math.cos(ang))
