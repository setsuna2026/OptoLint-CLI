# OptoLint-CLI：嘉立创EDA 光电前端确定性签核与计算工具

<!-- 工作流见 .github/workflows/ci.yml（push 时 Python 3.11/3.12 矩阵跑 pytest + check_loc）。 -->
[![CI](https://github.com/setsuna2026/OptoLint-CLI/actions/workflows/ci.yml/badge.svg)](https://github.com/setsuna2026/OptoLint-CLI/actions/workflows/ci.yml)

> 版本：v0.2（开发中）
>
> 参赛话题：#嘉立创EDA AI生态热身赛
>
> **诚实口径（2026-12-31）**：确定性核心（物理四核、8 条签核规则、CLI `lint` 签核）已在合成样本、双自建真实格式板 [REAL_ENGINE_SELF_BUILT]（官方 EasyEDA Pro 引擎建板）与 5 块第三方公开真板盲测下验证（5 板 lint 均不崩溃），全仓 581 passed、1 skipped、≥87 commit（截至 c65a53a，2026-12-31 实测）；自建板不算第三方复杂真板盲测；第三方 MIT 许可 2 板已合规入仓 `samples/third_party/`（RoboLink Matrix64Refined、temperature_survey，许可与上游见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)，两板 lint 均 EXIT=2/incomplete（WO-ASTRA1 后；原 EXIT=0 作废）且 8/8 规则 skipped，skipped≠clean）；外部 10 板零再分发基准 10/10 跑通、49/49 文件 sha256 核对一致、第三方工程文件不入仓（WO-B93，含光电/LED/模拟前端 4 板）；演示配音时间轴稿 175s 已备（[docs/VOICEOVER_TIMECODE.md](docs/VOICEOVER_TIMECODE.md)，未录音未发布）；硬缺口 HG1（真实样本严格可证口径待复审）/HG4（视频真人旁白正式版）/HG5（报名提交）均未关；7 板（双自建+5 盲测）已逐条人工金标标注（WO-B12）：修复前缺陷口径 FP 率 81.1%（TP7/FP30），改电源脚距+bulk 豁免+锚点校验+guard 收紧后（WO-B12b/B12c）告警 39→7、TP7/FP0；规则先在同一金标集上调参（样本内 TP7/FP0）；第二集 Q6–Q8 新盲测修复前 FP 率 66.7%（TP4/FP8）证伪外推，修锚点归属/电容组只报最近/非 IC 锚后该集 TP3/FP0/不可判 1（WO-B13/B13b）；第三集备选池 4 板（USBHub/EthBridge/KeyBoard/RoboLink）初测样本外 TP7/FP1、FP 率 12.5%（WO-B14，分母仅 8 条），残留 1 条（KeyBoard C35 轨电容锚点归属错）后由 WO-B71 修复（单 bulk 已服务时远距电容抑制记 skipped，非 clean），修复后该集样本内 TP7/FP0；第四集 R1–R5 全新盲测修复前 FP 率 35.7%（TP9/FP5，TIA 误读电源模块为主因），修 TIA 电源模块排除+guard 光敏分压后该集 TP9/FP0（WO-B17/B17b）；第五集备选 6 板盲测修复前 FP 率 16.7%（TP10/FP2，HV 无高压域误报+CS 跨器件拼接误触发），定点修复后该集 TP10/FP0（WO-B18/B18b）；五集修复后均为调参后样本内结果、各集小样本、7–8/8 规则多板 skipped，**不外推为盲测 FP≤15% 已普遍证**；规则未命中以显式 skipped 三态上报（skipped≠clean），静默漏检已消伪装但漏检本身未清零，不外推合成结果。

OptoLint-CLI 面向光电前端电路（光电二极管 + 跨阻放大器 TIA、LED/激光恒流驱动、光耦隔离等），做两件事：**确定性物理计算**（链路预算、TIA 参数与噪声、LED 功耗）和 **.eprj3 工程直读签核**（8 条光电专属规则）。主路径零大模型依赖、零第三方依赖，结果可离线一键复跑；大模型只在加分层作为外部调用方验证：截至 2026-12-31 实测计入 4 家（腾讯混元 hy4、NVIDIA Nemotron-3-Ultra、七牛 conatus-free、DeepSeek-V4.1-Flash 均冻结 6 题 6/6），智谱/Gemma/MiMo 429 未测不计入，其余厂商未实测、不申报。未实现的功能均明确标注「规划中」。

## 定位与差异化

- **.eprj3 离线签核**：直读嘉立创 EDA 工程目录跑 8 条光电专属规则并给出位号/网络/坐标级报告；已在双自建真实格式板 [REAL_ENGINE_SELF_BUILT] 与 5 块第三方公开真板盲测验证（均不崩溃）；金标口径见上方诚实口径（样本内 TP7/FP0，未外推）。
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
| `rules/`（8 条） | LED 串电流、TIA 极性与高阻走线、恒流检测电阻、光耦板级中心距估算（非爬电/非 CTR）、保护环、PD-运放间距、退耦距离、光窗 Keepout |
| `lint/runner.py` | 动态加载全部规则汇总签核报告（对齐 `schemas/report.json`），单规则崩溃隔离 |
| `cli/optolint.py` | 统一 CLI：`calc` 子命令读 JSON 调物理核输出设计参数；`lint` 子命令已接通 runner：读工程目录/project.json 跑 8 条规则，支持 `--svg`/`--html`/`--patch`/`--params`；`inspect-schema` 子命令探查工程记录字段 |
| `llm/json_guard.py`、`schemas/` | 大模型脏输出 JSON 提取修复；需求/报告双 JSON Schema |
| `scripts/check_loc.py` | CI 门禁：全仓 .py 逻辑行数 ≤60 |

已接通：`lint` 签核（good EXIT=0、bad EXIT=2，2026-12-31 实测）、SVG 故障高亮（`--svg`）、HTML 单文件报告（`--html`）、只读 `.patch.json` 建议（`--patch`）、good/bad/mutant 三套合成基准。

已接通：双自建板 [REAL_ENGINE_SELF_BUILT] 签核（板文件已入仓 `samples/real_eprj3/`，含 `REAL_SAMPLES_MANIFEST.json`）、5 板公开真板盲测、多模型计入 4 家、一键复现 `bash scripts/demo_e2e.sh`（默认读仓内双板，`OPTO_BOARD`/`NORMAL_BOARD` 环境变量可覆盖，全新 clone 无需仓外数据）。

真实样本逐板来源/许可/lint 与计数口径见 [docs/真实样本清单.md](docs/真实样本清单.md)（自建 2 块 [REAL_ENGINE_SELF_BUILT] 与第三方 MIT 2 块已入仓、其余第三方引用式归档未入仓；外部 10 板为零再分发基准，工程文件不入仓；HG1 未关，MIT 2 板计入严格可证口径待复审，不宣称达标）。

多模型逐家实调日期/题集/结果、429_SKIP 与无 key 不计入、interface_only 分开标注见 [docs/多模型实调日志.md](docs/多模型实调日志.md)（计入 4 家冻结 6 题 6/6）。

规划中：继续扩新盲测板复核 FP（现五集：金标样本内 TP7/FP0、Q6–Q8 修复后 TP3/FP0、备选 4 板修复后样本内 TP7/FP0（初测 TP7/FP1=12.5%，残留 C35 已由 WO-B71 修复）、R1–R5 修复后 TP9/FP0、备选 6 板修复后 TP10/FP0，均小样本且修复后为样本内、未外推）、多模型继续扩家、演示视频真人旁白正式版（无声字幕合规版与配音时间轴稿均 175s 已备，未录音未发布，HG4 未关）、报名提交（HG5 未关）。

竞品对照（可验证维度，不贬低对方）：pd64-easyeda-agent 为 AI Agent 赛道单板重构、强依赖桌面端；agent-eda-flow 为工具生态全链路画板+通用签核；eprj3-audit 偏制造 DFM/阻抗/语义 Diff。OptoLint 差异只在：工具生态赛道、零桌面只读 .eprj3、光电 8 规则+物理四核、只读 patch。对方覆盖面与实板基线强于本工具，详见内部对照表（WO-N15）。

## 演示素材（合成样本）

对合成故障样本 `samples/bad`（11 元件，签核结果 fail、score 0、error 7 / warning 4）生成的演示素材：

- [SVG 故障高亮图](docs/demo/bad.svg)：故障坐标标红/标橙，复现命令 `python3 cli/optolint.py lint samples/bad --svg docs/demo/bad.svg`（lint 判定 fail 时 EXIT=2 属预期）。
- [HTML 签核报告](docs/demo/bad.html)：单文件离线报告，内嵌 SVG 与全部 11 条告警明细；复现命令 `python3 cli/optolint.py lint samples/bad --html /tmp/optolint-bad.html`（2026-12-31 实测 EXIT=2 属预期、生成 7947B、11 条告警逐条对应）。

## 三层立项目标验收表（实测）

| 层级 | 目标 | 路径 | 复现命令 | 实测结果 |
|---|---|---|---|---|
| 核心层 | 物理核 + 8 规则 + .eprj3 直读，离线可复跑 | `core/`、`rules/`、`parser/`、`lint/` | `python3 -m pytest tests/ -q` | **581 passed、1 skipped**（2026-12-31 实测） |
| 核心层 | 接口统一：canonical 格式与输入规范化 | `docs/INTERFACE.md`、`lint/normalize.py` | `python3 -m pytest tests/test_normalize.py tests/test_normalize_integration.py -q` | 规范化测试纳入全仓 581 passed、1 skipped，坐标统一毫米 |
| 核心层 | 单文件 ≤60 逻辑行门禁 | `scripts/check_loc.py` | `python3 scripts/check_loc.py` | 全仓 OK，EXIT=0 |
| 核心层 | CLI 计算：Cin=10pF、GBW=100MHz、增益 10kΩ 的 TIA | `cli/optolint.py` | 见下方 calc 示例 | Rf=10000Ω、Cf=1.777pF、f-3dB=11.62MHz、相位裕度 65.5°，EXIT=0 |
| 核心层 | .eprj3 合成样本解析 | `parser/eprj3_loader.py`、`samples/synth_tia/` | `python3 parser/eprj3_loader.py samples/synth_tia` | 输出 U1/D1/R1 位号型号坐标，坏行计数 1，EXIT=0 |
| 核心层 | 双自建真板签核 [REAL_ENGINE_SELF_BUILT] | `samples/real_eprj3/` | `python3 cli/optolint.py lint samples/real_eprj3/opto_tia_demo` | opto_tia_demo EXIT=1、score 80/warn、error 0、warning 4、三态 triggered 4/skipped 3/clean 1（WO-B58 hv 隔离域推断后口径：R4 判低压侧、hv 仅 UNSOLVED warning 无间距 error）；normal_ldo_demo EXIT=2、score 0/incomplete（WO-ASTRA1 假通过 P0：零 clean 规则不得 pass，triggered 1/skipped 7/clean 0，skipped≠clean；原 EXIT=0/score 99 口径作废）；validate EXIT=0（2026-12-31 实测） |
| 核心层 | 5 板公开真板盲测 [REAL_PUBLIC_OPEN_SOURCE] | 盲测池 Q1–Q5（仓外隔离副本） | 逐板 `lint`（见诚实口径） | 5/5 不崩溃；FP 五集：金标 TP7/FP0（样本内）、Q6–Q8 修复后 TP3/FP0、备选 4 板修复后样本内 TP7/FP0（初测 TP7/FP1=12.5%，残留 C35 已由 WO-B71 修复）、R1–R5 修复后 TP9/FP0、备选 6 板修复后 TP10/FP0（小样本，修复后样本内、未外推） |
| 核心层 | 第三方 MIT 2 板入仓 + 外部 10 板零再分发基准 | `samples/third_party/`、`THIRD_PARTY_LICENSES.md`、`scripts/run_external_benchmark.py` | `python3 cli/optolint.py lint samples/third_party/robolink_matrix64`（temperature_survey 同） | MIT 2 板 lint EXIT=2/incomplete（WO-ASTRA1 后）、8/8 skipped（skipped≠clean）；外部基准 10/10 跑通、49/49 sha256 一致、第三方工程文件零再分发（WO-B93/B94）；HG1 未关 |
| 核心层 | 冷启动一键复现 | `scripts/demo_e2e.sh` | 全新 clone+venv+pytest+双板 lint+HTML | 总耗时 29.07s <180s（WO-B05 实测）；`bash scripts/demo_e2e.sh` EXIT=0 |
| 冲刺层 | Skill/CLI-JSON 接口、SVG 高亮、HTML 报告 | `skill/`、`report/` | `python3 cli/optolint.py lint samples/bad --html /tmp/optolint-bad.html` | 已接通，EXIT=2（预期）、HTML 8185B（2026-12-31 实测）；演示视频无声字幕合规版与配音时间轴稿 `docs/VOICEOVER_TIMECODE.md` 均 175s 已备、真人旁白正式版未录（HG4 未关） |
| 加分层 | 多模型工具调用兼容矩阵（目标 ≥4 家） | `scripts/model_matrix.py` | 冻结 6 题集逐家实测 | 计入 4 家（混元 hy4、NVIDIA Nemotron-3-Ultra、七牛 conatus-free、DeepSeek-V4.1-Flash 均冻结 6 题 6/6）；智谱 429 未测不计入；其余未实测（2026-12-31） |

## 安装与运行

核心零第三方依赖，Python 3 即可直接运行；只有跑测试需要装 `requirements.txt` 里的 pytest 与 jsonschema。

```bash
git clone <仓库地址>
cd OptoLint-CLI

# 一键复现（双自建真板 [REAL_ENGINE_SELF_BUILT] 已入仓 samples/real_eprj3/，离线可跑）
bash scripts/demo_e2e.sh
# 可选真板模式（本地第三方板追加全流水线，文件不入仓；未提供则打印跳过原因，跳过≠已签核）
REAL_BOARD=<本地第三方板路径> bash scripts/demo_e2e.sh

# 仅测试需要（核心运行可跳过）
pip install -r requirements.txt

# 签核（合成样本）：good 预期 EXIT=0，bad 预期 EXIT=2
python3 cli/optolint.py lint samples/good
python3 cli/optolint.py lint samples/bad --html /tmp/optolint-bad.html --svg /tmp/bad.svg --patch /tmp/bad.patch.json

# 物理计算：stdin 喂 JSON（link/tia/noise 至少一段）
echo '{"tia":{"cin_f":1e-11,"gbw_hz":1e8,"target_gain_ohm":10000}}' | python3 cli/optolint.py calc

# 解析 .eprj3 工程目录（示例为合成样本，非真实工程）
python3 parser/eprj3_loader.py samples/synth_tia

# 跑全部测试与行数门禁
python3 -m pytest tests/ -q
python3 scripts/check_loc.py
```

## 测试说明

- `tests/` 共 86 个测试文件、582 个用例（581 passed、1 skipped）（2026-12-31 实测），覆盖物理核解析解对比、8 条规则好/坏对照（合成口径：好板零误报、坏板全检出，不外推真实板）、解析器、CLI（含 `--html`/`inspect-schema`）、Schema 与 runner 容错；
- 运行：`python3 -m pytest tests/ -q`，预期 `581 passed, 1 skipped`；
- `samples/synth_tia/` 是明确标注的合成样本，不得当真实工程提交；双自建真板样本在 `samples/real_eprj3/` 并标 [REAL_ENGINE_SELF_BUILT]。

## 现有限制

- .eprj3 字段已用双自建真实格式板（官方 EasyEDA Pro 引擎建板）与 5 块第三方公开真板核对并修通解析（不崩溃）；但 FP 五集均为小样本（金标 TP7/FP0、Q6–Q8 TP3/FP0、备选 4 板修复后样本内 TP7/FP0（初测 12.5%）、R1–R5 TP9/FP0、备选 6 板 TP10/FP0，修复后样本内）未普遍证、FN 覆盖缺口仍在（LED 等规则多板 skipped），签核结论仅供参考、不作打板放行依据；
- 规则未命中显式报 skipped（skipped≠clean）；DECOUPLE 5mm 阈值为工程启发式、无标准出处（heuristic_no_standard）；
- 光耦高压规则为板级中心距估算，非封装外部爬电、非 CTR/隔离物理核，不作安规认证结论；
- 铜皮只算轮廓面积占位，未算实际铺铜填充/挖空；间距表为工程估算值，非 IEC 60664 认证值；
- 物理核为解析模型（假设写在各模块 docstring），不替代 SPICE 仿真与实测。

## 许可证

本项目采用 MIT 许可证，详见 [LICENSE](LICENSE)。仓内第三方样本（`samples/third_party/`，MIT 2 板）按各自上游许可再分发，版权与许可原文见 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)；无明确宽松许可的第三方工程不入仓（外部 10 板仅零再分发基准）。
