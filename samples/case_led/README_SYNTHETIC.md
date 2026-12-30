# case_led —— 大功率多串 LED 恒流（合成案例，非真实工程）

**手工合成的 .eprj3 格式样本，型号均为 SYNTH- 虚构，不得当真实工程提交。**坐标单位 mm。
场景：24V 供电 3 串 × 6 颗大功率 LED（Vf 3.2V/If_max 350mA），镇流电阻分串，RCS1 总电流检测。
埋入故障：第 2 串镇流电阻误装 10Ω（应 15Ω）致串电流 480mA 超额定且电阻功耗 2.3W 超 2W 额定；
RCS1 采样走功率回路 LED_RET/GND，无开尔文独立采样。
预期告警：LED_CURRENT_OVER / RESISTOR_POWER_OVER_DERATING / CS_KELVIN_MISSING，status=fail。
