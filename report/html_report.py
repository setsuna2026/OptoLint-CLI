"""告警清单 + SVG 内嵌的单文件 HTML 报告（无外部资源）。

做法对照 docs/参考对照表.md 第 7 节：借 InteractiveHtmlBom 的
「位号 ↔ 图形」对应关系与 eprj3-audit 的缺陷坐标 HTML 思路，
但不抄其代码；SVG 复用本仓 svg_overlay.render_svg，CSS 内联，
不引外部脚本/样式/图片，离线双击即可打开。
"""
from html import escape

try:
    from svg_overlay import COLORS, render_svg
except ImportError:  # 以 report.html_report 方式导入时
    from report.svg_overlay import COLORS, render_svg

CSS = ("body{font-family:sans-serif;margin:24px;color:#222}"
       "table{border-collapse:collapse;width:100%}"
       "th,td{border:1px solid #ccc;padding:6px 8px;text-align:left}"
       "th{background:#eee}.error{color:#d00;font-weight:bold}"
       ".warning{color:#e80;font-weight:bold}.info{color:#08c}"
       "svg{max-width:100%;height:auto;border:1px solid #ccc}")


def _pos(warn):
    """告警坐标文本 (x_mm, y_mm)；无坐标返回 —。"""
    p = warn.get("position") or {}
    x, y = p.get("x_mm", warn.get("x_mm")), p.get("y_mm", warn.get("y_mm"))
    ok = all(isinstance(v, (int, float)) and not isinstance(v, bool)
             for v in (x, y))
    return f"({x:g}, {y:g}) mm" if ok else "—"


def _row(warn):
    level = str(warn.get("level") or "warning")
    if level not in COLORS:
        level = "warning"
    cells = [level, warn.get("code") or "", warn.get("refdes") or "—",
             warn.get("net") or "—", _pos(warn), warn.get("message") or ""]
    tds = "".join(f"<td>{escape(str(c))}</td>" for c in cells)
    return f'<tr class="{level}">{tds}</tr>'


def render_html(components, warnings, board=None, title="OptoLint 签核报告", status=None):
    """components/warnings 为 list[dict]；返回完整单文件 HTML 字符串。"""
    warns = list(warnings or [])
    counts = {k: sum(1 for w in warns if w.get("level") == k) for k in COLORS}
    summary = (f"共 {len(warns)} 条告警：error {counts['error']}、"
               f"warning {counts['warning']}、info {counts['info']}")
    if warns:
        rows = "\n".join(_row(w) for w in warns)
        table = ("<table><thead><tr><th>等级</th><th>代码</th><th>位号</th>"
                 "<th>网络</th><th>坐标</th><th>说明</th></tr></thead>"
                 f"<tbody>\n{rows}\n</tbody></table>")
    else:
        table = "<p>无告警，签核通过。</p>" if status == "pass" else "<p>无告警，但签核未完成（incomplete），不得视为通过。</p>"
    svg = render_svg(components, warns, board=board, title=title)
    return ("<!DOCTYPE html>\n<html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
            f"<title>{escape(str(title))}</title><style>{CSS}</style></head>"
            f"<body><h1>{escape(str(title))}</h1><p>{escape(summary)}</p>"
            f"{svg}\n<h2>告警清单</h2>\n{table}\n</body></html>\n")
