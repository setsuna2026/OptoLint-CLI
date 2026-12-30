# 自建真板样本 [REAL_ENGINE_SELF_BUILT]

两块工程由嘉立创 EDA 专业版（EasyEDA Pro）官方引擎实机建板导出，2026-12-31 入仓，
使全新 clone 无需仓外数据即可跑 `bash scripts/demo_e2e.sh`。
标注口径：过官方引擎真实 `.eprj3` 格式，**不算**第三方复杂真板盲测。

| 工程 | 内容 |
|---|---|
| `opto_tia_demo/` | 光电板（TIA 前端） |
| `normal_ldo_demo/` | 普通对照板（LDO） |

结构校验与文件哈希见 `REAL_SAMPLES_MANIFEST.json`（`validate_eprj3_sample.py` 生成，双板 PASS）。

复现：

```bash
bash scripts/demo_e2e.sh            # 默认读本目录双板
OPTO_BOARD=<路径> NORMAL_BOARD=<路径> bash scripts/demo_e2e.sh   # 环境变量覆盖板路径
REAL_BOARD=<本地第三方板路径> bash scripts/demo_e2e.sh   # 可选真板模式: 追加 validate+lint+HTML/SVG/patch; 第三方文件不入仓, 未提供时打印跳过原因 (跳过≠已签核)
```

params 示例：双板各有 `params.example.json`（假设/典型值，非实测），
说明与实跑结果见 `PARAMS_EXAMPLE.md`；示例不自动加载，须 `--params` 显式指定。
