"""签核接口的统一入口。字段、单位和兼容写法见 docs/INTERFACE.md。"""
import re

from lint._components import connect, normalize_components
from lint._geometry import normalize_windows, unit_scale_mm, xy
from lint._nets import flat_pins, normalize_nets
from lint.params_guard import STR_LIST

LIST_KEYS = STR_LIST | {"pd_refdes", "opamp_refdes"}
ALIASES = {"supply_voltage_v": ("vcc_v", "vsupply_v"),
           "led_vf_v": ("vf_v", "vf"), "led_if_max_a": ("if_max_a", "if_max"),
           "resistor_power_w": ("resistor_rated_power_w", "rated_power_w"),
           "target_current_a": ("i_target_a", "iled_a"),
           "sense_voltage_v": ("vref_v", "vcs_v"), "cs_refdes": ("sense_refdes",)}


def normalize_params(params, scale=None):
    out = dict(params or {})
    if scale is None:
        scale = unit_scale_mm(out)
    if "coord_unit" in out or scale != 1:
        out["coord_unit"] = "mm"
    for key in LIST_KEYS & out.keys():
        if isinstance(out[key], str):
            out[key] = [out[key]] if out[key] else []
    if out.get("power_pins"):
        out["power_pins"] = [xy(p, scale) for p in out["power_pins"]]
    normalize_windows(out, scale)
    for key, aliases in ALIASES.items():
        for alias in aliases:
            if out.get(alias) is not None:
                out.setdefault(key, out[alias])
                break
    return out


def normalize_project(project):
    data = {"components": project} if isinstance(project, list) else dict(project or {})
    params = data.get("params") or data.get("spec") or data.get("parameters") or {}
    params = params if isinstance(params, dict) else {}
    scale = unit_scale_mm(params, data.get("assumptions"))
    components = normalize_components(data.get("components"), scale)
    refs = {c["id"]: c["refdes"] for c in components if c.get("id") is not None}
    nets = normalize_nets(data.get("nets"), scale, refs)
    connect(components, nets, flat_pins(data.get("pin_nets"), scale, refs))
    return dict(data, components=components, nets=nets, params=normalize_params(params, scale))


def normalize_warning(raw, rule="rule_warning"):
    # 仅输出报告模式允许的字段。建议由 runner 单独收集。
    raw = raw if isinstance(raw, dict) else {"message": str(raw)}
    code = str(raw.get("code") or rule.upper())
    level = str(raw.get("level") or raw.get("severity")).lower()
    w = {"level": level if level in ("info", "warning", "error") else "warning",
         "code": code if re.fullmatch(r"[A-Z][A-Z0-9_]{2,31}", code) else "RULE_WARNING",
         "message": str(raw.get("message") or raw.get("msg") or f"{rule} 告警")[:2000]}
    ref, net, pos = raw.get("refdes"), raw.get("net"), raw.get("position")
    if isinstance(ref, str) and re.fullmatch(r"[A-Za-z]{1,4}[0-9]{1,5}", ref):
        w["refdes"] = ref
    if isinstance(net, str) and net:
        w["net"] = net[:128]
    if isinstance(pos, dict) and all(type(pos.get(k)) in (int, float) and -1000 <= pos[k] <= 1000 for k in ("x_mm", "y_mm")):
        w["position"] = {"x_mm": pos["x_mm"], "y_mm": pos["y_mm"]}
        if pos.get("layer") in ("top", "bottom", "inner"):
            w["position"]["layer"] = pos["layer"]
    return w
