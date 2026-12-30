"""TIA跨阻放大器参数综合(纯函数,无IO)。

标准二阶模型(单极点运放A(s)=wu/s,wu=2*pi*GBW;Cin=PD结电容+杂散+运放输入电容
集总;忽略Rf寄生、输出负载与运放第二极点,结果为估算值):
  Zt(s)=-Rf/[1+s*(Rf*Cf+1/wu)+s^2*Rf*(Cin+Cf)/wu]
  w0=sqrt(wu/(Rf*(Cin+Cf)));Q=1/[w0*(Rf*Cf+1/wu)](默认Butterworth Q=1/sqrt(2))
  Cf由目标Q反解(不动点迭代,因w0含Cf);f-3dB由二阶低通幅频精确解;
  相位裕度由阻尼比zeta=1/(2Q)的标准二阶关系估算。
"""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class TIAResult:
    rf_ohm: float; cf_f: float; f0_hz: float; f_3db_hz: float
    q: float; phase_margin_deg: float; meets_bandwidth: bool | None


def _pos(name, value):
    if value is None or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive finite number, got {value!r}")
    return float(value)


def design_tia(*, cin_f, gbw_hz, rf_ohm=None, target_gain_ohm=None,
               photocurrent_a=None, vout_v=None, target_bandwidth_hz=None,
               cf_f=None, q_target=1 / math.sqrt(2)):
    """由目标增益/光电流、带宽、Cin、GBW综合Rf/Cf并估算带宽与相位裕度。"""
    cin, gbw = _pos("cin_f", cin_f), _pos("gbw_hz", gbw_hz)
    _pos("q_target", q_target)
    if (photocurrent_a is None) != (vout_v is None):
        raise ValueError("photocurrent_a and vout_v must be given together")
    if rf_ohm is not None:
        rf = _pos("rf_ohm", rf_ohm)
    elif target_gain_ohm is not None:
        rf = _pos("target_gain_ohm", target_gain_ohm)
    elif photocurrent_a is not None:
        rf = _pos("vout_v", vout_v) / _pos("photocurrent_a", photocurrent_a)
    else:
        raise ValueError("give rf_ohm, target_gain_ohm, or photocurrent_a+vout_v")
    wu = 2 * math.pi * gbw
    if cf_f is not None:
        cf = _pos("cf_f", cf_f)
    else:
        cf = math.sqrt(cin / (math.pi * gbw * rf))  # Butterworth近似初值
        for _ in range(50):
            w0 = math.sqrt(wu / (rf * (cin + cf)))
            cf = (1 / (q_target * w0) - 1 / wu) / rf
        if cf <= 0:
            raise ValueError("no positive Cf reaches q_target; raise GBW or lower Q")
    w0 = math.sqrt(wu / (rf * (cin + cf)))
    q = 1 / (w0 * (rf * cf + 1 / wu))
    b = 1 / q**2 - 2
    f_3db = w0 / (2 * math.pi) * math.sqrt((-b + math.sqrt(b * b + 4)) / 2)
    zeta = 1 / (2 * q)
    pm = math.degrees(math.atan(2 * zeta / math.sqrt(math.sqrt(1 + 4 * zeta**4) - 2 * zeta**2)))
    meets = None if target_bandwidth_hz is None else f_3db >= _pos("target_bandwidth_hz", target_bandwidth_hz)
    return TIAResult(rf, cf, w0 / (2 * math.pi), f_3db, q, pm, meets)
