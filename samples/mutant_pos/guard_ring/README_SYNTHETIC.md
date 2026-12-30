# mutant_pos/guard_ring —— [SYNTHETIC] 阳性对照（WO-B21）

**合成样本，型号均为 SYNTH- 虚构，非真实工程，不计入真板 FP 分母。**
基板 samples/good（0告警阴性对照），单变量注入：params删guard_ring_nets(高阻网TIA_IN无保护环签核)。
预注册期望：规则 guard_ring 触发 NO_GUARD_RING，且其余规则不触发（led_current 允许同规则功耗码）。
坐标单位 mm。锁触发测试：tests/test_mutant_pos.py。
