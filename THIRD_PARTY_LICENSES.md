# 第三方样本许可（THIRD_PARTY_LICENSES）

本仓 `samples/third_party/` 下的工程文件为第三方开源项目原件，未做内容修改，
按各自上游许可再分发。检索与核实过程见内部证据 `PERMISSIVE_LICENSE_SEARCH.json`
（WO-B94，2026-12-31，gh CLI/GitHub API 确定性检索）。无明确宽松许可的第三方
工程一律不入仓（引用式归档见 `docs/真实样本清单.md`）。

## 1. samples/third_party/robolink_matrix64/

- 上游仓：https://github.com/jiesou/RoboLink （默认分支 main）
- 上游路径：`examples/Matrix64Refined/`（Matrix64Refined.eprj3、
  sch/Matrix64Refined/Controller.esch2、pcb/Matrix64Refined.epcb2）
- 许可：MIT License，Copyright (c) 2026 jiesou
- 许可原文：https://github.com/jiesou/RoboLink/blob/main/LICENSE
  （raw: https://raw.githubusercontent.com/jiesou/RoboLink/main/LICENSE）
- 本仓 lint：`python3 cli/optolint.py lint samples/third_party/robolink_matrix64`
  EXIT=0，8 规则 skipped 8（skipped≠clean，非全清签核）

## 2. samples/third_party/temperature_survey/

- 上游仓：https://github.com/SteelAndWater/temperature_survey （默认分支 main，
  基于 STM32F103C8T6 的温敏报警与光敏控制项目）
- 上游路径：`hardware/EasyEDA/`（wiring.eprj3、sch/接线图/接线图.esch2；
  仅原理图，无 .epcb2）
- 许可：MIT License，Copyright (c) 2026 SteelAndWater
- 许可原文：https://github.com/SteelAndWater/temperature_survey/blob/main/LICENSE
  （raw: https://raw.githubusercontent.com/SteelAndWater/temperature_survey/main/LICENSE）
- 本仓 lint：`python3 cli/optolint.py lint samples/third_party/temperature_survey`
  EXIT=0，8 规则 skipped 8（skipped≠clean，非全清签核）

## MIT License 全文（两样本共同适用，版权人见上）

```
MIT License

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
