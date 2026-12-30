"""inspect-schema子命令的JSON、退出码、确定性与单文件/目录入口测试。"""
import json
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile
import pytest
ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "cli/optolint.py"


def run(path):
    return subprocess.run([sys.executable, str(CLI), "inspect-schema", str(path)],
                          capture_output=True, text=True, timeout=30)


@pytest.mark.parametrize("path", ["samples/bad", "samples/synth_tia", "samples/synth_tia/sch/tia/page1.esch2"])
def test_sample_cli_is_structured_and_deterministic(path):
    first, second = run(ROOT / path), run(ROOT / path)
    assert first.returncode == second.returncode == 0
    assert first.stderr == second.stderr == "" and first.stdout == second.stdout
    out = json.loads(first.stdout)
    assert out["ok"] is True and out["stats"]["records"] > 0
    assert out["record_types"]["COMPONENT"] > 0 and out["attribute_keys"]["Designator"] > 0
    assert out["netlist"]["field_keys"] and out["coordinates"]["fields"]


def test_eprj3_file_cli_counts_unknown_and_bad_lines(tmp_path):
    path = tmp_path / "synthetic.eprj3"
    path.write_text('{"type":"FUTURE","id":"u1"}||{"new":42}|\nbroken\n', encoding="utf-8")
    proc = run(path)
    assert proc.returncode == 0 and proc.stderr == ""
    out = json.loads(proc.stdout)
    assert out["unknown_record_count"] == out["unknown_field_count"] == out["stats"]["bad_lines"] == 1
    assert out["unknown_record_types"] == {"FUTURE": 1}


def test_missing_file_error_is_structured(tmp_path):
    proc = run(tmp_path / "missing.eprj3")
    assert proc.returncode == 3 and proc.stderr == ""
    assert json.loads(proc.stdout)["error"]["code"] == "INVALID_INPUT"


def test_zip_without_record_members_is_structured_error(tmp_path):
    path = tmp_path / "empty.eprj3"
    with ZipFile(path, "w") as archive: archive.writestr("params.json", "{}")
    proc = run(path)
    assert proc.returncode == 3 and proc.stderr == ""
    assert json.loads(proc.stdout)["error"]["code"] == "INVALID_INPUT"
