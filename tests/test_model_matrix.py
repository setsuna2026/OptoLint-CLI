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
    monkeypatch.setattr(mm.urllib.request, "urlopen", blocked)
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

    monkeypatch.setattr(mm.time, "sleep", waits.append)
    monkeypatch.setattr(mm.random, "uniform", jitter)
    return waits, windows


def http_error(code):
    return urllib.error.HTTPError(VENDOR["base_url"], code, "fake-key-for-test-only", {}, None)


@pytest.mark.parametrize("key_value", [None, "", "   "])
def test_no_key_not_tested_no_default_or_inline_key(monkeypatch, key_value):
    if key_value is None:
        monkeypatch.delenv("MM_TEST_KEY", raising=False)
    else:
        monkeypatch.setenv("MM_TEST_KEY", key_value)
    monkeypatch.setenv("OPENAI_API_KEY", "fake-default-key-must-not-be-used")
    transport = Mock()
    rows = mm.run_matrix([dict(VENDOR, api_key="fake-inline-key-must-not-be-used")], transport=transport)
    row = rows[0]
    assert row["status"] == "NOT_TESTED" and row["mode"] == "not-tested"
    assert "no_key" in row["reason"] and "MM_TEST_KEY" in row["reason"]
    assert list(row["cells"]) == list(PERFECT)
    assert all(c["schema_ok"] is None and c["status"] == "NOT_TESTED"
               and c["attempts"] == 0 for c in row["cells"].values())
    transport.assert_not_called()
    md = mm.render_markdown(rows)
    assert "实测厂商 0/1" in md and "申报数 = 0" in md and "NOT_TESTED=1" in md
    assert "fake-default" not in md and "fake-inline" not in md


@pytest.mark.parametrize("field", ["base_url", "model", "key_env"])
@pytest.mark.parametrize("value", [None, "", "   "])
def test_unconfigured_vendor_not_tested(fake_key, field, value):
    transport = Mock()
    rows = mm.run_matrix([dict(VENDOR, **{field: value})], transport=transport)
    assert rows[0]["status"] == "NOT_TESTED"
    assert "missing_config" in rows[0]["reason"] and field in rows[0]["reason"]
    assert len(rows[0]["cells"]) == 3
    transport.assert_not_called()


def test_dry_run_with_key_is_not_tested(fake_key):
    transport = Mock()
    rows = mm.run_matrix([VENDOR], dry_run=True, transport=transport)
    assert rows[0]["mode"] == "dry-run" and rows[0]["status"] == "NOT_TESTED"
    assert "dry_run" in rows[0]["reason"]
    assert "申报数 = 0" in mm.render_markdown(rows)
    transport.assert_not_called()


def test_main_no_config_empty_matrix_exit0(capsys):
    assert mm.main([]) == 0
    out = capsys.readouterr().out
    assert "未配置厂商" in out and all(cid in out for cid in PERFECT)
    assert "NOT_TESTED" in out and "申报数 = 0" in out and BASELINE_SHA256 in out


def test_perfect_vendor_all_pass_key_not_leaked(fake_key):
    transport = Mock(side_effect=lambda v, c, k, t: PERFECT[c["id"]])
    rows = mm.run_matrix([VENDOR], transport=transport)
    row = rows[0]
    md = mm.render_markdown(rows)
    assert transport.call_count == 3
    assert [call.args[2] for call in transport.call_args_list] == [fake_key] * 3
    assert fake_key not in md
    assert row["status"] == "PASS" and row["frozen_sha256"] == BASELINE_SHA256
    assert all(c["schema_ok"] and not c["drift"] and c["seconds"] is not None
               and c["attempts"] == 1 for c in row["cells"].values())
    assert "3/3" in md and md.count("✅") == 3 and "申报数 = 1" in md


