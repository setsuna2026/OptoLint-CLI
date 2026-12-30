"""LED串电流/限流电阻功耗降额:check(components,nets,params)->告警list,无问题[]。components=loader格式(refdes/model/attrs);nets={name:[refdes]}或[{name,pins}]。
params:supply_voltage_v/led_vf_v/led_if_max_a/resistor_power_w/derating_factor;attrs可覆盖Vf/If_max/阻值/功率,单位串可解析(20mA/4.7kΩ)。I=(Vcc-n·Vf)/R,P=I²R。降额默认50%只是本项目工程阈值,不是通用标准;NASA EEE-INST-002对贴片膜电阻给功率系数0.6(电压0.8),且仅在温度≤T1时成立,高于T1须按曲线线性降额,本规则未建温度轴。"""
import re; from rules._inputs import as_text, component_list, mapping, net_list, net_pins, number, part_text
# 电源/地网不连通并查集:含 VCC_3V3/VCC_ISO/GND_ISO/VIN_5V 类带后缀网名(WO-B56,
# 口径同 r_guard_ring._PWR);LED_A/OPTO_ANODE 等信号网不匹配。
POWER = re.compile(r"^(GND|AGND|DGND|PGND|VCC|VDD|AVDD|DVDD|VSS|VBAT|VBUS|VUSB|VSYS|VIN|VOUT|EARTH|3V3|5V|1V8|\d+V\d*|V\d+V\d*)([_+\-/].*)?$", re.I); _PD = re.compile(r"photodiode|photo[_-]?diode|光电二极管|\bBPW\d", re.I)
def _num(v, kind=""):
    if isinstance(v, (int, float)): return number(v)
    m = re.match(r"\s*([0-9]*\.?[0-9]+)\s*([a-zA-ZΩ]*)", v) if isinstance(v, str) else None
    if not m: return None
    return number(m.group(1), scale={"ma": 1e-3, "ua": 1e-6, "mv": 1e-3, "mw": 1e-3, "k": 1e3, "kω": 1e3, "kohm": 1e3, "m": 1e6 if kind == "r" else 1e-3, "mω": 1e6}.get(m.group(2).lower(), 1.0))
def _get(src, keys, kind=""):
    low = {as_text(k).lower(): v for k, v in mapping(src).items()}; return next((x for k in keys if (x := _num(low.get(k), kind)) is not None), None)
def _nested_names(c):
    # loader把DeviceName/FootprintName/SymbolName的JSON串解码成dict
    # ({"name":"LED0603",...}),part_text只拼字符串会漏掉嵌套name(WO-B63:
    # 555板D1/D2型号KT-0603G/B、Value GREEN/BLUE,LED证据只在嵌套name里)。
    # 只展开name/title,不展开uuid/source,避免随机串误触发;颜色Value不作证据。
    def walk(v): return [v[k] for k in ("name", "title") if isinstance(v.get(k), str)] if isinstance(v, dict) else [x for i in v for x in walk(i)] if isinstance(v, (list, tuple)) else []
    return " ".join(x for v in mapping(c.get("attrs")).values() for x in walk(v))
def _is_led(c):
    # 连接器/IC/阻容位号不算LED串(OLED连接器J2曾误报)。WO-B56:仅D位号不足以
    # 区分LED/PD/普通二极管(B48口径),须LED位号或型号/属性明示LED/发光二极管/Vf;
    # 明示PD(photodiode/光电二极管/BPW系)永不入LED组。认不出=D位号走skipped非clean。
    # WO-B63:嵌套dict的name/title同属明示证据,PD排除同样对其生效。
    # WO-B65:PD\d位号同为明示PD(与LED\d单独入组对称),一律排除:PD借LED0603
    # 封装/库件时嵌套name会误认LED并假clean签核;证据矛盾走skipped非clean。
    # 仅锚定位号前缀,不把PD加进文本排除(防B60功耗Pd/型号含PD子串误伤LED)。
    # WO-B66:APD(雪崩光电二极管)位号同理排除;PD/APD的_/-分隔与裸位号变体
    # (PD_1/PD-1/PD、APD_1/APD-1/APD)同为明示,一并排除。PD/APD后跟字母
    # (PDX1)非该器件类位号,不排除;型号含APD子串的真LED不误伤(不扩文本)。
    # WO-B68:LED_1/LED-1/裸LED同为设计者明示LED类,与PD/APD变体排除对称,
    # 单独入组(修前须LED文本证据才入,漏认走skipped覆盖损失)。LED后跟字母
    # (LEDX1/LED_A)非该器件类位号,不入组;驱动IC风险与既有LED\d单独入组
    # 及型号含led文本入组同类,分隔变体不新增误伤类,U位号驱动仍排除。
    ref, text = str(c.get("refdes") or "").upper(), part_text(c, "kind", "type", "model", "role", attr_keys=True) + " " + _nested_names(c)
    return not re.match(r"((J|CN|U|R|C|L|Q)\d|(APD|PD)([_-]?\d|[_-]?$))", ref) and not _PD.search(text) and (bool(re.match(r"LED([_-]?\d|[_-]?$)", ref)) or "led" in text.lower() or "发光二极管" in text or _get(c.get("attrs"), ("vf", "vf_v", "forward_voltage")) is not None)
