# DECOUPLE 真板金标（WO-B09）

> 目的：回应 Grok WO-G05 对 DECOUPLE 的 FAIL（真板金标缺、焊盘/引脚距 TBD、before 表为重构）。
> 本文件只记录实跑结果与人工判定依据；**不把 warning 级 heuristic 告警写成违规/真阳性**。
> 样本为已批准处理的公开样本，只解析数据文件，不运行样本仓代码。未 commit（由主线统一处理）。

## 1. 实跑口径（可复现）

- 仓 HEAD：`604119b93c73392a99fa5918f5404a108fd48a69`；实跑时工作区含并行工单（B06a 等）未提交改动，`rules/r_decouple.py` sha256=`acb2db17368d621cd760808098e70d999bcb49fd46f31cb65b69dfd9668c0cdd`。即下表是**当前工作区代码**的结果，不冒充 clean HEAD 结果。
- 三块公开真板（`/tmp/wo-c03` 隔离副本）：official（easyeda 示例）、agentflow（555 Type-C 呼吸灯）、audit（ESP32-C3 USB-C 四层，16 器件）。
- 距离 = 电容器件中心到最近同电源网 U 位号器件中心的直线距离（mm，坐标 mil×0.0254 换算后），**不是焊盘/引脚距**。阈值 `max_dist_mm=5.0` 默认值。

复现命令（在仓根目录执行）：

```bash
python3 cli/optolint.py lint /tmp/wo-c03/official/example/eprj3-example; echo EXIT=$?
python3 cli/optolint.py lint /tmp/wo-c03/agentflow/examples/case1-555-typec-breath-led/board_eprj3; echo EXIT=$?
python3 cli/optolint.py lint /tmp/wo-c03/audit/examples/case1_esp32_usbc_4layer; echo EXIT=$?
```

实跑结果：official EXIT=0（12 器件，DECOUPLE info×3）；agentflow EXIT=0（10 器件，DECOUPLE 零告警）；audit EXIT=1（16 器件，DECOUPLE warning×1）。器件数与 WO-C03 时（39/47/16）不同，系其后去重/过滤改动所致，如实记录、不回填旧数。

## 2. DECOUPLE 告警逐条金标（共 4 条：TP 0 / FP 0 / 待核 4）

| 板 | 告警 | 器件对（电容→锚点） | 电源网 | 中心距实测 | 判定 | 依据 |
|---|---|---|---|---|---|---|
| audit | `DECOUPLE_FAR` warning | C3（C-100nF-0603，23.368,-16.256）→ U1（ESP32-C3-MINI-1 模组，31.750,-19.812） | 3V3（C3 引脚 3V3/GND；U1 有 3V3 脚） | **9.11mm** > 5.00mm（次近 U2 ME6211C33 为 11.52mm） | **待核** | 100nF 接 3V3/GND、位号与网名都符合退耦电容形态，告警方向可信；但 U1 是大尺寸模组，中心距系统性大于焊盘距，且样本无「C3 服务于 U1」的意图标注（也可能是 U2 输出侧电容），无依据断言 TP；同理不能断言 FP。 |
| official | `DECOUPLE_NO_POWER_PIN` info | C1（UMK105CG181JV-F，7.338,6.802）→ 无锚点 | VCC（引脚 VCC/GND） | 无（全板 0 个 U 位号器件，仅 C/L/R） | **待核（覆盖缺口属实）** | info 陈述本身属实：同网无 U 器件可作锚点。但 C1 是否为退耦、服务对象是否在板外，样本无标注，不判 TP/FP。 |
| official | `DECOUPLE_NO_POWER_PIN` info | C2（UMK105CG181JV-F，11.250,3.010）→ 无锚点 | VCC（引脚 VCC/GND） | 无（同上） | **待核（覆盖缺口属实）** | 同 C1。 |
| official | `DECOUPLE_NO_POWER_PIN` info | C3（UMK105CG181JV-F，16.212,3.010）→ 无锚点 | VCC（引脚 VCC/GND） | 无（同上） | **待核（覆盖缺口属实）** | 同 C1。 |

结论：4 条告警无一可凭现有依据定 TP 或 FP，**FP 率不可算**（分母无金标真值），不得宣称 FP=0 或「违规 1 处」。

## 3. 未告警电容全集（防只看告警的幸存者偏差）

