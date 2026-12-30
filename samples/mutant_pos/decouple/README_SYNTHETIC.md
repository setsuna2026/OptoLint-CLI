# mutant_pos/decouple —— [SYNTHETIC] 阳性对照（WO-B21）

**合成样本，型号均为 SYNTH- 虚构，非真实工程，不计入真板 FP 分母。**
基板 samples/good（0告警阴性对照），单变量注入：C1坐标(11,12)->(25,25)远离U1。
预注册期望：规则 decouple 触发 DECOUPLE_FAR，且其余规则不触发（led_current 允许同规则功耗码）。
坐标单位 mm。锁触发测试：tests/test_mutant_pos.py。
