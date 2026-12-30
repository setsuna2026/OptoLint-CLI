"""SYMBOL 引脚名抽取（WO-B45）：按 (符号 uuid, pin id) 键控防串脚，经 Symbol 属性挂
pin_names，connect 再别名进 pins；PCB 靠唯一 Designator/Device 对应，冲突丢弃不猜。"""


def collect_symbol_pin(store, document, payload):
    """收 SYMBOL 文档 ATTR 的 Pin Name/Pin Number（parentId 为 pin 记录 id）。"""
    if document.get("docType") != "SYMBOL" or not document.get("uuid"):
        return
    key, pid, value = payload.get("key"), payload.get("parentId"), payload.get("value")
    if key not in ("Pin Name", "Pin Number") or type(pid) not in (str, int):
        return
    if type(value) not in (str, int) or str(value) == "":
        return
    store.setdefault((document["uuid"], pid), {}).setdefault(key, set()).add(str(value))


def symbol_pin_names(store):
    """{符号uuid: {焊盘号: 引脚名}}；同号多名/同脚多值冲突的焊盘号整号丢弃。"""
    out, bad = {}, set()
    for (uuid, _pid), kv in store.items():
        names, nums = kv.get("Pin Name", set()), kv.get("Pin Number", set())
        if len(names) != 1 or len(nums) != 1:
            continue
        num, name = next(iter(nums)), next(iter(names))
        pins = out.setdefault(uuid, {})
        if num in pins and pins[num] != name:
            bad.add((uuid, num))
        else:
            pins[num] = name
    for uuid, num in bad:
        out[uuid].pop(num, None)
    return out


def _unique(pairs):
    """key->value 唯一映射；同 key 不同 value 时整 key 丢弃。"""
    out, bad = {}, set()
    for key, value in pairs:
        if not isinstance(key, str) or not key or not isinstance(value, str) or not value:
            continue
        if key in out and out[key] != value:
            bad.add(key)
        else:
            out[key] = value
    return {k: v for k, v in out.items() if k not in bad}


def attach_pin_names(comps, by_symbol):
    """挂 pin_names：Symbol 直挂优先，其次唯一位号、唯一 Device 对应。"""
    by_ref = _unique((c.get("refdes"), (c.get("attrs") or {}).get("Symbol")) for c in comps)
    by_dev = _unique(((c.get("attrs") or {}).get("Device"),
                      (c.get("attrs") or {}).get("Symbol")) for c in comps)
    for comp in comps:
        attrs = comp.get("attrs") or {}
        symbol = attrs.get("Symbol") or by_ref.get(comp.get("refdes")) or by_dev.get(attrs.get("Device"))
        comp["pin_names"] = dict(by_symbol.get(symbol, {})) if isinstance(symbol, str) else {}


def pin_name_aliases(pins, pin_names):
    """引脚名->网络别名；同名多脚须同网（或无网）才别名，防同名串脚。"""
    if not isinstance(pin_names, dict):
        return {}
    out = {}
    for num, name in pin_names.items():
        net = pins.get(str(num))
        if not net or not isinstance(name, str) or not name or name in pins or name in out:
            continue
        if all(pins.get(str(n)) in (None, net) for n, nm in pin_names.items() if nm == name):
            out[name] = net
    return out
