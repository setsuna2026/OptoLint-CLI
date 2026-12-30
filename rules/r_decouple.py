"""退耦电容距电源引脚过远检出（坐标mm）。check(components,nets,params)->list[{level,code,refdes,net,message}]。
电容=位号C开头（decouple_caps可指定）；nets={网名:[引脚]}或[{name,pins}]，引脚{refdes,x?,y?}/(refdes,pin)/"U1.3"；
电源网匹配VCC/VDD/3V3/5V等（power_nets覆盖）；power_pins=[{refdes,x,y,net?}]直给优先；max_dist_mm默认5.0。
只判接电源网的电容：已知所连网络且无一电源网者（反馈/耦合电容）跳过不报；decouple_caps明示者照判。"""
import math, re
_POWER = re.compile(r"(VCC|VDD|AVDD|DVDD|VBAT|VIN|3V3|5V|1V8|\+)", re.I)

def _pins(nets):
    items = nets.items() if isinstance(nets, dict) else (
        (n.get("name") or n.get("net"), n.get("pins") or n.get("nodes") or [])
        for n in (nets or []) if isinstance(n, dict))
    out = []
    for net, pins in items:
        for p in pins or []:
            if isinstance(p, dict):
                out.append((net, p.get("refdes"), p.get("x"), p.get("y")))
            elif isinstance(p, (list, tuple)) and p:
                out.append((net, p[0], None, None))
            elif isinstance(p, str):
                out.append((net, re.split(r"[.\-]", p)[0], None, None))
    return out

def check(components, nets, params=None):
    params, comps = params or {}, components or []
    max_d = float(params.get("max_dist_mm", 5.0))
    by_ref = {c.get("refdes"): c for c in comps}
    pins, cap_nets = _pins(nets), {}
    for net, ref, _, _ in pins:
        cap_nets.setdefault(ref, set()).add(net)
    is_power = lambda net: net in params["power_nets"] if params.get("power_nets") else bool(net and _POWER.search(str(net)))  # noqa: E731
    power = [(p.get("net"), p.get("refdes"), p["x"], p["y"]) for p in params.get("power_pins") or []]
    if not power:
        for net, ref, x, y in pins:
            is_p = is_power(net)
            comp = by_ref.get(ref) or {}
            px, py = comp.get("x") if x is None else x, comp.get("y") if y is None else y
            if is_p and not str(ref or "").startswith("C") and px is not None and py is not None:
                power.append((net, ref, px, py))
    caps = [c for c in comps if c.get("refdes") in params["decouple_caps"]] if params.get("decouple_caps") \
        else [c for c in comps if re.match(r"C\d", str(c.get("refdes") or ""))]
    alerts = []
    for cap in caps:
        ref, cx, cy = cap.get("refdes"), cap.get("x"), cap.get("y")
        if cx is None or cy is None:
            continue
        known = cap_nets.get(ref)
        if known and not params.get("decouple_caps") and not any(is_power(n) for n in known):
            continue  # 反馈/耦合等非退耦电容，不判不报info
        cand = [p for p in power if not cap_nets.get(ref) or p[0] is None or p[0] in cap_nets[ref]]
        if not cand:
            alerts.append({"level": "info", "code": "DECOUPLE_NO_POWER_PIN",
                           "refdes": ref, "net": None, "message":
                           f"{ref} 无同网电源引脚坐标，无法核退耦距离"})
            continue
        net, pref, px, py = min(cand, key=lambda p: math.hypot(cx - p[2], cy - p[3]))
        dist = math.hypot(cx - px, cy - py)
        if dist > max_d:
            alerts.append({"level": "warning" if dist <= 2 * max_d else "error",
                           "code": "DECOUPLE_FAR", "refdes": ref, "net": net,
                           "message": f"退耦电容 {ref} 距最近电源引脚 {pref}({net}) "
                                      f"{dist:.2f}mm > {max_d:.2f}mm，请移近电源引脚"})
    return alerts
