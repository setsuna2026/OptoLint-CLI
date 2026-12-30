"""光电二极管识别（WO-B60，r_guard_ring/r_pd_dist 共用）。

强证据：photodiode/光电二极管/BPW 系（口径同 r_led_current 的 B48/B56）。
裸 PD 只在剔除功耗缩写语境后才认：Description 里常见的
「Pd - Power Dissipation:215mW」是额定功耗不是光电二极管，USB PD 同理；
只靠它命中的器件不得判 PD（skipped 非 clean），真 PD 靠强证据仍认。
"""
import re

from rules._inputs import part_text

_STRONG = re.compile(r"photodiode|photo[_-]?diode|光电二极管|\bBPW\d", re.I)
_BARE_PD = re.compile(r"\bPD\b", re.I)
# 功耗语境：Pd-Power Dissipation / Power Dissipation (Pd) / Pd:215mW / Pd功耗 / USB PD
_NOT_PD = re.compile(
    r"\bpd\b\s*[-–—:=]?\s*power\s+dissipation"
    r"|power\s+dissipation\s*\(?\s*\bpd\b\s*\)?"
    r"|\bpd\b\s*[:=]?\s*[\d.]+\s*[mwk]?w\b"
    r"|\bpd\b\s*功耗|功耗\s*\(?\s*\bpd\b\s*\)?"
    r"|\busb[-\s]?pd\b", re.I)


def is_photodiode(comp):
    text = part_text(comp, "role", "kind", "type", "model")
    return bool(_STRONG.search(text)
                or _BARE_PD.search(_NOT_PD.sub(" ", text)))
