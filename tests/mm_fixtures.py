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
}
BASELINE_SHA256 = "43a25ce046b325e03a2448c3170124fdf736796a39a011a1005b28a7c09f0c0e"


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

