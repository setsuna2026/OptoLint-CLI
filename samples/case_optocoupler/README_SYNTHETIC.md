# case_optocoupler —— 高压光耦隔离采样（合成案例，非真实工程）

**手工合成的 .eprj3 格式样本，型号均为 SYNTH- 虚构，不得当真实工程提交。**坐标单位 mm。
场景：400V 高压侧经光耦 OP1 隔离到低压侧 MCU，低压侧含隔离电源电流检测 RCS1。
埋入故障：低压上拉电阻 R2 距光耦仅 6mm，小于 400V 爬电要求 8mm；储能电容 C4 距最近IC器件中心 25mm 以上。
预期告警：HV_CLEARANCE / DECOUPLE_FAR，status=fail。
