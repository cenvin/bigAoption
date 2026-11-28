"""纯标准库 SVG 图表：权益曲线，无第三方依赖。"""
from __future__ import annotations

from datetime import date
from html import escape

PALETTE = ["#2563eb", "#dc2626", "#16a34a", "#d97706", "#7c3aed",
           "#0891b2", "#db2777", "#65a30d"]


def equity_svg(series: dict[str, list[tuple[date, float]]], width: int = 900,
               height: int = 420, title: str = "权益曲线",
               max_lines: int = 8) -> str:
    """把多条权益曲线画成 SVG 字符串。空数据返回占位图。"""
    usable = [(name, pts) for name, pts in series.items() if pts]
    usable.sort(key=lambda x: abs(x[1][-1][1]), reverse=True)
    usable = usable[:max_lines]
    left, right, top, bottom = 70, 20, 56, 46
    plot_w, plot_h = width - left - right, height - top - bottom

    if not usable:
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
                f'height="{height}"><rect width="100%" height="100%" fill="white"/>'
                f'<text x="20" y="30" font-size="14">{escape(title)}：无数据</text></svg>')

    all_dates = [d for _, pts in usable for d, _ in pts]
    all_vals = [v for _, pts in usable for _, v in pts]
    x0, x1 = min(all_dates).toordinal(), max(all_dates).toordinal()
    y0, y1 = min(all_vals), max(all_vals)
    pad = max((y1 - y0) * 0.08, abs(y1) * 0.02, 1.0)
    y0, y1 = y0 - pad, y1 + pad
    xspan = max(x1 - x0, 1)
    yspan = max(y1 - y0, 1.0)

    def sx(d: date) -> float:
        return left + (d.toordinal() - x0) / xspan * plot_w

    def sy(v: float) -> float:
        return top + (y1 - v) / yspan * plot_h

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" font-family="sans-serif">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{left}" y="24" font-size="16" font-weight="bold">'
        f'{escape(title)}</text>',
    ]
    # 网格与 y 轴刻度
    for i in range(6):
        v = y0 + yspan * i / 5
        y = sy(v)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" '
                     f'y2="{y:.1f}" stroke="#e5e7eb" stroke-width="1"/>')
        parts.append(f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" '
                     f'font-size="11" fill="#6b7280">{v:,.0f}</text>')
    # x 轴日期
    d0, d1 = date.fromordinal(x0), date.fromordinal(x1)
    parts.append(f'<text x="{left}" y="{height - 16}" font-size="11" fill="#6b7280">'
                 f'{d0.isoformat()}</text>')
    parts.append(f'<text x="{left + plot_w}" y="{height - 16}" text-anchor="end" '
                 f'font-size="11" fill="#6b7280">{d1.isoformat()}</text>')
    # 零线
    if y0 < 0 < y1:
        parts.append(f'<line x1="{left}" y1="{sy(0):.1f}" x2="{left + plot_w}" '
                     f'y2="{sy(0):.1f}" stroke="#9ca3af" stroke-dasharray="4 3"/>')
    # 曲线与图例
    for i, (name, pts) in enumerate(usable):
        color = PALETTE[i % len(PALETTE)]
        coord = " ".join(f"{sx(d):.1f},{sy(v):.1f}" for d, v in pts)
        parts.append(f'<polyline fill="none" stroke="{color}" stroke-width="1.8" '
                     f'points="{coord}"/>')
        lx = left + 10 + (i % 2) * 430
        ly = top + 12 + (i // 2) * 16
        parts.append(f'<rect x="{lx - 4}" y="{ly - 9}" width="10" height="10" '
                     f'fill="{color}"/>')
        parts.append(f'<text x="{lx + 10}" y="{ly}" font-size="11">{escape(name)}</text>')
    parts.append("</svg>")
    return "\n".join(parts)
