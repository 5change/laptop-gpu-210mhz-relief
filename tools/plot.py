"""Rebuild the README figure from the public 5 s aggregates, without dependencies."""

from pathlib import Path
import csv

ROOT = Path(__file__).resolve().parents[1]


def draw(rows):
    left, step = 120, 28
    x = lambda i: left + step * i
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 630" role="img" aria-labelledby="t d">',
        '<title id="t">210 MHz 时的游戏画面提交与功耗报告</title>',
        '<desc id="d">以第一次低频采样所在秒为零点。频率从2685降至210，报告功耗超过500瓦，游戏提交速率下降。</desc>',
        '<rect width="1100" height="630" fill="#101c2b" rx="18"/>',
        '<g font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif" fill="#edf5ff">',
    ]
    add = parts.append

    def label(px, y, text, size=16, color="#bdd0df", anchor="start"):
        add(
            f'<text x="{px}" y="{y}" fill="{color}" font-size="{size}" text-anchor="{anchor}">{text}</text>'
        )

    label(34, 46, "无畏契约   /   第一次掉帧的 165 秒", 26, "#f1f7fc")
    label(1060, 44, "RTX 4060 Laptop   ·   5 秒分组", 17, "#c6d6e8", "end")
    add(f'<rect x="{x(6)}" y="83" width="{step*19}" height="439" fill="#243043"/>')
    label(x(6) + 12, 106, "连续 19 组核心频率中位数为 210 MHz", 16, "#fcd38c")
    for i in (0, 6, 12, 18, 24, 30):
        add(f'<path d="M{x(i)} 83 V522" stroke="#546880" stroke-dasharray="4 6"/>')
        label(x(i), 549, str(i * 5 - 30), 15, "#cfdfed", "middle")
    label(1055, 549, "秒", 15, "#cfdfed", "end")
    for j, (field, name, unit, top, color) in enumerate(
        [
            ("clock_mhz", "核心频率", "MHz", 3000, "#58dbc3"),
            ("presents", "提交速率", "次 / 秒", 250, "#81bfff"),
            ("reported_w", "报告功耗", "W", 550, "#ffb56b"),
        ]
    ):
        y = 230 + j * 146
        label(22, y - 60, name, 18, color)
        label(22, y - 36, unit)
        add(f'<path d="M{left} {y} H{x(len(rows))}" stroke="#47586c"/>')
        for i, r in enumerate(rows):
            if r[field] == "":
                continue
            v = float(r[field]) / (5 if field == "presents" else 1)
            h = max(1, 104 * v / top)
            add(
                f'<rect x="{x(i)+2}" y="{y-h:.1f}" width="24" height="{h:.1f}" fill="{color}" rx="2"/>'
            )
            if i in ((1, 12, 30) if j != 2 else (1, 7, 30)):
                label(x(i) + 14, round(y - h) - 8, f"{v:g}", 16, color, "middle")
    label(34, 595, "功耗来自驱动读数，未用独立功率计校准。提交速率按 PresentMon 事件数计算。", 17)
    add("</g></svg>")
    return "\n".join(parts) + "\n"


if __name__ == "__main__":
    with (ROOT / "examples/incident.csv").open(encoding="utf-8") as f:
        (ROOT / "docs/incident.svg").write_text(draw(list(csv.DictReader(f))), encoding="utf-8")
