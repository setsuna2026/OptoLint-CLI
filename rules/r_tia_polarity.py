"""TIA 反馈极性与高阻节点走线检查。components:[{refdes,kind/model,pins:{脚名:网络}
或[{name,net}]}];nets:{网络:{length_mm}}或[{name,length_mm}];params:{max_hiz_trace_mm=5}。
返回[{level,code,refdes,net,message}]，level 为 error/warning。"""
from rules._inputs import as_text, component_list, items, mapping, number, pin_map
from rules._tia_power import power_skip

PD_KEYS = ("photodiode", "photo_diode", "光电二极管", "pd")

def _role(name):
    n = name.upper().replace("−", "-").replace(" ", "")
    if "IN-" in n or "反相" in name or n in ("-", "VN", "INN", "-IN"): return "in-"
    if "IN+" in n or "同相" in name or n in ("+", "VP", "INP", "+IN"): return "in+"
    return "out" if n in ("OUT", "OUTPUT", "VOUT", "输出") or n.startswith("OUT") else None
def _is_pd(comp, input_nets):
    text = " ".join(as_text(comp.get(k) or "") for k in ("kind", "type", "model")).lower()
    ref = str(comp.get("refdes") or "")
    if any(k in text for k in PD_KEYS): return True
    # LED 是发光器件非光电二极管（型号含 LED/发光二极管或 LED 位号），不认 PD；
    # 仅 D 位号+碰输入网不足以区分 LED 与 PD，明示 LED 时以型号为准。
    if "led" in text or "发光二极管" in text or ref.upper().startswith("LED"): return False
    return ref[:1] == "D" and bool(set(pin_map(comp).values()) & input_nets)
def _net_len_mm(nets, name):
    item = nets.get(name) if isinstance(nets, dict) else next(
        (x for x in items(nets) if isinstance(x, dict)
         and (x.get("name") or x.get("net")) == name), None)
    if isinstance(item, (int, float)): return number(item)
    if isinstance(item, dict):
        return next((number(item[k]) for k in ("length_mm", "trace_length_mm",
                     "routed_length_mm", "length") if isinstance(item.get(k), (int, float))), None)
def check_with_state(components, nets, params=None):
    """检 PD 接同相端、反馈网络接错/缺失、高阻求和节点走线过长。"""
    limit = number(mapping(params).get("max_hiz_trace_mm"), 5.0)
    alerts, comps, judged, pwr_skips = [], component_list(components), 0, []
    alert = lambda lv, code, ref, net, msg: alerts.append({"level": lv, "code": code, "refdes": ref, "net": net, "message": msg})  # noqa: E731
    for comp in comps:
        roles = {}
        for pin, net in pin_map(comp).items():
            if _role(pin): roles.setdefault(_role(pin), net)  # 首见为准
        if "in-" not in roles or "out" not in roles: continue  # 认不出不判，防误报
        if (skip := power_skip(comp, roles["in-"])):
            pwr_skips.append(skip); continue
        judged += 1
        ref, in_n = comp.get("refdes"), roles["in-"]
        in_p, out = roles.get("in+"), roles["out"]
        for pd in comps:
            # PD 一端接 in- 求和节点、另一端接 in+ 网（多为 GND/VREF 偏置参考）
            # 是零偏/反偏正常拓扑，信号电流入 in-，不报；仅 PD 碰 in+ 而
            # 完全不接 in- 才是误接同相端。
            if in_p and _is_pd(pd, {in_n, in_p}) and in_p in (pd_nets := set(pin_map(pd).values())) and in_n not in pd_nets:
                alert("error", "TIA_PD_ON_NONINVERTING", pd.get("refdes"), in_p,
                      f"光电二极管 {pd.get('refdes')} 接运放 {ref} 同相端，应接反相求和节点 {in_n}")
        fb = [c for c in comps if (c.get("refdes") or "").startswith(("R", "C")) and out in pin_map(c).values()]
        wrong = [c for c in fb if in_p and in_p in pin_map(c).values()]
        if wrong:
            alert("error", "TIA_FEEDBACK_TO_NONINVERTING", wrong[0].get("refdes"), in_p,
                  f"反馈网络 {wrong[0].get('refdes')} 接输出到同相端成正反馈，应接反相端 {in_n}")
        elif not [c for c in fb if in_n in pin_map(c).values()]:
            alert("error", "TIA_FEEDBACK_MISSING", ref, in_n,
                  f"输出 {out} 与反相端 {in_n} 间无反馈电阻/电容，TIA 无负反馈")
        length = _net_len_mm(nets, in_n)
        if length is not None and length > limit:
            alert("warning", "TIA_HIZ_TRACE_TOO_LONG", ref, in_n,
                  f"高阻求和节点 {in_n} 走线 {length:g}mm 超上限 {limit:g}mm，易拾噪/增寄生电容")
    skips = pwr_skips if judged else pwr_skips or [
        {"code": "TIA_NO_CANDIDATE", "reason": "未识别含IN-/OUT引脚的TIA候选,极性/反馈未签核(skipped非clean)"}]
    return alerts, skips
def check(components, nets, params=None): return check_with_state(components, nets, params)[0]
