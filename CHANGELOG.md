# 更新日志

本项目参加 #嘉立创EDA AI生态热身赛（工具生态赛道）。
当前版本 v0.2（tag `v0.2` 已打并推远端，钉 af97549；其后 main 继续开发，与 README「v0.2（开发中）」
及 skill/manifest.json 版本 0.2.0 对齐）：确定性核心与合成基准已跑通；
真实嘉立创 EDA 桌面端 `.eprj3` 样本字段对齐仍在进行，尚未宣称真实工程兼容。
下方 v0.1 为历史条目。
现状（2026-12-31）：581 passed、1 skipped（WO-ASTRA1 后实测）。

## 未发布 — v0.2 后续（tag `v0.2` 已钉 af97549；2026-12-31）

现状统一口径：`pytest tests/ -q` 581 passed、1 skipped（2026-12-31 WO-ASTRA1 后实测）。

### 新增

- WO-ASTRA1（假通过 P0）：空工程/零规则/全 skipped/零 clean 规则不得 EXIT=0 满分 pass——结论改 `incomplete`、score=0、EXIT=2，新增 `SIGNOFF_INCOMPLETE` 告警；HTML 无 status=pass 不得写「签核通过」；normal_ldo_demo 与第三方 MIT 2 板由原 EXIT=0 改 incomplete（skipped≠clean）；已有 error/warning 仍走 fail/warn 不被覆盖。581 passed、1 skipped。

- WO-B93/B94/B104/B108：外部 10 板零再分发基准（10/10 跑通、49/49 sha256 一致、第三方工程文件不入仓）；第三方 MIT 2 板合规入仓 `samples/third_party/`（RoboLink Matrix64Refined、temperature_survey，许可见 `THIRD_PARTY_LICENSES.md`，lint EXIT=2/incomplete（WO-ASTRA1 后）但 8/8 skipped，skipped≠clean）；配音时间轴稿 `docs/VOICEOVER_TIMECODE.md` 175s 已备（未录音未发布）；HG1/HG4/HG5 未关，不宣称 FP≤15% 已证；README/docs 现状数字同步至 581 passed、1 skipped。

- WO-B71/B75：备选 4 板残留 FP（KeyBoard C35，轨电容锚点归属错）已修复——单颗 bulk 在阈内已服务且候选距锚>2 倍阈值时抑制记 `DECOUPLE_REDUNDANT_SUPPRESSED` skipped（skipped≠clean，单 bulk 无高频去耦覆盖缺口仍在）；FP 五集现口径：金标样本内 TP7/FP0、Q6–Q8 修复后 TP3/FP0/不可判 1、备选 4 板修复后样本内 TP7/FP0（初测 TP7/FP1=12.5%、分母 8）、R1–R5 修复后 TP9/FP0、备选 6 板修复后 TP10/FP0；修复后均为调参后样本内小样本，不外推、不宣称 FP≤15% 已证；全仓当时 547 个通过、1 跳过（现口径见上方现状统一口径）。

- WO-B17b/B18b/B19：TIA 电源模块误分类排除（显式 skip）+ guard 光敏分压排除、HV 无高压域不报（hv 只认独立词元）+ CS 恒流证据逐器件匹配；FP 全集口径：金标 TP7/FP0、Q6–Q8 修复后 TP3/FP0/不可判 1、备选 4 板 TP7/FP1=12.5%（当时残留未清，后由 WO-B71 修复，见上）、R1–R5 修复前 35.7%→修复后 TP9/FP0、备选 6 板修复前 16.7%→修复后 TP10/FP0；修复后均为样本内小样本，不外推 FP≤15% 已普遍证；全仓当时 542 个通过、1 跳过。

- WO-B13b/B14b：DECOUPLE 锚点归属修复（U 位号误标被动器件不作 IC 锚、电容组只报最近、已服务冗余抑制显式 skip）+ FP 三集口径入 README：金标样本内 TP7/FP0、Q6–Q8 修复前 66.7%→修复后 TP3/FP0/不可判 1、备选 4 板样本外 TP7/FP1=12.5%（分母 8 条，小样本不外推）；全仓当时 542 个通过、1 跳过。

