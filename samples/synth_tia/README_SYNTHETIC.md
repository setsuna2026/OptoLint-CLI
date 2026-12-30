# synth_tia —— 合成样本（非真实工程）

**明确标注：本目录是按调研格式（research/03-eprj3-api.md）手工合成的最小样本，
不是嘉立创EDA真实导出的工程，不得当作真实工程提交或宣传。**
用途仅为 parser/eprj3_loader.py 的解析与容错测试。

结构：sch/tia/page1.esch2 内含 DOCHEAD + 3 个 COMPONENT（U1 跨阻放大器、
D1 光电二极管、R1 反馈电阻，型号均为 SYNTH- 前缀虚构）+ 对应 ATTR 行
（Designator/Value），另故意放 1 行坏行验证容错计数。
