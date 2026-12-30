"""多模型矩阵测试（拆分文件，共享 mm_fixtures）。"""
from mm_fixtures import *  # noqa: F401,F403
from mm_fixtures import fake_key, no_real_requests, retry_clock  # noqa: F401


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
