#!/usr/bin/env bash
# OptoLint-CLI 端到端一键复现: 双自建真板[REAL_ENGINE_SELF_BUILT] lint + calc物理四核
# + HTML/SVG/patch 产物 + 多模型表。零第三方依赖, 离线可跑。
# 用法: bash scripts/demo_e2e.sh [输出目录]   (默认 /tmp/optolint-demo)
# 板路径可用环境变量覆盖: OPTO_BOARD / NORMAL_BOARD
# 可选真板模式: REAL_BOARD=<本地第三方板路径> bash scripts/demo_e2e.sh [输出目录]
#   对该板追加跑 validate+lint+HTML/SVG/patch 全流水线; 第三方工程文件只作本地
#   只读输入、绝不入仓, 产物只写输出目录。未提供 REAL_BOARD 时明确打印跳过原因,
#   其余五步行为不变; 跳过≠已签核 (skipped≠clean)。已提供但路径不存在则 FAIL。
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-/tmp/optolint-demo}"
OPTO_BOARD="${OPTO_BOARD:-$ROOT/samples/real_eprj3/opto_tia_demo}"
NORMAL_BOARD="${NORMAL_BOARD:-$ROOT/samples/real_eprj3/normal_ldo_demo}"
PY="${PYTHON:-python3}"
mkdir -p "$OUT"
FAIL=0
step() { echo; echo "== $* =="; }
# lint EXIT: 0=pass 1=warn 2=fail 均属业务结论; 3=解析崩溃才算失败
check_lint() { # name exit
  if [ "$2" -ge 3 ]; then echo "FAIL $1 lint EXIT=$2 (解析崩溃)"; FAIL=1;
  else echo "OK   $1 lint EXIT=$2 (业务结论, 非崩溃)"; fi
}

step "1/5 样本结构校验 (validate_eprj3_sample)"
"$PY" "$ROOT/scripts/validate_eprj3_sample.py" --manifest "$OUT/manifest.json" \
  "$OPTO_BOARD" "$NORMAL_BOARD" > "$OUT/validate.json"
rc=$?; echo "validate EXIT=$rc"; [ "$rc" -eq 0 ] || FAIL=1

step "2/5 光电板 opto_tia_demo lint + HTML/SVG/patch [REAL_ENGINE_SELF_BUILT]"
"$PY" "$ROOT/cli/optolint.py" lint "$OPTO_BOARD" \
  --html "$OUT/opto.html" --svg "$OUT/opto.svg" --patch "$OUT/opto.patch.json" \
  > "$OUT/opto-lint.json"; check_lint opto_tia_demo $?
grep -o '"score": [0-9]*' "$OUT/opto-lint.json" | head -1

step "3/5 普通板 normal_ldo_demo lint + HTML/SVG/patch [REAL_ENGINE_SELF_BUILT]"
"$PY" "$ROOT/cli/optolint.py" lint "$NORMAL_BOARD" \
  --html "$OUT/normal.html" --svg "$OUT/normal.svg" --patch "$OUT/normal.patch.json" \
  > "$OUT/normal-lint.json"; check_lint normal_ldo_demo $?
grep -o '"score": [0-9]*' "$OUT/normal-lint.json" | head -1

step "4/5 calc 物理四核 (link链路预算/tia参数/noise噪声/led功耗)"
cat > "$OUT/calc-input.json" <<'JSON'
{"link":{"tx_power_mw":10,"distance_m":500,"coupling_loss_db":1,
 "transmission_loss_db_per_km":2,"responsivity_a_per_w":0.5},
 "tia":{"cin_f":1e-11,"gbw_hz":1e8,"target_gain_ohm":10000},
 "noise":{"rf_ohm":10000,"bandwidth_hz":1e6,"i_signal_a":1e-6},
 "led":{"supply_v":5,"led_count":1,"vf_v":2,"target_current_a":0.02}}
JSON
"$PY" "$ROOT/cli/optolint.py" calc "$OUT/calc-input.json" > "$OUT/calc.json"
rc=$?; echo "calc EXIT=$rc"; [ "$rc" -eq 0 ] || FAIL=1
cat "$OUT/calc.json"

step "5/5 多模型兼容表 (冻结6题集, 2026-12-31实测, 仅6/6计入)"
cat <<'TABLE'
冻结6题: calc_tia / calc_link / lint_project / calc_noise / calc_led / lint_patch_optocoupler
6题集SHA256=f04972e53921da0f15990f2b6a0c7adf52805a71a6fd305ab46018c2ae8b1e27
| 厂商/模型 | 6题结果 | 计入 |
|---|---|---|
| 腾讯混元 hy4 | PASS 6/6 | 是 |
| NVIDIA Nemotron-3-Ultra:free (OpenRouter) | PASS 6/6 | 是 |
| 七牛 conatus-free | PASS 6/6 | 是 |
| DeepSeek-V4.1-Flash:free | PASS 6/6 | 是 |
| 智谱 glm-4.7-flash | 429_SKIP(未测) | 否 |
| Google Gemma:free / MiMo | 429_SKIP(未测) | 否 |
申报数=4家 (证据 ops/ev/MULTIMODEL_6Q.json)
TABLE

step "可选步 非自建真板全流水线 validate+lint+HTML/SVG/patch [THIRD_PARTY_LOCAL_ONLY]"
if [ -z "${REAL_BOARD:-}" ]; then
  echo "SKIP 未提供 REAL_BOARD: 跳过非自建真板步 (第三方工程文件不入仓, 须本地路径显式指定)"
  echo "     用法: REAL_BOARD=<本地第三方板路径> bash scripts/demo_e2e.sh [输出目录]"
  echo "     跳过≠已签核: 本步未跑, 不得据此宣称真板通过 (skipped≠clean)"
elif [ ! -e "$REAL_BOARD" ]; then
  echo "FAIL REAL_BOARD 路径不存在: $REAL_BOARD (已显式提供却找不到, 不静默跳过)"; FAIL=1
else
  echo "真板模式: $REAL_BOARD (本地只读输入, 产物只写 $OUT, 第三方文件不入仓)"
  "$PY" "$ROOT/scripts/validate_eprj3_sample.py" --manifest "$OUT/real-manifest.json" \
    "$REAL_BOARD" > "$OUT/real-validate.json"
  rc=$?; echo "real validate EXIT=$rc"; [ "$rc" -eq 0 ] || FAIL=1
  "$PY" "$ROOT/cli/optolint.py" lint "$REAL_BOARD" \
    --html "$OUT/real.html" --svg "$OUT/real.svg" --patch "$OUT/real.patch.json" \
    > "$OUT/real-lint.json"; check_lint real_board $?
  grep -o '"score": [0-9]*' "$OUT/real-lint.json" | head -1
  grep -o '"summary": "[^"]*"' "$OUT/real-lint.json" | head -1
  for f in real-validate.json real-lint.json real.html real.svg real.patch.json; do
    [ -s "$OUT/$f" ] || { echo "FAIL 缺真板产物 $f"; FAIL=1; }
  done
fi

step "产物清单 $OUT"
ls -l "$OUT"
for f in opto.html opto.svg opto.patch.json normal.html normal.svg normal.patch.json calc.json; do
  [ -s "$OUT/$f" ] || { echo "FAIL 缺产物 $f"; FAIL=1; }
done
echo
if [ "$FAIL" -eq 0 ]; then echo "E2E PASS"; else echo "E2E FAIL"; fi
exit "$FAIL"
