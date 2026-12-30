"""退耦电容距最近IC器件中心过远检出（坐标mm；显式power_pins/网表引脚坐标时为电源引脚距）。check(components,nets,params)->list[{level,code,refdes,net,message}]。
电容=位号C开头（decouple_caps可指定）；nets={网名:[引脚]}或[{name,pins}]，引脚{refdes,x?,y?}/(refdes,pin)/"U1.3"；
电源网匹配VCC/VDD/VBUS/VUSB/VSYS及电压形5V0/12V/V3V3等（VBUS_DETECT类信号网不算，power_nets覆盖）；power_pins=[{refdes,x,y,net?}]直给优先；max_dist_mm默认5.0，为工程阈值（无标准出处）可配。
只判接电源网的电容：已知所连网络且无一电源网者（反馈/耦合电容）跳过不报；decouple_caps明示者照判。"""
import math, re; from rules._inputs import component_list, items, mapping, names, net_list, net_pins, number
_POWER = re.compile(r"(VCC|VDD|AVDD|DVDD|VBAT|VIN|3V3|5V|1V8|\+|(?<![A-Z0-9])(?:VBUS|VUSB|VSYS)(?:$|[_+\-/](?:\d|PWR|POWER|IN|OUT)|[0-9])|(?<![A-Z0-9])(?:\d+V\d*|V\d+V\d*)(?![A-Z0-9]))", re.I)


def _power_pins(raw):
    # 显式引脚缺坐标时跳过；若均不可用，仍可从网络恢复电源脚。
    for p in items(raw):
        if not isinstance(p, dict): continue
        x, y = number(p.get("x")), number(p.get("y"))
        if not all(p.get(k) is None or isinstance(p[k], str) for k in ("net", "refdes")): continue
        if x is not None and y is not None:
            yield p.get("net"), p.get("refdes"), x, y, "电源引脚"


def check_with_state(components, nets, params=None):
    params, comps = mapping(params), component_list(components); max_d = number(params.get("max_dist_mm"), 5.0); before = len(comps)
    # 只用PCB坐标:有source_file时原理图(.esch2)坐标不参与距离;同refdes去重优先PCB条目。
    dedup = {}
    for c in comps:
        ref, old = c.get("refdes"), dedup.get(c.get("refdes"))
        if old is None or (str(c.get("source_file", "")).lower().endswith(".epcb2") and not str(old.get("source_file", "")).lower().endswith(".epcb2")): dedup[ref] = c
    has_pcb = any(str(c.get("source_file", "")).lower().endswith(".epcb2") for c in dedup.values()); comps = [c for c in dedup.values() if not (has_pcb and str(c.get("source_file", "")).lower().endswith(".esch2"))]; dedup_n = len(dedup)
    by_ref = {c.get("refdes"): c for c in comps}
    pins = [(n.get("name") or n.get("net"), p["refdes"], p.get("x"), p.get("y")) for n in net_list(nets) for p in net_pins(n)]
    cap_nets = {}
    for net, ref, _, _ in pins: cap_nets.setdefault(ref, set()).add(net)
    power_nets, selected = names(params.get("power_nets")), names(params.get("decouple_caps"))
    def is_power(net): return net in power_nets if power_nets else bool(net and _POWER.search(net))
    power = list(_power_pins(params.get("power_pins")))
    if not power:
        for net, ref, x, y in pins:
            is_p = is_power(net); comp = by_ref.get(ref) or {}
            px = number(x, number(comp.get("x"))); py = number(y, number(comp.get("y")))
            # 锚点只认IC(U位号):无网表引脚坐标时用器件中心(非焊盘距);电阻/连接器/电感同网不算;显式power_pins不受此限。
            if is_p and re.match(r"U\d", str(ref or "")) and px is not None and py is not None:
                power.append((net, ref, px, py, "电源引脚" if x is not None and y is not None else "IC器件中心"))
    caps = [c for c in comps if c.get("refdes") in selected] if selected else [c for c in comps if re.match(r"C\d", str(c.get("refdes") or ""))]
    alerts, judged = [], 0
    non_u = sorted({str(ref) for net, ref, _, _ in pins if ref and is_power(net) and not re.match(r"(U|C)\d", str(ref))})
    for cap in caps:
        ref, cx, cy = cap.get("refdes"), number(cap.get("x")), number(cap.get("y"))
        if cx is None or cy is None:
            continue
        known = cap_nets.get(ref)
        if known and not selected and not any(is_power(n) for n in known):
            continue  # 反馈/耦合等非退耦电容，不判不报info
        judged += 1; cand = [p for p in power if not cap_nets.get(ref) or p[0] is None or p[0] in cap_nets[ref]]
        if not cand:
            alerts.append({"level": "info", "code": "DECOUPLE_NO_POWER_PIN",
                           "refdes": ref, "net": None, "message":
                           f"{ref} 无同网IC器件中心/电源引脚坐标，无法核退耦距离"})
            continue
        net, pref, px, py, kind = min(cand, key=lambda p: math.hypot(cx - p[2], cy - p[3])); dist = math.hypot(cx - px, cy - py)
        if dist > max_d:
            alerts.append({"level": "warning" if dist <= 2 * max_d else "error",
                           "code": "DECOUPLE_FAR", "refdes": ref, "net": net,
                           "message": f"退耦电容 {ref} 距最近{kind} {pref}({net}) "
                                      f"{dist:.2f}mm > {max_d:.2f}mm（heuristic_no_standard:工程阈值无标准出处，max_dist_mm可配），请移近{pref}"})
    skips = []
    if non_u: skips.append({"code": "DECOUPLE_NON_U_ANCHOR_SKIPPED", "reason": f"非U位号电源网器件不作锚点(heuristic_no_standard):{','.join(non_u[:12])};去重{before}->{dedup_n},判距电容{judged}个"})
    if not judged: skips.append({"code": "DECOUPLE_NO_CAPS_JUDGED", "reason": f"无电容被判距(覆盖率0),未签核(skipped非clean);去重{before}->{dedup_n}"})
    return alerts, skips
def check(components, nets, params=None): return check_with_state(components, nets, params)[0]
