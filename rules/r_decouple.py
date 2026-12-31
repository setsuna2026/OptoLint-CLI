"""DECOUPLE:以IC电源引脚(无焊盘坐标时器件中心)为锚,锚点最近电容过远才报,坐标mm。锚点已有近端电容服务时远距冗余/轨电容不报、同锚点电容组只报最近一颗(WO-B13b);
bulk≥1uF阈值放宽2倍;<1nF RF电容不判;连接器焊盘更近/模组/非IC锚点记skip不报FAR;已判距>0且有未知子项时发DECOUPLE_PARTIAL_JUDGED info部分判定,不整条skipped亦非全clean(WO-B53)。"""
import math, re; from rules._inputs import component_list, items, mapping, names, net_list, net_pins, number
from rules._decouple_caps import CONN as _CONN, cap_f as _cap_f, is_module as _is_module, power_pins as _power_pins, skip_list as _skips
from rules._decouple_anchor import anchor_pins as _anchors, is_ic_anchor as _is_ic, select_far as _select_far
_POWER = re.compile(r"(VCC|VDD|AVDD|DVDD|VBAT|VIN|3V3|5V|1V8|\+|(?<![A-Z0-9])(?:VBUS|VUSB|VSYS)(?:$|[_+\-/](?:\d|PWR|POWER|IN|OUT)|[0-9])|(?<![A-Z0-9])(?:\d+V\d*|V\d+V\d*)(?![A-Z0-9]))", re.I)


def check_with_state(components, nets, params=None):
    params, comps = mapping(params), component_list(components); max_d = number(params.get("max_dist_mm"), 5.0); before = len(comps)
    # 只用PCB坐标:有source_file时原理图(.esch2)坐标不参与距离;同refdes去重优先PCB条目。
    dedup = {}
    for c in comps:
        ref, old = c.get("refdes"), dedup.get(c.get("refdes"))  # 同refdes优先PCB条目
        if old is None or (str(c.get("source_file", "")).lower().endswith(".epcb2") and not str(old.get("source_file", "")).lower().endswith(".epcb2")): dedup[ref] = c
    has_pcb = any(str(c.get("source_file", "")).lower().endswith(".epcb2") for c in dedup.values()); comps = [c for c in dedup.values() if not (has_pcb and str(c.get("source_file", "")).lower().endswith(".esch2"))]; dedup_n = len(dedup)
    by_ref = {c.get("refdes"): c for c in comps}; pins = [(n.get("name") or n.get("net"), p["refdes"], p.get("x"), p.get("y")) for n in net_list(nets) for p in net_pins(n)]
    cap_nets, cap_pin_xy, conn_xy = {}, {}, {}
    for net, ref, x, y in pins:
        cap_nets.setdefault(ref, set()).add(net)
        if x is not None and y is not None:
            cap_pin_xy.setdefault((ref, net), (number(x), number(y)))
            if ref and _CONN.match(str(ref)): conn_xy.setdefault(net, []).append((number(x), number(y)))
    power_nets, selected = names(params.get("power_nets")), names(params.get("decouple_caps"))
    def is_power(net): return net in power_nets if power_nets else bool(net and _POWER.search(net))
    power = list(_power_pins(params.get("power_pins"))); explicit = bool(power); power, non_ic = (power, []) if power else _anchors(pins, by_ref, is_power)
    caps = [c for c in comps if c.get("refdes") in selected] if selected else [c for c in comps if re.match(r"C\d", str(c.get("refdes") or ""))]
    alerts, judged, ambig, rf, module, entries, cand_far = [], 0, [], [], [], [], []
    non_u = sorted({str(ref) for net, ref, _, _ in pins if ref and is_power(net) and not re.match(r"(U|C)\d", str(ref)) and (explicit or not _is_ic(ref, by_ref.get(ref)))})
    for cap in caps:
        ref, cx, cy = cap.get("refdes"), number(cap.get("x")), number(cap.get("y"))
        if cx is None or cy is None: continue
        known = cap_nets.get(ref)
        if known and not selected and not any(is_power(n) for n in known): continue  # 非退耦电容不判
        cap_f = _cap_f(cap)
        if cap_f is not None and cap_f < 1e-9 and not selected: rf.append(ref); continue
        cand = [p for p in power if not cap_nets.get(ref) or p[0] is None or p[0] in cap_nets[ref]]
        judged += 1
        if not cand:
            alerts.append({"level": "info", "code": "DECOUPLE_NO_POWER_PIN", "refdes": ref, "net": None,
                           "message": f"{ref} 无同网IC器件中心/电源引脚坐标，无法核退耦距离"}); continue
        def _dist(p):
            qx, qy = cap_pin_xy.get((ref, p[0]), (cx, cy)); return math.hypot(qx - p[2], qy - p[3])  # 电容同网焊盘距锚点
        net, pref, px, py, kind = min(cand, key=_dist); dist = _dist((net, pref, px, py, kind))
        bulk = cap_f is not None and cap_f >= 1e-6; limit = 2 * max_d if bulk else max_d
        # WO-B109:距最近锚点(含模组电源脚)阈内即判距通过,不因连接器更近/模组内部
        # 去耦未知而整颗未判;仅远距时归属不确定才记未知(不据此报FAR)。
        qx, qy = cap_pin_xy.get((ref, net), (cx, cy))
        if not selected and dist > limit and any(math.hypot(qx - x, qy - y) < dist for x, y in conn_xy.get(net, [])):
            ambig.append(ref); judged -= 1; continue  # 连接器焊盘更近:可能服务入口,锚点归属不确定
        if not selected and dist > limit and _is_module(by_ref.get(pref)):
            module.append(ref); judged -= 1; continue  # 模组内部去耦未知,电源脚不代表负载点
        entries += [(_dist(p), ref, limit, bulk, p) for p in cand if selected or not _is_module(by_ref.get(p[1]))]  # 模组锚点不参与服务判定
        if dist > limit: cand_far.append((dist, ref, limit, bulk, (net, pref, px, py, kind)))
    reported, redundant = _select_far(cand_far, entries, max_d)
    for ref, (dist, limit, bulk, (net, pref, px, py, kind)) in reported.items():
        alerts.append({"level": "warning" if dist <= 2 * limit else "error",
                       "code": "DECOUPLE_FAR", "refdes": ref, "net": net,
                       "message": f"退耦电容 {ref} 距最近{kind} {pref}({net}) "
                                  f"{dist:.2f}mm > {limit:.2f}mm{'（bulk≥1uF阈值放宽2倍）' if bulk else ''}（heuristic_no_standard:工程阈值无标准出处，max_dist_mm可配），请移近{pref}"})
    if judged and (unknown := ambig + module):  # 部分判定:已知结果不被未知子项整条skip掩盖
        alerts.append({"level": "info", "code": "DECOUPLE_PARTIAL_JUDGED", "refdes": str(unknown[0]), "net": None,
                       "message": f"去耦部分判定:已判距电容{judged}个(远距见DECOUPLE_FAR,无则已判距部分通过),另{len(unknown)}个电容因锚点未知未判距:{','.join(map(str, unknown[:12]))}(模组内部去耦未知/连接器归属不确定,子项见skip),非全clean"})
    return alerts, _skips(non_u, ambig, rf, module, judged, before, dedup_n, non_ic, redundant)
def check(components, nets, params=None): return check_with_state(components, nets, params)[0]