def test_drift_and_schema_fail_recorded(fake_key, retry_clock):
    bad = dict(PERFECT, calc_link='{"tool":"calc","section":"link","params":{"tx_power_mw":5,"distance_km":500,"coupling_loss_db":6,"transmission_loss_db_per_km":0.5,"responsivity_a_per_w":0.45,"extra":1}}',
               lint_project="我觉得这个工程没问题")
    rows = mm.run_matrix([VENDOR], transport=lambda v, c, k, t: bad[c["id"]])
    cells = rows[0]["cells"]
    assert cells["calc_link"]["schema_ok"]
    assert set(cells["calc_link"]["drift"]) == {"distance_km", "+extra"}
    assert not cells["lint_project"]["schema_ok"] and cells["lint_project"]["error"] == "no_json_found"
    assert rows[0]["status"] == "FAIL"
    assert "1/3" in mm.render_markdown(rows) and "申报数 = 0" in mm.render_markdown(rows)
    assert retry_clock == ([], [])  # 参数漂移、schema 失败不重试。


@pytest.mark.parametrize("failed_case", list(PERFECT))
def test_two_of_three_is_fail(fake_key, failed_case):
    responses = dict(PERFECT, **{failed_case: "invalid"})
    rows = mm.run_matrix([VENDOR], transport=lambda v, c, k, t: responses[c["id"]])
    assert rows[0]["status"] == "FAIL"
    assert "2/3" in mm.render_markdown(rows) and "申报数 = 0" in mm.render_markdown(rows)


@pytest.mark.parametrize("case_index", [0, 1])
def test_wrong_calc_section_cannot_pass(case_index):
    case = mm.CASES[case_index]
    data = json.loads(PERFECT[case["id"]])
    data["section"] = "wrong"
    cell = mm.evaluate(case, json.dumps(data))
    assert not cell["schema_ok"] and cell["error"] == "wrong_section"


def test_429_retries_with_exponential_jitter_then_success(fake_key, retry_clock):
    seen = []

    def fake(vendor, case, key, timeout):
        seen.append(case["id"])
        if len(seen) <= 2:
            raise http_error(429)
        return PERFECT[case["id"]]

    rows = mm.run_matrix([VENDOR], transport=fake, max_retries=2, backoff_base=1, backoff_cap=8)
    assert rows[0]["status"] == "PASS"
    assert seen == ["calc_tia"] * 3 + ["calc_link", "lint_project"]
    assert rows[0]["cells"]["calc_tia"]["attempts"] == 3
    assert rows[0]["cells"]["calc_tia"]["error"] is None
    waits, windows = retry_clock
    assert windows == [(0.5, 1), (1, 2)]
    assert waits == [0.75, 1.5]  # 确认使用 jitter 返回值，未固定等待窗口上界。
    assert "申报数 = 1" in mm.render_markdown(rows)


def test_429_exhausted_skip_with_capped_backoff(fake_key, retry_clock):
    transport = Mock(side_effect=lambda *args: (_ for _ in ()).throw(http_error(429)))
    rows = mm.run_matrix([VENDOR], transport=transport, max_retries=4, backoff_base=1, backoff_cap=2)
    assert rows[0]["status"] == "429_SKIP" and transport.call_count == 15
    assert all(c["status"] == "429_SKIP" and not c["schema_ok"]
               and c["error"] == "HTTP_429" and c["attempts"] == 5
               for c in rows[0]["cells"].values())
    waits, windows = retry_clock
    assert windows == [(0.5, 1), (1, 2), (1, 2), (1, 2)] * 3
    assert len(waits) == 12 and all(0 < delay <= 2 for delay in waits)
    md = mm.render_markdown(rows)
    assert "429_SKIP=1" in md and "申报数 = 0" in md and fake_key not in md


@pytest.mark.parametrize("error", [TimeoutError("slow"), urllib.error.URLError(TimeoutError("slow")),
                                        urllib.error.URLError("timed out")])
