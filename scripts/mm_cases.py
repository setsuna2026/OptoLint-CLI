"""冻结三题定义、SHA256 校验与厂商配置加载。"""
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
]
# 基线为上述原始三题的完整定义（含 prompt、期望值、顺序及 schema 字段）。
# UTF-8 JSON：ensure_ascii=False, sort_keys=True, separators=(",", ":")。
# 不可在运行时用当前题目生成期望值，否则无法发现冻结集被篡改。
FROZEN_SHA256 = "43a25ce046b325e03a2448c3170124fdf736796a39a011a1005b28a7c09f0c0e"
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
