"""scripts/model_matrix.py 测试:假transport注入,不发真实请求、不含真实key。"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import model_matrix as mm  # noqa: E402
VENDOR = {"name": "示例厂商", "base_url": "https://example.invalid/v1", "model": "m1", "key_env": "MM_TEST_KEY"}
PERFECT = {"calc_tia": '{"tool":"calc","section":"tia","params":{"cin_f":2e-11,"gbw_hz":10000000,"rf_ohm":100000}}',
           "calc_link": '{"tool":"calc","section":"link","params":{"tx_power_mw":5,"distance_km":0.5,"coupling_loss_db":6,"transmission_loss_db_per_km":0.5,"responsivity_a_per_w":0.45}}',
           "lint_project": '{"tool":"lint","path":"samples/bad","expect_status":"fail"}'}
def test_no_key_dry_run_empty_matrix(monkeypatch):
    monkeypatch.delenv("MM_TEST_KEY", raising=False)
    rows = mm.run_matrix([VENDOR], transport=lambda *a: (_ for _ in ()).throw(AssertionError("dry-run不应发请求")))
    assert rows[0]["mode"] == "dry-run" and all(c["schema_ok"] is None for c in rows[0]["cells"].values())
    md = mm.render_markdown(rows); assert "dry-run" in md and "实测厂商 0/1" in md
def test_main_no_config_empty_matrix_exit0(capsys):
    assert mm.main([]) == 0; out = capsys.readouterr().out
    assert "未配置厂商" in out and "calc_tia" in out and "lint_project" in out
def test_perfect_vendor_all_pass_key_not_leaked(monkeypatch):
    monkeypatch.setenv("MM_TEST_KEY", "fake-key-for-test-only"); seen = []
    def fake(vendor, case, key, timeout): seen.append(key); return PERFECT[case["id"]]
    rows = mm.run_matrix([VENDOR], transport=fake); md = mm.render_markdown(rows)
    assert seen == ["fake-key-for-test-only"] * 3 and "fake-key-for-test-only" not in md
    assert all(c["schema_ok"] and not c["drift"] and c["seconds"] is not None for c in rows[0]["cells"].values())
    assert "3/3" in md and md.count("✅") == 3
def test_drift_and_schema_fail_recorded(monkeypatch):
    monkeypatch.setenv("MM_TEST_KEY", "x")
    bad = dict(PERFECT, calc_link='{"tool":"calc","section":"link","params":{"tx_power_mw":5,"distance_km":500,"coupling_loss_db":6,"transmission_loss_db_per_km":0.5,"responsivity_a_per_w":0.45,"extra":1}}',
               lint_project="我觉得这个工程没问题")
    rows = mm.run_matrix([VENDOR], transport=lambda v, c, k, t: bad[c["id"]]); cells = rows[0]["cells"]
    assert cells["calc_link"]["schema_ok"] and set(cells["calc_link"]["drift"]) == {"distance_km", "+extra"}  # 500m未换算km=漂移
    assert not cells["lint_project"]["schema_ok"] and cells["lint_project"]["error"] == "no_json_found"
    assert "1/3" in mm.render_markdown(rows)
def test_call_failure_does_not_crash_matrix(monkeypatch):
    monkeypatch.setenv("MM_TEST_KEY", "x")
    def boom(v, c, k, t): raise TimeoutError("slow")
    rows = mm.run_matrix([VENDOR], transport=boom)
    assert all(c["error"] == "TimeoutError" and not c["schema_ok"] for c in rows[0]["cells"].values())
def test_load_vendors_both_formats_and_main_out(tmp_path, monkeypatch):
    monkeypatch.delenv("MM_TEST_KEY", raising=False)
    cfg = tmp_path / "vendors.json"; out = tmp_path / "matrix.md"
    cfg.write_text(json.dumps({"vendors": [VENDOR]}), encoding="utf-8")
    assert mm.load_vendors(cfg) == [VENDOR]
    cfg.write_text(json.dumps([VENDOR]), encoding="utf-8"); assert mm.load_vendors(cfg) == [VENDOR]
    assert mm.main(["--config", str(cfg), "--out", str(out)]) == 0  # 无key dry-run写空矩阵不报错
    assert "示例厂商" in out.read_text(encoding="utf-8")
    assert mm.main(["--config", str(tmp_path / "missing.json")]) == 2
def test_list_vendors_no_call_no_key_leak(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("MM_TEST_KEY", "fake-key-for-test-only")
    cfg = tmp_path / "vendors.json"; cfg.write_text(json.dumps({"vendors": [VENDOR]}), encoding="utf-8")
    monkeypatch.setattr(mm, "http_transport", lambda *a: (_ for _ in ()).throw(AssertionError("list不应发请求")))
    assert mm.main(["--config", str(cfg), "--list-vendors"]) == 0; out = capsys.readouterr().out
    assert "示例厂商" in out and "m1" in out and "MM_TEST_KEY(已设置)" in out and "fake-key-for-test-only" not in out
    monkeypatch.delenv("MM_TEST_KEY"); assert "MM_TEST_KEY(未设置)" in mm.list_vendors([VENDOR])
    assert mm.main(["--list-vendors"]) == 0 and "已配置厂商 0 家" in capsys.readouterr().out
    assert mm.main(["--config", str(tmp_path / "missing.json"), "--list-vendors"]) == 2
def test_cases_are_three_signoff_calls():
    assert [c["id"] for c in mm.CASES] == ["calc_tia", "calc_link", "lint_project"]
    assert all(c["prompt"] and c["expect"] for c in mm.CASES)
