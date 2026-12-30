# 多模型 demo 绑定证据（WO-B10）

> 目的：把 4 家多模型冻结集实测与 demo 流水线逐项对应，回应 Grok WO-G05「demo④多模型与 demo 实调绑定 FAIL 无新证据」。本单**未发起任何新的模型 API 调用**，只整理已有证据；绑定成立到哪一层、缺哪一层，均如实标注，不把接口层通过写成端到端实调。

- 仓 HEAD：`604119b`（WO-B03b commit，feat(model-matrix): WO-B03b 冻结集扩6题入仓，4家6/6口径同步；已推 github.com/setsuna2026/OptoLint-CLI main 9efe59c..604119b，CI run 52830991297 success）
- 冻结 6 题集 SHA256：`f04972e53921da0f15990f2b6a0c7adf52805a71a6fd305ab46018c2ae8b1e27`（原 3 题 `43a25ce046b325e03a2448c3170124fdf736796a39a011a1005b28a7c09f0c0e` 只读保留，新增 calc_noise/calc_led/lint_patch_optocoupler）
- 6 题实跑时间：2026-12-31T04:10:18.798497+08:00；方法：原冻结3题只读import不改;新增3题同格式;6题集SHA256锁定;connector surrogate调用key不落明文;temperature=0 max_tokens=2048;题间隔5s;429退避30s重试至多2次仍429熔断余题记429_SKIP;仅6/6 PASS计冲铜申报
- 3 题前序实跑：WO-N17 2026-12-31T03:48:11.552244+08:00，冻结 SHA `43a25ce046b325e03a2448c3170124fdf736796a39a011a1005b28a7c09f0c0e`，含逐次 `raw_calls`（http_status/usage/content）
- 证据指针（仓外 ops 账本，相对 loop 根 `~/workspace/goals/goal/loop/jlc-eda/`）：`ops/ev/MULTIMODEL_6Q.json`、`ops/ev/WO-B03b.json`、`ops/ev/WO-N17.json`、`ops/ev/WO-A6b.json`；本单 `ops/ev/WO-B10.json`。key 不落明文，调用经已注册 connector surrogate。

## 1. 四家逐题结果（6/6 PASS）

每格为 `状态（attempts/秒）`，原始模型输出在 `MULTIMODEL_6Q.json` 的 `vendors[i].cells.<题>.raw`，含 `schema_ok=true、drift=[]`。

| 家 / 模型 / connector | calc_tia | calc_link | lint_project | calc_noise | calc_led | lint_patch_optocoupler | 均延迟s |
|---|---|---|---|---|---|---|---|
| 腾讯混元 `hy4` `custom.tencent-tokenhub2` | PASS（1/19.896） | PASS（1/10.408） | PASS（1/7.124） | PASS（1/6.546） | PASS（1/7.361） | PASS（1/8.474） | 9.968 |
| NVIDIA(via OpenRouter) `nvidia/nemotron-3-ultra-550b-a55b:free` `custom.openrouter` | PASS（1/1.497） | PASS（1/2.063） | PASS（1/1.404） | PASS（1/2.179） | PASS（1/2.04） | PASS（1/2.052） | 1.872 |
| 七牛Conatus `qiniu/conatus-free` `custom.qiniu` | PASS（1/4.11） | PASS（1/6.359） | PASS（2/38.826） | PASS（1/4.592） | PASS（2/34.151） | PASS（1/2.827） | 15.144 |
| DeepSeek(via Numes) `deepseek/deepseek-v4.1-flash:free` `custom.numes` | PASS（2/40.973） | PASS（1/4.01） | PASS（2/35.966） | PASS（1/5.798） | PASS（2/37.759） | PASS（1/6.149） | 21.776 |

四家模型返回的工具调用 JSON 内容一致（数值写法差异如 `1e5`/`100000` 不计 drift）：calc 四题为 `{"tool":"calc","section":<tia|link|noise|led>,"params":{...冻结参数...}}`，lint 两题为 `{"tool":"lint","path":"samples/bad","expect_status":"fail"}` 与 `{"tool":"lint","path":"samples/case_optocoupler","expect_status":"fail","patch":true}`。逐字原文见上述 `raw` 指针，不在此转抄以免抄错。

