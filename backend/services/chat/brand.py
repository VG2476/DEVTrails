"""The GigKavach symbol: a shield drawn as a G, with the rider's delivery box safe inside.

The website draws the same shape in frontend/src/components/common/Mark.jsx and public/favicon.svg.
After changing it, run: python -m tools.make_brand
"""
import io
from functools import lru_cache

from PIL import Image, ImageDraw

WIDE, TALL, LINE = 48, 54, 7
START = (42, 11.5)
CURVES = [((33, 10.7), (24, 5)), ((15, 10.7), (6, 11.5)), ((4.8, 37), (24, 49)), ((41, 38), (42.3, 27))]  # (bend, end) of each
BAR = (29, 27)
BOX = (18.5, 21, 30.5, 33)
NAVY, EMERALD, ORANGE = (10, 26, 48), (22, 190, 133), (255, 122, 61)


def outline(steps: int = 24) -> list[tuple[float, float]]:
    points, a = [START], START
    for b, c in CURVES:
        points += [tuple((1 - t) ** 2 * p + 2 * t * (1 - t) * q + t * t * r for p, q, r in zip(a, b, c)) for t in (i / steps for i in range(1, steps + 1))]
        a = c
    return points + [BAR]


@lru_cache(maxsize=4)
def symbol(h: int) -> Image.Image:
    """The symbol h pixels tall, on nothing. It is drawn large and scaled down, which keeps its curves smooth."""
    k = 1600 / TALL
    image = Image.new("RGBA", (round(WIDE * k), 1600), (*EMERALD, 0))
    draw, r = ImageDraw.Draw(image), LINE / 2 * k
    points = [(a * k, b * k) for a, b in outline(200)]
    draw.line(points, fill=EMERALD, width=round(r * 2))
    for a, b in points:  # round ends and corners
        draw.ellipse((a - r, b - r, a + r, b + r), fill=EMERALD)
    draw.rounded_rectangle([v * k for v in BOX], 2.5 * k, fill=ORANGE)
    return image.resize((round(WIDE / TALL * h), h), Image.LANCZOS)


def paint(image: Image.Image, x: float, y: float, h: int) -> None:
    """Put the symbol h pixels tall on a picture, centred on x with its top at y."""
    it = symbol(h)
    image.paste(it, (round(x - it.width / 2), round(y)), it)


def photo() -> bytes:
    """The bot's profile photo. Telegram cuts it to a circle, so the symbol keeps clear of the corners."""
    image = Image.new("RGB", (640, 640), NAVY)
    paint(image, 317, 145, 350)
    out = io.BytesIO()
    image.save(out, "JPEG", quality=92)
    return out.getvalue()


def _moves(*keys, size: int) -> dict:
    """Animation keys of (frame, value), with a soft start and stop."""
    ease = dict(i=dict(x=[0.3] * size, y=[1] * size), o=dict(x=[0.5] * size, y=[0] * size))
    return dict(a=1, k=[dict(t=t, s=[v, v, 100] if size == 3 else [v], **(ease if n < len(keys) - 1 else {})) for n, (t, v) in enumerate(keys)])


def _still(value) -> dict:
    return dict(a=0, k=value)


def _layer(n: int, shapes: list, scale: dict, opacity: dict | None = None) -> dict:
    place = dict(o=opacity or _still(100), r=_still(0), p=_still([256, 256, 0]), a=_still([0, 0, 0]), s=scale)
    return dict(ddd=0, ind=n, ty=4, nm=f"l{n}", sr=1, ks=place, ao=0, shapes=shapes, ip=0, op=180, st=0, bm=0)


def _group(*items) -> dict:
    return dict(ty="gr", it=[*items, dict(ty="tr", p=_still([0, 0]), a=_still([0, 0]), s=_still([100, 100]), r=_still(0), o=_still(100))])


def _path(v: list, i: list, o: list, closed: bool) -> dict:
    return dict(ty="sh", ks=_still(dict(v=v, i=i, o=o, c=closed)))


def _color(rgb) -> dict:
    return _still([round(c / 255, 3) for c in rgb] + [1])


def _stroke(rgb, width: float) -> dict:
    return dict(ty="st", c=_color(rgb), o=_still(100), w=_still(width), lc=2, lj=2)


def sticker() -> dict:
    """The welcome sticker (Lottie, 3 seconds): a badge lands, the G is drawn, and the box drops into it."""
    k, r2 = 5, lambda n: round(n, 2)
    at = lambda p: [r2((p[0] - WIDE / 2) * k), r2((p[1] - TALL / 2) * k - 10)]
    # Telegram wants cubic curves, whose bends sit two thirds of the way to ours.
    ends = [START] + [c for _, c in CURVES] + [BAR]
    toward = lambda p, q: [r2((q[0] - p[0]) * 2 / 3 * k), r2((q[1] - p[1]) * 2 / 3 * k)]
    after = [toward(ends[n], b) for n, (b, _) in enumerate(CURVES)] + [[0, 0], [0, 0]]
    before = [[0, 0]] + [toward(c, b) for b, c in CURVES] + [[0, 0]]
    letter = _path([at(p) for p in ends], before, after, False)
    badge = _path([[0, -200], [150, -150], [0, 200], [-150, -150]], [[-40, 24], [-50, -2], [75, -50], [-6, 120]], [[40, 24], [6, 120], [-75, -50], [50, -2]], True)
    x0, y0, x1, y1 = BOX
    middle = at(((x0 + x1) / 2, (y0 + y1) / 2))
    box = dict(ty="rc", d=1, s=_still([(x1 - x0) * k, (y1 - y0) * k]), p=_still([0, 0]), r=_still(2.5 * k))
    land = _moves((0, 0), (16, 108), (26, 96), (34, 100), (150, 100), (162, 104), (172, 0), size=3)
    drop = _layer(1, [_group(box, dict(ty="fl", c=_color(ORANGE), o=_still(100), r=1))], _moves((44, 0), (56, 125), (66, 100), (150, 100), (162, 104), (172, 0), size=3))
    drop["ks"]["p"] = _still([256 + middle[0], 256 + middle[1], 0])
    return dict(tgs=1, v="5.5.2", fr=60, ip=0, op=180, w=512, h=512, nm="GigKavach", ddd=0, assets=[], layers=[
        drop,
        _layer(2, [_group(letter, _stroke(EMERALD, LINE * k)), dict(ty="tm", s=_still(0), e=_moves((18, 0), (50, 100), size=1), o=_still(0), m=1)], land),
        _layer(3, [_group(badge, dict(ty="fl", c=_color(NAVY), o=_still(100), r=1))], land),
        _layer(4, [_group(badge, _stroke(EMERALD, 10))], _moves((56, 70), (100, 122), size=3), _moves((56, 70), (100, 0), size=1)),
    ])
