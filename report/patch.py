"""告警清单+元件表 -> 独立 .patch.json 修正建议，只读不改原工程。每条
{refdes,field,current,suggested,reason,code,level[,net]}，current 实读不到为 null。"""
import copy, json
from datetime import datetime, timezone
from pathlib import Path

# code -> (字段, 建议动作)；数值建议只给重算口径，不虚构具体数值
RULES = {
    "LED_CURRENT_OVER": ("限流电阻阻值", "增大限流电阻，使串电流≤LED额定If（用calc重算）"), "RESISTOR_POWER_OVER_DERATING": ("电阻额定功率", "换更大额定功率电阻，或增大阻值降功耗到降额线内"),
    "LED_NO_HEADROOM": ("供电电压/LED串联数", "提高供电或减少串联LED数，留出限流压降"), "CS_VALUE_MISMATCH": ("检测电阻阻值", "按 sense_voltage/target_current 重选阻值"),
    "CS_POWER_OVER_RATED": ("检测电阻额定功率", "换更大额定功率的检测电阻"), "CS_POWER_DERATING": ("检测电阻额定功率", "换更大额定功率的检测电阻，功耗留降额余量"),
    "CS_KELVIN_MISSING": ("采样走线", "CS+/CS- 改开尔文四线采样，采样点落在电阻焊盘上"), "CS_RESISTOR_NOT_FOUND": ("恒流检测电阻", "在恒流回路串入检测电阻并标注位号"),
    "TIA_PD_ON_NONINVERTING": ("PD连接引脚", "光电二极管改接运放反相输入端"), "TIA_FEEDBACK_TO_NONINVERTING": ("反馈网络连接", "Rf/Cf 改接在输出与反相输入之间"),
    "TIA_FEEDBACK_MISSING": ("反馈电阻Rf", "输出与反相输入间加Rf，阻值按TIA计算选"), "TIA_HIZ_TRACE_TOO_LONG": ("高阻节点走线", "PD紧靠运放反相端，缩短高阻节点走线"),
    "NO_GUARD_RING": ("保护环", "高阻节点周围加接参考电位的保护环并挖空铺铜"), "POUR_NOT_KEPT_OUT": ("铺铜挖空", "高阻节点下方/周围铺铜挖空，避免寄生电容与漏电"),
    "HV_CLEARANCE": ("高压间距", "拉开高压与低压元件至间距要求，并按适用安规复核"), "DECOUPLE_FAR": ("退耦电容位置", "退耦电容移近同网IC（器件中心距工程阈值，max_dist_mm可配；焊盘距另核）"),
    "DECOUPLE_NO_POWER_PIN": ("退耦电容连接", "确认退耦电容一端接电源网、一端接地"), "KEEPOUT_COMPONENT": ("元件位置", "元件移出光窗Keepout区"), "KEEPOUT_TRACE": ("走线路径", "走线绕开光窗Keepout区"),
    "PD_OPAMP_DIST_EXCEEDED": ("PD-运放间距", "PD移近运放反相输入端至规定距离内")}
ALIASES = {"阻值": ("resistance", "value_ohm", "value", "值"), "功率": ("rated_power_w", "power_w", "power")}

def _index(components):  # list[dict] 或 {refdes:dict} -> {refdes:dict}，不改原对象
    if isinstance(components, dict): return {str(k): v for k, v in components.items() if isinstance(v, dict)}
    return {str(c["refdes"]): c for c in components or [] if isinstance(c, dict) and c.get("refdes")}

def _current(comp, field):  # 按字段关键词实读当前值；位置类拼坐标；读不到 None
    if not comp: return None
    if any(k in field for k in ("位置", "间距")):
        x, y = comp.get("x_mm", comp.get("x")), comp.get("y_mm", comp.get("y"))
        return {"x_mm": x, "y_mm": y} if x is not None and y is not None else None
    attrs = comp.get("attrs") if isinstance(comp.get("attrs"), dict) else {}
    for kw, keys in ALIASES.items():
        if kw in field:
            for k in keys:
                if comp.get(k) is not None: return comp[k]
                if attrs.get(k) is not None: return attrs[k]
    return comp.get(field, attrs.get(field))

def build_patch(warnings, components, project=None):  # 纯函数：不改入参、不写文件
    index, patches, seen = _index(components), [], set()
    for warn in warnings or []:
        if not isinstance(warn, dict): continue
        code, ref = str(warn.get("code") or "UNKNOWN"), warn.get("refdes")
        if (key := (ref, code, str(warn.get("message") or ""))) in seen: continue
        seen.add(key)
        field, action = RULES.get(code, ("待人工确认", "按告警信息人工整改后复跑签核"))
        if code.endswith(("_PARAMS_MISSING", "_VALUE_MISSING", "_RATING_MISSING", "_NO_COORD")):
            field, action = "签核参数/坐标", "补齐缺失参数或坐标后复跑签核（缺数据不等于通过）"
        entry = {"refdes": ref, "field": warn.get("field") or field,
                 "current": warn["current"] if "current" in warn else _current(index.get(str(ref)), field),
                 "suggested": warn.get("suggested", warn.get("expected", warn.get("suggestion") or action)),
                 "reason": str(warn.get("message") or code), "code": code,
                 "level": warn.get("level") if warn.get("level") in ("info", "warning", "error") else "warning"}
        if warn.get("net"): entry["net"] = warn["net"]
        patches.append(entry)
    return {"format": "optolint.patch/1", "generated_at": datetime.now(timezone.utc).isoformat(),
            "project": project, "readonly": True, "patches": patches,
            "note": "独立修正建议文件，未修改原工程；逐条人工确认后在EDA中手动改，改完复跑签核。"}

def write_patch(warnings, components, out_path, project=None):  # 只写 .patch.json，防误写工程文件
    out = Path(out_path)
    if not out.name.endswith(".patch.json"): raise ValueError(f"只允许写 .patch.json，拒绝: {out.name}")
    data = build_patch(copy.deepcopy(warnings), copy.deepcopy(components), project)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return out