| 板 | 电容 | 所连网 | 最近同网 U 器件中心距 | 未告警原因 / 风险 |
|---|---|---|---|---|
| audit | C2（C-10uF-0805） | 3V3/GND | U2（ME6211C33）**4.57mm** | 中心距 ≤5mm 不报；焊盘距未核，不等于签核通过。 |
| audit | C4（C-100nF-0603） | 3V3/GND | U4（BME280）**4.57mm** | 同上。 |
| audit | C1（C-10uF-0805） | **VBUS**/GND | 未判（距 U2 中心 4.06mm，仅供参考） | **覆盖缺口**：电源网正则不含 `VBUS`，该电容被静默跳过。VBUS 是 USB 供电网，10uF 接 VBUS/GND 形态上是输入退耦——这是本金标实测到的漏判面，应修正则或走 `power_nets` 配置，不得当 clean。 |
| agentflow | C1（10uF） | TIM_RC/GND | 未判 | 非电源网（555 定时电容），跳过正确。 |
| agentflow | C2（100nF） | CTRL_CAP/GND | 未判 | 非电源网（555 控制脚电容），跳过正确。但注意：该板 VBUS5V 网上**没有任何电容**，规则只查「已有电容太远」、查不出「缺退耦电容」，属已知盲区。 |

## 4. 契约：焊盘/引脚距本期不做，降级口径明示

- **不做原因（数据层实测）**：`.epcb2` 的 `PAD` 记录是封装局部坐标（`centerX/centerY` 相对封装原点，`id` 为 `e1/e2…` 跨封装复用、无器件直连字段）；`PAD_NET` 只给网名、无坐标。当前解析器将 PAD 计入 skipped（audit 板 PAD 82 条、official 25 条、agentflow 32 条）。要算焊盘距须先实现封装实例化变换（原点/旋转/镜像/层）并以金标验证，本期无此实现与验证，**不硬凑引脚距数字**。
- **降级口径**：现行判定 = 器件中心距 heuristic，文案明标 `heuristic_no_standard`；`DECOUPLE_FAR` 在 5–10mm 为 warning 级、>10mm 为 error 级，但两者都只是复核提示，**不能当违规闭环**（与 WO-G05 判词一致）。
- **5mm 无标准出处**：没有任何标准规定退耦电容须在电源脚 5mm 内（见 `docs/参考对照表.md` §6：ADI MT-101 只有「高频电容尽量近、大电容 ≤2 inch」，无毫米阈值；5mm 只见于无页码二手文）。`max_dist_mm=5.0` 是工程阈值、可配，报告与文案必须如此标注，不得挂标准名义。
- **锚点限制**：只认 U 位号器件中心（显式 `power_pins`/网表引脚坐标时才为引脚距）；非 U 电源器件（连接器、稳压模块等）不作锚点；电源网靠网名正则，`VBUS` 等未覆盖命名会漏判（§3 实测）。大封装/模组中心距偏大，5–10mm warning 须人工看焊盘位置复核。

## 5. before/after 表来源（L13 原文 vs 重构，分开标注）

**L13 原文**（`ops/ev/WO-L13.json`，盲测板 Q1 EnvMon-v3 / Q2 esp32s3-color-epd / Q3 nRF52840 GPS，与本文件三板不是同一组）：

- before（本单开工基线）：总告警 12，`CS_RESISTOR_NOT_FOUND` 3、`DECOUPLE_FAR` 8、`LED_PARAMS_MISSING` 1；EXIT Q1/Q2/Q3 = 2/2/2。
- after：总告警 12，`DECOUPLE_FAR` 11、`DECOUPLE_NO_POWER_PIN` 1；EXIT = 2/1/0。after 逐条明细在 L13 `after_warnings` 字段（Q1：C3→U4 9.89mm、C7→U1 10.24mm、C8→U1 9.62mm；Q2：C10→U4 5.56、C11→U7 7.48、C13→U6 5.89、C14→U6 7.17、C15→U6 5.66、C22→U7 6.12、C23→U8 5.74、C5→U3 6.06mm，及 C26 info；Q3 无）。
- **L13 原文没有 before 逐条表**（只有计数）。任何 before 逐条数字都不是 L13 原文。

**重构**（WO-A4 按 L13 改动语义自解析复算，`ops/ev/WO-A4.json`，非原文、已双重校验计数与 R17/J3 引用）：Q2 before 5 条→after 8 条 = +4 新增（C10/C13/C14/C15，原靠电阻 R13/R19 在 5mm 内、改认 IC 后 5.56–7.17mm）−1 退出（C26 转 info）；Q1 3→3（锚点 R9→U1，条数不变）；Q3 0→0。总计 8→11 全分解、无残差。引用 before 逐条时必须标注「WO-A4 重构」，不得冒充 L13 原文或冻结金标。
