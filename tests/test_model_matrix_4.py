"""多模型矩阵测试（拆分文件，共享 mm_fixtures）。"""
from mm_fixtures import *  # noqa: F401,F403
from mm_fixtures import fake_key, no_real_requests, retry_clock  # noqa: F401


@pytest.mark.parametrize("error", [TimeoutError("slow"), urllib.error.URLError(TimeoutError("slow")),
                                        urllib.error.URLError("timed out")])
def test_timeout_exhausted_is_fail(fake_key, retry_clock, error):
    transport = Mock(side_effect=error)
    rows = mm.run_matrix([VENDOR], transport=transport, max_retries=2)
    assert transport.call_count == 18 and rows[0]["status"] == "FAIL"
    assert all(c["status"] == "FAIL" and c["error"] == "TimeoutError" and c["attempts"] == 3
               for c in rows[0]["cells"].values())
    assert retry_clock[0] == [0.75, 1.5] * 6
    assert "申报数 = 0" in mm.render_markdown(rows)

@pytest.mark.parametrize("error", [http_error(401), http_error(500), urllib.error.URLError("dns"),
                                        RuntimeError("fake-key-for-test-only")])
def test_other_errors_fail_without_retry_or_secret_leak(fake_key, retry_clock, error):
    transport = Mock(side_effect=error)
    rows = mm.run_matrix([VENDOR], transport=transport)
    assert rows[0]["status"] == "FAIL" and transport.call_count == 6
    assert retry_clock == ([], [])
    assert fake_key not in mm.render_markdown(rows)

def test_zero_retries_means_single_attempt(fake_key, retry_clock):
    transport = Mock(side_effect=http_error(429))
    rows = mm.run_matrix([VENDOR], transport=transport, max_retries=0)
    assert rows[0]["status"] == "429_SKIP" and transport.call_count == 6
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
