"""LED 串限流/检测电阻纯函数。

公式：电阻压降 V_R = Vcc - n×Vf (V)；理想限流电阻
R = V_R / I_目标 (Ω)；若给定实选电阻 R_实，实际电流
I_实 = V_R / R_实 (A)，否则 I_实 = I_目标；电阻功耗
P = V_R × I_实 = I_实²×R_实 (W)；降额比 = P / P_额定。
判定（常用 50% 降额准则）：降额比 ≤0.5 绿，≤0.8 黄，>0.8 红。
假设：各 LED Vf 相同且不随电流/温度变化，供电为理想电压源，
忽略导线与驱动管压降；检测电阻同理，V_R 为其两端压降。
校验：电压/电流/额定功率须为正有限数，颗数须为正整数，
且 Vcc 必须大于 n×Vf（否则无压降可限流，电流不可控）。
"""
import math
from typing import NamedTuple


class LedPowerResult(NamedTuple):
    headroom_v: float          # 电阻压降 V_R
    resistor_ohm: float        # 理想限流电阻
    actual_current_a: float    # 实际串电流
    resistor_power_w: float    # 电阻功耗
    derating_ratio: float      # P / 额定功率
    verdict: str               # 绿 / 黄 / 红


def _pos(name, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} 须为数值")
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} 须为正有限数")


def led_string(supply_v, led_count, vf_v, target_current_a,
               resistor_rating_w=0.25, chosen_resistor_ohm=None):
    """由供电、颗数、单颗 Vf 与目标电流算限流电阻、功耗与降额判定。"""
    _pos("supply_v", supply_v)
    _pos("vf_v", vf_v)
    _pos("target_current_a", target_current_a)
    _pos("resistor_rating_w", resistor_rating_w)
    if isinstance(led_count, bool) or not isinstance(led_count, int):
        raise TypeError("led_count 须为正整数")
    if led_count <= 0:
        raise ValueError("led_count 须为正整数")
    if chosen_resistor_ohm is not None:
        _pos("chosen_resistor_ohm", chosen_resistor_ohm)
    headroom_v = supply_v - led_count * vf_v
    if headroom_v <= 0:
        raise ValueError("supply_v 须大于 led_count×vf_v，否则无压降限流")
    resistor_ohm = headroom_v / target_current_a
    actual = (headroom_v / chosen_resistor_ohm
              if chosen_resistor_ohm is not None else float(target_current_a))
    power_w = headroom_v * actual
    ratio = power_w / resistor_rating_w
    verdict = "绿" if ratio <= 0.5 else "黄" if ratio <= 0.8 else "红"
    return LedPowerResult(headroom_v, resistor_ohm, actual,
                          power_w, ratio, verdict)
