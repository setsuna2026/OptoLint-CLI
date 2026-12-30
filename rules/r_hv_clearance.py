# 高压/光耦与低压侧元件隔离间距工程估算检查(纯函数,无IO;不是安规认证)。
# 假设:1)x/y默认mm(params coord_unit可mil/inch);无宽高用中心距近似边距,
#   会漏检大封装,给width/height(mm)则按外接圆半径扣减。
# 2)侧别优先级:params hv_refdes/lv_refdes > 元件side/domain显式字段
#   > nets的side/网名高压词元/voltage_v > 元件voltage_v(>hv_threshold_v默认60)
#   > 光耦型号(按高压侧隔离器件计) > 隔离域推断(WO-B58:全脚在光耦
#   WO-B18b:型号/位号文本含hv子串(如超级电容PHV-5R4H474)不是高压域
#   证据,不判侧;hv/lv只认独立词元,无高压域/光耦证据不报UNSOLVED。
#   输出侧网域/ISO类网名内判低压侧,跨域元件不判侧,见 _hv_domain);
#   判不出侧别或无坐标跳过,无高压对象时隔离域元件 alone 仍 skipped。
# 3)最小间距:params clearance_table_mm={电压V:间距mm}或[[V,mm],...],按
#   工作电压(voltage_v/isolation_voltage_v,默认250)取不小于它的最小档;
#   未给表且无min_clearance_mm:缺封装爬电/开槽参数,报warning级
#   HV_CLEARANCE_UNSOLVED并明示来源=DEFAULT_TABLE工程估算,不静默套用、
#   不据此判定安规通过。它不靠IEC名义,不是IEC 60664爬电表,
#   未建污染等级/材料组(CTI)/基本或加强绝缘,不能宣称符合IEC 60664;
#   min_clearance_mm可直接覆盖。间距>=估算要求不报,小于报error。
# 待办:光耦须读具体封装数据手册的外部爬电/电气间隙(UL 1577、IEC/EN
#   60747-5-5)及板上焊盘/开槽对壳体爬电路径的影响;当前中心距减外接圆
#   半径只是板上元件间距近似,不等于封装外部爬电。
import math, re
from rules._inputs import as_text, component_list, items, mapping, names, net_list, net_refs, number, part_text
from rules._hv_domain import iso_lv_map

DEFAULT_TABLE = {50: 1.0, 100: 2.0, 250: 5.0, 400: 8.0, 600: 12.0, 1000: 20.0}
OPTO = ("opto", "光耦", "pc817", "el817", "tlp", "hcpl", "6n137", "ps2501", "l817")
HV_WORDS = ("hv", "high_voltage", "primary", "mains", "高压", "一次侧", "市电"); LV_WORDS = ("lv", "low_voltage", "secondary", "低压", "二次侧", "selv"); UNIT_MM = {"mm": 1.0, "mil": 0.0254, "inch": 25.4}


def _has_word(text, words): return any(re.search(rf"(?<![a-z0-9]){w}(?![a-z0-9])", text) if w in ("hv", "lv") else w in text for w in words)  # hv/lv须独立词元(PHV不算)
def _side_word(text): return "hv" if _has_word(text, HV_WORDS) else ("lv" if _has_word(text, LV_WORDS) else None)
def _explicit_side(c):  # 只认side/domain显式字段(含attrs同名),型号文本不作侧别证据
    a = {as_text(k).lower(): v for k, v in mapping(c.get("attrs")).items()}; return _side_word(" ".join(as_text(v).lower() for v in (c.get("side"), c.get("domain"), a.get("side"), a.get("domain")) if v))


def _voltage_side(row, threshold): volt = number(row.get("voltage_v")); return None if volt is None else ("hv" if volt > threshold else "lv")


def _net_map(nets, threshold):
    # nets: [{name,refdes|components|pins,side,voltage_v}] 或 {name:[refdes]}
    out = {}
    for n in net_list(nets):  # 同元件跨hv/lv两域网不判侧(光耦/连接器),防末网覆盖
        side = _side_word(as_text(n.get("side", "")).lower()) or _side_word(as_text(n.get("name") or n.get("net") or "").lower()) or _voltage_side(n, threshold)
        for ref in net_refs(n):
            prev = out.get(ref); out[ref] = (side if prev is None or prev[0] in (None, side) else "both", n.get("name") if side else (prev[1] if prev else None))
    return {ref: (None if side == "both" else side, net) for ref, (side, net) in out.items()}


