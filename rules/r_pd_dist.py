"""规则: 光电二极管(PD)与运放间距检查(纯函数,无 IO)。PD/运放按关键词或
params 列名识别,配对优先同网。nets: dict 列表或 {网名:[引脚]/dict}。"""
import math, re
from rules._inputs import as_text, component_list, mapping, names, net_list, net_refs, number, part_text

_PD = re.compile(r"photodiode|photo[_-]?diode|光电二极管|\bPD\b", re.I)
_AMP = re.compile(r"opamp|op[_-]?amp|amplifier|\bTIA\b|运放|跨阻", re.I)
_UNIT = {"mm": 1.0, "mil": 0.0254, "inch": 25.4, "in": 25.4}


def _text(comp):
    return part_text(comp, "role", "kind", "type", "model")


def _xy(comp, scale):
    point = tuple(number(comp.get(k), scale=scale) for k in ("x", "y"))
    return None if None in point else point


def check_with_state(components, nets, params=None):
    params, comps = mapping(params), component_list(components)
    links = [(n, net_refs(n)) for n in net_list(nets)]
    pd_named = names(params.get("pd_refdes"))
    amp_named = names(params.get("opamp_refdes"))
    pds = [c for c in comps if c.get("refdes") in pd_named or _PD.search(_text(c))]
    amps = [c for c in comps if c.get("refdes") in amp_named or _AMP.search(_text(c))]
    if not amps:  # 无显式运放标记时回退 U* 位号
        amps = [c for c in comps if (c.get("refdes") or "").startswith(("U", "u"))]
    limit = number(params.get("max_pd_opamp_dist_mm") or params.get("max_dist_mm") or 10.0, 10.0)
    scale = _UNIT.get(as_text(params.get("coord_unit") or "mm").lower(), 1.0)
    warnings = []
    for pd in pds:
        linked = [(n, a) for n, refs in links if pd.get("refdes") in refs
                  for a in amps if a.get("refdes") in refs]
        cands = linked or [(None, a) for a in amps]
        scored = []
        for net, amp in cands:
            p, q = _xy(pd, scale), _xy(amp, scale)
            if p and q and math.isfinite(dist := math.dist(p, q)):
                scored.append((dist, net, amp))
        base = {"refdes": pd.get("refdes"), "net": None}
        if not scored:
            warnings.append({**base, "level": "info", "code": "PD_DIST_NO_COORD",
                "message": f"{pd.get('refdes')} 或运放缺 PCB 坐标,无法核验 PD-运放间距"})
            continue
        dist, net, amp = min(scored, key=lambda s: s[0])
        if dist > limit:
            warnings.append({**base, "level": "warning",
                "code": "PD_OPAMP_DIST_EXCEEDED",
                "net": (net or {}).get("name") or (net or {}).get("net"),
                "message": f"PD {pd.get('refdes')} 与运放 {amp.get('refdes')} 间距 "
                           f"{dist:.1f}mm 超过上限 {limit:.1f}mm,高阻走线过长易拾噪/"
                           "增寄生电容,建议 PD 紧贴运放输入端布局"})
    skips = ([{"code": "PD_NO_PD", "reason": "未识别光电二极管(pd_refdes/型号关键词),PD-运放间距未签核(skipped非clean)"}] if not pds else [{"code": "PD_NO_OPAMP", "reason": "有PD但未识别运放(opamp_refdes/型号/U位号),间距未签核(skipped非clean)"}] if not amps else [])
    return warnings, skips
def check(components, nets, params=None): return check_with_state(components, nets, params)[0]
