"""DECOUPLE 电容分类：容值解析、连接器/模组锚点识别（WO-B12b）。"""
import re
from rules._inputs import part_text

CONN = re.compile(r"^(J|CN|BT|USB)\d", re.I)
MODULE = re.compile(r"ESP32|MINI|MODULE|模组|L76K|SIM\d|NEO-|A9G|BC2\d", re.I)


_UUID = re.compile(r"\b[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\b|\b[0-9a-fA-F]{8,}\b")


def cap_f(comp):
    """容值(F)：显式值串优先，其次型号三位码(104=100nF/475=4.7uF/226=22uF/330=33pF)。

    attrs 里的 Device/Footprint 等 uuid 不参与匹配(WO-B43)：先剥 uuid/纯十六进制
    长 token，显式值数字前须非字母数字，避免 uuid 尾部 0f/12f 被误读为 0F/12F。"""
    text = _UUID.sub(" ", part_text(comp, "model", "value", "name"))
    m = re.search(r"(?<![0-9A-Za-z])(\d+(?:\.\d+)?)\s*([pnuµμ]?)F\b", text, re.I)
    if m:
        return float(m[1]) * {"p": 1e-12, "n": 1e-9, "u": 1e-6,
                              "µ": 1e-6, "μ": 1e-6, "": 1.0}[m[2].lower()]
    m = re.search(r"(?<=[A-Z])([1-9][0-9])([0-7])(?=[A-Z])", text)
    return int(m[1]) * 10 ** (int(m[2]) - 12) if m else None


def is_module(comp):
    return bool(MODULE.search(part_text(comp or {}, "model")))


def power_pins(raw):
    """显式 power_pins=[{refdes,x,y,net?}]，缺坐标跳过。"""
    from rules._inputs import items, number
    for p in items(raw):
        if not isinstance(p, dict):
            continue
        x, y = number(p.get("x")), number(p.get("y"))
        if not all(p.get(k) is None or isinstance(p[k], str) for k in ("net", "refdes")):
            continue
        if x is not None and y is not None:
            yield p.get("net"), p.get("refdes"), x, y, "电源引脚"


def anchor_pins(pins, by_ref, is_power):
    """同网 U 位号锚点：有焊盘坐标用电源引脚，否则器件中心。"""
    import re
    from rules._inputs import number
    out = []
    for net, ref, x, y in pins:
        comp = by_ref.get(ref) or {}
        px, py = number(x, number(comp.get("x"))), number(y, number(comp.get("y")))
        if is_power(net) and re.match(r"U\d", str(ref or "")) and px is not None and py is not None:
            out.append((net, ref, px, py, "电源引脚" if x is not None and y is not None else "IC器件中心"))
    return out


def skip_list(non_u, ambig, rf, module, judged, before, dedup_n):
    skips = []
    if non_u: skips.append({"code": "DECOUPLE_NON_U_ANCHOR_SKIPPED", "reason": f"非U位号电源网器件不作锚点(heuristic_no_standard):{','.join(non_u[:12])};去重{before}->{dedup_n},判距电容{judged}个"})
    if ambig: skips.append({"code": "DECOUPLE_ANCHOR_AMBIGUOUS", "reason": f"同网连接器锚点归属不确定未判距:{','.join(map(str, ambig[:12]))}(skipped非clean)"})
    if rf: skips.append({"code": "DECOUPLE_RF_CAP_SKIPPED", "reason": f"<1nF RF/匹配电容不判去耦:{','.join(map(str, rf[:12]))}"})
    if module: skips.append({"code": "DECOUPLE_MODULE_ANCHOR_SKIPPED", "reason": f"模组锚点内部去耦未知未判距:{','.join(map(str, module[:12]))}(skipped非clean)"})
    if not judged: skips.append({"code": "DECOUPLE_NO_CAPS_JUDGED", "reason": f"无电容被判距(覆盖率0),未签核(skipped非clean);去重{before}->{dedup_n}"})
    return skips
