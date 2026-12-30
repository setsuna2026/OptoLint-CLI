# mutant_pos/keepout —— [SYNTHETIC] 阳性对照（WO-B21）

**合成样本，型号均为 SYNTH- 虚构，非真实工程，不计入真板 FP 分母。**
基板 samples/good（0告警阴性对照），单变量注入：R1坐标(10,14)->(12,10)移入光窗keepout矩形。
预注册期望：规则 keepout 触发 KEEPOUT_COMPONENT，且其余规则不触发（led_current 允许同规则功耗码）。
坐标单位 mm。锁触发测试：tests/test_mutant_pos.py。
