"""WO-G02 七条 P0 黑盒回归：已修应绿（不冒充已修）。"""
import json, re, subprocess, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
DOCS = ["README.md", "CHANGELOG.md", "docs/FAQ.md", "docs/立项书.md", "docs/里程碑自评.md"]
def text(p): return (ROOT / p).read_text(encoding="utf-8")
def run(*a, inp=None):
    return subprocess.run([sys.executable, "cli/optolint.py", *a], cwd=ROOT,
                          input=inp, capture_output=True, text=True)
def calc(obj): return run("calc", inp=json.dumps(obj))

def test_p0_1_readme_lint_connected_and_exit_codes():  # README 口径
    r = text("README.md")
    assert "lint` 子命令已接通" in r and "待接 runner" not in r
    assert run("lint", "samples/good").returncode == 0
    assert run("lint", "samples/bad").returncode == 2

def test_p0_2_no_extrapolation_claims():  # 合成外推
    blob = "\n".join(text(p) for p in DOCS[:1] + DOCS[2:4])
    assert "任意嘉立创" not in blob and "任意 .eprj3" not in blob
    assert "不外推" in blob and "合成" in blob

def test_p0_3_led_section_via_cli():  # 物理 CLI 闭环
    p = calc({"led": {"supply_v": 5, "led_count": 1, "vf_v": 2, "target_current_a": 0.02}})
    assert p.returncode == 0 and json.loads(p.stdout)["ok"]

def test_p0_3_distance_unit_trap():
    link = {"tx_power_mw": 1, "coupling_loss_db": 1,
            "transmission_loss_db_per_km": 0.2, "responsivity_a_per_w": 0.5}
    m, km = calc({"link": {**link, "distance_m": 500}}), calc({"link": {**link, "distance_km": 0.5}})
    assert m.returncode == km.returncode == 0 and json.loads(m.stdout) == json.loads(km.stdout)

@pytest.mark.parametrize("bandwidth", [0, -1])
@pytest.mark.parametrize("signal", [0, 1e-6])
def test_p0_3_noise_nonpositive_bandwidth(bandwidth, signal):
    p = calc({"noise": {"rf_ohm": 1e5, "bandwidth_hz": bandwidth, "i_signal_a": signal}})
    assert p.returncode == 2 and not json.loads(p.stdout)["ok"] and p.stderr == ""

def test_p0_4_optocoupler_naming_honest():  # 光耦命名
    assert "中心距估算（非爬电/非 CTR）" in text("README.md")

def test_p0_4_unsolved_without_package_data():  # 缺封装参数不静默套默认表
    sys.path.insert(0, str(ROOT)); from rules.r_hv_clearance import check
    comps = [{"refdes": "U1", "model": "PC817", "x": 0, "y": 0},
             {"refdes": "R5", "side": "lv", "x": 8, "y": 0}]  # 距离达标也不静默通过
    alerts = check(comps, [], {"voltage_v": 250})
    assert [(a["level"], a["code"]) for a in alerts] == [("warning", "HV_CLEARANCE_UNSOLVED")]
    assert "UNSOLVED" in alerts[0]["message"] and "DEFAULT_TABLE" in alerts[0]["message"]
    assert check(comps, [], {"voltage_v": 250, "clearance_table_mm": {250: 5.0}}) == []

def test_p0_5_multimodel_single_count():  # 多模型口径
    blob = "\n".join(text(p) for p in DOCS)
    assert "计入 4 家" in blob and "实测 0 家" not in blob and "429" in blob

def test_p0_6_numbers_consistent_no_stale():  # 数字打架
    nums = {n for p in DOCS for n in re.findall(r"(\d+) passed", text(p))}
    assert len(nums) == 1, nums
    assert not re.search(r"\b(181|200|270) passed", "\n".join(text(p) for p in DOCS))

def test_p0_7_html_cli_regenerates(tmp_path):  # HTML 开关
    out = tmp_path / "bad.html"
    p = run("lint", "samples/bad", "--html", str(out))
    assert p.returncode == 2 and out.stat().st_size > 1000
    assert "--html" in run("lint", "--help").stdout
