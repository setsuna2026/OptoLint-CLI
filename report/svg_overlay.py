"""WO-J16R-a: 生成 SVG 故障高亮图（纯字符串，无第三方库）。
输入元件坐标（loader 格式 {refdes,x,y} 或 x_mm/y_mm，mm）与告警清单
（report.json warnings）。输出板框+元件点+告警红圈/位号；无坐标告警
列入图例，保证全部告警位号出现。PCB y 向上，SVG 内翻转。"""
from xml.sax.saxutils import escape
COLORS = {"error": "#d00", "warning": "#e80", "info": "#08c"}

def _xy(item):
    """取坐标 (x,y) mm；缺失或非数值返回 None。"""
    pos = item.get("position") or item
    x, y = pos.get("x_mm", pos.get("x")), pos.get("y_mm", pos.get("y"))
    ok = all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (x, y))
    return (float(x), float(y)) if ok else None


def render_svg(components, warnings, board=None, title="OptoLint 故障高亮图"):
    """components/warnings 为 list[dict]；board 可选 {width_mm,height_mm}。返回 SVG 字符串。"""
    comps = [(str(c.get("refdes") or "?"), _xy(c)) for c in components or []]
    placed = {r: p for r, p in comps if p}
    pts = [p for _, p in comps if p]
    if board and board.get("width_mm") and board.get("height_mm"):
        x0, y0, x1, y1 = 0.0, 0.0, float(board["width_mm"]), float(board["height_mm"])
    elif pts:
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        x0, x1, y0, y1 = min(xs) - 5, max(xs) + 5, min(ys) - 5, max(ys) + 5
    else:
        x0, y0, x1, y1 = 0.0, 0.0, 100.0, 80.0
    w, h = max(x1 - x0, 1.0), max(y1 - y0, 1.0)
    sx = lambda x: (x - x0) / w * 800
    sy = lambda y: (y1 - y) / h * 600
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 660" '
           f'font-family="sans-serif"><title>{escape(str(title))}</title>',
           f'<rect x="0" y="0" width="800" height="600" fill="#123" stroke="#6a6"/>']
    for ref, p in comps:
        if p:
            out.append(f'<circle cx="{sx(p[0]):.1f}" cy="{sy(p[1]):.1f}" r="4" fill="#ccc"/>'
                       f'<text x="{sx(p[0]) + 6:.1f}" y="{sy(p[1]) + 4:.1f}" '
                       f'font-size="12" fill="#eee">{escape(ref)}</text>')
    legend = []
    for warn in warnings or []:
        ref = str(warn.get("refdes") or "?")
        p = _xy(warn) or placed.get(ref)
        color = COLORS.get(warn.get("level"), COLORS["warning"])
        label = f'{ref} {warn.get("code") or ""}'.strip()
        if p:
            out.append(f'<circle cx="{sx(p[0]):.1f}" cy="{sy(p[1]):.1f}" r="14" fill="none" '
                       f'stroke="{color}" stroke-width="3">'
                       f'<title>{escape(str(warn.get("message") or label))}</title></circle>'
                       f'<text x="{sx(p[0]) + 16:.1f}" y="{sy(p[1]) - 10:.1f}" font-size="14" '
                       f'font-weight="bold" fill="{color}">{escape(label)}</text>')
        else:
            legend.append(f'{label}: {warn.get("message") or ""}')
    for i, line in enumerate(legend):
        out.append(f'<text x="8" y="{622 + i * 16}" font-size="13" '
                   f'fill="#d00">{escape(line)}</text>')
    out.append("</svg>")
    return "\n".join(out)
