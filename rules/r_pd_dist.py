"""规则: 光电二极管(PD)与运放间距检查(纯函数,无 IO)。PD/运放按关键词或
params 列名识别,配对优先同网。nets: dict 列表或 {网名:[引脚]/dict}。"""
import math, re

_PD = re.compile(r"photodiode|photo[_-]?diode|光电二极管|\bPD\b", re.I)
_AMP = re.compile(r"opamp|op[_-]?amp|amplifier|\bTIA\b|运放|跨阻", re.I)
_UNIT = {"mm": 1.0, "mil": 0.0254, "inch": 25.4, "in": 25.4}


def _text(comp):
    attrs = comp.get("attrs") or {}
    return " ".join(str(comp.get(k) or "") for k in ("role", "kind", "type", "model")) \
        + " " + " ".join(map(str, attrs.values()))


def _nets(nets):
    if not isinstance(nets, dict): return list(nets or [])
    return [{"name": k, **v} if isinstance(v, dict) else
            {"name": k, "pins": list(v) if isinstance(v, (list, tuple, set))
             else [v] if v else []} for k, v in nets.items()]


def _refs(net):
    out = set()
    for p in net.get("pins") or net.get("nodes") or net.get("connections") or []:
        out.add(str(p.get("refdes") if isinstance(p, dict) else p).split(".")[0])
    return out


def _xy(comp, scale):
    try:
        return float(comp["x"]) * scale, float(comp["y"]) * scale
    except (KeyError, TypeError, ValueError):
        return None


def check(components, nets, params=None):
    params, comps = params or {}, list(components or [])
    net_list = _nets(nets)
    pd_named = {str(r) for r in params.get("pd_refdes") or []}
    amp_named = {str(r) for r in params.get("opamp_refdes") or []}
    pds = [c for c in comps if c.get("refdes") in pd_named or _PD.search(_text(c))]
    amps = [c for c in comps if c.get("refdes") in amp_named or _AMP.search(_text(c))]
    if not amps:  # 无显式运放标记时回退 U* 位号
        amps = [c for c in comps if str(c.get("refdes") or "")[:1] in "Uu"]
    limit = float(params.get("max_pd_opamp_dist_mm") or params.get("max_dist_mm") or 10.0)
    scale = _UNIT.get(str(params.get("coord_unit") or "mm").lower(), 1.0)
    warnings = []
    for pd in pds:
        linked = [(n, a) for n in net_list for a in amps
                  if pd.get("refdes") in _refs(n) and a.get("refdes") in _refs(n)]
        cands = linked or [(None, a) for a in amps]
        scored = []
        for net, amp in cands:
            p, q = _xy(pd, scale), _xy(amp, scale)
            if p and q:
                scored.append((math.dist(p, q), net, amp))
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
    return warnings
