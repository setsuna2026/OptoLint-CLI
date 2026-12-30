"""电源模块/稳压器识别(WO-B17b):其 IN+/IN- 是电源输入脚而非运放
同相/反相端(R4 MP1584:IN+=SYS_IN、IN-=GND 被误判 TIA)。型号语义
或反相端落电源/地网任一成立即非 TIA 候选。"""
import re

from rules._inputs import as_text

_PWR_DEV = re.compile(r"regulator|converter|buck|boost|dc[-_/ ]?dc|\bldo\b|"
                      r"power[_ ]?module|电源模块|稳压器|降压|升压|mp1584", re.I)
_PWR_NET = re.compile(r"^(GND|AGND|DGND|PGND|VCC|VDD|AVDD|DVDD|VBAT|VBUS|"
                      r"VIN|VOUT|SYS_IN|\d+V\d*|V\d+V\d*)([_+\-/].*)?$", re.I)


def power_skip(comp, in_n_net):
    """疑电源模块返回 skip 条目,否则 None。"""
    text = " ".join(as_text(comp.get(k) or "")
                    for k in ("kind", "type", "model", "role"))
    if not (_PWR_DEV.search(text) or _PWR_NET.match(str(in_n_net))):
        return None
    return {"code": "TIA_POWER_MODULE_SKIPPED",
            "reason": f"{comp.get('refdes')} 疑电源模块/稳压器"
            "(IN+/IN-为电源脚或反相端落电源/地网),非TIA运放未签核"}
