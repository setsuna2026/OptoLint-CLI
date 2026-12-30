"""多模型矩阵测试（拆分文件，共享 mm_fixtures）。"""
from mm_fixtures import *  # noqa: F401,F403
from mm_fixtures import fake_key, no_real_requests, retry_clock  # noqa: F401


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
    monkeypatch.setattr(mm_runner, "http_transport", transport)
    assert mm.main(["--config", str(cfg), "--max-retries", "1", "--timeout", "0.25",
                    "--backoff-base", "8", "--backoff-cap", "2"]) == 0
    assert transport.call_count == 12 and all(c.args[3] == 0.25 for c in transport.call_args_list)
    assert retry_clock == ([1.5] * 6, [(1, 2)] * 6)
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
