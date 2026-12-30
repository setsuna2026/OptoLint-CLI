"""规则: TIA 高阻节点保护环/铺铜挖空检查(纯函数,无 IO)。
高阻判定(任一): params["high_z_nets"] 列名; 名含 TIA_IN/IN-/SUMMING/高阻/PD;
或同网络连光电二极管与运放(U*)。保护证据: guard_ring/has_guard_ring=True、
params["guard_ring_nets"] 列名、或 GUARD* 网络与之共用元件。铺铜未挖空:
pour/copper_pour/has_pour=True 且 keepout/pour_keepout 非 True 且不在
params["pour_keepout_nets"]。nets 元素为 dict,也可为 {网络名: dict}。"""
import re

_HI = re.compile(r"TIA[_-]?IN|IN[-_]|SUMMING|HIGH[_-]?Z|高阻|PD[_-]?IN|PHOTO", re.I)
_PD = re.compile(r"photodiode|photo[_-]?diode|光电二极管|\bPD\b", re.I)


def _nets(nets):
    return ([{"name": k, **(v or {})} for k, v in nets.items()]
            if isinstance(nets, dict) else list(nets or []))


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
        if not is_hi or "GUARD" in name.upper():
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
