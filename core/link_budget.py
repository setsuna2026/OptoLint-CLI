"""光电链路预算纯函数。

公式：总损耗 L = 耦合损耗 + 传输损耗系数 × 距离 (dB)；
接收光功率 Prx = Ptx × 10^(-L/10) (mW)；光电流 Iph = R × Prx/1000 (A，
其中 Prx/1000 把 mW 换算为 W，R 为 PD 响应度 A/W)；
dBm = 10×log10(P_mW)，反之 P_mW = 10^(dBm/10)。
口径对照（参考16-references.md第9节）：FOA损耗预算把光纤/连接器/熔接
分开计、另加常用3dB余量，并以接收灵敏度判链路成立（ANSI/TIA-568限值
如连接器对≤0.75dB、熔接≤0.3dB为转述值）；本函数把损耗合并为
「耦合+每公里系数」一项，无连接器/熔接/余量/灵敏度项，不等同FOA口径，
也不含自由空间的立体角/口径/大气衰减。dBm=10log10(P_mW)仅单位换算。
假设：不含色散、非线性、连接器老化与温度漂移；PD线性区，无暗电流与饱和。
校验：物理量拒绝负数与非有限值；发射功率须 >0（否则 dBm 无定义）；
dBm 本身可为负（表示功率 <1 mW），故 dbm_to_mw 不拒绝负 dBm。
"""
import math
from typing import NamedTuple


class LinkBudgetResult(NamedTuple):
    total_loss_db: float
    rx_power_mw: float
    rx_power_dbm: float
    photocurrent_a: float


def _check(name, value, *, positive=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} 须为数值")
    if not math.isfinite(value) or value < 0 or (positive and value == 0):
        raise ValueError(f"{name} 须为{'正' if positive else '非负'}有限数")


def mw_to_dbm(power_mw):
    """mW -> dBm，power_mw 须 >0。"""
    _check("power_mw", power_mw, positive=True)
    return 10.0 * math.log10(power_mw)


def dbm_to_mw(power_dbm):
    """dBm -> mW，power_dbm 可为负，只拒绝非有限值。"""
    if isinstance(power_dbm, bool) or not isinstance(power_dbm, (int, float)):
        raise TypeError("power_dbm 须为数值")
    if not math.isfinite(power_dbm):
        raise ValueError("power_dbm 须为有限数")
    return 10.0 ** (power_dbm / 10.0)


def link_budget(tx_power_mw, distance_km, coupling_loss_db,
                transmission_loss_db_per_km, responsivity_a_per_w):
    """由发射功率、距离、损耗与 PD 响应度算接收光功率与光电流。"""
    _check("tx_power_mw", tx_power_mw, positive=True)
    _check("distance_km", distance_km)
    _check("coupling_loss_db", coupling_loss_db)
    _check("transmission_loss_db_per_km", transmission_loss_db_per_km)
    _check("responsivity_a_per_w", responsivity_a_per_w)
    total_loss_db = coupling_loss_db + transmission_loss_db_per_km * distance_km
    rx_power_mw = tx_power_mw * 10.0 ** (-total_loss_db / 10.0)
    return LinkBudgetResult(
        total_loss_db=total_loss_db,
        rx_power_mw=rx_power_mw,
        rx_power_dbm=mw_to_dbm(rx_power_mw) if rx_power_mw > 0 else -math.inf,
        photocurrent_a=responsivity_a_per_w * rx_power_mw / 1000.0,
    )
