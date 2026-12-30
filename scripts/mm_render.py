"""矩阵 Markdown 渲染与厂商配置列表。"""
import os

import mm_cases
from mm_cases import STATUSES, FrozenSetError
from mm_runner import _vendor_status


def _cell(cell):
    if cell["status"] == "NOT_TESTED":
        return "NOT_TESTED"
    mark = "✅" if cell["status"] == "PASS" else "❌"
    return (f"{mark} {cell['status']} 漂移{len(cell['drift'])} {cell['seconds']}s"
            f" 尝试{cell['attempts']}" + (f" {cell['error']}" if cell["error"] else ""))


def render_markdown(rows):
    digest = mm_cases.verify_frozen_cases()
    for row in rows:
        if row.get("frozen_sha256") != digest:
            raise FrozenSetError(
                f"FROZEN_SET_MISMATCH: 结果 SHA256 校验失败; expected={digest}; actual={row.get('frozen_sha256')}"
            )
    lines = [
        "# OptoLint 多模型兼容矩阵", "",
        f"冻结集 SHA256: `{digest}`（校验通过）", "",
        "| 厂商 | 模型 | 模式 | 状态 | " + " | ".join(c["id"] for c in mm_cases.CASES) + " | 通过 | 原因 |",
        "|---|---|---|---|" + "---|" * (len(mm_cases.CASES) + 2),
    ]
    counts = dict.fromkeys(STATUSES, 0)
    for row in rows:
        status = _vendor_status(row["cells"])
        counts[status] += 1
        cells = [row["cells"][c["id"]] for c in mm_cases.CASES]
        passed = sum(c["status"] == "PASS" for c in cells)
        lines.append(
            f"| {row['name']} | {row['model']} | {row['mode']} | {status} | "
            + " | ".join(_cell(c) for c in cells)
            + f" | {passed}/{len(mm_cases.CASES)} | {row['reason']} |"
        )
    if not rows:
        lines.append("| （未配置厂商） | — | not-tested | NOT_TESTED | "
                     + "NOT_TESTED | " * len(mm_cases.CASES) + "0/3 | missing_config: 未配置厂商 |")
    live = sum(row["mode"] == "live" for row in rows)
    lines += [
        "", f"实测厂商 {live}/{len(rows)}; " + "; ".join(f"{s}={counts[s]}" for s in STATUSES),
        f"申报数 = {counts['PASS']}（实测 PASS 家数；同 3 题全部通过才 PASS；429_SKIP 与 NOT_TESTED 不计入）",
    ]
    return "\n".join(lines) + "\n"


def list_vendors(vendors):
    # 只列配置：key 只报环境变量名与有无，永不打印值。
    lines = [f"已配置厂商 {len(vendors)} 家(仅列配置,未发任何请求):"]
    for vendor in vendors:
        key_env = vendor.get("key_env")
        has_key = isinstance(key_env, str) and bool(os.environ.get(key_env, "").strip())
        lines.append(
            f"- {vendor.get('name', '?')} | model={vendor.get('model', '?')}"
            f" | base_url={vendor.get('base_url', '?')} | key_env={key_env or '?'}"
            f"({'已设置' if has_key else '未设置'})"
        )
    return "\n".join(lines) + "\n"