def test_timeout_retries_then_success(fake_key, retry_clock, error):
    counts = Counter()

    def fake(vendor, case, key, timeout):
        assert timeout == 0.25
        counts[case["id"]] += 1
        if counts[case["id"]] == 1:
            raise error
        return PERFECT[case["id"]]

    rows = mm.run_matrix([VENDOR], transport=fake, timeout=0.25, max_retries=1)
    assert rows[0]["status"] == "PASS" and counts == {cid: 2 for cid in PERFECT}
    assert retry_clock == ([0.75] * 3, [(0.5, 1)] * 3)


@pytest.mark.parametrize("error", [TimeoutError("slow"), urllib.error.URLError(TimeoutError("slow")),
                                        urllib.error.URLError("timed out")])
def test_timeout_exhausted_is_fail(fake_key, retry_clock, error):
    transport = Mock(side_effect=error)
    rows = mm.run_matrix([VENDOR], transport=transport, max_retries=2)
    assert transport.call_count == 9 and rows[0]["status"] == "FAIL"
    assert all(c["status"] == "FAIL" and c["error"] == "TimeoutError" and c["attempts"] == 3
               for c in rows[0]["cells"].values())
    assert retry_clock[0] == [0.75, 1.5] * 3
    assert "申报数 = 0" in mm.render_markdown(rows)


@pytest.mark.parametrize("error", [http_error(401), http_error(500), urllib.error.URLError("dns"),
                                        RuntimeError("fake-key-for-test-only")])
def test_other_errors_fail_without_retry_or_secret_leak(fake_key, retry_clock, error):
    transport = Mock(side_effect=error)
    rows = mm.run_matrix([VENDOR], transport=transport)
    assert rows[0]["status"] == "FAIL" and transport.call_count == 3
    assert retry_clock == ([], [])
    assert fake_key not in mm.render_markdown(rows)


def test_zero_retries_means_single_attempt(fake_key, retry_clock):
    transport = Mock(side_effect=http_error(429))
    rows = mm.run_matrix([VENDOR], transport=transport, max_retries=0)
    assert rows[0]["status"] == "429_SKIP" and transport.call_count == 3
    assert retry_clock == ([], [])


@pytest.mark.parametrize("last_error, expected", [(http_error(429), "429_SKIP"), (TimeoutError(), "FAIL")])
def test_mixed_retry_errors_use_final_error(fake_key, retry_clock, last_error, expected):
    def fake(vendor, case, key, timeout):
        if case["id"] == "calc_tia":
            raise next(errors)
        return PERFECT[case["id"]]

    errors = iter([http_error(429), TimeoutError(), last_error])
    rows = mm.run_matrix([VENDOR], transport=fake, max_retries=2)
    assert rows[0]["status"] == expected
    assert rows[0]["cells"]["calc_tia"]["attempts"] == 3
    assert "申报数 = 0" in mm.render_markdown(rows)


def test_actual_failure_takes_priority_over_429_skip(fake_key, retry_clock):
    def fake(vendor, case, key, timeout):
        if case["id"] == "calc_tia":
            raise http_error(429)
        return "invalid" if case["id"] == "calc_link" else PERFECT[case["id"]]

    rows = mm.run_matrix([VENDOR], transport=fake, max_retries=1)
    assert rows[0]["status"] == "FAIL"
    assert rows[0]["cells"]["calc_tia"]["status"] == "429_SKIP"
    assert "申报数 = 0" in mm.render_markdown(rows)


