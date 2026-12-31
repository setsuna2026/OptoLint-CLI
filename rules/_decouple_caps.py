"""DECOUPLE 电容分类：容值解析、连接器/模组锚点识别（WO-B12b）。"""
import re
from rules._inputs import part_text

CONN = re.compile(r"^(J|CN|BT|USB)\d", re.I)
MODULE = re.compile(r"ESP32|MINI|MODULE|模组|L76K|SIM\d|NEO-|A9G|BC2\d", re.I)


_UUID = re.compile(r"\b[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}\b|\b[0-9a-fA-F]{8,}\b")
# 型号开头封装尺寸三位码(105=0402/155=0402/212=0805/316=1206 等,WO-B47)。
_SIZE3 = {"105", "107", "155", "168", "188", "212", "219", "316", "325", "432", "550"}


def _model_cap(text):
    """型号三位码容值;跳过 token 开头字母前缀后的尺寸段,取其后真容值码。

    容值码+容差字母+三位电压码(如105K500/475M250)优先:介质段以数字
    结尾时(R5/X5R)真容值码前置数字、旧候选正则漏检,反把电压码500
    误读50pF令1uF bulk被当RF跳过(WO-B103 Q4 C95)。"""
    for tok in text.split():
        m = re.search(r"([1-9][0-9])([0-7])[JKLM]\d{3}(?![0-9])", tok)
        if m:
            return int(m[1]) * 10 ** (int(m[2]) - 12)
        cands = list(re.finditer(r"(?<=[A-Z])([1-9][0-9])([0-7])(?=[A-Z]|$)", tok))  # 词尾容值码如CC0603KRX7R9BB104=100nF(WO-B109)
        for i, m in enumerate(cands):
            initial = re.fullmatch(r"[^0-9A-Za-z]*[A-Z]+", tok[:m.start()])
            if initial and (m[1] + m[2] in _SIZE3 or i + 1 < len(cands)):
                continue  # 尺寸码不当容值;同 token 后面的三位码才是容值码
            return int(m[1]) * 10 ** (int(m[2]) - 12)
    return None


def cap_f(comp):
    """容值(F)：显式值串优先，其次型号三位码(104=100nF/475=4.7uF/226=22uF/330=33pF)。

    attrs 里的 Device/Footprint 等 uuid 不参与匹配(WO-B43)：先剥 uuid/纯十六进制
    长 token，显式值数字前须非字母数字，避免 uuid 尾部 0f/12f 被误读为 0F/12F。
    型号开头尺寸段(UMK105/GRM155 的 105/155)不作容值码(WO-B47)。"""
    text = _UUID.sub(" ", part_text(comp, "model", "value", "name"))
    m = re.search(r"(?<![0-9A-Za-z])(\d+(?:\.\d+)?)\s*([pnuµμ]?)F\b", text, re.I)
    if m:
        return float(m[1]) * {"p": 1e-12, "n": 1e-9, "u": 1e-6,
                              "µ": 1e-6, "μ": 1e-6, "": 1.0}[m[2].lower()]
    return _model_cap(text)


def is_module(comp):
    return bool(MODULE.search(part_text(comp or {}, "model")))


def power_pins(raw):
    """显式 power_pins=[{refdes,x,y,net?}]，缺坐标跳过。"""
    from rules._inputs import items, number
    for p in items(raw):
        if not isinstance(p, dict):
            continue
        x, y = number(p.get("x")), number(p.get("y"))
        if not all(p.get(k) is None or isinstance(p[k], str) for k in ("net", "refdes")):
            continue
        if x is not None and y is not None:
            yield p.get("net"), p.get("refdes"), x, y, "电源引脚"


def skip_list(non_u, ambig, rf, module, judged, before, dedup_n, non_ic=(), redundant=()):
    skips = []
    if non_u: skips.append({"code": "DECOUPLE_NON_U_ANCHOR_SKIPPED", "reason": f"非U位号电源网器件不作锚点(heuristic_no_standard):{','.join(non_u[:12])};去重{before}->{dedup_n},判距电容{judged}个"})
    if ambig: skips.append({"code": "DECOUPLE_ANCHOR_AMBIGUOUS", "reason": f"同网连接器锚点归属不确定未判距:{','.join(map(str, ambig[:12]))}(skipped非clean)"})
    if rf: skips.append({"code": "DECOUPLE_RF_CAP_SKIPPED", "reason": f"<1nF RF/匹配电容不判去耦:{','.join(map(str, rf[:12]))}"})
    if module: skips.append({"code": "DECOUPLE_MODULE_ANCHOR_SKIPPED", "reason": f"模组锚点内部去耦未知未判距:{','.join(map(str, module[:12]))}(skipped非clean)"})
    if non_ic: skips.append({"code": "DECOUPLE_NON_IC_ANCHOR_SKIPPED", "reason": f"U位号误标被动器件不作IC锚点:{','.join(map(str, non_ic[:12]))}(skipped非clean)"})
    if redundant: skips.append({"code": "DECOUPLE_REDUNDANT_SUPPRESSED", "reason": f"远距电容锚点已有近端电容服务或同锚点非最近电容,不重复报缺陷:{','.join(map(str, redundant[:12]))}"})
    if not judged: skips.append({"code": "DECOUPLE_NO_CAPS_JUDGED", "reason": f"无电容被判距(覆盖率0),未签核(skipped非clean);去重{before}->{dedup_n}"})
    return skips