前序 3 题（WO-N17）：NVIDIA/七牛/DeepSeek 3/3 PASS 且有 `raw_calls` 逐次日志（DeepSeek calc_tia、lint_project 各先 429 后重试 200）；腾讯混元 hy4 为 prior_pass（源 `MULTIMODEL_OVERNIGHT.json`）。6 题轮（WO-B03）四家同集重跑 6/6，WO-B03b 将 6 题并入 `scripts/mm_cases.py` 冻结 SHA 并同步文档，干净 worktree 448 passed/1 xfailed。

## 2. 与 demo 流水线的对应关系

demo 流水线 = `scripts/demo_e2e.sh` 五步：①validate_eprj3_sample 结构校验 → ②opto_tia_demo[REAL_ENGINE_SELF_BUILT] lint+HTML/SVG/patch → ③normal_ldo_demo[REAL_ENGINE_SELF_BUILT] 同上 → ④calc 物理四核（link/tia/noise/led）→ ⑤多模型兼容表。真板同流水线证据 WO-A6b：非自建 audit ESP32 USB-C 4layer 板 validate EXIT0、lint warn EXIT1（score 95，DECOUPLE_FAR×1）、patch 1 条、acceptance_contract EXIT0 ok=true；自建两板同命令 score 85/80（WO-A6b 时点，均 [REAL_ENGINE_SELF_BUILT]）；WO-B49b 时点 opto_tia_demo 85/warn、normal_ldo_demo 100 但 8/8 规则 skipped（skipped≠clean）；WO-B53 部分判定后 normal_ldo_demo 为 99、info 1、triggered 1/skipped 7/clean 0；现口径 WO-B58 hv 隔离域推断后 opto_tia_demo 80/warn（error 0、warning 4、triggered 4/skipped 3/clean 1）。

| 冻结题 | 模型输出绑定的 demo 环节 | 对应程度 |
|---|---|---|
| calc_tia / calc_link / calc_noise / calc_led | demo_e2e ④ calc 的 tia/link/noise/led 四段，`section` 与参数名（cin_f/gbw_hz/rf_ohm 等 SI 单位）逐一对齐 | 接口层绑定：模型能正确选段并填冻结参数 |
| lint_project | demo_e2e ②③ 的 `cli/optolint.py lint <path>` 签核调用，`expect_status=fail` 与已知故障样本结论一致 | 接口层绑定；对象是 `samples/bad`，非真板 |
| lint_patch_optocoupler | demo_e2e ②③ 的 `lint --patch` 只读修复建议（`patch:true`），真板轮 WO-A6b 三板均产出非空 patch | 接口层绑定；对象是 `samples/case_optocoupler`，非真板 |
| （无对应题） | demo_e2e ① validate、HTML/SVG 产物、真板 lint 分数 | 模型未参与，属本地流水线证据（WO-A6b） |

## 3. 缺口（如实标注，不计入绑定结论）

- 【缺口】**非端到端实调**：现有证据只证明四家模型输出的工具调用 JSON 通过 schema/参数 drift 校验（`schema_ok/drift/raw`），没有把任一家的返回 JSON 实际喂入 `demo_e2e.sh` 或 `cli/optolint.py calc/lint` 执行并比对产物的记录。demo_e2e ⑤ 是静态打印的冻结 6 题表（WO-B09b 已同步 6 题口径）、不在运行时调用模型。
- 【缺口】**calc 金标未逐家比对**：冻结题参数（如 tia cin_f=2e-11/rf_ohm=1e5）与 demo_e2e ④ 内置 calc-input（如 tia cin_f=1e-11/target_gain_ohm=10000）不同；证据中无「模型参数 → calc 实跑数值 → 独立手算金标」逐家对照表。
- 【缺口】**lint 题非真板**：两道 lint 题对象为 `samples/bad`、`samples/case_optocoupler`；真板（audit 非自建 + 两自建板）lint 由本地流水线跑（WO-A6b，HEAD 9efe59c 脏树结果、非 604119b clean 复现），模型未对真板下过调用。
- 【缺口】**6 题轮调用日志粒度**：`MULTIMODEL_6Q.json` 只有每格 raw/attempts/seconds，无 http_status/usage 明细（3 题轮 WO-N17 有 `raw_calls`）；不补造。
- **未测不计入**：智谱/Gemma/MiMo 429 未测，不计入申报数（WO-B03b `not_counted`）；其中 Gemma（google/gemma-4-31b-it:free）、MiMo（mimo-v2.6-flash-free）在 WO-N17 为 429_SKIP 有逐次日志，智谱在本批证据中仅有 WO-B03b 一句标注。

