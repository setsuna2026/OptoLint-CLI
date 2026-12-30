# 自建双板 params 示例（WO-B54）

双板 [REAL_ENGINE_SELF_BUILT] 各配一份 `params.example.json`，演示靠 params 签核的
`r_led_current` 与 `r_keepout` 如何从 skipped 进入判定。**示例参数全部是假设值/典型值，
不是实测、不是器件手册签核值**，逐项来源见下表；正式签核须换成所用器件手册值与
设计定义的光窗坐标。

文件名故意不用 `params.json`：CLI 会自动加载工程目录内的 `params.json`
（`cli/project_load.py`），改名可保持双板默认 lint 基线不变
（opto score 80/warn 且 triggered 4/skipped 3/clean 1，WO-B58 hv 隔离域推断口径；normal score 99 且 triggered 1/skipped 7/clean 0，WO-B53 decouple 部分判定口径，skipped≠clean）。使用方式二选一：

```bash
python3 cli/optolint.py lint samples/real_eprj3/opto_tia_demo \
  --params samples/real_eprj3/opto_tia_demo/params.example.json
# 或复制为工程目录内 params.json 后直接 lint 工程目录（--params 显式指定优先）
```

## 格式要点（`lint/params_guard.py` 校验，未知键剔除并 warning）

- `r_led_current` 需 `supply_voltage_v` + `led_vf_v` + `led_if_max_a`
  （别名 `vcc_v/vf_v/if_max_a` 亦可），可选 `resistor_power_w`、`derating_factor`；
  限流电阻值从元件 attrs `Value` 或型号解析，params 里没有电阻值字段。
- `r_keepout` 需 `keepout`（或 `optical_window`）矩形
  `{x_min,y_min,x_max,y_max}` 或 `{x,y,w,h}`，单个或列表；`keepout_exempt` 豁免位号。
- **坐标单位坑**：双板 `.eprj3` 原始坐标是 mil，示例写 `"coord_unit": "mil"`，
  矩形坐标也按 mil 给，规范化时统一换算 mm。若误写 `"mm"`，原始 mil 数值被当 mm，
  全部距离放大 39.37 倍（实测 opto/normal 均 EXIT=2、凭空多出 error），切勿照抄
  合成样本 `samples/good/params.json` 的 mm 写法到真板上。

## opto_tia_demo 示例参数来源

| 键 | 值 | 来源/依据（假设标注） |
|---|---|---|
| `coord_unit` | `mil` | 工程原始坐标单位（parser 默认假设 PCB 坐标 mil） |
| `supply_voltage_v` | 3.3 | 板上网名 `VCC_3V3`，LED 支路 R2 一端接该网 |
| `led_vf_v` | 2.0 | **假设典型值**：D2 为未知色温贴片 LED（`贴片LED_C9900008255`，板内无 Vf 数据）；红/黄绿指示 LED Vf 常见约 1.8–2.2V@20mA，蓝/白约 2.8–3.4V，须按实物手册改 |
| `led_if_max_a` | 0.02 | **假设典型值**：0603 指示 LED 额定电流常见 20mA 量级，须按实物手册改 |
| `resistor_power_w` | 0.1 | **假设典型值**：0603 厚膜电阻常见额定 100mW（板上 R1/R3/R4 Description 亦标 100mW，R2 标 125mW） |
| `keepout` | x 500–700、y −500…−300 mil（=12.7–17.78、−12.7…−7.62 mm） | **假设光窗**：以 PD D1 中心 (15.24, −10.16) mm 为中心取 5.08×5.08 mm 方窗；板文件本身未定义光窗，此矩形是设计意图示例，不是板上实测区域 |
| `keepout_exempt` | `["D1"]` | 光窗本为 D1（BPW34）受光面，豁免其自身 |

手算预期（仅 D2 支路）：I=(3.3−2.0)/330Ω≈3.9mA < 20mA，R2 功耗≈5mW，
远低于 100mW×50% 降额——设计意图上应 clean。但规则当前到不了这一步，见实测。

## normal_ldo_demo 示例参数来源

| 键 | 值 | 来源/依据（假设标注） |
|---|---|---|
| `coord_unit` | `mil` | 同上 |
| `supply_voltage_v` | 5.0 | 板上网名 `VIN_5V` |
| `keepout` | x 1200–1400、y −800…−600 mil（=30.48–35.56、−20.32…−15.24 mm） | **纯格式演示的假设区**：该板是 LDO 对照板、无光学窗，矩形放在元件区外空角；clean 只证明无元件/走线侵入该假设区，不构成光学签核 |

该板无 LED，故示例不给 `led_*` 字段，`r_led_current` 保持 skipped 是正确行为。

## 实跑结果（2026-12-31，`--params` 指向示例文件）

| 板 | 规则 | 无 params | 带示例 params | 说明 |
|---|---|---|---|---|
| opto | `r_keepout` | skipped `KEEPOUT_NO_RECT` | **triggered**，7 条 `KEEPOUT_TRACE` error | 假设光窗内无元件（D1 已豁免），但 7 段 PCB 走线穿窗（TIA_OUT/PD_IN_N/GND×3/VCC_3V3/ISO_OUT 的水平干线压过 D1 所在行 y=−10.16mm）。该演示板布局时未预留光窗，结果合理；去掉豁免则多 1 条 `KEEPOUT_COMPONENT`（D1 本身） |
| opto | `r_led_current` | skipped `LED_NO_SIGNOFF_PARAMS`（组仅 D2） | **clean** | WO-B56 已修三根因：① D1（BPW34 光电二极管）不再因 D 位号误入 LED 组（仅 D 位号不足以认 LED，须明示 LED/Vf，明示 PD 永不入组）；② 电源网识别含 `VCC_3V3` 类带后缀网名，不再整板并组，LED 支路只含 R2+D2；③ 阻值从 Description `Resistance:330Ω` 抽取。手算 I=(3.3−2.0)/330≈3.9mA<假设典型 If 20mA、电阻功耗≈5mW<假设额定 100mW×50%，故 clean；Vf/If/额定仍是假设典型值，非器件手册签核 |
| normal | `r_keepout` | skipped `KEEPOUT_NO_RECT` | **clean** | 假设区无侵入；把矩形移到 U1 上（x 600–800、y −400…−200 mil）即 triggered `KEEPOUT_COMPONENT`，证明判定非空转 |
| normal | `r_led_current` | skipped `LED_NO_GROUPS` | skipped `LED_NO_GROUPS`（不变） | 无 LED，合理不适用；给 LED 参数也不会变 |

整板口径随之变化（示例 params 下实测）：opto EXIT=2、score 0
（error 7 全为 keepout 穿窗、warning 4、triggered 5/skipped 1/clean 2，WO-B56 后 LED clean、WO-B58 后 hv 判定）；
normal EXIT=0、score 99（info 1 为 decouple 部分判定，triggered 1/skipped 6/clean 1；WO-B53 前为 100、0/7/1）。
默认无 params 基线不受示例影响，仍为 opto 80/warn、normal 99（triggered 1/skipped 7/clean 0，WO-B53 部分判定口径）。

## 结论

params 格式对两条规则都够用：keepout 给矩形即判定（opto 真触发、normal 假设区 clean
且移位可触发）；LED 给齐供电/Vf/If 即开门控，WO-B56 修复分组与阻值抽取后 opto
支路按假设典型参数判 clean。示例值全部为假设/典型值，换真实器件手册值与设计
光窗后才可作签核依据。
