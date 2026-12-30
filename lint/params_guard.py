# WO-J50: params.json 进 runner 前校验。坏参数只产结构化 errors/warnings，永不抛错；cleaned 只留合法已知键。
import json, math
from pathlib import Path
# 数值键: (下限, 上限, 下限可取等)；范围按光电前端工程量级设，防单位填错的大数
NUM = {"supply_voltage_v": (0, 1000, 0), "vcc_v": (0, 1000, 0), "vsupply_v": (0, 1000, 0), "voltage_v": (0, 10000, 1), "led_vf_v": (0, 20, 0), "vf_v": (0, 20, 0), "sense_voltage_v": (0, 10, 0), "vcs_v": (0, 10, 0), "vref_v": (0, 100, 1), "hv_threshold_v": (0, 10000, 0),
       "isolation_voltage_v": (0, 100000, 0), "led_if_max_a": (0, 10, 0), "if_max_a": (0, 10, 0), "target_current_a": (0, 100, 0), "i_target_a": (0, 100, 0), "iled_a": (0, 100, 0), "resistor_power_w": (0, 1000, 0), "resistor_rated_power_w": (0, 1000, 0),
       "rated_power_w": (0, 1000, 0), "max_dist_mm": (0, 1000, 0), "max_hiz_trace_mm": (0, 1000, 0), "max_pd_opamp_dist_mm": (0, 1000, 0), "min_clearance_mm": (0, 100, 1), "expected_resistance_ohm": (0, 1e9, 0), "derating_factor": (0, 1, 0)}
STR_LIST = {"guard_ring_nets", "high_z_nets", "decouple_caps", "keepout_exempt", "hv_refdes", "lv_refdes", "power_nets", "pour_keepout_nets"}
STR = {"cs_refdes", "sense_refdes", "pd_refdes", "opamp_refdes", "refdes"}
RECT = {"keepout", "keepouts", "keepout_rect", "optical_window"}
KNOWN = set(NUM) | STR_LIST | STR | RECT | {"coord_unit", "clearance_table_mm", "power_pins"}
def _issue(level, code, key, msg): return {"level": level, "code": code, "key": key, "message": msg}
def _num(v): return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
def _rect_ok(v):
    if isinstance(v, list): return bool(v) and all(_rect_ok(r) for r in v)
    if not isinstance(v, dict): return False
    if all(_num(v.get(k)) for k in ("x_min", "y_min", "x_max", "y_max")): return v["x_max"] > v["x_min"] and v["y_max"] > v["y_min"]
    return all(_num(v.get(k)) for k in ("x", "y", "w", "h")) and v["w"] > 0 and v["h"] > 0
def _table_ok(v):  # clearance_table_mm: {电压:间距} 或 [[电压,间距],...]，皆须为正数
    pairs = v.items() if isinstance(v, dict) else v if isinstance(v, list) else []
    try: return bool(pairs) and all(float(a) > 0 and _num(b) and b > 0 for a, b in pairs)
    except (TypeError, ValueError): return False
def _pins_ok(v): return isinstance(v, list) and all(isinstance(p, dict) and isinstance(p.get("refdes"), str) and _num(p.get("x")) and _num(p.get("y")) for p in v)
def validate_params(params):
    # 返回 {ok, errors, warnings, params}；ok=无 error（未知键仅 warning 并剔除）
    errors, warnings, clean = [], [], {}
    if params is None: params = {}
    if not isinstance(params, dict):
        return {"ok": False, "warnings": [], "params": {}, "errors": [_issue("error", "PARAMS_NOT_OBJECT", None, f"params 须为 JSON 对象，收到 {type(params).__name__}")]}
    for key, v in params.items():
        if key not in KNOWN: warnings.append(_issue("warning", "PARAM_UNKNOWN_KEY", key, f"未知键 {key}，已剔除（拼写错误？）")); continue
        if key in NUM:
            lo, hi, eq = NUM[key]
            if not _num(v): errors.append(_issue("error", "PARAM_TYPE", key, f"{key} 须为有限数值，收到 {v!r}"))
            elif v < lo or (v == lo and not eq) or v > hi: errors.append(_issue("error", "PARAM_RANGE", key, f"{key}={v} 超出范围 ({lo}, {hi}]，查单位"))
            else: clean[key] = v
        elif key == "coord_unit":
            if isinstance(v, str) and v.lower() in ("mm", "mil", "inch"): clean[key] = v.lower()
            else: errors.append(_issue("error", "PARAM_ENUM", key, f"coord_unit 须为 mm/mil/inch，收到 {v!r}"))
        elif key in STR_LIST:
            if isinstance(v, str) and v: clean[key] = [v]; warnings.append(_issue("warning", "PARAM_COERCED", key, f"{key} 单值已包成列表"))
            elif isinstance(v, list) and all(isinstance(s, str) and s for s in v): clean[key] = list(v)
            else: errors.append(_issue("error", "PARAM_TYPE", key, f"{key} 须为非空字符串列表，收到 {v!r}"))
        elif key in STR:
            if isinstance(v, str) and v: clean[key] = v
            else: errors.append(_issue("error", "PARAM_TYPE", key, f"{key} 须为非空字符串，收到 {v!r}"))
        elif key in RECT:
            if _rect_ok(v): clean[key] = v
            else: errors.append(_issue("error", "PARAM_BAD_RECT", key, f"{key} 须为 x_min<x_max/y_min<y_max 或 x/y/w/h>0 的矩形"))
        elif key == "clearance_table_mm":
            if _table_ok(v): clean[key] = v
            else: errors.append(_issue("error", "PARAM_BAD_TABLE", key, "clearance_table_mm 须为正数电压->正数间距映射或数对列表"))
        elif _pins_ok(v): clean[key] = v
        else: errors.append(_issue("error", "PARAM_BAD_PINS", key, "power_pins 须为 [{refdes,x,y}] 列表"))
    return {"ok": not errors, "errors": errors, "warnings": warnings, "params": clean}
def load_params(path):
    # 读 params.json 并校验；缺文件/坏 JSON 同样结构化报错不抛
    try: raw = Path(path).read_text(encoding="utf-8")
    except OSError as e: return {"ok": False, "warnings": [], "params": {}, "errors": [_issue("error", "PARAMS_FILE", None, f"读不到 params 文件 {path}: {e.strerror or e}")]}
    try: data = json.loads(raw)
    except ValueError as e: return {"ok": False, "warnings": [], "params": {}, "errors": [_issue("error", "PARAMS_JSON", None, f"params 不是合法 JSON: {e}")]}
    return validate_params(data)
guard_params = validate_params
