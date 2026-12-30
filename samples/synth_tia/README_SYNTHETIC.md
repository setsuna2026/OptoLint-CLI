# synth_tia —— 合成样本（非真实工程）

**明确标注：本目录是按调研格式（research/03-eprj3-api.md）手工合成的最小样本，
不是嘉立创EDA真实导出的工程，不得当作真实工程提交或宣传。**
用途仅为 parser/eprj3_loader.py 的解析与容错测试。

结构：sch/tia/page1.esch2 内含 DOCHEAD + 3 个 COMPONENT（U1 跨阻放大器、
D1 光电二极管、R1 反馈电阻，型号均为 SYNTH- 前缀虚构）+ 对应 ATTR 行
（Designator/Value），另故意放 1 行坏行验证容错计数。
WO-J12 增补（同为合成）：NET×2（TIA_IN/TIA_OUT）+ PAD_NET×5（引脚-网络）+
LINE×3（走线，含 x1/y1/x2/y2 与 points 两种写法）+ POLY×1（GND 铜皮轮廓占位）。
这些记录的字段名按调研（PAD_NET/NET/POLY/LINE 类型名）推测、未经真实工程实测，
parser/net_geom.py 对字段名做别名容忍；坐标按 PCB mil 假设（见该文件头注）。
