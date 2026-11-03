"""Warehouse hourly email — the indicator picture (PNG, drawn with Pillow).

Email clients do not run charts or show SVG, so the summary is drawn server side and
embedded in the message. Layout is in logical pixels (640 wide) and rendered at 2x so
it stays sharp on retina screens; the email shows it at 640 px.
"""

from __future__ import annotations

import io
import os
from datetime import datetime
from functools import lru_cache
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from services.operational_overview_recommendations import (
    STATUS_LABELS,
    format_hours,
    picker_name,
)

WIDTH = 640
SCALE = 2
PAD = 24

INK = "#141414"
INK_2 = "#4A4740"
INK_3 = "#8A857A"
RULE = "#E4DFD3"
RULE_SOFT = "#EFEBE2"
WHITE = "#FFFFFF"
YELLOW = "#FDD402"
YELLOW_EDGE = "#C9A800"
YELLOW_SOFT = "#FFF8CC"
NEG = "#A8332B"
NEG_SOFT = "#FFF1EE"
POS = "#1F6F4A"
COPPER = "#C98A5A"

GROUP_EDGE = {"unprocessed": INK, "in_process": COPPER, "finished": POS}
GROUP_SURFACE = {"unprocessed": "#F3F1EC", "in_process": "#FBF6D8", "finished": "#E6F0E8"}
GROUP_LABEL = {"unprocessed": "Unprocessed", "in_process": "In process", "finished": "Shipped today"}

_FONT_FILES = {
    "regular": (
        os.environ.get("QCT_REPORT_FONT", ""),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "DejaVuSans.ttf",
    ),
    "bold": (
        os.environ.get("QCT_REPORT_FONT_BOLD", ""),
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "DejaVuSans-Bold.ttf",
    ),
}


@lru_cache(maxsize=64)
def _font(weight: str, size: float) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    pixels = max(int(round(size * SCALE)), 1)
    for path in _FONT_FILES[weight]:
        if not path:
            continue
        try:
            return ImageFont.truetype(path, pixels)
        except OSError:
            continue
    return ImageFont.load_default(size=pixels)


