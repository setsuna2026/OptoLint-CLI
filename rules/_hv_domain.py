# WO-B58:隔离域(低压侧)推断。eprj3 无 side/voltage 属性,光耦板靠拓扑判侧:
# 隔离域网 = 光耦输出脚(COL/EM/VO/OUT;4脚光耦数字脚3/4)所在网 ∪ ISO类网名
# (ISO/ISOLATED/VISO 独立词元,如 GND_ISO/VCC_ISO/ISO_OUT;HV_ISO 类高压词元
# 网名不算)。元件全部已知引脚网都在隔离域内才判低压侧:跨域元件(如同时接
# VCC_3V3/GND 与 ISO_OUT 的连接器)不判侧,光耦本身是隔离器件不入低压侧,
# 输入侧网与输出侧同名(隔离被短接)时该网不作隔离域证据。普通电源/地网
# (GND/VCC 类无 ISO 词元)即使接在光耦输出脚也不作隔离域,防同地误判。
# 这只是侧别推断,间距仍是中心距近似+UNSOLVED 口径,不是安规认证。
import re
from rules._inputs import net_list, net_pins, part_text, pin_map

_ISO = re.compile(r"(^|[^A-Z])ISO([^A-Z]|$)|ISOLATED|(^|[^A-Z])VISO([^A-Z]|$)")
_HVTOK = re.compile(r"(^|[^A-Z])(HV|MAINS|PRIMARY)([^A-Z]|$)")
_PWR = re.compile(r"^(GND|AGND|DGND|PGND|VCC|VDD|AVDD|DVDD|VSS|VBAT|VBUS|VIN|VOUT|EARTH|\d+V\d*|V\d+V\d*)([_+\-/].*)?$")
_OUT = {"COL", "EM", "VO", "VOUT", "OUT", "C", "E"}; _IN = {"AN", "CAT", "A", "K", "LED+", "LED-", "IN", "IN+", "IN-"}


def _iso_net(name):
    up = str(name).upper(); return bool(_ISO.search(up)) and not _HVTOK.search(up)


def _pin_nets(components, nets):
    # (refdes->{脚名大写:网名}, refdes->{网名});元件 pins 与 nets 两路合并,
    # nets 侧无脚号时只进网集合,防跨域元件因丢网被误判全在隔离域。
    pins, comp_nets = {}, {}
    for c in components:
        ref = str(c.get("refdes") or "")
        if ref:
            pins.setdefault(ref, {}).update({k.upper(): v for k, v in pin_map(c).items()})
            comp_nets.setdefault(ref, set()).update(pin_map(c).values())
    for n in net_list(nets):
        name = n.get("name") or n.get("net")
        if not name: continue
        for p in net_pins(n):
            comp_nets.setdefault(p["refdes"], set()).add(name)
            pin = str(p.get("pin") or "").upper()
            if pin: pins.setdefault(p["refdes"], {})[pin] = name
    return pins, comp_nets


def iso_lv_map(components, nets, opto_words):
    """返回 {refdes: 隔离域网名}:全脚在隔离域内的非光耦元件(低压侧推断)。"""
    pins, comp_nets = _pin_nets(components, nets)
    optos = {str(c.get("refdes") or "") for c in components
             if any(w in part_text(c, "refdes", "model", "type", "side", "domain").lower() for w in opto_words)}
    domain, in_nets = set(), set()
    for ref in optos:
        pp = pins.get(ref, {})
        numeric_only = pp and set(pp) <= {"1", "2", "3", "4"}
        for pin, net in pp.items():
            if pin in _IN or (numeric_only and pin in ("1", "2")): in_nets.add(net)
            elif pin in _OUT or (numeric_only and pin in ("3", "4")):
                if _iso_net(net) or not _PWR.match(str(net).upper()): domain.add(net)
    domain = {n for n in domain if n not in in_nets and not _HVTOK.search(str(n).upper())}
    out = {}
    for c in components:
        ref = str(c.get("refdes") or "")
        if not ref or ref in optos: continue
        known = {n for n in comp_nets.get(ref, set()) if n and n != "?"}
        if known and all(n in domain or _iso_net(n) for n in known):
            out[ref] = sorted(known)[0]
    return out
