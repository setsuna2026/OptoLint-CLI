"""WO-B71:单颗bulk已在max_dist内时远距100nF属轨电容归属错,不报DECOUPLE_FAR。

blind3/KeyBoard C35型:100nF距最近+5V锚36.79mm,锚点已有1uF在4.42mm
(≤max_dist=5mm)服务;旧判据要求≥2颗bulk在max_dist内才抑制,单颗不算,
误报error。通用判据:单颗bulk在max_dist内且候选距锚>2倍阈值(error界)
时属轨电容归属错不报(抑制记skip非clean);候选边际超阈(金标Q2 C22/
blind5 S3 C6型)或bulk仅在放宽阈内(金标Q1 C5型)仍报。样本内修复不外推。
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rules.r_decouple import check_with_state as decouple  # noqa: E402

NF = "CC0603KRX7R9BB104"   # 100nF
UF1 = "CL10A105KB8NNNC"    # 1uF bulk


def _board(caps):
    """U1电源脚在原点;caps=[(refdes,x,model)]同挂VCC网。"""
    comps = [{"refdes": "U1", "x": 0, "y": 0, "model": "SY6280AAC"},
             *[{"refdes": r, "x": x, "y": 0, "model": m} for r, x, m in caps]]
    nets = [{"name": "+5V", "pins": [
        {"refdes": "U1", "pin": "5", "x": 0, "y": 0},
        *[{"refdes": r, "pin": "1", "x": x, "y": 0} for r, x, _ in caps]]}]
    return comps, nets


def _far(caps):
    alerts, skips = decouple(*_board(caps))
    return [a["refdes"] for a in alerts if a["code"] == "DECOUPLE_FAR"], skips


def test_single_bulk_within_max_dist_serves_anchor():
    # C35型:1uF在4.42mm服务锚点,36.79mm外100nF为轨电容不报,抑制记skip
    far, skips = _far([("C1", 4.42, UF1), ("C2", 36.79, NF)])
    assert far == []
    assert any(s["code"] == "DECOUPLE_REDUNDANT_SUPPRESSED" and "C2" in s["reason"]
               for s in skips)


def test_marginal_100nf_single_bulk_still_reports():
    # 防假绿(金标Q2 C22/blind5 S3 C6型):单bulk在max_dist内,但候选仅
    # 边际超阈(≤2倍阈值)且为最近100nF,单bulk不替代,仍报
    far, _ = _far([("C1", 4.76, UF1), ("C2", -6.56, NF)])
    assert far == ["C2"]


def test_single_bulk_beyond_max_dist_still_reports():
    # 防假绿(Q1 C5型):bulk在7.5mm仅放宽阈内,锚点无近端电容,远100nF仍报
    far, _ = _far([("C1", 7.5, UF1), ("C2", -36.79, NF)])
    assert far == ["C2"]


def test_bulk_just_beyond_max_dist_still_reports():
    far, _ = _far([("C1", 5.01, UF1), ("C2", 20, NF)])
    assert far == ["C2"]


def test_no_near_cap_far_100nf_still_reports():
    # 真远去耦:锚点无任何近端电容,远距100nF仍报
    far, _ = _far([("C1", 20, NF)])
    assert far == ["C1"]