class _Canvas:
    """Thin wrapper so the layout code works in logical pixels."""

    def __init__(self, height: int) -> None:
        self.image = Image.new("RGB", (WIDTH * SCALE, height * SCALE), WHITE)
        self.draw = ImageDraw.Draw(self.image)

    @staticmethod
    def _s(value: float) -> int:
        return int(round(value * SCALE))

    def rect(self, x: float, y: float, w: float, h: float, fill: str, radius: float = 0, outline: str | None = None) -> None:
        if w <= 0 or h <= 0:
            return
        box = (self._s(x), self._s(y), self._s(x + w) - 1, self._s(y + h) - 1)
        if radius:
            self.draw.rounded_rectangle(box, radius=self._s(radius), fill=fill, outline=outline)
        else:
            self.draw.rectangle(box, fill=fill, outline=outline)

    def line(self, points: list[tuple[float, float]], fill: str, width: float = 1, dash: float = 0) -> None:
        scaled = [(self._s(x), self._s(y)) for x, y in points]
        if not dash:
            self.draw.line(scaled, fill=fill, width=max(self._s(width), 1), joint="curve")
            return
        for (x1, y1), (x2, y2) in zip(scaled, scaled[1:]):
            length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
            step = self._s(dash)
            if length == 0 or step == 0:
                continue
            segments = int(length // step)
            for i in range(0, segments + 1, 2):
                t1 = i * step / length
                t2 = min((i + 1) * step / length, 1)
                self.draw.line(
                    [(x1 + (x2 - x1) * t1, y1 + (y2 - y1) * t1), (x1 + (x2 - x1) * t2, y1 + (y2 - y1) * t2)],
                    fill=fill,
                    width=max(self._s(width), 1),
                )

    def dot(self, x: float, y: float, r: float, fill: str) -> None:
        self.draw.ellipse((self._s(x - r), self._s(y - r), self._s(x + r), self._s(y + r)), fill=fill)

    def width_of(self, text: str, size: float, weight: str = "regular") -> float:
        return self.draw.textlength(text, font=_font(weight, size)) / SCALE

    def text(
        self,
        x: float,
        y: float,
        text: str,
        size: float,
        fill: str = INK,
        weight: str = "regular",
        anchor: str = "la",
        max_width: float | None = None,
    ) -> float:
        """Draw text; shrink it to fit ``max_width``. Returns the drawn width."""
        while max_width and size > 7 and self.width_of(text, size, weight) > max_width:
            size -= 0.5
        self.draw.text((self._s(x), self._s(y)), text, font=_font(weight, size), fill=fill, anchor=anchor)
        return self.width_of(text, size, weight)

    def png(self) -> bytes:
        buffer = io.BytesIO()
        self.image.save(buffer, format="PNG", optimize=True)
        return buffer.getvalue()


def _wrap(canvas: _Canvas, text: str, size: float, weight: str, max_width: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if current and canvas.width_of(candidate, size, weight) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def _nice_max(value: float) -> int:
    if value <= 4:
        return 4
    for step in (5, 10, 20, 25, 50, 100, 200, 250, 500, 1000):
        if value <= step * 4:
            return step * 4
    return int(value) + 1


def _section_title(canvas: _Canvas, y: float, title: str, note: str = "") -> None:
    canvas.rect(PAD, y, WIDTH - 2 * PAD, 1.5, INK)
    canvas.text(PAD, y + 8, title, 13, INK, "bold")
    if note:
        canvas.text(WIDTH - PAD, y + 10, note, 9.5, INK_3, anchor="ra")


# --- sections -------------------------------------------------------------------


def _header(canvas: _Canvas, view: dict[str, Any], *, sample: bool) -> float:
    as_of = datetime.fromisoformat(view["asOf"])
    canvas.rect(0, 0, WIDTH, 76, INK)
    canvas.rect(0, 76, WIDTH, 4, YELLOW)
    title_w = canvas.text(PAD, 20, "Warehouse status", 21, WHITE, "bold")
    if sample:
        tag_x = PAD + title_w + 10
        canvas.rect(tag_x, 23, 78, 18, YELLOW, radius=3)
        canvas.text(tag_x + 39, 32, "Sample data", 9.5, INK, "bold", anchor="mm")
    client = view.get("selectedClient") or "All"
    client_label = "All clients" if client == "All" else client
    canvas.text(
        PAD,
        50,
        f"{as_of.strftime('%A, %B')} {as_of.day}. {client_label}. Miami time.",
        10.5,
        "#BDB8AC",
    )
    canvas.text(WIDTH - PAD, 14, as_of.strftime("%H:%M"), 28, YELLOW, "bold", anchor="ra")
    canvas.text(WIDTH - PAD, 52, "data as of", 9.5, "#BDB8AC", anchor="ra")
    return 80


def _kpis(canvas: _Canvas, y: float, view: dict[str, Any], recs: dict[str, Any]) -> float:
    totals = view["totals"]
    priority = view["priority"]
    cells = [
        ("Open orders", totals["openOrders"], INK, f"{recs['workableCount']} ready to start"),
        ("Arrived today", totals["arrivedToday"], INK, ""),
        ("Shipped today", totals["despatchedToday"], POS, ""),
        (
            "Must ship today",
            priority["mustShipToday"],
            NEG if priority["mustShipToday"] else INK,
            f"{priority['mustShipUnprocessed']} not started",
        ),
    ]
    top = y + 16
    cell_w = (WIDTH - 2 * PAD) / len(cells)
    for index, (label, value, color, sub) in enumerate(cells):
        x = PAD + index * cell_w
        if index:
            canvas.rect(x, top, 1, 56, RULE)
        inner = x + (12 if index else 0)
        canvas.text(inner, top, label, 10, INK_2)
        canvas.text(inner, top + 15, f"{value:,}", 26, color, "bold")
        if sub:
            canvas.text(inner, top + 46, sub, 9, INK_3)
    return top + 72


def _sparkline(canvas: _Canvas, x: float, y: float, w: float, h: float, values: list[int], color: str) -> None:
    if len(values) < 2:
        canvas.line([(x, y + h), (x + w, y + h)], RULE, 1, dash=2)
        return
    top = max(values) or 1
    points = [
        (x + i * w / (len(values) - 1), y + h - (h * v / top))
        for i, v in enumerate(values)
    ]
    canvas.line(points, color, 1.4)
    canvas.dot(points[-1][0], points[-1][1], 1.8, color)


def _status_flow(canvas: _Canvas, y: float, view: dict[str, Any]) -> float:
    flow = view["statusFlow"]
    cuts = view.get("cuts") or []
    note = f"change vs the {cuts[-2]} cut" if len(cuts) >= 2 else "history starts with the next cut"
    _section_title(canvas, y, "Order flow", note)
    y += 34

    inner_w = WIDTH - 2 * PAD
    col_w = inner_w / len(flow)
    bottleneck = (view.get("bottleneck") or {}).get("status")

    # Group headers.
    spans: list[tuple[str, int, int]] = []
    for index, item in enumerate(flow):
        if spans and spans[-1][0] == item["group"]:
            group, start, count = spans[-1]
            spans[-1] = (group, start, count + 1)
        else:
            spans.append((item["group"], index, 1))
    for group, start, count in spans:
        x = PAD + start * col_w
        w = count * col_w - (3 if start + count < len(flow) else 0)
        canvas.rect(x, y, w, 3, GROUP_EDGE[group])
        canvas.rect(x, y + 3, w, 17, GROUP_SURFACE[group])
        total = (
            view["totals"]["despatchedToday"]
            if group == "finished"
            else sum(i["count"] for i in flow if i["group"] == group)
        )
        if count > 1:
            canvas.text(x + 5, y + 6, GROUP_LABEL[group], 9, INK, "bold")
            canvas.text(x + w - 5, y + 6, f"{total:,}", 9, INK_2, anchor="ra")
        else:
            canvas.text(x + w / 2, y + 6, "Done", 9, INK, "bold", anchor="ma")
    y += 20

    current = next((row for row in view.get("hours") or [] if row.get("isCurrent")), None)
    col_h = 96
    for index, item in enumerate(flow):
        x = PAD + index * col_w
        is_neck = item["status"] == bottleneck
        surface = NEG_SOFT if is_neck else GROUP_SURFACE[item["group"]]
        canvas.rect(x, y, col_w - (0 if index == len(flow) - 1 else 1), col_h, surface)
        if is_neck:
            canvas.rect(x, y, col_w - 1, 3, NEG)
        if index:
            canvas.rect(x - 1, y + 6, 1, col_h - 12, WHITE)

        label_lines = _wrap(canvas, STATUS_LABELS.get(item["status"], item["status"]), 9, "bold", col_w - 10)
        for line_index, line in enumerate(label_lines[:2]):
            canvas.text(x + 6, y + 8 + line_index * 11, line, 9, INK_2, "bold")

        color = NEG if is_neck else INK
        canvas.text(x + 6, y + 32, f"{item['count']:,}", 19, color, "bold", max_width=col_w - 10)

        if item["status"] == "DESPATCHED":
            this_hour = (current or {}).get("despatched") or 0
            delta_text, delta_color = f"+{this_hour} this hour", POS
        elif item.get("previousCount") is None:
            delta_text, delta_color = "no prior cut", INK_3
        else:
            delta = item["count"] - item["previousCount"]
            if delta == 0:
                delta_text, delta_color = "no change", INK_3
            else:
                arrow = "▲" if delta > 0 else "▼"
                delta_text, delta_color = f"{arrow} {abs(delta)}", NEG if delta > 0 else POS
        canvas.text(x + 6, y + 58, delta_text, 8.5, delta_color, "bold", max_width=col_w - 10)

        values = [point["count"] for point in item.get("history") or []]
        spark_color = NEG if is_neck else (POS if item["status"] == "DESPATCHED" else INK_2)
        _sparkline(canvas, x + 6, y + 74, col_w - 14, 14, values, spark_color)
    y += col_h

    # Where the open orders are right now.
    y += 14
    counts = {item["status"]: item["count"] for item in flow}
    parts = [
        ("Unprocessed", sum(i["count"] for i in flow if i["group"] == "unprocessed"), INK),
        ("Picking", counts.get("PICKINGSTARTED", 0), COPPER),
        ("Picked", counts.get("PICKED", 0), YELLOW),
        ("Packed", counts.get("PACKED", 0), POS),
    ]
    total = max(sum(part[1] for part in parts), 1)
    canvas.text(PAD, y, "Where open orders are now", 10, INK_2)
    y += 16
    canvas.rect(PAD, y, inner_w, 10, RULE_SOFT, radius=5)
    x = PAD
    for _, value, color in parts:
        if not value:
            continue
        w = max(inner_w * value / total, 3)
        canvas.rect(x, y, w, 10, color)
        x += w
    y += 18
    x = PAD
    for label, value, color in parts:
        canvas.rect(x, y + 2, 8, 8, color, radius=1.5)
        share = round(100 * value / total)
        x += 12 + canvas.text(x + 12, y, f"{label} {value:,} ({share}%)", 9.5, INK_2) + 16
    return y + 22


def _hour_chart(canvas: _Canvas, y: float, view: dict[str, Any]) -> float:
    _section_title(canvas, y, "Arrived and shipped by hour")
    # Legend on the title row.
    legend = [("Arrived", INK, "bar"), ("Shipped", YELLOW, "bar"), ("Open orders", NEG, "line"), ("Arrived last week", INK_3, "dash")]
    lx = WIDTH - PAD
    for label, color, kind in reversed(legend):
        width = canvas.width_of(label, 9)
        lx -= width
        canvas.text(lx, y + 10, label, 9, INK_2)
        lx -= 14
        if kind == "bar":
            canvas.rect(lx, y + 12, 9, 8, color, outline=YELLOW_EDGE if color == YELLOW else None)
        elif kind == "line":
            canvas.line([(lx - 1, y + 16), (lx + 10, y + 16)], color, 1.8)
        else:
            canvas.line([(lx - 1, y + 16), (lx + 10, y + 16)], color, 1.2, dash=2)
        lx -= 12
    y += 36

    rows = view.get("hours") or []
    if not rows:
        canvas.text(PAD, y, "No hours to show yet.", 10, INK_3)
        return y + 24

    plot_x, plot_w = PAD + 26, WIDTH - 2 * PAD - 54
    plot_y, plot_h = y + 4, 140
    bar_top = max(
        [max(r.get("arrived") or 0, r.get("despatched") or 0, r.get("arrivedLastWeek") or 0) for r in rows] + [1]
    )
    left_max = _nice_max(bar_top)
    open_top = max([r.get("openOrders") or 0 for r in rows] + [1])
    right_max = _nice_max(open_top)

    for step in range(5):
        gy = plot_y + plot_h - plot_h * step / 4
        canvas.rect(plot_x, gy, plot_w, 1, RULE if step == 0 else RULE_SOFT)
        canvas.text(plot_x - 6, gy, f"{int(left_max * step / 4):,}", 8.5, INK_3, anchor="rm")
        canvas.text(plot_x + plot_w + 6, gy, f"{int(right_max * step / 4):,}", 8.5, NEG, anchor="lm")

    slot = plot_w / len(rows)
    bar_w = min(slot * 0.32, 11)
    last_week_points: list[tuple[float, float]] = []
    open_points: list[tuple[float, float]] = []
    for index, row in enumerate(rows):
        cx = plot_x + slot * index + slot / 2
        if row.get("isCurrent"):
            canvas.rect(plot_x + slot * index + 1, plot_y, slot - 2, plot_h, YELLOW_SOFT)
        arrived = row.get("arrived")
        shipped = row.get("despatched")
        if arrived:
            h = plot_h * arrived / left_max
            canvas.rect(cx - bar_w - 0.5, plot_y + plot_h - h, bar_w, h, INK)
        if shipped:
            h = plot_h * shipped / left_max
            canvas.rect(cx + 0.5, plot_y + plot_h - h, bar_w, h, YELLOW, outline=YELLOW_EDGE)
        if row.get("arrivedLastWeek") is not None:
            last_week_points.append((cx, plot_y + plot_h - plot_h * row["arrivedLastWeek"] / left_max))
        if row.get("openOrders") is not None:
            open_points.append((cx, plot_y + plot_h - plot_h * row["openOrders"] / right_max))
        label_color = INK if row.get("isCurrent") else (INK_3 if not row.get("isFuture") else "#C4BFB3")
        canvas.text(cx, plot_y + plot_h + 6, row["label"][:2], 8.5, label_color, "bold" if row.get("isCurrent") else "regular", anchor="ma")

    if len(last_week_points) >= 2:
        canvas.line(last_week_points, INK_3, 1.2, dash=2.5)
    if len(open_points) >= 2:
        canvas.line(open_points, NEG, 1.8)
    if open_points:
        ox, oy = open_points[-1]
        canvas.dot(ox, oy, 2.6, NEG)
        last_open = next(r["openOrders"] for r in reversed(rows) if r.get("openOrders") is not None)
        canvas.text(ox + 5, oy - 12, f"{last_open:,} open", 9, NEG, "bold")
    return plot_y + plot_h + 24


def _facts(canvas: _Canvas, y: float, view: dict[str, Any]) -> float:
    canvas.rect(PAD, y, WIDTH - 2 * PAD, 1, RULE)
    y += 12
    best = view.get("mostProductive")
    neck = view.get("bottleneck")
    pickers = view.get("pickers") or []
    active = sum(1 for p in pickers if p.get("state") == "active")
    idle = [p for p in pickers if p.get("state") == "idle"]

    cells = [
        (
            "Best hour",
            f"{best['hour']}  {best['pickingFinished']} picks" if best else "-",
            (f"{best['pickers']} pickers, {best['perPicker']} per picker" if best and best.get("perPicker") else ""),
            INK,
        ),
        (
            "Bottleneck",
            f"{STATUS_LABELS.get(neck['status'], neck['status'])}: {neck['count']:,}" if neck else "None",
            f"{format_hours(neck.get('avgHours'))} on average" if neck else "queues are moving",
            NEG if neck else POS,
        ),
        (
            "Pickers",
            f"{active} picking, {len(idle)} idle",
            (", ".join(picker_name(p["user"]) for p in idle[:3]) + (" ..." if len(idle) > 3 else "")) if idle else "everyone active",
            NEG if idle else INK,
        ),
    ]
    cell_w = (WIDTH - 2 * PAD) / len(cells)
    for index, (label, value, sub, color) in enumerate(cells):
        x = PAD + index * cell_w + (12 if index else 0)
        if index:
            canvas.rect(PAD + index * cell_w, y, 1, 44, RULE)
        canvas.text(x, y, label, 10, INK_2)
        canvas.text(x, y + 14, value, 14, color, "bold", max_width=cell_w - 16)
        if sub:
            canvas.text(x, y + 34, sub, 9, INK_3, max_width=cell_w - 16)
    return y + 56


def render_report_png(view: dict[str, Any], recs: dict[str, Any], *, sample: bool = False) -> bytes:
    """Draw the hourly indicator. Returns PNG bytes."""
    canvas = _Canvas(height=740)
    y = _header(canvas, view, sample=sample)
    y = _kpis(canvas, y, view, recs)
    y = _status_flow(canvas, y + 4, view)
    y = _hour_chart(canvas, y + 6, view)
    y = _facts(canvas, y, view)
    canvas.text(PAD, y, "Quick Control Tower. Built from the last Mintsoft sync.", 9, INK_3)
    height = int(y + 22)
    cropped = canvas.image.crop((0, 0, WIDTH * SCALE, height * SCALE))
    buffer = io.BytesIO()
    cropped.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def report_png_size(png: bytes) -> tuple[int, int]:
    """Logical (display) size of a rendered report."""
    with Image.open(io.BytesIO(png)) as image:
        return image.width // SCALE, image.height // SCALE
