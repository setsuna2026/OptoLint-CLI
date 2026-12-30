"""兼容真实 PAD_NET keyed id 与合成记录别名，拒绝无效标识符。"""
import json
try: from .geometry_fields import get
except ImportError: from geometry_fields import get


def pad_pin(head, payload, by_id, stats=None):
    cid = get(payload, "componentId", "parentId", "component_id")
    pin = get(payload, "pinNumber", "pin", "pinName", "padNumber", "pad", "padNum")
    pad_id = head.get("id")
    if isinstance(pad_id, str) and pad_id.startswith("["):
        try: keyed = json.loads(pad_id)
        except json.JSONDecodeError: keyed = None
        if isinstance(keyed, list) and len(keyed) >= 3 and keyed[0] == "PAD_NET":
            if cid is None: cid = keyed[1]
            if pin is None: pin = keyed[2]
            if len(keyed) >= 4: pad_id = keyed[3]
    if type(cid) not in (str, int) or type(pin) not in (str, int) or cid == "" or pin == "":
        if stats is not None: stats["dropped_pad_net"] = stats.get("dropped_pad_net", 0) + 1
        return None
    return {"component_id": cid, "refdes": (by_id.get(cid) or {}).get("refdes"),
            "pin": pin, "pad_id": pad_id}