- WO-B58：hv 隔离域低压侧推断修复——eprj3 无 side 属性时，全脚在光耦输出侧网域（COL/EM 脚网）或 ISO 类网名（`GND_ISO`/`VCC_ISO`/`ISO_OUT`）内的非光耦元件判低压侧，跨域元件（如同时接 VCC_3V3/GND 与 ISO_OUT 的连接器 J1）不判侧、光耦本身不入低压侧、无高压对象仍 skipped；间距仍中心距近似、缺封装参数仍 `HV_CLEARANCE_UNSOLVED`，不靠推断变绿。opto_tia_demo[REAL_ENGINE_SELF_BUILT] R4 判低压侧，`r_hv_clearance` 由 skipped（高压侧1/低压侧0）转 triggered（仅 UNSOLVED warning，中心距约 10.93mm>5mm 无间距 error），整板 score 85→80、warning 4、triggered 4/skipped 3/clean 1；合成回归 5 例（间距不足仍报/正常隔离不误报/无高压对象仍 skip/输出网无 ISO 名靠两侧推断/真板判定），全仓当时 509 个通过、1 跳过。

- WO-B56：LED 分组与阻值抽取修复——仅 D 位号不再认 LED（须 LED 位号或型号/属性明示 LED/发光二极管/Vf，明示 PD 含 BPW 系永不入 LED 组，B48 口径）；电源网识别含 `VCC_3V3`/`VCC_ISO`/`GND_ISO` 类带后缀网名，不再整板并组；限流阻值可从 Description `Resistance:330Ω` 抽取。opto_tia_demo 带 params 示例（假设典型 3.3V/Vf 2.0V/If 20mA）`r_led_current` 由 triggered `LED_PARAMS_MISSING` 转 clean（I≈3.9mA），无 params 基线仍 skipped 且组仅 D2；合成回归 3 例（PD 不误分/超流仍报/普通二极管不认 LED），全仓当时 509 个通过、1 跳过。

- WO-B53：decouple 部分判定——已判距电容>0 且有真未知子项（模组锚点内部去耦未知/连接器归属不确定）时发 info `DECOUPLE_PARTIAL_JUDGED`（已判距数+未知位号+非全 clean），skip 子项保留，整条不再 skipped 掩盖已知结果、亦不报全 clean；全未知仍 skipped、全已知不变、non-U/RF 启发式排除口径不变。normal_ldo_demo 现口径 score 99、info 1、triggered 1/skipped 7/clean 0（取代 WO-B49b 的 100/8-8 skipped）；全仓当时 509 个通过、1 跳过。

- WO-B49b：score 口径文档同步——自建双板现口径 opto_tia_demo score 85/warn（error 0、warning 3、triggered 3/skipped 4/clean 1，tia 解锁后口径）、normal_ldo_demo score 100 但 8/8 规则 skipped（skipped≠clean）；全仓当时 494 通过、1 skipped（现口径见 WO-B53）。
- WO-B06a/B06b：8 条规则全上报 SKIP 三态（triggered/skipped/clean，coverage=reported），未签核显式 skipped 非 clean；bad_ratio>20% PARSE_DEGRADED 禁 pass（当时全量通过，数字见上方现状口径）。

- WO-C01：HTML 导出接通，实测命令 `python3 cli/optolint.py lint samples/bad --html /tmp/optolint-bad.html`（EXIT=2 为有告警预期，报告 7947B、11 条告警全对应，二次导出字节一致）；`inspect-schema` 探针接通，坏行不崩。
- WO-B03/B03b：多模型冻结集由 3 题扩至 6 题（新增 calc_noise/calc_led/lint_patch_optocoupler，原三题只读保留），6 题集 SHA256 `f04972e53921da0f15990f2b6a0c7adf52805a71a6fd305ab46018c2ae8b1e27` 锁定入仓；腾讯混元 hy4、NVIDIA Nemotron-3-Ultra、七牛 conatus-free、DeepSeek-V4.1-Flash 实跑均 6/6 PASS，计入 4 家，智谱/Gemma/MiMo 429 未测不计入。
- WO-C02：多模型脚手架升级，429/超时指数退避+jitter、冻结 3 题集 SHA256 校验、PASS/FAIL/429_SKIP/NOT_TESTED 四状态严格区分，申报数=实测 PASS；智谱无 key 记 NOT_TESTED，未编造。
- WO-L02：真实样本校验脚本 `scripts/validate_eprj3_sample.py`，核 `.eprj3` format:folder、esch2/epcb2 体积与 records、components/tracks，输出 REAL_SAMPLES_MANIFEST.json；空壳判 FAIL、完整结构判 PASS。

