"""LED串电流/限流电阻功耗降额:check(components,nets,params)->告警list,无问题[]。components=loader格式(refdes/model/attrs);nets={name:[refdes]}或[{name,pins}]。
params:supply_voltage_v/led_vf_v/led_if_max_a/resistor_power_w/derating_factor;attrs可覆盖Vf/If_max/阻值/功率,单位串可解析(20mA/4.7kΩ)。I=(Vcc-n·Vf)/R,P=I²R。
降额默认50%只是本项目工程阈值,不是通用标准;NASA EEE-INST-002对贴片膜电阻给功率系数0.6(电压0.8),且仅在温度≤T1时成立,高于T1须按曲线线性降额,本规则未建温度轴。"""
import re
POWER = {"GND", "VCC", "VDD", "VSS", "AGND", "DGND", "PGND", "EARTH"}
def _num(v, kind=""):
    if isinstance(v, (int, float)) and not isinstance(v, bool): return float(v)
    m = re.match(r"\s*([0-9]*\.?[0-9]+)\s*([a-zA-ZΩ]*)", v) if isinstance(v, str) else None
    if not m: return None
    scale = {"ma": 1e-3, "ua": 1e-6, "mv": 1e-3, "mw": 1e-3, "k": 1e3, "kω": 1e3, "kohm": 1e3, "m": 1e6 if kind == "r" else 1e-3, "mω": 1e6}
    return float(m.group(1)) * scale.get(m.group(2).lower(), 1.0)
def _get(src, keys, kind=""):
    low = {str(k).lower(): v for k, v in src.items()} if isinstance(src, dict) else {}
    return next((x for k in keys if (x := _num(low.get(k), kind)) is not None), None)
def _is_led(c):
    return "led" in f"{c.get('refdes')} {c.get('model')} {c.get('attrs')}".lower() or _get(c.get("attrs"), ("vf", "vf_v", "forward_voltage")) is not None
def _groups(comps, nets):
    """非电源网连成串联组(电源/地不连通,免并联支路并组);无nets全体一组。"""
    parent = {c["refdes"]: c["refdes"] for c in comps if c.get("refdes")}
    def find(x):
        while parent[x] != x: parent[x], x = parent[parent[x]], parent[x]
        return x
    items = nets.items() if isinstance(nets, dict) else ((n.get("name") or n.get("net"), n.get("pins") or n.get("refdes") or []) for n in nets or [] if isinstance(n, dict))
    net_of = {}
    for name, pins in items:
        refs = [r for p in pins or [] if (r := str(p.get("refdes") if isinstance(p, dict) else p).split(".")[0]) in parent]
        net_of.update({r: name for r in refs if r not in net_of})
        if refs and str(name).upper() not in POWER and not str(name).startswith(("+", "-")):
            for r in refs[1:]: parent[find(r)] = find(refs[0])
    out = {}
    for c in comps:
        if c.get("refdes"): out.setdefault(find(c["refdes"]), []).append(c)
    return list(out.values()), net_of
def check(components, nets, params):
    params, alerts = params or {}, []
    groups, net_of = _groups(components or [], nets)
    def add(level, code, ref, msg):
        alerts.append({"level": level, "code": code, "refdes": ref, "net": net_of.get(ref) or "", "message": msg})
    for g in groups:
        leds = [c for c in g if _is_led(c)]
        if not leds: continue
        res = [c for c in g if str(c.get("refdes", "")).upper().startswith("R")]
        vcc = _get(params, ("supply_voltage_v", "vcc_v", "vsupply_v", "voltage_v"))
        vf = [_get(c.get("attrs"), ("vf", "vf_v", "forward_voltage")) or _get(params, ("led_vf_v", "vf_v", "vf")) for c in leds]
        ifs = [_get(c.get("attrs"), ("if_max", "if_max_a", "max_current")) or _get(params, ("led_if_max_a", "if_max_a", "if_max")) for c in leds]
        ohms = [(c, _get(c.get("attrs"), ("resistance", "resistance_ohm", "value", "值"), "r") or _num(c.get("model"), "r")) for c in res]
        if vcc is None or None in vf or None in ifs or not ohms or any(r is None for _, r in ohms):
            add("warning", "LED_PARAMS_MISSING", leds[0]["refdes"], "LED串缺供电/Vf/If额定/限流电阻值,无法核电流"); continue
        if vcc - sum(vf) <= 0:
            add("warning", "LED_NO_HEADROOM", leds[0]["refdes"], f"供电{vcc:.2f}V≤LED串Vf合计{sum(vf):.2f}V,LED不导通"); continue
        cur, ifmax = (vcc - sum(vf)) / sum(r for _, r in ohms), min(ifs)
        if cur > ifmax:
            add("error", "LED_CURRENT_OVER", leds[0]["refdes"], f"LED串{','.join(c['refdes'] for c in leds)}电流{cur*1e3:.1f}mA超额定{ifmax*1e3:.1f}mA")
        derate = _get(params, ("derating_factor", "derating_ratio", "derating")) or 0.5
        for c, r in ohms:
            rated = _get(c.get("attrs"), ("rated_power_w", "power_w", "power")) or _get(params, ("resistor_power_w", "resistor_rated_power_w", "rated_power_w"))
            if rated and cur * cur * r > rated * derate:
                add("error" if cur * cur * r > rated else "warning", "RESISTOR_POWER_OVER_DERATING", c["refdes"],
                    f"限流电阻功耗{cur*cur*r*1e3:.0f}mW超工程阈值允许{rated*derate*1e3:.0f}mW(额定{rated*1e3:.0f}mW×{derate*100:g}%;默认50%非通用标准,EEE-INST-002贴片膜电阻0.6仅≤T1)")
    return alerts
