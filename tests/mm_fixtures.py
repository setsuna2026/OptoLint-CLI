"""仅使用假 key 和 mock；禁止所有真实 urlopen 请求。"""
import copy
import hashlib
import json
import sys
import urllib.error
from collections import Counter
from pathlib import Path
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import mm_cases  # noqa: E402
import mm_request  # noqa: E402
import mm_runner  # noqa: E402
import model_matrix as mm  # noqa: E402

VENDOR = {"name": "示例厂商", "base_url": "https://example.invalid/v1", "model": "m1", "key_env": "MM_TEST_KEY"}
PERFECT = {
    "calc_tia": '{"tool":"calc","section":"tia","params":{"cin_f":2e-11,"gbw_hz":10000000,"rf_ohm":100000}}',
    "calc_link": '{"tool":"calc","section":"link","params":{"tx_power_mw":5,"distance_km":0.5,"coupling_loss_db":6,"transmission_loss_db_per_km":0.5,"responsivity_a_per_w":0.45}}',
    "lint_project": '{"tool":"lint","path":"samples/bad","expect_status":"fail"}',
    "calc_noise": '{"tool":"calc","section":"noise","params":{"rf_ohm":1000000,"bandwidth_hz":100,"i_signal_a":1e-08,"i_dark_a":1e-09}}',
    "calc_led": '{"tool":"calc","section":"led","params":{"supply_v":5,"led_count":2,"vf_v":1.8,"target_current_a":0.02,"resistor_rating_w":0.25}}',
    "lint_patch_optocoupler": '{"tool":"lint","path":"samples/case_optocoupler","expect_status":"fail","patch":true}',
}
BASELINE_SHA256 = "f04972e53921da0f15990f2b6a0c7adf52805a71a6fd305ab46018c2ae8b1e27"


@pytest.fixture(autouse=True)
def no_real_requests(monkeypatch):
    blocked = Mock(side_effect=AssertionError("测试不应发真实请求"))
    monkeypatch.setattr(mm_request.urllib.request, "urlopen", blocked)
    yield
    blocked.assert_not_called()


@pytest.fixture
def fake_key(monkeypatch):
    monkeypatch.setenv("MM_TEST_KEY", "fake-key-for-test-only")
    return "fake-key-for-test-only"


@pytest.fixture
def retry_clock(monkeypatch):
    waits, windows = [], []

    def jitter(low, high):
        windows.append((low, high))
        return (low + high) / 2

    monkeypatch.setattr(mm_request.time, "sleep", waits.append)
    monkeypatch.setattr(mm_request.random, "uniform", jitter)
    return waits, windows


def http_error(code):
    return urllib.error.HTTPError(VENDOR["base_url"], code, "fake-key-for-test-only", {}, None)

