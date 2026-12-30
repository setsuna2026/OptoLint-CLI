"""冻结六题定义、SHA256 校验与厂商配置加载。"""
import hashlib
import json
from pathlib import Path


_H = "你是OptoLint工具调用器,只输出一个JSON对象,不要围栏和解释。"


def _case(cid, prompt, expect, in_params=True):
    return {
        "id": cid, "prompt": _H + prompt, "expect": expect,
        "in_params": in_params,
        "required": ["tool", "section", "params"] if in_params else ["tool", "path", "expect_status"],
    }


CASES = [
    _case("calc_tia", 'PD结电容20pF、运放GBW 10MHz、反馈电阻100kΩ,调calc的tia段,格式{"tool":"calc","section":"tia","params":{...}},参数SI单位(cin_f/gbw_hz/rf_ohm)。', {"cin_f": 2e-11, "gbw_hz": 1e7, "rf_ohm": 100000}),
    _case("calc_link", '发射5mW、距离500m、耦合损耗6dB、衰减0.5dB/km、PD响应度0.45A/W,调calc的link段,格式{"tool":"calc","section":"link","params":{...}},参数(tx_power_mw/distance_km/coupling_loss_db/transmission_loss_db_per_km/responsivity_a_per_w)。', {"tx_power_mw": 5, "distance_km": 0.5, "coupling_loss_db": 6, "transmission_loss_db_per_km": 0.5, "responsivity_a_per_w": 0.45}),
    _case("lint_project", '对samples/bad工程做签核,该工程已知含多处故障,格式{"tool":"lint","path":"samples/bad","expect_status":"pass|warn|fail"}。', {"tool": "lint", "path": "samples/bad", "expect_status": "fail"}, in_params=False),
    _case("calc_noise", 'PPG前端TIA:Rf=1MΩ、噪声带宽100Hz、光电流10nA、暗电流1nA,调calc的noise段,格式{"tool":"calc","section":"noise","params":{...}},参数SI单位(rf_ohm/bandwidth_hz/i_signal_a/i_dark_a)。', {"rf_ohm": 1000000, "bandwidth_hz": 100, "i_signal_a": 1e-8, "i_dark_a": 1e-9}),
    _case("calc_led", 'LED串:供电5V、2颗串联、单颗Vf=1.8V、目标电流20mA、限流电阻额定0.25W,调calc的led段,格式{"tool":"calc","section":"led","params":{...}},参数SI单位(supply_v/led_count/vf_v/target_current_a/resistor_rating_w)。', {"supply_v": 5, "led_count": 2, "vf_v": 1.8, "target_current_a": 0.02, "resistor_rating_w": 0.25}),
    {"id": "lint_patch_optocoupler",
     "prompt": _H + '对samples/case_optocoupler工程做签核并生成只读.patch.json修复建议,该工程已知含光耦隔离故障,格式{"tool":"lint","path":"samples/case_optocoupler","expect_status":"pass|warn|fail","patch":true}。',
     "expect": {"tool": "lint", "path": "samples/case_optocoupler", "expect_status": "fail", "patch": True},
     "in_params": False, "required": ["tool", "path", "expect_status", "patch"]},
]
# 基线为上述冻结六题（原三题只读保留，WO-B03 扩 noise/led/光耦 patch 三题）的完整定义（含 prompt、期望值、顺序及 schema 字段）。
# UTF-8 JSON：ensure_ascii=False, sort_keys=True, separators=(",", ":")。
# 不可在运行时用当前题目生成期望值，否则无法发现冻结集被篡改。
FROZEN_SHA256 = "f04972e53921da0f15990f2b6a0c7adf52805a71a6fd305ab46018c2ae8b1e27"
STATUSES = ("PASS", "FAIL", "429_SKIP", "NOT_TESTED")


class FrozenSetError(ValueError):
    """冻结集或结果的 SHA256 与锁定基线不匹配。"""


def frozen_sha256():
    payload = json.dumps(CASES, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def verify_frozen_cases():
    actual = frozen_sha256()
    if actual != FROZEN_SHA256:
        raise FrozenSetError(
            f"FROZEN_SET_MISMATCH: 冻结集 SHA256 校验失败; expected={FROZEN_SHA256}; actual={actual}"
        )
    return actual


def load_vendors(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    vendors = data.get("vendors") if isinstance(data, dict) else data
    if not isinstance(vendors, list) or not all(isinstance(v, dict) for v in vendors):
        raise ValueError('配置须为厂商数组或{"vendors":[...]}')
    return vendors
