# mutant_pos/pd_dist —— [SYNTHETIC] 阳性对照（WO-B21）

**合成样本，型号均为 SYNTH- 虚构，非真实工程，不计入真板 FP 分母。**
基板 samples/good（0告警阴性对照），单变量注入：D1坐标(12,10)->(12,30)远离运放U1。
预注册期望：规则 pd_dist 触发 PD_OPAMP_DIST_EXCEEDED，且其余规则不触发（led_current 允许同规则功耗码）。
坐标单位 mm。锁触发测试：tests/test_mutant_pos.py。
