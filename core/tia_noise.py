"""TIA(跨阻放大器)噪声纯函数,无副作用。

假设(解析估算,非SPICE):
1. 带宽B须>0,为噪声等效带宽(砖墙积分0~B),各噪声源白色、互不相关,RSS合成
   (TI Art Kay光电二极管噪声文同此合成法);忽略1/f噪声与Cf滚降,
   电压噪声项仅近似,不恒为上界(真值噪声增益用Cin+Cf)。
2. Rf热噪声:输出 sqrt(4kT*Rf*B)(ADI MT-050);散粒噪声:
   sqrt(2q*(I光+I暗)*B)*Rf(泊松过程,APD增益M=1、过剩因子F=1)。
3. 运放电流噪声:in*sqrt(B)*Rf;电压噪声经噪声增益|NG(f)|^2=1+(f/fz)^2
   (fz=1/(2π*Cin*Rf))放大,砖墙积分∫0^B(1+(f/fz)^2)df=B+B^3/(3*fz^2),
   故 en*sqrt(B)*sqrt(1+(2π*Cin*Rf*B)^2/3)——/3即该积分的B^3项系数,
   是推导结果,无对应ADI/TI应用笔记公式号,勿挂AN编号;Cin=0退化为en*sqrt(B)。
4. 信号输出|V|=I光*Rf;SNR=20log10(V信号/V总噪声)。
极高Rf用hypot/拆根号避免中间量溢出;非法参数抛ValueError。
"""
import math

K_B, Q_E = 1.380649e-23, 1.602176634e-19  # 玻尔兹曼常数 J/K,元电荷 C


def tia_noise(rf_ohm, bandwidth_hz, i_signal_a=0.0, i_dark_a=0.0,
              en_v_sqrt_hz=0.0, in_a_sqrt_hz=0.0, c_in_f=0.0, temp_k=300.0):
    """返回各噪声项/总输出噪声(Vrms)、信号(V)、SNR(dB)、等效输入噪声电流(Arms)。"""
    vals = dict(rf_ohm=rf_ohm, bandwidth_hz=bandwidth_hz, i_signal_a=i_signal_a,
                i_dark_a=i_dark_a, en_v_sqrt_hz=en_v_sqrt_hz,
                in_a_sqrt_hz=in_a_sqrt_hz, c_in_f=c_in_f, temp_k=temp_k)
    if any(not math.isfinite(v) for v in vals.values()):
        raise ValueError("参数须为有限数")
    if rf_ohm <= 0 or bandwidth_hz <= 0 or temp_k <= 0:
        raise ValueError("rf_ohm、bandwidth_hz与temp_k须>0")
    if min(i_signal_a, i_dark_a, en_v_sqrt_hz,
           in_a_sqrt_hz, c_in_f) < 0:
        raise ValueError("电流/噪声密度/电容须>=0")
    b, rf, sq_b = bandwidth_hz, rf_ohm, math.sqrt(bandwidth_hz)
    v_rf = math.sqrt(4 * K_B * temp_k * b) * math.sqrt(rf)          # Rf热噪声
    v_shot = rf * math.sqrt(2 * Q_E * (i_signal_a + i_dark_a) * b)  # 散粒噪声
    v_in = rf * in_a_sqrt_hz * sq_b                                 # 运放电流噪声
    x = 2 * math.pi * c_in_f * rf * b  # 噪声增益随频率上升项(Cin=0则x=0)
    v_en = en_v_sqrt_hz * sq_b * math.hypot(1.0, x / math.sqrt(3))  # 运放电压噪声
    v_total = math.hypot(v_rf, v_shot, v_in, v_en)
    v_signal = i_signal_a * rf
    if v_signal == 0:
        snr_db = -math.inf
    elif v_total == 0:
        snr_db = math.inf
    else:
        snr_db = 20 * math.log10(v_signal / v_total)
    return {"v_rf_thermal": v_rf, "v_shot": v_shot, "v_opamp_current": v_in,
            "v_opamp_voltage": v_en, "v_total_noise": v_total,
            "v_signal": v_signal, "snr_db": snr_db,
            "i_noise_rms": v_total / rf}
