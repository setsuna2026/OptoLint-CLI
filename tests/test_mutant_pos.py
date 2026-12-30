"""WO-B21 mutant阳性对照:[SYNTHETIC]单变量故障逐规则锁触发。

基板samples/good为阴性对照(0告警);samples/mutant_pos/<规则>各注入
一个已知故障,预注册期望码必须触发且仅目标规则triggered(其余规则
clean或基线skipped),防7条零触发规则在真板上静默失效无人知。
合成样本只证检出能力,不计入真板FP分母。
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lint.runner import run_lint  # noqa: E402
from test_benchmarks import load_project  # noqa: E402

# 规则 -> (期望码, 允许的全部告警码);led功耗码与过流同属r_led_current
CASES = {
    "decouple": ("DECOUPLE_FAR", {"DECOUPLE_FAR"}),
    "led_current": ("LED_CURRENT_OVER",
                    {"LED_CURRENT_OVER", "RESISTOR_POWER_OVER_DERATING"}),
    "cs_resistor": ("CS_VALUE_MISMATCH", {"CS_VALUE_MISMATCH"}),
    "pd_dist": ("PD_OPAMP_DIST_EXCEEDED", {"PD_OPAMP_DIST_EXCEEDED"}),
    "tia_polarity": ("TIA_FEEDBACK_TO_NONINVERTING",
                     {"TIA_FEEDBACK_TO_NONINVERTING"}),
    "guard_ring": ("NO_GUARD_RING", {"NO_GUARD_RING"}),
    "hv_clearance": ("HV_CLEARANCE", {"HV_CLEARANCE"}),
    "keepout": ("KEEPOUT_COMPONENT", {"KEEPOUT_COMPONENT"}),
}


def test_good_negative_control_zero_warnings():
    assert run_lint(load_project("good"))["warnings"] == []


@pytest.mark.parametrize("rule", sorted(CASES))
def test_mutant_positive_control_triggers_only_target(rule):
    expected, allowed = CASES[rule]
    report = run_lint(load_project(f"mutant_pos/{rule}"))
    codes = {w["code"] for w in report["warnings"]}
    assert expected in codes, (rule, codes)
    assert codes <= allowed, (rule, codes)
    triggered = {r["rule"] for r in report["rules"]
                 if r["state"] == "triggered"}
    assert triggered == {f"r_{rule}"}, (rule, triggered)