def test_summary_four_statuses_declared_count_equals_pass_count(fake_key, monkeypatch, retry_clock):
    names = ["mock-pass-a", "mock-fail", "mock-skip", "mock-no-key", "mock-pass-b"]
    vendors = [dict(VENDOR, name=name) for name in names]
    vendors[3]["key_env"] = "MM_MISSING_TEST_KEY"
    monkeypatch.delenv("MM_MISSING_TEST_KEY", raising=False)
    seen = []

    def fake(vendor, case, key, timeout):
        seen.append((vendor["name"], case["id"]))
        if vendor["name"] == "mock-skip" and case["id"] == "calc_tia":
            raise http_error(429)
        if vendor["name"] == "mock-fail" and case["id"] == "lint_project":
            return "invalid"
        return PERFECT[case["id"]]

    rows = mm.run_matrix(vendors, transport=fake, max_retries=1)
    assert [r["status"] for r in rows] == ["PASS", "FAIL", "429_SKIP", "NOT_TESTED", "PASS"]
    for row in rows:
        assert list(row["cells"]) == list(PERFECT)
        actual_cases = {cid for name, cid in seen if name == row["name"]}
        assert actual_cases == (set() if row["status"] == "NOT_TESTED" else set(PERFECT))
    md = mm.render_markdown(rows)
    assert "PASS=2; FAIL=1; 429_SKIP=1; NOT_TESTED=1" in md
    assert "实测厂商 4/5" in md and "申报数 = 2" in md
    for row in rows:
        assert f"| {row['mode']} | {row['status']} |" in md
    # 汇总重算题目结果，不信任外部误写的行级 PASS 标记。
    rows[1]["status"] = "PASS"
    assert "申报数 = 2" in mm.render_markdown(rows)


