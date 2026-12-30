"""多模型矩阵测试（拆分文件，共享 mm_fixtures）。"""
from mm_fixtures import *  # noqa: F401,F403
from mm_fixtures import fake_key, no_real_requests, retry_clock  # noqa: F401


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
