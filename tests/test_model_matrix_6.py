"""多模型矩阵测试（拆分文件，共享 mm_fixtures）。"""
from mm_fixtures import *  # noqa: F401,F403
from mm_fixtures import fake_key, no_real_requests, retry_clock  # noqa: F401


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
    monkeypatch.setattr(mm_cases, "CASES", cases)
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
    monkeypatch.setattr(mm_cases, "FROZEN_SHA256", "0" * 64)
    transport = Mock()
    monkeypatch.setattr(mm_runner, "http_transport", transport)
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
