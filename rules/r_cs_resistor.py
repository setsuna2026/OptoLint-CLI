"""恒流检测电阻签核:阻值与目标电流匹配、功耗降额、开尔文采样。components=[{refdes,value_ohm|value|attrs,rated_power_w|attrs{Power,Package},role/model}],检测电阻由params.refdes指定或位号RCS*/RSENSE*、描述含sense/shunt/检测/采样识别;nets={网名:[(位号,引脚)]}或[{name,pins}];params={target_current_a,sense_voltage_v|expected_resistance_ohm,tolerance_frac=.05,derating_frac=.5};返回[{level,code,refdes,net,message}]。"""
import math, re; from rules._inputs import as_text, component_list, mapping, names, net_list, net_pins, number
_SENSE, _ID = re.compile(r"sense|kelvin|isen|cs[_]?[pn+\-]|采样|检测", re.I), re.compile(r"^R(CS|SENSE|ISEN|SHUNT)", re.I); _PKG_W = {"0402": .0625, "0603": .1, "0805": .125, "1206": .25, "1210": .5, "2512": 1.0}  # 封装->额定W

def _num(v):  # 数值或'0R1'/'286mΩ'/'1k'/'250mW'->float,无法解析None
    if not isinstance(v, str): return number(v)
    s = v.strip().replace("Ω", "").replace("ohm", "").replace("W", ""); m = re.fullmatch(r"(\d+)R(\d+)", s, re.I)
    if m: return number(f"{m[1]}.{m[2]}")
    m = re.fullmatch(r"([\d.]+)\s*([kKmM]?)", s)
    return number(m[1], scale={"": 1, "k": 1e3, "K": 1e3, "M": 1e6, "m": 1e-3}[m[2]]) if m else None

def _get(comp, keys):
    low = {as_text(k).lower(): v for k, v in {**mapping(comp.get("attrs")), **comp}.items()}; return next((low[k] for k in keys if low.get(k) not in (None, "")), None)

def _is_cs(comp, wanted):
    ref = str(comp.get("refdes") or "")
    if wanted: return ref in wanted  # 指定位号优先
    text = " ".join(as_text(_get(comp, [k]) or "") for k in ("role", "type", "name", "model", "description", "功能", "描述"))
    return bool(_ID.match(ref)) or bool(re.search(r"sense|shunt|检测电阻|采样电阻|恒流", text, re.I))

def _norm_nets(nets):
    return [(n.get("name") or n.get("net") or "", [(p["refdes"], as_text(p.get("pin") or "")) for p in net_pins(n)])
            for n in net_list(nets)]

def _kelvin_ok(ref, netlist):  # 两端各有独立采样网络(网名含sense/kelvin/cs±或连CS±/SENSE引脚)
    covered, sense_nets = set(), 0
    for name, pins in netlist:  # 逐网核采样覆盖
        mine = [pin for r, pin in pins if r == ref]
        if mine and (_SENSE.search(name) or all(r == ref or _SENSE.search(pin) for r, pin in pins)):
            sense_nets += 1; covered.update(p for p in mine if p)
    return len(covered) >= 2 or (not covered and sense_nets >= 2)

def check_with_state(components, nets, params=None):
    params, alarms = mapping(params), []; wanted = names(params.get("refdes") or params.get("cs_refdes") or params.get("sense_refdes")); comps = component_list(components)
    targets = [c for c in comps if _is_cs(c, wanted)]
    if not targets:
        # 适用性门控:无恒流证据(指定位号/目标电流参数/恒流驱动描述)不报,普通板无检测电阻属正常。
        keys = ("target_current_a", "i_target_a", "iled_a", "sense_voltage_v", "vref_v", "vcs_v", "expected_resistance_ohm")
        texts = [" ".join(as_text(_get(c, [k]) or "") for k in ("role", "type", "name", "model", "description", "功能", "描述")) for c in comps]  # WO-B18b逐器件匹配,不拼接全器件文本防跨器件误触发
        if not (wanted or any(params.get(k) is not None for k in keys) or any(re.search(r"恒流|constant.?current|led.?driver|驱动.*led", t, re.I) for t in texts)):
            return [], [{"code": "CS_NO_CONSTANT_CURRENT_EVIDENCE", "reason": "无检测电阻且无恒流证据,未签核(skipped非clean)"}]
        return [{"level": "error", "code": "CS_RESISTOR_NOT_FOUND", "refdes": None, "net": None, "message": "未找到恒流检测电阻(params.refdes或RCS*/sense描述)"}], []
    i_t = _num(params.get("target_current_a") or params.get("i_target_a") or params.get("iled_a")); v_s = _num(params.get("sense_voltage_v") or params.get("vref_v") or params.get("vcs_v"))
    r_exp = _num(params.get("expected_resistance_ohm")) or (number(v_s / i_t) if v_s and i_t else None)
    def frac(keys, default):
        v = next((number(params[k], default) for k in keys if params.get(k) is not None), default)
        return v / 100 if v > 1 else v
    tol, der, netlist = frac(("tolerance_frac", "tolerance"), .05), frac(("derating_frac", "derating"), .5), _norm_nets(nets)
    for comp in targets:
        ref, r = str(comp.get("refdes") or "") or None, _num(_get(comp, ("value_ohm", "resistance_ohm", "value", "阻值")))
        add = lambda level, code, msg, net=None: alarms.append({"level": level, "code": code, "refdes": ref, "net": net, "message": msg})
        if not r or r <= 0: add("error", "CS_VALUE_MISSING", "检测电阻阻值缺失或无效,无法签核")
        elif r_exp and abs(r - r_exp) / r_exp > tol:
            add("error", "CS_VALUE_MISMATCH", f"阻值{r:g}Ω与目标电流所需{r_exp:g}Ω偏差{abs(r-r_exp)/r_exp:.1%}(容差{tol:.0%}),实际电流偏离目标约{abs(r_exp/r-1):.1%}")
        elif not r_exp: add("warning", "CS_PARAMS_MISSING", "缺target_current_a+sense_voltage_v,阻值匹配未签核")
        rated = _num(_get(comp, ("rated_power_w", "power_w", "power", "额定功率"))) or _PKG_W.get(as_text(_get(comp, ("package", "封装")) or "").strip())
        if r and r > 0 and (i_t or v_s):
            # 浮点乘法溢出返回无穷大，可单独告警并继续核验开尔文连接。
            p = max(i_t * i_t * r if i_t else 0, v_s * v_s / r if v_s else 0)
            if not math.isfinite(p): add("warning", "CS_POWER_OUT_OF_RANGE", "功耗计算超出数值范围，降额未签核")
            elif rated is None: add("warning", "CS_POWER_RATING_MISSING", f"功耗约{p:.3g}W但额定功率缺失,降额未签核")
            elif p > rated: add("error", "CS_POWER_OVER_RATED", f"功耗{p:.3g}W超额定{rated:g}W")
            elif p > der * rated: add("warning", "CS_POWER_DERATING", f"功耗{p:.3g}W超降额上限{der:.0%}×{rated:g}W={der*rated:.3g}W")
        if not _kelvin_ok(ref, netlist):
            add("warning", "CS_KELVIN_MISSING", "检测电阻两端无独立开尔文采样网络,功率走线压降将计入采样误差",
                net=next((n for n, pins in netlist if any(x == ref for x, _ in pins)), None))
    return alarms, []
def check(components, nets, params=None): return check_with_state(components, nets, params)[0]
