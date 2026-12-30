"""多模型矩阵测试（拆分文件，共享 mm_fixtures）。"""
from mm_fixtures import *  # noqa: F401,F403
from mm_fixtures import fake_key, no_real_requests, retry_clock  # noqa: F401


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
    monkeypatch.setattr(mm_cases, "CASES", reordered)
    assert mm.verify_frozen_cases() == BASELINE_SHA256
