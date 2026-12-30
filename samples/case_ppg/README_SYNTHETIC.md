# case_ppg —— PPG 血氧 TIA 前端（合成案例，非真实工程）

**手工合成的 .eprj3 格式样本，型号均为 SYNTH- 虚构，不得当真实工程提交。**坐标单位 mm。
场景：红外 LED 发射 + 光电二极管 + TIA 跨阻放大，LED 恒流检测 RCS1。
埋入故障：PD 距运放 20mm、高阻节点 TIA_IN 走线 18mm、无保护环、退耦电容 C3 误入光窗 Keepout。
预期告警：PD_OPAMP_DIST_EXCEEDED / TIA_HIZ_TRACE_TOO_LONG / NO_GUARD_RING / KEEPOUT_COMPONENT，status=fail。
