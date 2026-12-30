"""TIA参数综合(纯函数)。二阶模型:A(s)=wu/s,wu=2pi*GBW,Cin为PD+杂散+运放输入集总(未拆CJ+CDIFF+CCM,无PCB寄生1-2pF经验项),忽略Rf寄生/负载/第二极点。
w0=sqrt(wu/(Rf(Cin+Cf))),Q=1/[w0(Rf*Cf+1/wu)]。默认q_target=1/sqrt(2)即Butterworth,对齐TI TIA计算器口径(E2E工程师述其计算器用65度相位裕度/Q=0.707;参考16-references.md第2节);这不是TI SBOA055的45度闭式Cf,勿混引。
Cf由目标Q反解完整二阶式(迭代+回代校验,发散转解析解);Q上限Qmax(s=wu*Rf*Cin:s>=1/2时sqrt(s),否则1/(2sqrt(1-s))),超限无解。f-3dB为二阶精确式;相位裕度由阻尼比zeta=1/(2Q)估算,非环路增益L(jw)实测值,Cf>0时反馈零点另供正相位,故此估算偏保守(约低几度)。"""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class TIAResult:
    rf_ohm: float; cf_f: float; f0_hz: float; f_3db_hz: float
    q: float; phase_margin_deg: float; meets_bandwidth: bool | None


def _pos(name, value):
    if isinstance(value, bool) or value is None or not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a positive finite number, got {value!r}")
    return float(value)


def _q_of(cf, cin, rf, wu):
    return 1 / (math.sqrt(wu / (rf * (cin + cf))) * (rf * cf + 1 / wu))


def _solve_cf(cin, rf, wu, q_target):
    s = wu * rf * cin
    q_max = math.sqrt(s) if s >= 0.5 else 1 / (2 * math.sqrt(1 - s))
    if q_target > q_max * (1 + 1e-12):
        raise ValueError(f"q_target={q_target:g} exceeds Qmax={q_max:g} for this "
                         "Cin/Rf/GBW; lower q_target or raise GBW/Rf/Cin")
    cf = math.sqrt(2 * cin / (wu * rf))  # Butterworth近似初值
    for _ in range(50):  # 不动点迭代,任一步非正/非有限即停,转解析解
        if not math.isfinite(cf) or cf <= 0:
            break
        cf = (1 / (q_target * math.sqrt(wu / (rf * (cin + cf)))) - 1 / wu) / rf
    ok = math.isfinite(cf) and cf > 0 and abs(_q_of(cf, cin, rf, wu) - q_target) <= 1e-6 * q_target
    if not ok:  # Q方程化为cf^2+p*cf+r=0,取大根(与迭代收敛分支一致)并避消减
        p = (2 - 1 / q_target**2) / (wu * rf)
        r = 1 / (wu * rf)**2 - cin / (wu * rf * q_target**2)
        if p * p - 4 * r < 0:
            raise ValueError(f"no Cf reaches q_target={q_target:g} (Qmax={q_max:g})")
        root = math.sqrt(p * p - 4 * r)
        cf = (-p + root) / 2 if p < 0 else 2 * r / (-p - root)
    if not math.isfinite(cf) or cf <= 0 or abs(_q_of(cf, cin, rf, wu) - q_target) > 1e-6 * q_target:
        raise ValueError(f"Cf solve did not converge to q_target={q_target:g}")
    return cf


def design_tia(*, cin_f, gbw_hz, rf_ohm=None, target_gain_ohm=None, photocurrent_a=None,
               vout_v=None, target_bandwidth_hz=None, cf_f=None, q_target=1 / math.sqrt(2)):
    """由目标增益/光电流、带宽、Cin、GBW综合Rf/Cf并估算带宽与相位裕度。"""
    cin, gbw, _ = _pos("cin_f", cin_f), _pos("gbw_hz", gbw_hz), _pos("q_target", q_target)
    if (photocurrent_a is None) != (vout_v is None):
        raise ValueError("photocurrent_a and vout_v must be given together")
    if rf_ohm is not None or target_gain_ohm is not None:
        rf = _pos("rf_ohm", rf_ohm if rf_ohm is not None else target_gain_ohm)
    elif photocurrent_a is not None:
        rf = _pos("vout_v", vout_v) / _pos("photocurrent_a", photocurrent_a)
    else:
        raise ValueError("give rf_ohm, target_gain_ohm, or photocurrent_a+vout_v")
    wu = 2 * math.pi * gbw
    cf = _pos("cf_f", cf_f) if cf_f is not None else _solve_cf(cin, rf, wu, q_target)
    w0 = math.sqrt(wu / (rf * (cin + cf))); q = 1 / (w0 * (rf * cf + 1 / wu))
    b = 1 / q**2 - 2
    f_3db = w0 / (2 * math.pi) * math.sqrt((-b + math.sqrt(b * b + 4)) / 2)
    zeta = 1 / (2 * q)  # 稳定式:原式分母sqrt(sqrt(1+4z^4)-2z^2)大z时消减到0
    pm = 90.0 if zeta > 1e6 else math.degrees(
        math.atan(2 * zeta * math.sqrt(math.sqrt(1 + 4 * zeta**4) + 2 * zeta**2)))
    meets = None if target_bandwidth_hz is None else f_3db >= _pos("target_bandwidth_hz", target_bandwidth_hz)
    return TIAResult(rf, cf, w0 / (2 * math.pi), f_3db, q, pm, meets)
