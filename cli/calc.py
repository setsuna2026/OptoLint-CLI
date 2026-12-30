"""calc JSON 分发、单位换算与输出序列化。"""
import json, math, sys
from dataclasses import asdict, is_dataclass
from pathlib import Path
from core.led_power import led_string
from core.link_budget import link_budget
from core.tia_calc import design_tia
from core.tia_noise import tia_noise


def _link(**params):
    if "distance_m" in params:
        if "distance_km" in params:
            raise ValueError("distance_m 与 distance_km 只能给一个")
        distance = params.pop("distance_m")
        if isinstance(distance, bool) or not isinstance(distance, (int, float)):
            raise TypeError("distance_m 须为数值")
        if not math.isfinite(distance) or distance < 0:
            raise ValueError("distance_m 须为非负有限数")
        params["distance_km"] = distance / 1000.0
    return link_budget(**params)


SECTIONS = {"link": _link, "tia": design_tia, "noise": tia_noise, "led": led_string}


def emit(payload, code):
    print(json.dumps(payload, ensure_ascii=False))
    return code


def clean(value):  # 非有限浮点(如SNR=-inf)转None,保证合法JSON
    return None if isinstance(value, float) and not math.isfinite(value) else {k: clean(v) for k, v in value.items()} if isinstance(value, dict) else value


def run_calc(source):
    try:
        raw = sys.stdin.read() if source in (None, "-") else Path(source).read_text(encoding="utf-8")
        spec = json.loads(raw)
        if not isinstance(spec, dict) or not (set(spec) & set(SECTIONS)) or set(spec) - set(SECTIONS):
            raise ValueError(f"输入须为JSON对象,至少含{'/'.join(SECTIONS)}一段且无未知字段")
        result = {}
        for name, fn in SECTIONS.items():
            if name in spec:
                if not isinstance(spec[name], dict): raise ValueError(f"{name}段须为JSON对象")
                out = fn(**spec[name])
                result[name] = clean(asdict(out) if is_dataclass(out)
                                     else dict(out._asdict()) if hasattr(out, "_asdict") else out)
    except (OSError, ValueError, TypeError) as exc:
        return emit({"ok": False, "error": {"code": "INVALID_INPUT", "message": str(exc)}}, 2)
    return emit({"ok": True, "result": result}, 0)
