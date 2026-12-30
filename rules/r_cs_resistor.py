"""恒流检测电阻签核:阻值与目标电流匹配、功耗降额、开尔文采样。components=[{refdes,value_ohm|value|attrs,rated_power_w|attrs{Power,Package},role/model}],检测电阻由params.refdes指定或位号RCS*/RSENSE*、描述含sense/shunt/检测/采样识别;nets={网名:[(位号,引脚)]}或[{name,pins}];params={target_current_a,sense_voltage_v|expected_resistance_ohm,tolerance_frac=.05,derating_frac=.5};返回[{level,code,refdes,net,message}]。"""
import math, re
_SENSE, _ID = re.compile(r"sense|kelvin|isen|cs[_]?[pn+\-]|采样|检测", re.I), re.compile(r"^R(CS|SENSE|ISEN|SHUNT)", re.I)
_PKG_W = {"0402": .0625, "0603": .1, "0805": .125, "1206": .25, "1210": .5, "2512": 1.0}  # 封装->额定W

def _num(v):  # 数值或'0R1'/'286mΩ'/'1k'/'250mW'->float,无法解析None
    if isinstance(v, (int, float)) and math.isfinite(v): return float(v)
    if not isinstance(v, str): return None
    s = v.strip().replace("Ω", "").replace("ohm", "").replace("W", ""); m = re.fullmatch(r"(\d+)R(\d+)", s, re.I)
    if m: return float(f"{m[1]}.{m[2]}")
    m = re.fullmatch(r"([\d.]+)\s*([kKmM]?)", s)
    return float(m[1]) * {"": 1, "k": 1e3, "K": 1e3, "M": 1e6, "m": 1e-3}[m[2]] if m else None

def _get(comp, keys):
    low = {str(k).lower(): v for k, v in {**(comp.get("attrs") or {}), **comp}.items()}
    return next((low[k] for k in keys if low.get(k) not in (None, "")), None)

def _is_cs(comp, wanted):
    ref = str(comp.get("refdes") or "")
    if wanted: return ref in wanted
    text = " ".join(str(_get(comp, [k]) or "") for k in ("role", "type", "name", "model", "description", "功能", "描述"))
    return bool(_ID.match(ref)) or bool(re.search(r"sense|shunt|检测电阻|采样电阻|恒流", text, re.I))

def _norm_nets(nets):
    items = nets.items() if isinstance(nets, dict) else ((n.get("name"), n.get("pins") or n.get("nodes") or []) for n in nets or [])
    return [(str(name), [(str(p.get("refdes") or ""), str(p.get("pin") or "")) if isinstance(p, dict)
             else (str(p[0]), str(p[1]) if len(p) > 1 else "") if isinstance(p, (list, tuple))
             else tuple(str(p).partition(".")[::2]) for p in pins or []]) for name, pins in items]

def _kelvin_ok(ref, netlist):  # 两端各有独立采样网络(网名含sense/kelvin/cs±或连CS±/SENSE引脚)
    covered, sense_nets = set(), 0
    for name, pins in netlist:
        mine = [pin for r, pin in pins if r == ref]
        if mine and (_SENSE.search(name) or all(r == ref or _SENSE.search(pin) for r, pin in pins)):
            sense_nets += 1; covered.update(p for p in mine if p)
    return len(covered) >= 2 or (not covered and sense_nets >= 2)

def check(components, nets, params=None):
    params, alarms = params or {}, []
    wanted = params.get("refdes") or params.get("cs_refdes") or params.get("sense_refdes")
    wanted = {wanted} if isinstance(wanted, str) else set(wanted or []); targets = [c for c in components or [] if _is_cs(c, wanted)]
    if not targets:
        return [{"level": "error", "code": "CS_RESISTOR_NOT_FOUND", "refdes": None, "net": None,
                 "message": "未找到恒流检测电阻(params.refdes或RCS*/sense描述)"}]
    i_t = _num(params.get("target_current_a") or params.get("i_target_a") or params.get("iled_a")); v_s = _num(params.get("sense_voltage_v") or params.get("vref_v") or params.get("vcs_v"))
    r_exp = _num(params.get("expected_resistance_ohm")) or (v_s / i_t if v_s and i_t else None)
    frac = lambda keys, d: (lambda v: v / 100 if v > 1 else float(v))(next((params[k] for k in keys if params.get(k) is not None), d))
    tol, der, netlist = frac(("tolerance_frac", "tolerance"), .05), frac(("derating_frac", "derating"), .5), _norm_nets(nets)
    for comp in targets:
        ref, r = str(comp.get("refdes") or "") or None, _num(_get(comp, ("value_ohm", "resistance_ohm", "value", "阻值")))
        add = lambda level, code, msg, net=None: alarms.append({"level": level, "code": code, "refdes": ref, "net": net, "message": msg})
        if not r or r <= 0: add("error", "CS_VALUE_MISSING", "检测电阻阻值缺失或无效,无法签核")
        elif r_exp and abs(r - r_exp) / r_exp > tol:
            add("error", "CS_VALUE_MISMATCH", f"阻值{r:g}Ω与目标电流所需{r_exp:g}Ω偏差{abs(r-r_exp)/r_exp:.1%}(容差{tol:.0%}),实际电流偏离目标约{abs(r_exp/r-1):.1%}")
        elif not r_exp: add("warning", "CS_PARAMS_MISSING", "缺target_current_a+sense_voltage_v,阻值匹配未签核")
        rated = _num(_get(comp, ("rated_power_w", "power_w", "power", "额定功率"))) or _PKG_W.get(str(_get(comp, ("package", "封装")) or "").strip())
        if r and r > 0 and (i_t or v_s):
            p = max(i_t ** 2 * r if i_t else 0, v_s ** 2 / r if v_s else 0)
            if rated is None: add("warning", "CS_POWER_RATING_MISSING", f"功耗约{p:.3g}W但额定功率缺失,降额未签核")
            elif p > rated: add("error", "CS_POWER_OVER_RATED", f"功耗{p:.3g}W超额定{rated:g}W")
            elif p > der * rated: add("warning", "CS_POWER_DERATING", f"功耗{p:.3g}W超降额上限{der:.0%}×{rated:g}W={der*rated:.3g}W")
        if not _kelvin_ok(ref, netlist):
            add("warning", "CS_KELVIN_MISSING", "检测电阻两端无独立开尔文采样网络,功率走线压降将计入采样误差",
                net=next((n for n, pins in netlist if any(x == ref for x, _ in pins)), None))
    return alarms
