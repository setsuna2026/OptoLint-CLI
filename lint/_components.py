"""统一元件字段，在元件和网络之间补全已知的连接。"""
from lint._geometry import xy
from parser.eprj3_loader import MODEL_KEYS, REFDES_KEYS, pin_name_aliases


def _pins(raw):
    if isinstance(raw, dict):
        pairs = raw.items()
    else:
        pairs = ((p.get("name") or p.get("pin"), p.get("net")) for p in raw or [] if isinstance(p, dict))
    return {str(pin): str(net) for pin, net in pairs if pin not in (None, "") and net}


def _text(attrs, keys):
    return next((attrs[k] for k in keys if isinstance(attrs.get(k), str) and attrs[k]), None)


def normalize_components(components, scale=1):
    items = components.items() if isinstance(components, dict) else ((None, c) for c in components or [])
    out = []
    for key, raw in items:
        if not isinstance(raw, dict):
            continue
        c = xy(raw, scale)
        attrs = dict(c["attrs"]) if isinstance(c.get("attrs"), dict) else {}
        ref = c.get("refdes") or c.get("ref") or c.get("designator") or _text(attrs, REFDES_KEYS) or key
        c["refdes"] = str(ref) if ref else None
        c["model"] = c.get("model") or _text(attrs, MODEL_KEYS) or c.get("partId")
        # LED 规则从 attrs 读数，检测电阻还可从顶层读。保留原值及单位串。
        for field in ("value", "resistance_ohm", "rated_power_w", "power_w", "vf_v", "if_max_a"):
            if field in c:
                attrs.setdefault(field, c[field])
        if "value_ohm" in c:
            attrs.setdefault("resistance_ohm", c["value_ohm"])
        c["attrs"], c["pins"] = attrs, _pins(c.get("pins"))
        out.append(c)
    return out


def connect(components, nets, pin_nets):
    # 只写入刚创建的对象。一个脚可能同时出现在功率网和开尔文采样网，保留每条网络记录。
    by_ref = {c["refdes"]: c for c in components if c["refdes"]}
    by_name = {n["name"]: n for n in nets}
    seen = {(n["name"], p["refdes"], p["pin"]): p for n in nets for p in n["pins"]}

    def add(name, p):
        key = (name, p["refdes"], p["pin"])
        if key in seen:
            return
        # 原网络只列位号时就地补脚号。带坐标的无名引脚不猜其归属。
        bare = seen.get((name, p["refdes"], ""))
        if bare and not bare["pin"] and len(bare) == 2:
            bare.update(p)
            seen[key] = bare
            return
        if name not in by_name:
            by_name[name] = {"name": name, "pins": [], "segments": []}
            nets.append(by_name[name])
        by_name[name]["pins"].append(p)
        seen[key] = p

    # 解析器同时给出 nets 和平铺的 pin_nets，重合部分只记一次。
    for name, pin in pin_nets:
        add(name, pin)
    for ref, c in by_ref.items():
        for pin, name in c["pins"].items():
            add(name, {"refdes": ref, "pin": pin})
    for net in nets:
        for p in net["pins"]:
            if p["refdes"] in by_ref and p["pin"]:
                by_ref[p["refdes"]]["pins"].setdefault(p["pin"], net["name"])
    for c in components:  # SYMBOL 引脚名别名进 pins，焊盘号键保留（WO-B45）
        c["pins"].update(pin_name_aliases(c["pins"], c.get("pin_names")))
