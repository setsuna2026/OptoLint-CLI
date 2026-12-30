# OptoLint-CLI：嘉立创EDA 光电前端确定性签核与计算工具

<!-- CI 徽章占位：仓库公开到 GitHub 后，把 OWNER/REPO 换成真实账号/仓库名即生效。
     工作流见 .github/workflows/ci.yml（push 时 Python 3.11/3.12 矩阵跑 pytest + check_loc）。 -->
[![CI](https://github.com/OWNER/REPO/actions/workflows/ci.yml/badge.svg)](https://github.com/OWNER/REPO/actions/workflows/ci.yml)

> 版本：v0.2（开发中，核心层已落地）
>
> 参赛话题：#嘉立创EDA AI生态热身赛
>
> **v0.1 诚实口径**：确定性核心（物理四核、8 条签核规则、.eprj3 直读）与合成基准已全绿（测试与门禁见验收表）；真实工程验证尚未完成，正在对齐嘉立创 EDA 桌面端 v4.1.70+ 导出的真实 .eprj3 样本（字段名、网络/走线记录格式、坐标单位），对齐前不声称已兼容真实工程。

OptoLint-CLI 面向光电前端电路（光电二极管 + 跨阻放大器 TIA、LED/激光恒流驱动、光耦隔离等），做两件事：**确定性物理计算**（链路预算、TIA 参数与噪声、LED 功耗）和 **.eprj3 工程直读签核**（8 条光电专属规则）。主路径零大模型依赖、零第三方依赖，结果可离线一键复跑；大模型只在加分层作为外部调用方验证（规划中）。未实现的功能均明确标注「规划中」。

## 定位与差异化

- **任意 .eprj3 离线签核**：不绑定某一块演示板，面向任意嘉立创 EDA 工程目录直读光电前端（真实样本字段对齐进度见上方诚实口径），打板前离线一键跑 8 条光电专属规则并给出位号/网络/坐标级报告。
- **零模型主路径**：签核与物理计算全部由确定性代码完成，不调用大模型、不联网也能复跑出同一结论；模型只作为外部调用方经 Skill/CLI 接口接入，不参与判定。
- **三案例分开验证**：PPG 脉搏血氧 TIA 前端、高功率多串 LED 恒流、光耦高压隔离采样三个场景各自独立成样本、独立埋故障、独立验收，不混成一块板演示。
- **与单板 Agent 重构的区别**：本工具定位是可复用的签核与计算层——输入是已有工程、输出是可核查的签核结论；不做从需求生成/重构单块板的端到端 Agent，两者可组合（生成方产出工程，本工具负责签核把关）。

## 目标用户与使用场景

- **目标用户**：做光电检测、LED/激光驱动、光耦隔离采样的学生与工程师，尤其是懂光学指标、但模拟前端细节（TIA 稳定性、噪声、退耦、爬电间距）容易踩坑的人。
- **典型场景**：打板前对嘉立创 EDA 工程跑一遍光电签核；设计阶段先用物理核算清增益/带宽/噪声再画板。

## 已实现功能

| 模块 | 内容 |
|---|---|
| `core/link_budget.py` | 光电链路预算：发射功率、损耗、响应度 → 接收功率与光电流，含 dBm 换算 |
| `core/tia_calc.py` | TIA 参数综合：Rf/Cf 反解、-3dB 带宽、Q 值、相位裕度（二阶模型） |
| `core/tia_noise.py` | TIA 噪声：Rf 热噪声、散粒噪声、运放电压/电流噪声 RSS 合成 → SNR |
| `core/led_power.py` | LED 串限流电阻、实际电流、功耗与降额判定（绿/黄/红） |
| `parser/eprj3_loader.py` | .eprj3 工程目录纯文本直读：元件位号/型号/坐标/属性，坏行跳过计数 |
| `parser/net_geom.py` | 网表与几何提取：引脚-网络、走线长度、元件间距、铜皮轮廓（占位） |
| `rules/`（8 条） | LED 串电流、TIA 极性与高阻走线、恒流检测电阻、光耦爬电间距、保护环、PD-运放间距、退耦距离、光窗 Keepout |
| `lint/runner.py` | 动态加载全部规则汇总签核报告（对齐 `schemas/report.json`），单规则崩溃隔离 |
| `cli/optolint.py` | 统一 CLI：`calc` 子命令读 JSON 调物理核输出设计参数；`lint` 子命令待接 runner（规划中，现诚实报未实现） |
| `llm/json_guard.py`、`schemas/` | 大模型脏输出 JSON 提取修复；需求/报告双 JSON Schema |
| `scripts/check_loc.py` | CI 门禁：全仓 .py 逻辑行数 ≤60 |

规划中：真实 .eprj3 样本核对字段名、good/bad/mutant 三套基准工程、SVG 故障坐标高亮图、easyeda-cli-skill 接口封装、多模型工具调用兼容矩阵、演示视频。

## 演示素材（合成样本）

对合成故障样本 `samples/bad`（11 元件，签核结果 fail、score 0、error 7 / warning 4）生成的演示素材：

- [SVG 故障高亮图](docs/demo/bad.svg)：故障坐标标红/标橙，复现命令 `python3 cli/optolint.py lint samples/bad --svg docs/demo/bad.svg`（lint 判定 fail 时 EXIT=2 属预期）。
- [HTML 签核报告](docs/demo/bad.html)：单文件离线报告，内嵌 SVG 与全部 11 条告警明细，浏览器直接打开即可。

## 三层立项目标验收表（实测）

| 层级 | 目标 | 路径 | 复现命令 | 实测结果 |
|---|---|---|---|---|
| 核心 60% | 物理核 + 8 规则 + .eprj3 直读，离线可复跑 | `core/`、`rules/`、`parser/`、`lint/` | `python3 -m pytest tests/ -q` | **270 passed**（2026-12-31 实测） |
| 核心 60% | 接口统一：canonical 格式与输入规范化 | `docs/INTERFACE.md`、`lint/normalize.py` | `python3 -m pytest tests/test_normalize.py tests/test_normalize_integration.py -q` | 规范化测试纳入全仓 270 passed，坐标统一毫米 |
| 核心 60% | 单文件 ≤60 逻辑行门禁 | `scripts/check_loc.py` | `python3 scripts/check_loc.py` | 全仓 OK，EXIT=0 |
| 核心 60% | CLI 计算：Cin=10pF、GBW=100MHz、增益 10kΩ 的 TIA | `cli/optolint.py` | 见下方 calc 示例 | Rf=10000Ω、Cf=1.777pF、f-3dB=11.62MHz、相位裕度 65.5°，EXIT=0 |
| 核心 60% | .eprj3 合成样本解析（真实样本核对规划中） | `parser/eprj3_loader.py`、`samples/synth_tia/` | `python3 parser/eprj3_loader.py samples/synth_tia` | 输出 U1/D1/R1 位号型号坐标，坏行计数 1 |
| 冲刺 30% | Skill 接口、SVG 高亮、3 套真实案例、演示视频 | `skill/`、`report/`（规划中） | — | 未实现，规划中 |
| 加分 10% | ≥4 家免费模型工具调用兼容矩阵 | （规划中） | — | 未实现，规划中 |

## 安装与运行

核心零第三方依赖，Python 3 即可直接运行；只有跑测试需要装 `requirements.txt` 里的 pytest 与 jsonschema。

```bash
git clone <仓库地址>
cd OptoLint-CLI

# 仅测试需要（核心运行可跳过）
pip install -r requirements.txt

# 物理计算：stdin 喂 JSON（link/tia/noise 至少一段）
echo '{"tia":{"cin_f":1e-11,"gbw_hz":1e8,"target_gain_ohm":10000}}' | python3 cli/optolint.py calc

# 解析 .eprj3 工程目录（示例为合成样本，非真实工程）
python3 parser/eprj3_loader.py samples/synth_tia

# 跑全部测试与行数门禁
python3 -m pytest tests/ -q
python3 scripts/check_loc.py
```

## 测试说明

- `tests/` 共 34 个测试文件、270 个用例，覆盖物理核解析解对比（误差 ≤1%）、8 条规则好/坏对照（好板零误报、坏板全检出）、解析器、CLI、Schema 与 runner 容错；
- 运行：`python3 -m pytest tests/ -q`，预期 `270 passed`；
- `samples/synth_tia/` 是明确标注的合成样本，不得当真实工程提交；真实工程样本核对在规划中。

## 现有限制

- .eprj3 字段名按公开格式调研推测并容忍别名，尚未用真实嘉立创 EDA 导出工程核对（规划中，最高优先级）；
- CLI 的 `lint` 子命令尚未接通 runner（规划中），签核目前通过 `lint/runner.py` 以结构化工程数据调用；
- 铜皮只算轮廓面积占位，未算实际铺铜填充/挖空；爬电间距表为工程估算值，非 IEC 60664 认证值；
- 物理核为解析模型（假设写在各模块 docstring），不替代 SPICE 仿真与实测。

## 许可证

本项目采用 MIT 许可证，详见 [LICENSE](LICENSE)。
