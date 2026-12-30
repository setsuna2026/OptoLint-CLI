"""规则: TIA 高阻节点保护环/铺铜挖空检查(纯函数,无 IO)。VREF 类参考电压网
不判(显式列名除外)。nets: dict 列表或 {网名:[引脚]/dict}。"""
import re

_HI = re.compile(r"TIA[_-]?IN|IN[-_]|SUMMING|HIGH[_-]?Z|高阻|PD[_-]?IN|PHOTO", re.I)
_PD = re.compile(r"photodiode|photo[_-]?diode|光电二极管|\bPD\b", re.I)
_REF = re.compile(r"VREF|V[_-]?REF|REF[_-]?V|REFERENCE|基准|参考电压", re.I)


def _nets(nets):
    if not isinstance(nets, dict): return list(nets or [])
    return [{"name": k, **v} if isinstance(v, dict) else
            {"name": k, "pins": list(v) if isinstance(v, (list, tuple, set))
             else [v] if v else []} for k, v in nets.items()]


def _name(net): return str(net.get("name") or net.get("net") or "")


def _refs(net):
    out = set()
    for p in net.get("pins") or net.get("nodes") or net.get("connections") or []:
        out.add(str(p.get("refdes") if isinstance(p, dict) else p).split(".")[0])
    return out


def _is_pd(comp):
    text = " ".join(str(comp.get(k) or "") for k in ("role", "kind", "type", "model"))
    attrs = comp.get("attrs") or {}
    return bool(_PD.search(text + " " + " ".join(map(str, attrs.values()))))


def _pin_nets(comp):
    pins = comp.get("pins") or {}
    return set(pins.values()) if isinstance(pins, dict) else {
        p.get("net") for p in pins if isinstance(p, dict)}


def _warn(code, net, refs, message):
    return {"level": "warning", "code": code,
            "refdes": sorted(refs)[0] if refs else None,
            "net": _name(net) or None, "message": message}


def check(components, nets, params=None):
    params, comps, net_list = params or {}, list(components or []), _nets(nets)
    pd_refs = {c.get("refdes") for c in comps if _is_pd(c)}
    hi_names = {str(n) for n in params.get("high_z_nets") or []}
    guard_names = {str(n) for n in params.get("guard_ring_nets") or []}
    keepout_names = {str(n) for n in params.get("pour_keepout_nets") or []}
    guards = [n for n in net_list if "GUARD" in _name(n).upper()]
    warnings = []
    for net in net_list:
        name, refs = _name(net), _refs(net)
        refs |= {c.get("refdes") for c in comps if name in _pin_nets(c)}
        is_hi = name in hi_names or bool(_HI.search(name)) or (
            bool(refs & pd_refs) and any(r and r[0] in "Uu" for r in refs))
        if not is_hi or "GUARD" in name.upper() or (
                _REF.search(name) and name not in hi_names):
            continue
        has_guard = bool(net.get("guard_ring") or net.get("has_guard_ring")
                         or name in guard_names
                         or any(_refs(g) & refs for g in guards))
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
    return warnings