def _ohms(c):
    # 阻值:attrs Value/Resistance优先,型号次之;嘉立创导出常只在Description文本
    # "Resistance:330Ω"(WO-B56),最后从描述类属性抽,抽不到仍None报缺参不猜。
    v = _get(c.get("attrs"), ("resistance", "resistance_ohm", "value", "值"), "r") or _num(c.get("model"), "r")
    return v if v is not None else next((_num(m.group(1), "r") for raw in mapping(c.get("attrs")).values() if isinstance(raw, str) and (m := re.search(r"(?:Resistance|电阻值?)\s*[:：]\s*([0-9]*\.?[0-9]+\s*(?:[kKmM]?Ω|kohm|ohm)?)", raw))), None)
def _groups(comps, nets):
    # 非电源网连成串联组，电源或地不连通，避免并联支路并组。
    parent = {c["refdes"]: c["refdes"] for c in comps if c.get("refdes")}
    def find(x):
        while parent[x] != x: parent[x], x = parent[parent[x]], parent[x]
        return x
    net_of = {}
    for net in net_list(nets):
        name = net.get("name") or net.get("net"); refs = [p["refdes"] for p in net_pins(net) if p["refdes"] in parent]
        net_of.update({r: name for r in refs if r not in net_of})
        if refs and not POWER.match(str(name or "")) and not str(name).startswith(("+", "-")):
            for r in refs[1:]: parent[find(r)] = find(refs[0])
    out = {}; [out.setdefault(find(c["refdes"]), []).append(c) for c in comps if c.get("refdes")]; return list(out.values()), net_of
def check_with_state(components, nets, params=None):
    params, alerts, skips, led_groups = mapping(params), [], [], 0; groups, net_of = _groups(component_list(components), nets)
    def add(level, code, ref, msg): alerts.append({"level": level, "code": code, "refdes": ref, "net": net_of.get(ref) or "", "message": msg})
    for g in groups:
        leds = [c for c in g if _is_led(c)]; led_groups += bool(leds)
        if not leds: continue
        # 门控改显式skip(WO-B01):LED组存在但无供电/Vf/If签核参数=未签核,禁止伪装clean。
        if not any(params.get(k) is not None for k in ("supply_voltage_v", "vcc_v", "vsupply_v", "voltage_v", "led_vf_v", "vf_v", "vf", "led_if_max_a", "if_max_a", "if_max")):
            skips.append({"code": "LED_NO_SIGNOFF_PARAMS", "refdes": leds[0]["refdes"], "reason": f"LED组{','.join(c['refdes'] for c in leds)}存在但无供电/Vf/If签核参数,未签核(skipped非clean)"}); continue
        res = [c for c in g if str(c.get("refdes", "")).upper().startswith("R")]; vcc = _get(params, ("supply_voltage_v", "vcc_v", "vsupply_v", "voltage_v"))
        vf = [_get(c.get("attrs"), ("vf", "vf_v", "forward_voltage")) or _get(params, ("led_vf_v", "vf_v", "vf")) for c in leds]
        ifs = [_get(c.get("attrs"), ("if_max", "if_max_a", "max_current")) or _get(params, ("led_if_max_a", "if_max_a", "if_max")) for c in leds]
        ohms = [(c, _ohms(c)) for c in res]  # 阻值含Description抽取
        # 零阻值不能作分母，负阻值也不能与同串的正电阻相抵。
        if vcc is None or None in vf or None in ifs or not ohms or any(r is None or r <= 0 for _, r in ohms):
            add("warning", "LED_PARAMS_MISSING", leds[0]["refdes"], "LED串供电/Vf/If额定/限流电阻值缺失或无效,无法核电流"); continue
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
    if not led_groups: skips.append({"code": "LED_NO_GROUPS", "reason": "未识别LED组,覆盖率0,未签核(skipped非clean)"})
    return alerts, skips
def check(components, nets, params=None): return check_with_state(components, nets, params)[0]
