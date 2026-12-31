"""规则三态(triggered|skipped|clean)与解析质量门(WO-B06a,承WO-B01手术包)。

skipped=规则对象存在但缺签核参数/证据而未签核,或覆盖率为0;与clean(真签核无告警)
严格区分,禁止把静默漏检伪装成clean。规则以check_with_state()->(alerts,skips)
上报skips=[{code,refdes?,reason}];未上报覆盖率的规则coverage=unreported。
bad_ratio=bad_lines/(bad_lines+records)>0.20时PARSE_DEGRADED,禁止exit0/pass解读。
"""

def parse_gate(stats):
    bad, rec = stats.get("bad_lines"), stats.get("records")
    if type(bad) is not int or type(rec) is not int or bad + rec <= 0:
        return None
    ratio = bad / (bad + rec)
    if ratio <= 0.20:
        return None
    return {"level": "warning", "code": "PARSE_DEGRADED",
            "message": f"解析坏行率{ratio:.1%}(bad_lines {bad}/{bad + rec})>20%,结果降级:"
                       "禁止以clean/pass解读,须核多版叠加/字段丢失"}


def entry(name, findings, skips, coverage):
    clean = []
    for s in skips or []:
        if isinstance(s, dict) and s.get("code") and s.get("reason"):
            item = {"code": str(s["code"])[:64], "reason": str(s["reason"])[:500]}
            if isinstance(s.get("refdes"), str) and s["refdes"]:
                item["refdes"] = s["refdes"][:16]
            clean.append(item)
    state = "triggered" if findings else "skipped" if clean else "clean"
    return {"rule": name, "state": state, "findings": findings, "skipped": clean,
            "skip_reasons": [s["reason"] for s in clean], "coverage": coverage}


def incomplete_gate(n_components, n_rules, tri):
    """WO-ASTRA1假通过P0:pass须工程非空+规则非零+至少1条真clean,否则incomplete。"""
    why = [t for t, bad in (("空工程(0器件)", not n_components), ("零规则", not n_rules),
           ("全skipped", bool(n_rules) and tri["skipped"] == n_rules),
           ("零clean规则", bool(n_rules) and not tri["clean"])) if bad]
    warn = {"level": "warning", "code": "SIGNOFF_INCOMPLETE",
            "message": "签核未完成:" + "/".join(why) + ";skipped≠clean,不得以pass/满分解读"} if why else None
    return why, warn
