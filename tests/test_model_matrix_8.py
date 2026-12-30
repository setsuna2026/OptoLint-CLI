"""多模型矩阵测试（拆分文件，共享 mm_fixtures）。"""
from mm_fixtures import *  # noqa: F401,F403
from mm_fixtures import fake_key, no_real_requests, retry_clock  # noqa: F401


def test_list_vendors_no_call_no_key_leak(tmp_path, monkeypatch, capsys, fake_key):
    cfg = tmp_path / "vendors.json"
    cfg.write_text(json.dumps({"vendors": [VENDOR]}), encoding="utf-8")
    transport = Mock()
    monkeypatch.setattr(mm_runner, "http_transport", transport)
    assert mm.main(["--config", str(cfg), "--list-vendors"]) == 0
    out = capsys.readouterr().out
    assert "示例厂商" in out and "m1" in out and "MM_TEST_KEY(已设置)" in out and fake_key not in out
    transport.assert_not_called()
    monkeypatch.delenv("MM_TEST_KEY")
    assert "MM_TEST_KEY(未设置)" in mm.list_vendors([VENDOR])
    assert mm.main(["--list-vendors"]) == 0 and "已配置厂商 0 家" in capsys.readouterr().out
    assert mm.main(["--config", str(tmp_path / "missing.json"), "--list-vendors"]) == 2