def _required(params):
    if params.get("min_clearance_mm") is not None: return number(params["min_clearance_mm"])
    table = params.get("clearance_table_mm") or DEFAULT_TABLE
    rows = table.items() if isinstance(table, dict) else items(table)
    pairs = [(number(r[0]), number(r[1])) for r in rows if isinstance(r, (list, tuple)) and len(r) == 2]
    volt = number(params.get("voltage_v", params.get("isolation_voltage_v", 250)))
    if volt is None or not pairs or any(None in pair for pair in pairs): return None
    pairs.sort(); return next((mm for v, mm in pairs if volt <= v), pairs[-1][1])


def _classify(c, params, net_map, threshold, iso_map):
    ref = str(c.get("refdes") or ""); net_side, net = net_map.get(ref, (None, None))
    forced = "hv" if ref in names(params.get("hv_refdes")) else ("lv" if ref in names(params.get("lv_refdes")) else None)
    if forced: return forced, net
    text = part_text(c, "refdes", "model", "type").lower(); side = _explicit_side(c) or ("hv" if any(w in text for w in OPTO) else None) or net_side or _voltage_side(c, threshold) or ("lv" if ref in iso_map else None)
    return side, net or iso_map.get(ref)


def _dist(hv, lv, scale):
    dist = math.hypot(float(hv["x"]) - float(lv["x"]), float(hv["y"]) - float(lv["y"])) * scale
    for c in (hv, lv):
        w, h = number(c.get("width_mm") or c.get("width")), number(c.get("height_mm") or c.get("height"))
        if w and h: dist -= math.hypot(w, h) / 2
    return dist


def check_with_state(components, nets=None, params=None):
    """返回告警[{level,code,refdes,net,message}],无违规且参数齐全返回[]。"""
    params = mapping(params); threshold = number(params.get("hv_threshold_v"), 60); required = _required(params)
    scale = UNIT_MM.get(as_text(params.get("coord_unit", "mm")), 1.0); user_given = params.get("min_clearance_mm") is not None or bool(params.get("clearance_table_mm")); basis = "用户给定间距要求(未按IEC 60664认证)" if user_given else "UNSOLVED(缺封装爬电/开槽参数,来源=DEFAULT_TABLE)默认工程估算间距(未按IEC 60664认证)"
    if required is None: return [], [{"code": "HV_NO_REQUIREMENT", "reason": "间距要求无法解析(min_clearance_mm/clearance_table_mm/电压),隔离间距未签核(skipped非clean)"}]

    comps = component_list(components); net_map = _net_map(nets, threshold); iso_map = iso_lv_map(comps, nets, OPTO)
    placed = [(side, net, c) for c in comps if number(c.get("x")) is not None
              and number(c.get("y")) is not None for side, net in [_classify(c, params, net_map, threshold, iso_map)] if side]
    hv_side = [p for p in placed if p[0] == "hv"]; lv_side = [p for p in placed if p[0] == "lv"]; alerts = []
    if not user_given and hv_side and lv_side: alerts.append({"level": "warning", "code": "HV_CLEARANCE_UNSOLVED",
        "refdes": hv_side[0][2].get("refdes"), "net": hv_side[0][1] or "", "message": f"UNSOLVED:{hv_side[0][2].get('refdes')}缺封装爬电/开槽参数,已套用DEFAULT_TABLE默认工程估算{required:.2f}mm(非爬电距离、非电气间隙,未按IEC 60664认证),不能据此判定安规通过;请给clearance_table_mm/min_clearance_mm或按封装数据手册复核"})
    for _, hv_net, hv in hv_side:
        for _, lv_net, lv in lv_side:
            dist = _dist(hv, lv, scale)
            if dist < required:
                alerts.append({"level": "error", "code": "HV_CLEARANCE", "refdes": hv.get("refdes"),
                    "net": hv_net or lv_net or "", "message": f"{hv.get('refdes')}(高压/光耦侧)与"
                    f"{lv.get('refdes')}(低压侧)中心距/元件间距近似{dist:.2f}mm（非爬电距离、非电气间隙）"
                    f"<{basis}{required:.2f}mm,请拉开布局或开槽并按适用安规复核"})
    skips = [] if hv_side and lv_side else [{"code": "HV_NO_HV_LV_PAIR", "reason": f"可判高压侧{len(hv_side)}/低压侧{len(lv_side)}个(须侧别+坐标),无配对未签核(skipped非clean)"}]
    return alerts, skips
def check(components, nets=None, params=None): return check_with_state(components, nets, params)[0]
