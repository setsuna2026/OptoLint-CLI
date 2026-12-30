---
name: optolint
description: 光电前端确定性计算与签核:链路预算、TIA跨阻放大器参数/噪声计算、.eprj3工程光电规则检查。用户要算光电链路/TIA增益带宽噪声、或检查光电板LED电流/TIA极性/爬电间距等问题时使用。数值由确定性Python核给出,禁止模型自行估算替代。
---

# OptoLint Skill

与官方 `easyeda/easyeda-cli-skill` 互补:官方 Skill 操作嘉立创EDA专业版桌面
客户端(v4.1.70+,命令 `lceda-pro`)建工程画板;本 Skill 只做离线确定性
计算与只读签核,不打开编辑器、不改 `.eprj3` 工程文件。装法与官方相同:
本目录放进宿主 skills 目录(如 `~/.claude/skills/optolint/`),保证
`SKILL.md` 直接在该目录下,重启 Agent。支持 Claude Code、OpenCode、
QwenCode、GitHub Copilot 等能加载 SKILL.md 的宿主。运行时 Python>=3.10,
无第三方依赖。

## calc 计算(可用)

命令:`python3 cli/optolint.py calc [input.json|-]`(省略或 `-` 读 stdin)。
输入 JSON 对象,至少含 `link`/`tia`/`noise` 一段,参数名与 core 签名一致:

```json
{"tia": {"cin_f": 1e-11, "gbw_hz": 100000000, "target_gain_ohm": 10000}}
{"link": {"tx_power_mw": 10, "distance_km": 0, "coupling_loss_db": 0,
          "transmission_loss_db_per_km": 0, "responsivity_a_per_w": 0.8}}
{"noise": {"rf_ohm": 10000, "bandwidth_hz": 1000000, "i_signal_a": 1e-5}}
```

输出单行 JSON:`{"ok": true, "result": {"tia": {...设计参数...}}}`,
非有限浮点(如无信号 SNR)为 `null`。坏输入输出
`{"ok": false, "error": {"code": "INVALID_INPUT", "message": "..."}}`,
exit 2;成功 exit 0。

## lint 签核(可用)

命令:`python3 cli/optolint.py lint <工程目录|project.json> [--params params.json] [--svg out.svg] [--patch out.patch.json] [--rules-dir DIR]`
只读解析 `.eprj3` 工程目录(或含 components/nets/params 的 project.json)。
输入先经 `lint/normalize.py` 规范化为 canonical 标准格式:components/
nets/params/warning 字段与单位见 `docs/INTERFACE.md`,坐标统一毫米
(`params.coord_unit` 支持 mm/mil/inch,未声明默认 mm)。
`--params` 显式指定参数文件,优先于工程目录内 `params.json`(目录模式
自动读同目录 params.json),参数经 params_guard 校验,坏参数 exit 3。
`--svg` 另写 SVG 故障高亮图,`--patch` 另写只读修正建议
(路径须以 `.patch.json` 结尾),两者都不改工程文件。
跑 8 条光电规则(LED 电流、TIA 极性、检测电阻、爬电间距、保护环、
PD 间距、退耦、光窗 Keepout),输出报告 JSON 对齐 `schemas/report.json`:
`conclusion{status:pass|warn|fail,score,summary}`、`warnings[]`(含
level/code/refdes 位号/net 网络/message)、`suggestions[]`。
exit 按 status:pass 0 / warn 1 / fail 2;坏输入 exit 3 且
`error.code=INVALID_INPUT`。示例:`lint samples/synth_tia` 合成样本
埋保护环故障,预期 warn exit 1(WO-L13门控后无恒流证据不报CS error);`lint samples/bad --svg /tmp/bad.svg
--patch /tmp/bad.patch.json` 同时出高亮图与修正建议。

## Agent 纪律

- 输出数值原样引用 `result` 字段,禁止改写、四舍五入冒充或自行估算。
- `ok=false` 时按 `error.code` 如实报告,禁止编造计算或检查结果。
- 参数不全先向用户索取(如 PD 结电容、运放 GBW),不要猜典型值填入。
- 机器可读契约见同目录 `manifest.json`,字段定义见 `schemas/`。