def test_frozen_sha256_matches_locked_original_three_cases():
    assert [c["id"] for c in mm.CASES] == list(PERFECT)
    payload = json.dumps(mm.CASES, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    assert hashlib.sha256(payload.encode("utf-8")).hexdigest() == BASELINE_SHA256
    assert mm.FROZEN_SHA256 == BASELINE_SHA256 and mm.verify_frozen_cases() == BASELINE_SHA256
    assert BASELINE_SHA256 in mm.render_markdown([])


def test_frozen_digest_ignores_dict_insertion_order(monkeypatch):
    reordered = [dict(reversed(list(case.items()))) for case in mm.CASES]
    monkeypatch.setattr(mm, "CASES", reordered)
    assert mm.verify_frozen_cases() == BASELINE_SHA256


@pytest.mark.parametrize("change", ["prompt", "expect", "required", "in_params", "id", "order", "remove"])
def test_tampered_frozen_cases_block_all_requests(fake_key, monkeypatch, change):
    cases = copy.deepcopy(mm.CASES)
    if change == "prompt":
        cases[0]["prompt"] += "tampered"
    elif change == "expect":
        cases[0]["expect"]["rf_ohm"] = 1
    elif change == "required":
        cases[0]["required"].remove("section")
    elif change == "in_params":
        cases[0]["in_params"] = False
    elif change == "id":
        cases[0]["id"] = "another_case"
    elif change == "order":
        cases.reverse()
    else:
        cases.pop()
    monkeypatch.setattr(mm, "CASES", cases)
    transport = Mock()
    with pytest.raises(mm.FrozenSetError, match="FROZEN_SET_MISMATCH.*SHA256"):
        mm.run_matrix([VENDOR], transport=transport)
    transport.assert_not_called()
    with pytest.raises(mm.FrozenSetError):
        mm.run_matrix([], dry_run=True, transport=transport)
    with pytest.raises(mm.FrozenSetError):
        mm.render_markdown([])


def test_expected_sha_mismatch_main_exits_before_call_or_output(fake_key, monkeypatch, tmp_path, capsys):
    cfg, out = tmp_path / "vendors.json", tmp_path / "matrix.md"
    cfg.write_text(json.dumps([VENDOR]), encoding="utf-8")
    monkeypatch.setattr(mm, "FROZEN_SHA256", "0" * 64)
    transport = Mock()
    monkeypatch.setattr(mm, "http_transport", transport)
    assert mm.main(["--config", str(cfg), "--out", str(out)]) == 2
    transport.assert_not_called()
    captured = capsys.readouterr()
    assert not captured.out and not out.exists()
    assert "FROZEN_SET_MISMATCH" in captured.err and "校验失败" in captured.err
    assert "expected=" + "0" * 64 in captured.err and "actual=" + BASELINE_SHA256 in captured.err


def test_result_digest_mismatch_cannot_render_frozen_summary(monkeypatch):
    monkeypatch.delenv("MM_TEST_KEY", raising=False)
    rows = mm.run_matrix([VENDOR])
    rows[0]["frozen_sha256"] = "0" * 64
    with pytest.raises(mm.FrozenSetError, match="结果 SHA256 校验失败"):
        mm.render_markdown(rows)


@pytest.mark.parametrize("options", [
    {"max_retries": -1}, {"max_retries": 1.5}, {"max_retries": True},
    {"backoff_base": 0}, {"backoff_cap": -1}, {"backoff_cap": float("inf")},
    {"timeout": 0}, {"timeout": float("nan")},
])
def test_invalid_retry_options_rejected_before_request(fake_key, options):
    transport = Mock()
    with pytest.raises(ValueError):
        mm.run_matrix([VENDOR], transport=transport, **options)
    transport.assert_not_called()


def test_cli_retry_options_forwarded(fake_key, monkeypatch, retry_clock, tmp_path, capsys):
    cfg = tmp_path / "vendors.json"
    cfg.write_text(json.dumps([VENDOR]), encoding="utf-8")
    transport = Mock(side_effect=http_error(429))
    monkeypatch.setattr(mm, "http_transport", transport)
    assert mm.main(["--config", str(cfg), "--max-retries", "1", "--timeout", "0.25",
                    "--backoff-base", "8", "--backoff-cap", "2"]) == 0
    assert transport.call_count == 6 and all(c.args[3] == 0.25 for c in transport.call_args_list)
    assert retry_clock == ([1.5] * 3, [(1, 2)] * 3)
    out = capsys.readouterr().out
    assert "429_SKIP=1" in out and "申报数 = 0" in out
    assert mm.main(["--max-retries", "-1"]) == 2
    assert "max_retries" in capsys.readouterr().err


def test_load_vendors_both_formats_and_main_out(tmp_path, monkeypatch):
    monkeypatch.delenv("MM_TEST_KEY", raising=False)
    cfg, out = tmp_path / "vendors.json", tmp_path / "matrix.md"
    cfg.write_text(json.dumps({"vendors": [VENDOR]}), encoding="utf-8")
    assert mm.load_vendors(cfg) == [VENDOR]
    cfg.write_text(json.dumps([VENDOR]), encoding="utf-8")
    assert mm.load_vendors(cfg) == [VENDOR]
    assert mm.main(["--config", str(cfg), "--out", str(out)]) == 0
    output = out.read_text(encoding="utf-8")
    assert "示例厂商" in output and "NOT_TESTED=1" in output and BASELINE_SHA256 in output
    assert mm.main(["--config", str(tmp_path / "missing.json")]) == 2


@pytest.mark.parametrize("data", [{}, {"vendors": None}, {"vendors": ["bad"]}, "bad"])
def test_invalid_vendor_config_is_clear_error(tmp_path, capsys, data):
    cfg = tmp_path / "vendors.json"
    cfg.write_text(json.dumps(data), encoding="utf-8")
    assert mm.main(["--config", str(cfg)]) == 2
    assert "配置错误" in capsys.readouterr().err


def test_list_vendors_no_call_no_key_leak(tmp_path, monkeypatch, capsys, fake_key):
    cfg = tmp_path / "vendors.json"
    cfg.write_text(json.dumps({"vendors": [VENDOR]}), encoding="utf-8")
    transport = Mock()
    monkeypatch.setattr(mm, "http_transport", transport)
    assert mm.main(["--config", str(cfg), "--list-vendors"]) == 0
    out = capsys.readouterr().out
    assert "示例厂商" in out and "m1" in out and "MM_TEST_KEY(已设置)" in out and fake_key not in out
    transport.assert_not_called()
    monkeypatch.delenv("MM_TEST_KEY")
    assert "MM_TEST_KEY(未设置)" in mm.list_vendors([VENDOR])
    assert mm.main(["--list-vendors"]) == 0 and "已配置厂商 0 家" in capsys.readouterr().out
    assert mm.main(["--config", str(tmp_path / "missing.json"), "--list-vendors"]) == 2