## v0.1（2026-12-30）

首个公开版本，17 个提交，200 个测试全过，CI 全绿。

### 新增

- WO-B53：decouple 部分判定——已判距电容>0 且有真未知子项（模组锚点内部去耦未知/连接器归属不确定）时发 info `DECOUPLE_PARTIAL_JUDGED`（已判距数+未知位号+非全 clean），skip 子项保留，整条不再 skipped 掩盖已知结果、亦不报全 clean；全未知仍 skipped、全已知不变、non-U/RF 启发式排除口径不变。normal_ldo_demo 现口径 score 99、info 1、triggered 1/skipped 7/clean 0（取代 WO-B49b 的 100/8-8 skipped）；全仓当时 509 个通过、1 跳过。

- 项目骨架、中文 README、spec/report 双 JSON Schema、单文件逻辑行门禁。
- 确定性物理核：光电链路预算、TIA 参数/带宽/相位裕度、TIA 噪声、
  LED 串电流与限流电阻功耗降额。
- `.eprj3` 纯文本解析：元件/属性/位号/坐标提取，PAD_NET 键式 id、
  DOCHEAD、含 `||` 的 payload 等字段按公开参考格式对齐。
- 8 条光电签核规则与签核 runner：LED 电流、TIA 极性与高阻走线、
  采样电阻与 Kelvin、光耦高压间距、保护环、PD-运放间距、去耦距离、
  光窗 Keepout。
- 统一 CLI：`calc` 计算与 `lint` 签核，支持 `--params` 显式参数、
  `--svg` 故障高亮、`--patch` 只读修正建议、单文件离线 HTML 报告。
- canonical 接口规范化（docs/INTERFACE.md）：components/nets/params/
  warning 统一格式与毫米单位，适配器接入 runner。
- 合成基准工程 good/bad/mutant（明确标注合成、非真实工程）：
  good 全通过 100 分，bad 检出 10 类故障码，mutant 单元件变更精准定位；
  另有 PPG、LED 恒流、光耦隔离 3 个合成场景案例与期望快照。
- Skill 接口清单（skill/manifest.json、skill/SKILL.md），与官方
  easyeda-cli-skill 互补，声明 calc/lint 契约与退出码。
- 多模型兼容矩阵脚本与摸底清单：同题三测、Schema 与参数漂移记录，
  dry-run 不计入兼容家数，不虚报。
- 参数守卫：params 数值/单位/范围校验，坏参数不崩溃。
- LLM JSON 修复：从脏输出提取完整 JSON 对象并校验必填字段。
- 演示素材：SVG 高亮与 HTML 签核报告样例入仓。

### 修复

- 规则 nets 字典格式兼容与误报修复，CLI lint 接通 runner。
- 代码审查三项修复：TIA Cf 求解收敛与无解报错、解析器属性丢失、
  JSON 守卫多候选与顶层数组拒绝；测试拆分满足行数门禁。
- 工程加载拆分与 `--params` 显式参数优先于目录内 params.json。

### 文档

- 立项书、演示视频脚本、参考对照表、字段对照待真实样本、
  里程碑自评、GitHub 公开仓清单。
- 公开前清理内部表述，README 保留 v0.1 诚实口径标注。
- README 验收表补 INTERFACE 规范化一行，里程碑数字同步。

### 已知限制

- 尚未用真实桌面端导出的 `.eprj3` 工程验证字段与坐标单位；
  合成基准结果不等于真实工程兼容性。
- 多模型兼容家数以实测通过为准，摸底进行中。
- 间距/降额等部分阈值为工程估算，已在文档中标注，
  不宣称 IEC 等标准合规。
