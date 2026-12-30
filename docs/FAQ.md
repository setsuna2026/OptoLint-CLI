# 常见问题（FAQ）

参赛话题：#嘉立创EDA AI生态热身赛

## 安装需要什么？

- Python >= 3.10。核心计算与签核零第三方依赖，克隆仓库即可运行，不需要嘉立创 EDA 桌面客户端，也不需要联网或大模型账号。
- 只有跑测试时才需要安装 `requirements.txt` 中的 pytest 与 jsonschema：

```bash
git clone <仓库地址>
cd OptoLint-CLI
pip install -r requirements.txt   # 仅测试需要，核心运行可跳过
```

## 怎么运行物理计算？

`calc` 子命令读 JSON 文件或 stdin，输入至少包含 `link`（链路预算）、`tia`（TIA 参数）、`noise`（噪声）中的一段：

```bash
echo '{"tia":{"cin_f":1e-11,"gbw_hz":1e8,"target_gain_ohm":10000}}' | python3 cli/optolint.py calc
```

输出单行 JSON，数值在 `result` 字段；非有限浮点（如无信号时的 SNR）输出为 `null`。参数不全或不合法时输出 `{"ok": false, "error": {"code": "INVALID_INPUT", ...}}`，不会用猜测的典型值代替。

## 怎么运行签核检查？

`lint` 子命令只读解析 `.eprj3` 工程目录，或含 `components`/`nets`/`params` 的 `project.json`，跑 8 条光电签核规则（LED 电流、TIA 极性与高阻走线、恒流检测电阻、光耦板级中心距估算（非爬电/非 CTR）、保护环、PD-运放间距、退耦距离、光窗 Keepout），输出对齐 `schemas/report.json` 的报告 JSON：

```bash
python3 cli/optolint.py lint samples/bad --svg /tmp/bad.svg --patch /tmp/bad.patch.json
```

- 输入先经 `lint/normalize.py` 规范化为 canonical 格式，坐标统一毫米，字段与单位见 [INTERFACE.md](INTERFACE.md)。
- `--params params.json` 显式指定参数，优先于工程目录内的 `params.json`（目录模式自动读同目录参数）；参数经校验，坏参数直接报错，不静默放行。
- `--svg` 另写 SVG 故障高亮图，`--html` 另写单文件离线 HTML 签核报告（如 `python3 cli/optolint.py lint samples/bad --html /tmp/optolint-bad.html`，EXIT=2 属预期），`--patch` 另写只读修正建议（路径须以 `.patch.json` 结尾）。都不修改工程文件，本工具不回写 `.eprj3`。

## 退出码是什么意思？

| 命令 | 退出码 | 含义 |
|---|---|---|
| `calc` | 0 | 计算成功 |
| `calc` | 2 | 坏输入，`error.code=INVALID_INPUT` |
| `lint` | 0 | `status=pass`，无 warning/error |
| `lint` | 1 | `status=warn`，有 warning 无 error |
| `lint` | 2 | `status=fail`，有 error（如合成故障样本 `samples/bad`，属预期） |
| `lint` | 3 | 坏输入（路径不存在、JSON 不合法、参数校验失败），`error.code=INVALID_INPUT` |

注意 `lint` 退出码 2 表示「查出了故障」，不是程序崩溃；脚本里不要把非零一律当执行失败。

## 样本是真实工程吗？

不是。`samples/` 下全部是**合成样本**（good/bad/mutant 基准与 PPG、LED 恒流、光耦隔离三场景），由脚本构造、明确标注合成，只用于验证规则检出率与误报率，不得当作真实工程或实测数据引用。合成基准的结果（好板零误报、坏板全检出）只证明规则逻辑在构造数据上成立，不等于真实工程兼容性。

## 真实 .eprj3 工程能直接用吗？

尚在对齐，暂不声称兼容。解析器字段格式已按公开格式资料与开源实现对齐（记录三段式、PAD_NET 引脚网络、属性键等），但还没有用嘉立创 EDA 桌面端 v4.1.70+ 导出的真实 `.eprj3` 样本逐字段核对：字段名、网络/走线记录格式、坐标单位与 Y 轴方向都待真实样本验证。待对齐清单见 [字段对照待真实样本.md](字段对照待真实样本.md)。在真实样本对齐并补回归测试之前，真实工程的签核结论仅供参考，不能替代人工核对与 DRC。

## 支持多少家大模型？

当前实测计入 **4 家**（2026-12-31 口径）：腾讯混元 hy4、NVIDIA Nemotron-3-Ultra、七牛 conatus-free、DeepSeek-V4.1-Flash 同一冻结 3 题集均 3/3 通过；智谱/Gemma/MiMo 遇 429 未测完，不计入；通义、豆包、文心、Gemini 等其余厂商未实测，不申报。主路径零大模型依赖：计算与签核全部由确定性代码完成，模型只是加分层的外部调用方，经 Skill/CLI 的 JSON 契约调用（见 `skill/SKILL.md` 与 `skill/manifest.json`）。矩阵脚本 `scripts/model_matrix.py` 严格区分 PASS/FAIL/429_SKIP/NOT_TESTED，申报数只等于实测 PASS 家数，dry-run 不计入。

## 结果能替代 SPICE 仿真或实测吗？

不能。物理核是解析模型（假设写在各模块 docstring），光耦间距为板级中心距估算、间距表是工程估算值，均非 IEC 60664 认证值，降额阈值是项目工程阈值而非通用标准。本工具定位是打板前的确定性初筛与计算，关键结论仍需 SPICE 仿真、器件手册核对与实测确认。

## 怎么验证自己装对了？

```bash
python3 -m pytest tests/ -q        # 预期 438 passed, 1 xfailed（2026-12-31 实测）
python3 scripts/check_loc.py       # 单文件 ≤60 逻辑行门禁，预期 EXIT=0
python3 cli/optolint.py lint samples/good   # 预期 pass，EXIT=0
python3 cli/optolint.py lint samples/bad    # 预期 fail，EXIT=2
```
