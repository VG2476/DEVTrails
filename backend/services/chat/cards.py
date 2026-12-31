"""Draws the picture cards sent in chat: membership, cover, area risk, alert, receipt and week.

Each is drawn at twice its size and scaled down for smooth edges, then saved as a small JPEG.
"""
import io
from functools import lru_cache
from math import cos, pi, sin
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from services.chat import brand
from services.chat.labels import word

SIZE, S = (1080, 680), 2
W, H = SIZE
M = 64  # margin
NAVY, DEEP, SLATE = (9, 26, 48), (15, 45, 74), (43, 72, 101)
EMERALD, MINT, WHITE, MUTED = (22, 190, 133), (150, 240, 203), (246, 250, 252), (156, 180, 199)
AMBER, RED = (255, 170, 76), (255, 107, 92)
_FONTS = Path(__file__).resolve().parents[2] / "assets" / "fonts"
_FAMILY = {"en": "Latin", "kn": "Kannada", "hi": "Devanagari", "ta": "Tamil", "te": "Telugu"}


@lru_cache(maxsize=256)
def _font(language: str, size: int, weight: int, width: int = 100):
    font = ImageFont.truetype(_FONTS / f"Anek{_FAMILY[language]}.ttf", size * S)
    axes = [a["name"] for a in font.get_variation_axes()]
    font.set_variation_by_axes([width if a in (b"Width", "Width") else weight for a in axes])
    return font


