# 高压/光耦与低压侧元件隔离间距工程估算检查(纯函数,无IO;不是安规认证)。
# 假设:1)x/y默认mm(params coord_unit可mil/inch);无宽高用中心距近似边距,
#   会漏检大封装,给width/height(mm)则按外接圆半径扣减。
# 2)侧别优先级:params hv_refdes/lv_refdes > 元件side/domain/attrs关键词
#   > nets的side/voltage_v > 元件voltage_v(>hv_threshold_v默认60为高压)
#   > 型号关键词(光耦按高压侧隔离器件计);判不出侧别或无坐标跳过。
# 3)最小间距:params clearance_table_mm={电压V:间距mm}或[[V,mm],...],按
#   工作电压(voltage_v/isolation_voltage_v,默认250)取不小于它的最小档;
#   未给表用DEFAULT_TABLE工程估算。它不靠IEC名义,不是IEC 60664爬电表,
#   未建污染等级/材料组(CTI)/基本或加强绝缘,不能宣称符合IEC 60664;
#   min_clearance_mm可直接覆盖。间距>=估算要求不报,小于报error。
# 待办:光耦须读具体封装数据手册的外部爬电/电气间隙(UL 1577、IEC/EN
#   60747-5-5)及板上焊盘/开槽对壳体爬电路径的影响;当前中心距减外接圆
#   半径只是板上元件间距近似,不等于封装外部爬电。
import math

DEFAULT_TABLE = {50: 1.0, 100: 2.0, 250: 5.0, 400: 8.0, 600: 12.0, 1000: 20.0}
OPTO = ("opto", "光耦", "pc817", "el817", "tlp", "hcpl", "6n137", "ps2501", "l817")
HV_WORDS = ("hv", "high_voltage", "primary", "mains", "高压", "一次侧", "市电")
LV_WORDS = ("lv", "low_voltage", "secondary", "低压", "二次侧", "selv"); UNIT_MM = {"mm": 1.0, "mil": 0.0254, "inch": 25.4}


def _side_word(text):
    return "hv" if any(w in text for w in HV_WORDS) else ("lv" if any(w in text for w in LV_WORDS) else None)


def _net_map(nets, threshold):
    # nets: [{name,refdes|components|pins,side,voltage_v}] 或 {name:[refdes]}
    items = nets.items() if isinstance(nets, dict) else ((n.get("name"), n) for n in nets or [] if isinstance(n, dict))
    out = {}
    for name, n in items:
        members = n if isinstance(n, list) else next((n[k] for k in ("refdes", "components", "pins", "members") if n.get(k)), [])
        side = _side_word(str(n.get("side", "")).lower()) if isinstance(n, dict) else None
        volt = n.get("voltage_v") if isinstance(n, dict) else None
        if side is None and volt is not None:
            side = "hv" if float(volt) > threshold else "lv"
        out.update({str(ref): (side, name) for m in members for ref in [m.get("refdes") if isinstance(m, dict) else m] if ref})
    return out


def _required(params):
    if params.get("min_clearance_mm") is not None: return float(params["min_clearance_mm"])
    table = params.get("clearance_table_mm") or DEFAULT_TABLE
    pairs = sorted((float(k), float(v)) for k, v in (table.items() if isinstance(table, dict) else table))
    volt = float(params.get("voltage_v", params.get("isolation_voltage_v", 250)))
    return next((mm for v, mm in pairs if volt <= v), pairs[-1][1])


def _classify(c, params, net_map, threshold):
    ref = str(c.get("refdes") or ""); net_side, net = net_map.get(ref, (None, None))
    forced = "hv" if ref in (params.get("hv_refdes") or []) else ("lv" if ref in (params.get("lv_refdes") or []) else None)
    if forced: return forced, net
    vals = [c.get(k) for k in ("refdes", "model", "type", "side", "domain")]
    text = " ".join(str(v) for v in vals + list((c.get("attrs") or {}).values()) if v).lower()
    volt = c.get("voltage_v")
    side = _side_word(text) or net_side or (("hv" if float(volt) > threshold else "lv") if volt is not None else None) or ("hv" if any(w in text for w in OPTO) else None)
    return side, net


def _dist(hv, lv, scale):
    dist = math.hypot(float(hv["x"]) - float(lv["x"]), float(hv["y"]) - float(lv["y"])) * scale
    for c in (hv, lv):
        w, h = c.get("width_mm") or c.get("width"), c.get("height_mm") or c.get("height")
        if w and h: dist -= math.hypot(float(w), float(h)) / 2
    return dist


def check(components, nets=None, params=None):
    """返回告警[{level,code,refdes,net,message}],无违规返回[]。"""
    params = params or {}; threshold = float(params.get("hv_threshold_v", 60))
    required = _required(params); scale = UNIT_MM.get(params.get("coord_unit", "mm"), 1.0)
    basis = ("用户给定间距要求(未按IEC 60664认证)" if params.get("min_clearance_mm") is not None
             or params.get("clearance_table_mm") else "默认工程估算间距(非IEC 60664认证爬电值)")
    net_map = _net_map(nets, threshold)
    comps = components.values() if isinstance(components, dict) else components or []
    placed = [(side, net, c) for c in comps if c.get("x") is not None and c.get("y") is not None
              for side, net in [_classify(c, params, net_map, threshold)] if side]
    alerts = []
    for _, hv_net, hv in (p for p in placed if p[0] == "hv"):
        for _, lv_net, lv in (p for p in placed if p[0] == "lv"):
            dist = _dist(hv, lv, scale)
            if dist < required:
                alerts.append({"level": "error", "code": "HV_CLEARANCE", "refdes": hv.get("refdes"),
                    "net": hv_net or lv_net or "", "message": f"{hv.get('refdes')}(高压/光耦侧)与"
                    f"{lv.get('refdes')}(低压侧)间距约{dist:.2f}mm<{basis}{required:.2f}mm,请拉开布局或开槽并按适用安规复核"})
    return alerts
