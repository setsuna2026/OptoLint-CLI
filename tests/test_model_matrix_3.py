"""多模型矩阵测试（拆分文件，共享 mm_fixtures）。"""
from mm_fixtures import *  # noqa: F401,F403
from mm_fixtures import fake_key, no_real_requests, retry_clock  # noqa: F401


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
