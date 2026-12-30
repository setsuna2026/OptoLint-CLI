# 教学示例包（C 版）

签核引擎的教学应用示例：3 个模板与仓内三场景合成样本一一对应，学生先按任务书设计/改参数，再用引擎核查工程，报告带位号、三态（triggered/skipped/clean，skipped≠clean）。

| 模板 | 样本 [SYNTHETIC] | 核查命令 | 预期 |
|---|---|---|---|
| [PPG 光电前端](template_ppg.md) | `samples/case_ppg` | `python3 cli/optolint.py lint samples/case_ppg` | EXIT=2（埋设故障检出） |
| [LED 恒流驱动](template_led.md) | `samples/case_led` | `python3 cli/optolint.py lint samples/case_led` | EXIT=2（埋设故障检出） |
| [光耦隔离](template_optocoupler.md) | `samples/case_optocoupler` | `python3 cli/optolint.py lint samples/case_optocoupler` | EXIT=2（埋设故障检出） |

诚实边界：样本为合成工程，BOM 为教学选型清单（立创现货优先，价格/库存下单前核实，本文不报静态价）；核查结论来自确定性引擎，不外推真实板误报率（盲测无金标，FP 不可证）。
