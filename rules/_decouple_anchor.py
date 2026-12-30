"""DECOUPLE 锚点归属(WO-B13b):非IC锚排除、已服务锚点冗余抑制、电容组只报最近。"""
import re
from rules._inputs import number

_PASSIVE = re.compile(r"\d+(?:\.\d+)?\s*(?:[unmµμ]H|[pnuµμ]F|Ω|ohm)\b|电感|inductor", re.I)


def anchor_pins(pins, by_ref, is_power):
    """同网 U 位号锚点:有焊盘坐标用电源引脚,否则器件中心。

    U 位号误标被动器件(型号/值含电感/电容/电阻量值,如10uH电感)不作IC锚点,
    返回 (anchors, excluded_refs) 以便显式记skip。"""
    out, excluded = [], []
    for net, ref, x, y in pins:
        comp = by_ref.get(ref) or {}
        px, py = number(x, number(comp.get("x"))), number(y, number(comp.get("y")))
        if is_power(net) and re.match(r"U\d", str(ref or "")) and px is not None and py is not None:
            text = " ".join(v for v in (comp.get(k) for k in ("model", "value", "name")) if isinstance(v, str))
            if _PASSIVE.search(text):
                if ref not in excluded: excluded.append(ref)
                continue
            out.append((net, ref, px, py, "电源引脚" if x is not None and y is not None else "IC器件中心"))
    return out, excluded


def select_far(cand_far, entries, max_d):
    """候选为电容最近锚点远距项;返回 (reported, redundant_refs)。

    服务按(网,器件)计(同器件多电源脚同轨):bulk候选被阈内任一电容服务且
    同网另有bulk电容时属冗余轨电容(唯一bulk远置仍报);非bulk候选须近端
    非bulk服务,或锚点已有≥2颗bulk在max_dist内(输入电容组)才算冗余
    ——单颗bulk不替代边际超阈的最近100nF。例外(WO-B71):单颗bulk已在
    max_dist内且候选距锚>2倍阈值(error界)时,候选远离所有锚点属轨电容
    归属错,不报;bulk仅在放宽阈内(>max_dist)或候选边际超阈仍报。组只报最近。"""
    def served(d, ref, lim, bulk, p):
        same = [e for e in entries if e[4][0] == p[0] and e[4][1] == p[1]]
        if bulk:
            other_bulk = any(e[3] and e[1] != ref and e[4][0] == p[0] for e in entries)
            return other_bulk and any(e[0] <= lim for e in same)
        near_bulk = {e[1] for e in same if e[3] and e[0] <= max_d}
        return (any(not e[3] and e[0] <= max_d for e in same)
                or len(near_bulk) >= 2 or (bool(near_bulk) and d > 2 * lim))
    best = {}
    for d, ref, lim, bulk, p in cand_far:
        key = (p[0], p[1], round(p[2], 3), round(p[3], 3))
        if not served(d, ref, lim, bulk, p) and (key not in best or d < best[key][0]):
            best[key] = (d, ref, lim, bulk, p)
    reported = {ref: (d, lim, bulk, p) for d, ref, lim, bulk, p in best.values()}
    redundant = sorted({ref for _, ref, _, _, _ in cand_far if ref not in reported})
    return reported, redundant
