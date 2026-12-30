"""规则: TIA 高阻节点保护环/铺铜挖空检查(纯函数,无 IO)。VREF 类参考电压网
不判(显式列名除外)。nets: dict 列表或 {网名:[引脚]/dict}。"""
import re
from rules._inputs import component_list, mapping, names, net_list, net_refs, pin_map
from rules._pd import is_photodiode

_HI = re.compile(r"TIA[_-]?IN|(?<![A-Z0-9])IN[-_]|SUMMING|HIGH[_-]?Z|高阻|PD[_-]?IN|PHOTO(?!RESISTOR|[_-]?RES)", re.I)
# 光敏电阻分压节点(WO-B17 R3 PHOTORESISTOR:光敏电阻+10k到GND)阻抗10k量级,
# 非TIA高阻求和节点,保护环非必需;params显式列名时仍判。
_LDR = re.compile(r"PHOTO[_-]?RESISTOR|\bLDR\b|光敏电阻", re.I)
_PWR = re.compile(r"^(GND|AGND|DGND|PGND|VCC|VDD|AVDD|DVDD|VBAT|VBUS|VUSB|VSYS|VIN|VOUT|3V3|5V|1V8|\d+V\d*|V\d+V\d*)([_+\-/].*)?$", re.I)
_REF = re.compile(r"VREF|V[_-]?REF|REF[_-]?V|REFERENCE|基准|参考电压", re.I)


def _name(net): return str(net.get("name") or net.get("net") or "")




def _warn(code, net, refs, message):
    return {"level": "warning", "code": code,
            "refdes": sorted(refs)[0] if refs else None,
            "net": _name(net) or None, "message": message}


def check_with_state(components, nets, params=None):
    params, nets = mapping(params), net_list(nets)
    # 不将未知位号混入排序，也不能把两个缺位号的元件当成同一元件。
    comps = [c for c in component_list(components) if c.get("refdes")]
    pd_refs = {c["refdes"] for c in comps if is_photodiode(c)}  # WO-B60:功耗Pd不认PD
    hi_names = names(params.get("high_z_nets"))
    guard_names = names(params.get("guard_ring_nets"))
    keepout_names = names(params.get("pour_keepout_nets"))
    guards = [net_refs(n) for n in nets if "GUARD" in _name(n).upper()]
    warnings, judged = [], 0
    for net in nets:
        name, refs = _name(net), net_refs(net)
        refs |= {c["refdes"] for c in comps if name in pin_map(c).values()}
        is_hi = name in hi_names or bool(_HI.search(name)) or (
            bool(refs & pd_refs) and any(r and r[0] in "Uu" for r in refs))
        if not is_hi or "GUARD" in name.upper() or (
                _LDR.search(name) and name not in hi_names) or (
                _PWR.match(name) and name not in hi_names) or (
                _REF.search(name) and name not in hi_names):
            continue
        judged += 1
        has_guard = bool(net.get("guard_ring") or net.get("has_guard_ring")
                         or name in guard_names
                         or any(g & refs for g in guards))
        if not has_guard:
            warnings.append(_warn("NO_GUARD_RING", net, refs,
                f"高阻节点 {name} 未见保护环(guard ring),漏电流/表面污染易引入误差,"
                "建议以同电位保护环包围输入引脚与走线"))
        has_pour = bool(net.get("pour") or net.get("copper_pour") or net.get("has_pour"))
        kept_out = bool(net.get("keepout") or net.get("pour_keepout")
                        or net.get("copper_keepout") or name in keepout_names)  # 已挖空
        if has_pour and not kept_out:
            warnings.append(_warn("POUR_NOT_KEPT_OUT", net, refs,
                f"高阻节点 {name} 下方/周围有铺铜但未挖空,寄生电容增大且漏电风险上升,"
                "建议在输入节点区域做铺铜挖空(keepout)"))
    skips = [] if judged else [{"code": "GUARD_NO_HIZ_NETS", "reason": "未识别高阻节点(无high_z_nets/网名/PD+U同网证据),保护环未签核(skipped非clean)"}]
    return warnings, skips
def check(components, nets, params=None): return check_with_state(components, nets, params)[0]