def shield(x: float, y: float, h: float) -> list[tuple[float, float]]:
    """A plain shield for the background pattern, centred on x with its top at y."""
    w, points = h * 0.42, []
    curve = lambda a, b, c, n=14: [((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * b[0] + t * t * c[0], (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * b[1] + t * t * c[1])
                                   for t in (i / n for i in range(n + 1))]
    right = curve((0, 0), (w * 0.5, h * 0.13), (w, h * 0.14)) + curve((w, h * 0.14), (w * 1.08, h * 0.72), (0, h))
    points = right + [(-a, b) for a, b in reversed(right)]
    return [((x + a) * S, (y + b) * S) for a, b in points]


@lru_cache(maxsize=4)
def _paper(warm: bool) -> Image.Image:
    """Navy paper with nested shields, like the fine line pattern on a certificate."""
    y, x = np.mgrid[0:H * S, 0:W * S]
    t = np.clip((x / (W * S) + y / (H * S)) / 2, 0, 1)[..., None]
    end = (74, 38, 38) if warm else DEEP
    image = Image.fromarray((np.array(NAVY) * (1 - t) + np.array(end) * t).astype("uint8"))
    lines = Image.new("RGBA", image.size)
    draw = ImageDraw.Draw(lines)
    for i in range(16):
        h = 190 + i * 52
        draw.line(shield(W - 170, H / 2 - h * 0.48, h) + shield(W - 170, H / 2 - h * 0.48, h)[:1], fill=(*(AMBER if warm else EMERALD), max(10, 58 - i * 3)), width=S)
    image.paste(lines, (0, 0), lines)
    return image


class Card:
    def __init__(self, language: str, label: str = "", warm: bool = False):
        self.language, self.image = language, _paper(warm).copy()
        self.draw = ImageDraw.Draw(self.image)
        brand.paint(self.image, (M + 20) * S, 45 * S, 54 * S)
        self.text(M + 54, 73, "GigKavach", 32, weight=700, language="en")
        if label:
            self.text(W - M, 73, label, 27, MUTED, align="r")

    def say(self, key: str, **values) -> str:
        return word(key, self.language, **values)

    def text(self, x, y, text, size, color=WHITE, weight=500, align="l", room=None, width=100, language=None) -> float:
        """Write one line, centred on y and made smaller if it doesn't fit. Returns its width."""
        language, text = language or self.language, str(text)
        font = _font(language, size, weight, width)
        while room and size > 14 and font.getlength(text) > room * S:
            size -= 1
            font = _font(language, size, weight, width)
        self.draw.text((x * S, y * S), text, fill=color, font=font, anchor=f"{align}m")
        return font.getlength(text) / S

    def bar(self, x, y, w, h, color):
        if w > 0:
            self.draw.rounded_rectangle((x * S, y * S, (x + max(w, h)) * S, (y + h) * S), h * S / 2, fill=color)

    def facts(self, facts, y, columns=4):
        """Label above value, in equal columns with a thin rule between them."""
        gap = (W - 2 * M) / columns
        for i, (label, value) in enumerate(facts):
            x = M + i * gap
            if i:
                self.draw.line((x * S - 20 * S, (y - 14) * S, x * S - 20 * S, (y + 56) * S), fill=SLATE, width=S)
            self.text(x, y, label, 24, MUTED, room=gap - 34)
            self.text(x, y + 42, value, 31, weight=600, room=gap - 34)

    def gauge(self, x, y, r, score):
        """A ring that fills with the score. The notch marks 65, where payouts begin."""
        box = tuple(v * S for v in (x - r, y - r, x + r, y + r))
        self.draw.arc(box, 135, 405, fill=SLATE, width=22 * S)
        color = level(score)[1]
        if score:
            self.draw.arc(box, 135, 135 + 270 * score / 100, fill=color, width=22 * S)
        a = (135 + 270 * 0.65) * pi / 180
        self.draw.line([((x + cos(a) * d) * S, (y + sin(a) * d) * S) for d in (r - 34, r + 14)], fill=WHITE, width=4 * S)
        self.text(x, y - 8, score, 112, weight=700, align="m", language="en")
        self.text(x, y + 66, self.say("trigger"), 23, MUTED, align="m", room=r * 1.5)

    def jpeg(self) -> bytes:
        out = io.BytesIO()
        self.image.resize(SIZE, Image.LANCZOS).save(out, "JPEG", quality=84, optimize=True, progressive=True)
        return out.getvalue()


def level(score: int):
    return ("stop", RED) if score >= 65 else ("watch", AMBER) if score >= 30 else ("calm", EMERALD)


def member(c, d):
    c.text(M, 196, d["name"], 66, weight=700, room=640, width=110)
    c.text(M, 262, d["plan"], 34, MINT, weight=600)
    used = c.text(M, 402, f"{d['pct']}%", 128, weight=700, width=88, language="en")
    c.text(M + used + 22, 420, c.say("protects"), 30, MUTED, room=W - 2 * M - used - 260)
    c.facts([(c.say("area"), d["area"]), (c.say("shift"), d["shift"]), (c.say("from"), d["start"]), (c.say("until"), d["end"])], 562)


def status(c, d):
    c.gauge(250, 372, 158, d["score"])
    c.text(500, 178, d["area"], 50, weight=700, room=W - M - 500)
    c.text(500, 232, c.say(level(d["score"])[0]), 31, level(d["score"])[1], weight=600, room=W - M - 500)
    rows = [(c.say("cover"), d["plan"]), (c.say("until"), d["until"]), (c.say("shift"), d["shift"]), ("GigScore", d["trust"])] if d.get("plan") else [(c.say("cover"), c.say("none"))]
    for i, (label, value) in enumerate(rows):
        y = 324 + i * 72
        c.draw.line((500 * S, (y - 36) * S, (W - M) * S, (y - 36) * S), fill=SLATE, width=S)
        c.text(500, y, label, 27, MUTED, room=190)
        c.text(W - M, y, value, 31, weight=600, align="r", room=310)


def risk(c, d):
    used = c.text(M, 196, d["score"], 128, level(d["score"])[1], weight=700, width=88, language="en")
    c.text(M + used + 26, 174, d["area"], 44, weight=700, room=600)
    c.text(M + used + 26, 224, c.say(level(d["score"])[0]), 30, level(d["score"])[1], weight=600, room=600)
    for i, (signal, value) in enumerate(d["signals"]):
        y = 318 + i * 50
        c.text(M, y, c.say(signal), 27, room=270)
        c.bar(350, y - 7, 220, 14, SLATE)
        if value is None:
            c.text(592, y, c.say("no_data"), 24, MUTED, room=120)
        else:
            c.bar(350, y - 7, 220 * value / 100, 14, level(value)[1])
            c.text(592, y, value, 27, weight=600)
    # The last 24 hours, one column an hour. The line is the score that starts payouts.
    x0, base, tall = 720, 532, 214
    for i, v in enumerate(d["trend"]):
        if v is not None:
            top = base - max(8, tall * v / 100)
            c.draw.rounded_rectangle(((x0 + i * 12.4) * S, top * S, (x0 + i * 12.4 + 8) * S, base * S), 4 * S, fill=level(v)[1])
    c.draw.line((x0 * S, (base - tall * 0.65) * S, (W - M) * S, (base - tall * 0.65) * S), fill=WHITE, width=2 * S)
    c.text(x0, base - tall * 0.65 - 20, c.say("trigger"), 22, MUTED, room=300)
    c.text(W - M, 575, "24 h", 22, MUTED, align="r", language="en")
    c.text(M, 610, c.say("updated", when=d["when"]), 24, MUTED)


def alert(c, d):
    for i in range(46):  # rain
        x, y = 470 + (i * 137) % 640, 110 + (i * 211) % 520
        c.draw.line((x * S, y * S, (x - 13) * S, (y + 48) * S), fill=(142, 92, 80), width=2 * S)
    c.text(M, 196, d["area"], 66, weight=700, room=720, width=110)
    c.text(M, 262, c.say("s_detected"), 34, AMBER, weight=600, room=720)
    used = c.text(M, 446, d["score"], 210, weight=700, width=88, language="en")
    c.text(M + used + 30, 484, "/ 100", 44, MUTED, language="en")
    c.text(M, 592, c.say("score"), 28, MUTED)
    c.text(W - M, 592, c.say("trigger"), 28, MUTED, align="r")


def payout(c, d):
    c.text(M, 176, c.say("paid_to_you"), 34, MINT, weight=600)
    c.text(M, 288, f"₹{d['amount']:,.2f}", 148, weight=700, width=88, room=880, language="en")
    c.text(M, 404, c.say("lost"), 27, MUTED)
    c.text(W - M, 404, d["lost_text"], 27, weight=600, align="r")
    c.bar(M, 432, W - 2 * M, 18, SLATE)
    c.bar(M, 432, (W - 2 * M) * min(1, d["lost"]), 18, EMERALD)
    c.facts([(c.say("area"), d["area"]), (c.say("to"), d["to"]), (c.say("s_paid"), d["when"])], 540, 3)
    c.text(M, 634, f"{c.say('ref')}: {d['ref']}", 21, MUTED)


def week(c, d):
    c.text(M, 176, c.say("paid_to_you"), 32, MINT, weight=600)
    c.text(M, 264, f"₹{d['paid']:,.0f}", 112, weight=700, width=88, language="en")
    c.text(W - M, 176, c.say("premium"), 27, MUTED, align="r")
    c.text(W - M, 232, f"₹{d['premium']:,.0f}", 54, weight=600, align="r", language="en")
    most, step = max([n for _, n in d["days"]] + [1]), (W - 2 * M) / 7
    for i, (day, n) in enumerate(d["days"]):
        x, tall = M + i * step, 190 * n / most
        c.draw.rounded_rectangle((x * S, (574 - max(tall, 10)) * S, (x + step - 26) * S, 574 * S), min(14, max(tall, 10) / 2) * S, fill=EMERALD if n else SLATE)
        if n:
            c.text(x + (step - 26) / 2, 574 - tall - 22, f"₹{n:,.0f}", 25, weight=600, align="m", language="en")
        c.text(x + (step - 26) / 2, 610, day, 24, MUTED, align="m", language="en")


CARDS = dict(member=(member, "card"), status=(status, "cover"), risk=(risk, "score"), alert=(alert, ""), payout=(payout, ""), week=(week, "week"))


def draw(name: str, language: str, data: dict) -> bytes:
    paint, label = CARDS[name]
    c = Card(language, word(label, language) if label else data.get("number", ""), warm=name == "alert")
    paint(c, data)
    return c.jpeg()


SAMPLES = dict(
    member=dict(name="Ravi Kumar", plan="Shield Pro", pct=70, area="Koramangala", shift="Day", start="31 Dec, 09:10 AM", end="07 Jan, 09:10 AM", number="7F3A9C21"),
    status=dict(area="Koramangala", score=34, plan="Shield Pro", until="07 Jan, 09:10 AM", shift="Day", trust="92"),
    risk=dict(area="Koramangala", score=72, signals=[["weather", 90], ["aqi", 41], ["heat", 12], ["social", 35], ["platform", None]],
              trend=[None, 8, 8, 10, 12, 12, 14, 18, 22, 20, 18, 22, 26, 30, 34, 38, 42, 40, 48, 56, 64, 70, 78, 72], when="30 Dec, 03:40 PM"),
    alert=dict(area="Koramangala", score=95),
    payout=dict(amount=234.5, area="Koramangala", to="ra•••@upi", ref="MOCK-7F3A9C21", when="30 Dec, 04:06 PM", lost=2 / 12, lost_text="2 h / 12 h"),
    week=dict(days=[["24 Dec", 0], ["25 Dec", 0], ["26 Dec", 234.5], ["27 Dec", 0], ["28 Dec", 410], ["29 Dec", 0], ["30 Dec", 120]], paid=764.5, count=3, premium=99),
)