## 4. 结论口径

可申报：**4 家（腾讯混元 hy4、NVIDIA Nemotron-3-Ultra:free、七牛 conatus-free、DeepSeek-V4.1-Flash:free）在同一冻结 6 题集（SHA f04972e5…）上 6/6 通过，输出与 demo 的 calc 四段 + lint/lint--patch 接口逐项对齐**。不可申报：模型已在 demo_e2e 内端到端实调、已对真板签核、calc 数值已逐家过金标——三项均为上列【缺口】，需后续工单实跑补证（本单按令不新调 API 省额度）。

## 5. WO-B11 离线端到端喂入校验（2026-12-31，无新 API 调用）

补 §3 前两项缺口：把 `ops/ev/MULTIMODEL_6Q.json` 已存 4 家 6 题模型 raw JSON 逐家逐题实际喂入本地 CLI 执行。仓外脚本 `/tmp/wo-b11/verify_binding.py`（不入仓），结果 `/tmp/wo-b11/result.json`，证据 `ops/ev/WO-B11.json`；脚本 EXIT=0。calc 容差：相对 1e-9、绝对 1e-15，字符串/None 精确；金标按 `docs/评分与金标.md` §2 公式在脚本内独立实现手算（不 import 仓 core），代入冻结题参数。

| 题 | 喂入方式 | 实跑关键值（4 家参数数值等价，结果一致） | 公式金标比对 |
|---|---|---|---|
| calc_tia | `{tia:params}`→`calc -` | Rf=100000Ω，Cf=2.518108pF，f-3dB=840705.94Hz，Q=0.707107，PM=65.530° | 4/4 PASS |
| calc_link | 同上 | 总损耗6.25dB，Prx=1.185687mW/0.739700dBm，Iph=5.335591e-4A | 4/4 PASS |
| calc_noise | 同上 | V_total=1.417483e-6V，SNR=76.9696dB | 4/4 PASS |
| calc_led | 同上 | R=70Ω，P=0.028W，降额0.112，绿 | 4/4 PASS |
| lint_project | `lint samples/bad` | status=fail=expect_status，EXIT=2，score=0，报告含 schema required 四键、warnings 条目含 level/code/message | 4/4 PASS |
| lint_patch_optocoupler | `lint samples/case_optocoupler --patch <tmp>.patch.json` | status=fail，EXIT=2，score=60；patch format=`optolint.patch/1`、readonly=true、2 条含 refdes/field/suggested/reason | 4/4 PASS |

合计 **24/24 PASS**。如实保留两点：①与 `评分与金标.md` demo **数值**金标直接比对 calc 四题全为 FAIL_INPUT_DIFF——demo 输入与冻结题参数不同（如 tia demo cin_f=1e-11/Rf=10000 vs 冻结 cin_f=2e-11/Rf=1e5），数值本不应相等，未改数凑齐；有效金标是同文公式代入冻结参数的手算值，上表已逐家比对。②lint 在当前工作树执行（含 B06a 未提交 rules/lint 改动），非 HEAD `604119b` clean 复现；lint 对象仍为合成样本非真板，§3 该缺口不变。至此可申报口径升级为：4 家模型输出 JSON 已离线端到端喂入 calc/lint 执行并逐家过公式金标/结构校验；仍不可申报模型在 demo_e2e 内运行时实调或对真板签核。
