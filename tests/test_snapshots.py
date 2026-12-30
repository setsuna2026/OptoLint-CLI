"""WO-J52: good/bad/mutant runner 输出快照，防规则改动悄悄漂移。

快照为 runner 实际输出（samples/expected/*.json），仅剔除每次变化的
generated_at。规则有意变更时须重新生成快照并在提交说明中写明原因。
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lint.runner import run_lint  # noqa: E402
from test_benchmarks import load_project  # noqa: E402


def _check(name):
    report = run_lint(load_project(name))
    report.pop("generated_at", None)
    expected = json.loads(
        (ROOT / "samples" / "expected" / f"{name}.json").read_text(encoding="utf-8"))
    assert report == expected, f"{name} 输出与快照不一致，规则漂移或快照需更新"


def test_good_snapshot():
    _check("good")


def test_bad_snapshot():
    _check("bad")


def test_mutant_snapshot():
    _check("mutant")
