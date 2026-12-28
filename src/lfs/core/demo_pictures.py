"""The product pictures of the demo shop (management command lfs_seed), drawn with Pillow.

A picture is a list of parts on a canvas of 600 x 600: areas, lines, folds and buttons. Their outlines are paths with the
commands M, L, C and Z of SVG. Every colour of a part is a tone of the product's colour, so one drawing serves all
colours. ``picture`` draws at three times the size and scales down, for smooth edges.
"""

import io
import math
import re
from dataclasses import dataclass
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter

SIZE = 600
SCALE = 3

Points = list[tuple[float, float]]
# The share of the product's colour (below 1 darker, above 1 lighter), or a colour of its own.
Tone = float | str


@dataclass(frozen=True)
class Area:
    """A filled area with a thin contour. ``sides``: see ``_outlines``. ``hole``: the background shows through it."""

    path: str
    tone: Tone = 1.0
    sides: str = "one"
    hole: bool = False


@dataclass(frozen=True)
class Line:
    """A seam, or with ``dash`` a stitching. ``inside`` keeps it within the area drawn before it,
    ``beyond`` makes it a part of its own, e.g. the handles of a bag; otherwise it ends at the edge of the product."""

    path: str
    tone: Tone = 0.72
    width: float = 2.5
    sides: str = "one"
    dash: bool = False
    inside: bool = False
    beyond: bool = False


@dataclass(frozen=True)
class Fold:
    """A soft shadow (``light`` False) or highlight on everything drawn before it."""

    path: str
    width: float = 14
    strength: float = 0.3
    sides: str = "one"
    light: bool = False


@dataclass(frozen=True)
class Dots:
    """Buttons, eyelets, rivets."""

    centres: tuple[tuple[float, float], ...]
    radius: float = 6
    tone: Tone = 0.6


Part = Area | Line | Fold | Dots


# Drawing ---------------------------------------------------------------------------------------------------------


def _points(path: str) -> Points:
    """The path as a polyline; a curve becomes 24 pieces."""
    points: Points = []
    for command, numbers in re.findall(r"([MLCZ])([^MLCZ]*)", path):
        values = [float(number) for number in numbers.split()]
        pairs = list(zip(values[::2], values[1::2], strict=True))
        if command == "Z":
            points.append(points[0])
        elif command == "C":
            for i in range(0, len(pairs), 3):
                (x0, y0), ((x1, y1), (x2, y2), (x3, y3)) = points[-1], pairs[i : i + 3]
                for step in range(1, 25):
                    t = step / 24
                    a, b, c, d = (1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t**3
                    points.append((a * x0 + b * x1 + c * x2 + d * x3, a * y0 + b * y1 + c * y2 + d * y3))
        else:
            points.extend(pairs)
    return points


def _outlines(path: str, sides: str) -> list[Points]:
    """The outlines of a part, in pixels of the large canvas.

    ``one``: the path as it is. ``both``: also mirrored at the vertical centre line, e.g. a pair of sleeves. ``half``:
    the path is the left half of a symmetric outline, from the centre line to the centre line.
    """
    points = _points(path)
    mirrored = [(SIZE - x, y) for x, y in points]
    outlines = {"one": [points], "both": [points, mirrored], "half": [points + mirrored[::-1]]}[sides]
    return [[(x * SCALE, y * SCALE) for x, y in outline] for outline in outlines]


def _tone(colour: str, tone: Tone) -> tuple[int, int, int]:
    if isinstance(tone, str):
        colour, tone = tone, 1.0
    red, green, blue = (int(colour[i : i + 2], 16) for i in (1, 3, 5))
    if tone > 1:
        red, green, blue = (channel + (255 - channel) * (tone - 1) for channel in (red, green, blue))
        tone = 1.0
    return round(red * tone), round(green * tone), round(blue * tone)


def _stroke(draw: ImageDraw.ImageDraw, points: Points, fill: object, width: float) -> None:
    """A line with round ends and corners."""
    pixels = max(1, round(width * SCALE))
    draw.line(points, fill=fill, width=pixels, joint="curve")
    radius = pixels / 2
    for x, y in (points[0], points[-1]):
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=fill)


def _dashes(points: Points, length: float = 7, gap: float = 5) -> list[Points]:
    """The polyline cut into dashes."""
    dashes: list[Points] = []
    dash: Points = [points[0]]
    drawing, left = True, length * SCALE
    for (x0, y0), (x1, y1) in zip(points, points[1:], strict=False):
        distance = math.dist((x0, y0), (x1, y1))
        done = 0.0
        while distance - done > left:
            done += left
            point = (x0 + (x1 - x0) * done / distance, y0 + (y1 - y0) * done / distance)
            if drawing:
                dashes.append([*dash, point])
            drawing, dash, left = not drawing, [point], (gap if drawing else length) * SCALE
        left -= distance - done
        dash.append((x1, y1))
    return dashes


def _along(points: Points, step: float = 6) -> list[tuple[float, float, float]]:
    """Points at even distances on the polyline, each with its share of the way from 0 to 1."""
    lengths = [math.dist(start, end) for start, end in zip(points, points[1:], strict=False)]
    total, done = sum(lengths), 0.0
    result = []
    for (x0, y0), (x1, y1), length in zip(points, points[1:], lengths, strict=False):
        pieces = max(1, round(length / step))
        for i in range(pieces):
            t = i / pieces
            result.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, (done + length * t) / total))
        done += length
    return result


class _Canvas:
    """The large canvas: the drawing, and the mask of everything the product covers."""

    def __init__(self, colour: str) -> None:
        self.colour = colour
        self.size = (SIZE * SCALE, SIZE * SCALE)
        self.image = Image.new("RGB", self.size, "white")
        self.product = Image.new("L", self.size, 0)
        self.last_area = self.product

    def draw(self, part: Part) -> None:
        if isinstance(part, Area):
            self._area(part)
        elif isinstance(part, Line):
            self._line(part)
        elif isinstance(part, Fold):
            self._fold(part)
        else:
            draw = ImageDraw.Draw(self.image)
            for x, y in part.centres:
                for radius, tone in ((part.radius + 1.5, 0.5), (part.radius, part.tone)):
                    box = [(value + side * radius) * SCALE for side in (-1, 1) for value in (x, y)]
                    draw.ellipse(box, fill=_tone(self.colour, tone))

    def _area(self, part: Area) -> None:
        self.last_area = Image.new("L", self.size, 0)
        mask, draw = ImageDraw.Draw(self.last_area), ImageDraw.Draw(self.image)
        fill = _tone(self.colour, part.tone)
        contour = tuple(round(channel * 0.74) for channel in fill)
        for outline in _outlines(part.path, part.sides):
            draw.polygon(outline, fill=fill)
            mask.polygon(outline, fill=255)
            _stroke(draw, [*outline, outline[0]], contour, 2.2)
        if part.hole:
            self.product = ImageChops.subtract(self.product, self.last_area)
        else:
            self.product = ImageChops.lighter(self.product, self.last_area)

    def _line(self, part: Line) -> None:
        for outline in _outlines(part.path, part.sides):
            # A mask of the line's own size: full ones would take most of the drawing time.
            margin = round(part.width * SCALE)
            left, top = (round(min(values)) - margin for values in zip(*outline, strict=True))
            right, bottom = (round(max(values)) + margin for values in zip(*outline, strict=True))
            box = (left, top, right, bottom)
            mask = Image.new("L", (right - left, bottom - top), 0)
            draw = ImageDraw.Draw(mask)
            moved = [(x - left, y - top) for x, y in outline]
            for points in _dashes(moved) if part.dash else [moved]:
                _stroke(draw, points, 255, part.width)
            if part.inside:
                mask = ImageChops.multiply(mask, self.last_area.crop(box))
            if part.beyond:
                self.product.paste(255, box, mask)
            self.image.paste(_tone(self.colour, part.tone), box, mask)

    def _fold(self, part: Fold) -> None:
        small = Image.new("L", (SIZE, SIZE), 0)
        draw = ImageDraw.Draw(small)
        for outline in _outlines(part.path, part.sides):
            for x, y, share in _along(outline):  # a brush that fades in and out
                x, y, radius = x / SCALE, y / SCALE, part.width / 2
                fill = round(255 * part.strength * math.sin(math.pi * share) ** 0.8)
                draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=fill)
        self._shade(small.filter(ImageFilter.GaussianBlur(part.width * 0.5)), "white" if part.light else "black")

    def _shade(self, small: Image.Image, colour: str) -> None:
        mask = ImageChops.multiply(small.resize(self.size, Image.Resampling.BILINEAR), self.product)
        self.image.paste(colour, (0, 0), mask)

    def finished(self) -> Image.Image:
        """The picture with light from the upper left and a soft shadow on the white background."""
        across = Image.linear_gradient("L").rotate(90).resize((SIZE, SIZE))
        self._shade(across.point(lambda value: max(0, value - 110) * 0.2), "black")
        self._shade(across.point(lambda value: max(0, 110 - value) * 0.22), "white")
        image = self.image.resize((SIZE, SIZE), Image.Resampling.LANCZOS)
        product = self.product.resize((SIZE, SIZE), Image.Resampling.LANCZOS)
        shadow = ImageChops.offset(product, 7, 12).filter(ImageFilter.GaussianBlur(11))
        background = Image.new("RGB", (SIZE, SIZE), "white")
        background.paste("#3a3f38", (0, 0), shadow.point(lambda value: value * 0.36))
        background.paste(image, (0, 0), product)
        # The drawings and their shadows keep a margin: cut most of it, so the product fills the picture.
        return background.crop((24, 40, 576, 592)).resize((SIZE, SIZE), Image.Resampling.LANCZOS)


@lru_cache(maxsize=64)
def picture(shape: str, colour: str) -> bytes:
    """The drawing ``shape`` (a key of ``SHAPES``) in ``colour`` (``#rrggbb``) on white, as PNG."""
    canvas = _Canvas(colour)
    for part in SHAPES[shape]:
        canvas.draw(part)
    buffer = io.BytesIO()
    canvas.finished().save(buffer, "PNG")
    return buffer.getvalue()


# Drawings --------------------------------------------------------------------------------------------------------

METAL = "#c9b06b"
RUBBER = "#efe9dc"
NAVY = "#2b3a55"
STITCH = "#c98f4a"

# Shared by the tops: the inside of the back at the neck, sleeves and creases.
BACK_NECK = Area("M300 116 C278 116 258 112 244 102 L250 170 L300 172", 0.62, "half")
SHORT_SLEEVES = Area(
    "M176 130 C142 146 112 186 90 232 C108 250 130 262 154 268 C172 256 194 246 214 242 L214 130 Z", 0.96, "both"
)
LONG_SLEEVES = Area(
    "M176 130 C142 146 130 190 122 250 C114 320 104 390 92 456 C106 464 126 468 142 466 C152 400 170 320 214 262 L214 130 Z",
    0.95,
    "both",
)
SLEEVE_FOLDS = Fold("M168 200 C156 250 142 320 130 400", 12, 0.22, "both")
BODY_FOLDS = (
    Fold("M196 250 C214 300 212 380 204 480", 16, 0.2, "both"),
    Fold("M262 300 C256 370 262 430 254 500", 12, 0.13),
    Fold("M352 260 C346 340 356 420 348 500", 14, 0.13),
    Fold("M236 190 C240 260 232 330 236 420", 20, 0.22, light=True),
)
TOP = "C272 152 250 134 244 102 C222 112 198 122 176 130 C186 164 194 200 194 244 C190 330 188 420 186 500 "
TOP_BODY = Area("M300 152 " + TOP + "C224 510 262 512 300 512", 1.0, "half")
NECK_RIB = Line("M244 104 C250 136 272 156 300 156", 0.86, 9, "half")

# Shirts: open collar and button placket.
SHIRT_BODY = Area(
    "M300 168 C278 150 258 126 248 98 C222 110 198 120 176 130 C186 164 194 200 194 244 C190 330 188 420 188 484 "
    "C214 502 260 514 300 510",
    1.0,
    "half",
)
SHIRT_COLLAR = Area("M250 90 C262 112 280 134 300 156 L268 186 C250 160 238 130 236 102 Z", 1.12, "both")
SHIRT_PLACKET = (Line("M289 168 L289 510", 0.8, 2), Line("M311 168 L311 510", 0.8, 2))
SHIRT_BUTTONS = Dots(tuple((300, y) for y in range(196, 500, 52)), 4.5, 1.5)
SHIRT_CUFFS = Line("M97 426 C114 434 132 436 147 434", 0.78, 2.5, "both")

# Coats and jackets: an open front with lapels over the lining.
COAT_SLEEVES = Area(
    "M172 120 C136 138 124 186 116 250 C108 320 98 396 88 462 C104 472 128 476 146 472 C156 404 174 320 214 262 L214 120 Z",
    0.94,
    "both",
)

JEANS = (
    Area(
        "M300 84 L196 84 C190 130 182 190 180 250 C178 340 178 430 182 520 C208 526 238 526 262 520 C272 420 284 320 "
        "300 232",
        1.0,
        "half",
    ),
    Area("M300 84 L196 84 L193 108 C230 114 270 116 300 116", 0.92, "half"),
)

# fmt: off
SHAPES: dict[str, list[Part]] = {
    "tee": [
        BACK_NECK, SHORT_SLEEVES, Line("M98 224 C116 240 136 252 160 258", 0.8, 2, "both", dash=True),
        TOP_BODY, NECK_RIB, Line("M190 488 C230 500 370 500 410 488", 0.8, 2, dash=True), *BODY_FOLDS,
    ],
    "breton": [
        BACK_NECK, SHORT_SLEEVES,
        *(Line(f"M{60 + 9 * i} {212 - 23 * i} C{90 + 9 * i} {240 - 22 * i} {130 + 8 * i} {256 - 20 * i} 200 {266 - 21 * i}",
               NAVY, 9, "both", inside=True) for i in range(5)),
        TOP_BODY,
        *(Line(f"M160 {y} C230 {y + 9} 370 {y + 9} 440 {y}", NAVY, 11, inside=True) for y in range(176, 510, 30)),
        NECK_RIB, *BODY_FOLDS,
    ],
    "tank": [
        Area("M300 130 C280 130 258 120 246 92 L262 190 L300 200", 0.62, "half"),
        Area("M300 186 C268 184 248 150 244 86 L212 86 C212 150 208 206 186 236 C190 330 188 420 184 504 "
             "C224 514 262 516 300 516", 1.0, "half"),
        *(Line(f"M{x} 90 L{x + (300 - x) * -0.03:.0f} 520", 0.87, 2.5, inside=True) for x in range(192, 412, 12)),
        Line("M244 88 C248 152 268 188 300 190", 0.8, 8, "half"),
        Line("M212 88 C212 150 208 206 188 236", 0.8, 7, "both"), *BODY_FOLDS,
    ],
    "shirt": [
        BACK_NECK, LONG_SLEEVES, SHIRT_CUFFS, SLEEVE_FOLDS, SHIRT_BODY, *SHIRT_PLACKET,
        Area("M326 236 L382 236 L382 292 L354 306 L326 292 Z", 1.05), SHIRT_COLLAR, SHIRT_BUTTONS, *BODY_FOLDS,
    ],
    "blouse": [
        Area("M300 120 C276 120 256 112 244 100 L262 240 L300 280", 0.6, "half"),
        Area("M176 130 C140 150 120 200 108 270 C98 330 82 380 88 430 C104 444 128 446 146 438 C166 380 182 310 214 262 L214 130 Z",
             0.95, "both"),
        Line("M92 416 C108 428 130 430 148 422", 0.76, 3, "both"), SLEEVE_FOLDS,
        Area("M352 100 C378 112 402 122 424 130 C414 164 406 200 406 244 C402 290 398 330 396 356 L244 372 "
             "C290 310 334 220 352 100 Z", 0.96),
        Area("M248 100 C222 112 198 122 176 130 C186 164 194 200 194 244 C198 290 202 330 204 356 L388 372 "
             "C318 320 266 230 248 100 Z"),
        Area("M204 356 L396 356 C404 410 412 450 416 494 C340 516 260 516 184 494 C188 450 196 410 204 356 Z"),
        Line("M204 356 C260 366 340 366 396 356", 0.74, 14),
        Area("M378 352 C404 372 420 410 424 450 L404 456 C398 420 386 390 368 366 Z", 0.9),
        Area("M372 358 C376 390 374 430 362 462 L342 454 C354 424 358 392 356 362 Z", 0.86),
        *(Fold(f"M{x} 376 C{x - 4} 420 {x - 10} 460 {x - 14} 500", 9, 0.22) for x in (230, 262, 298, 330)),
        Fold("M250 170 C280 250 320 310 370 350", 14, 0.2),
    ],
    "hoodie": [
        LONG_SLEEVES, SLEEVE_FOLDS, Line("M96 436 C114 444 132 446 148 444", 0.76, 3, "both"),
        Area("M300 60 C246 58 214 92 222 146 L300 210", 0.96, "half"),
        Area("M300 84 C264 84 246 110 252 146 C264 168 282 180 300 190", 0.55, "half"),
        Area("M300 196 C268 190 240 168 222 128 C206 126 190 126 176 130 C186 164 194 200 194 244 C190 330 188 420 188 478 "
             "C224 486 262 488 300 488", 1.0, "half"),
        Area("M188 478 C260 490 340 490 412 478 L408 514 C340 524 260 524 192 514 Z", 0.9),
        *(Line(f"M{x} 480 L{x} 524", 0.78, 2, inside=True) for x in range(200, 410, 9)),
        Area("M236 346 L364 346 L396 424 L396 462 C330 470 270 470 204 462 L204 424 Z", 1.03),
        Line("M244 352 L212 424", 0.76, 2, "both", dash=True),
        Line("M276 196 C270 230 274 260 270 292", RUBBER, 6, "both"), *BODY_FOLDS,
    ],
    "jumper": [
        BACK_NECK, LONG_SLEEVES, SLEEVE_FOLDS, Line("M97 430 C114 438 132 440 147 438", 0.76, 3, "both"), TOP_BODY,
        *(Line(f"M{x} 480 L{x} 514", 0.8, 2.5, inside=True) for x in range(190, 414, 9)),
        Line("M187 480 C240 490 360 490 413 480", 0.8, 2.5),
        Line("M244 106 C250 140 272 160 300 160", 0.84, 16, "half"), *BODY_FOLDS,
    ],
    "turtleneck": [
        LONG_SLEEVES, SLEEVE_FOLDS, Line("M97 430 C114 438 132 440 147 438", 0.76, 3, "both"),
        Area("M300 138 C276 138 256 128 244 104 C222 114 198 122 176 130 C186 164 194 200 194 244 C190 330 188 420 186 500 "
             "C224 510 262 512 300 512", 1.0, "half"),
        *(Line(f"M{x} 480 L{x} 514", 0.8, 2.5, inside=True) for x in range(190, 414, 9)),
        Line("M187 480 C240 490 360 490 413 480", 0.8, 2.5),
        Area("M300 58 C276 58 256 60 248 66 C244 96 242 116 240 128 C258 146 280 152 300 152", 1.05, "half"),
        *(Line(f"M{x} 62 L{300 + (x - 300) * 1.12:.0f} 152", 0.86, 2.5, inside=True) for x in range(256, 350, 9)),
        Fold("M242 118 C260 134 340 134 358 118", 10, 0.3), *BODY_FOLDS,
    ],
    "cable": [
        BACK_NECK, LONG_SLEEVES, SLEEVE_FOLDS, Line("M97 430 C114 438 132 440 147 438", 0.76, 3, "both"), TOP_BODY,
        *(Line(f"M{x - 12} {y} C{x - 12} {y + 14} {x + 12} {y + 14} {x + 12} {y + 28}", 0.76, 5, inside=True)
          for x in (240, 300, 360) for y in range(176, 470, 28)),
        *(Line(f"M{x + 12} {y} C{x + 12} {y + 14} {x - 12} {y + 14} {x - 12} {y + 28}", 0.86, 4, inside=True)
          for x in (240, 300, 360) for y in range(176, 470, 28)),
        *(Line(f"M{x} 150 L{x} 480", 0.84, 2.5, inside=True) for x in (216, 264, 276, 324, 336, 384)),
        *(Line(f"M{x} 482 L{x} 514", 0.78, 2.5, inside=True) for x in range(190, 414, 9)),
        Line("M187 480 C240 490 360 490 413 480", 0.8, 2.5),
        Line("M244 106 C250 140 272 160 300 160", 0.84, 16, "half"), *BODY_FOLDS,
    ],
    "cardigan": [
        BACK_NECK, Area("M300 120 L240 120 L250 300 L300 340", 0.55, "half"), LONG_SLEEVES, SLEEVE_FOLDS,
        Line("M97 430 C114 438 132 440 147 438", 0.76, 3, "both"),
        Area("M244 102 C222 112 198 122 176 130 C186 164 194 200 194 244 C190 330 188 420 186 500 C224 510 270 514 310 512 "
             "L310 320 C276 270 252 190 244 102 Z"),
        Area("M356 102 C378 112 402 122 424 130 C414 164 406 200 406 244 C410 330 412 420 414 500 C380 510 340 514 290 512 "
             "L290 320 C324 270 348 190 356 102 Z"),
        Line("M246 104 C254 190 276 266 300 318", 0.84, 15, "both"), Line("M300 318 L300 508", 0.84, 18),
        Dots(tuple((300, y) for y in range(340, 500, 38)), 6, 1.35),
        Line("M206 400 L262 404", 0.7, 4, "both"), *BODY_FOLDS,
    ],
    "overcoat": [
        Area("M300 100 C276 100 256 96 246 88 L256 260 L300 300", 0.5, "half"), COAT_SLEEVES, SLEEVE_FOLDS,
        Area("M352 84 C378 100 404 110 428 120 C416 160 406 200 406 250 C416 350 426 450 432 540 C390 550 340 552 288 550 "
             "L288 300 Z", 0.97),
        Area("M248 84 C222 100 196 110 172 120 C184 160 194 200 194 250 C184 350 174 450 168 540 C210 550 270 554 320 552 "
             "L320 300 Z"),
        Area("M362 82 C350 150 330 230 292 300 L330 296 C360 250 384 200 392 166 L370 164 L384 132 Z", 1.1),
        Area("M238 82 C250 150 274 230 320 300 L270 296 C240 250 216 200 208 166 L230 164 L216 132 Z", 1.13),
        Dots(((302, 330), (302, 392), (302, 454)), 7, 0.62),
        Area("M194 382 L262 388 L260 406 L193 400 Z", 1.05), Area("M406 382 L346 388 L348 406 L407 400 Z", 1.02),
        Line("M318 300 L318 550", 0.7, 2),
        Fold("M212 270 C214 360 206 450 200 540", 18, 0.24), Fold("M392 270 C388 360 394 450 402 540", 18, 0.24),
        Fold("M250 320 C246 400 244 470 240 545", 18, 0.16, light=True),
    ],
    "trench": [
        Area("M300 100 C276 100 256 96 246 88 L256 240 L300 260", 0.5, "half"), COAT_SLEEVES, SLEEVE_FOLDS,
        Line("M94 420 C114 428 134 432 152 428", 0.7, 9, "both"),
        Area("M352 84 C378 100 404 110 428 120 C416 160 406 200 404 250 L396 330 C412 400 428 470 438 536 C390 550 340 552 "
             "288 550 L288 240 Z", 0.97),
        Area("M248 84 C222 100 196 110 172 120 C184 160 194 200 196 250 L204 330 C188 400 172 470 162 536 C210 550 280 554 "
             "340 552 L340 240 Z"),
        Line("M172 122 C190 170 220 200 262 212", 0.76, 2.5, "both"),
        Area("M362 80 C352 140 340 196 318 250 L362 238 C382 204 394 170 400 144 L372 150 L386 124 Z", 1.08),
        Area("M238 80 C250 140 274 200 338 262 L272 244 C238 210 214 176 202 144 L230 150 L214 124 Z", 1.12),
        Dots(((270, 284), (326, 284), (270, 400), (326, 400), (272, 450), (328, 450)), 6.5, 0.5),
        Area("M200 318 L400 318 L398 348 L202 348 Z", 0.88),
        Area("M318 310 L354 310 L354 356 L318 356 Z", 0.6), Area("M325 317 L347 317 L347 349 L325 349 Z", 0.88),
        Area("M330 348 C340 390 336 420 322 452 L300 444 C312 416 314 384 308 348 Z", 0.84),
        Line("M340 360 L340 550", 0.72, 2),
        Fold("M214 360 C208 420 200 480 192 540", 18, 0.26), Fold("M388 360 C396 420 402 480 410 540", 18, 0.26),
        Fold("M250 366 C246 430 242 480 236 545", 16, 0.18, light=True),
    ],
    "raincoat": [
        COAT_SLEEVES, SLEEVE_FOLDS, Line("M95 432 C114 440 134 444 150 440", 0.72, 3, "both"),
        Area("M300 58 C244 56 212 92 222 142 L300 206", 0.96, "half"),
        Area("M300 84 C264 84 246 110 252 146 C264 168 282 180 300 190", "#3b4658", "half"),
        Area("M300 196 C268 190 240 168 222 124 C206 122 190 116 172 120 C184 160 194 200 194 250 C188 340 182 430 178 512 "
             "C218 522 262 524 300 524", 1.0, "half"),
        Line("M286 196 L286 522", 0.76, 2.5), Line("M314 196 L314 522", 0.76, 2.5),
        Dots(tuple((300, y) for y in range(222, 510, 56)), 6, "#f2ede2"),
        Area("M204 372 L270 378 L268 408 L203 402 Z", 1.08, "both"),
        Line("M276 192 C270 216 274 236 268 256", RUBBER, 5, "both"),
        Line("M181 496 C250 508 350 508 419 496", 0.76, 2, dash=True), *BODY_FOLDS,
    ],
    "denim-jacket": [
        Area("M300 116 C278 116 258 112 244 98 L256 190 L300 200", 0.5, "half"), LONG_SLEEVES, SLEEVE_FOLDS,
        Line("M97 428 C114 436 132 438 147 436", STITCH, 2, "both", dash=True),
        Area("M300 176 C278 156 256 130 246 98 C222 110 198 120 176 130 C186 164 194 200 194 244 C194 310 196 370 198 424 "
             "C230 432 266 434 300 434", 1.0, "half"),
        Area("M198 424 C260 436 340 436 402 424 L400 460 C340 470 260 470 200 460 Z", 0.92),
        Line("M184 214 C226 222 264 224 290 224", STITCH, 2, "both", dash=True),
        Line("M212 296 L228 424", STITCH, 2, "both", dash=True), Line("M268 296 L256 428", STITCH, 2, "both", dash=True),
        Area("M210 224 L272 226 L272 250 L241 266 L210 248 Z", 1.1, "both"),
        Line("M286 176 L286 464", STITCH, 2, dash=True), Line("M314 176 L314 464", STITCH, 2, dash=True),
        Area("M250 88 C262 112 280 136 300 160 L262 188 C244 160 232 130 232 102 Z", 1.14, "both"),
        Dots(((241, 246), (359, 246), *((300, y) for y in range(196, 460, 50))), 5, METAL),
        Fold("M200 250 C210 310 208 370 208 420", 14, 0.2, "both"),
        Fold("M240 280 C244 330 240 380 242 420", 18, 0.16, light=True),
    ],
    "vest": [
        Area("M300 116 C278 116 258 112 244 92 L250 180 L300 190", 0.5, "half"),
        Area("M300 140 C276 134 254 118 242 96 L198 112 C206 160 204 206 184 244 C188 330 186 420 184 500 C224 510 262 512 "
             "300 512", 1.0, "half"),
        *(Line(f"M150 {y} C230 {y + 12} 370 {y + 12} 450 {y}", 0.74, 3, inside=True) for y in range(160, 500, 42)),
        *(Fold(f"M170 {y} C240 {y + 11} 360 {y + 11} 430 {y}", 13, 0.24) for y in range(168, 500, 42)),
        *(Fold(f"M200 {y} C240 {y + 8} 280 {y + 10} 292 {y + 10}", 11, 0.26, "both", light=True) for y in range(146, 480, 42)),
        Area("M300 84 C276 84 256 82 246 84 C240 100 238 114 240 126 C258 144 280 152 300 152", 0.96, "half"),
        Line("M300 90 L300 510", 0.5, 7), Line("M300 96 L300 506", METAL, 2.5, dash=True),
        Line("M198 114 C206 160 204 206 186 242", 0.72, 7, "both"),
        Line("M206 392 L250 420", 0.55, 4, "both"),
    ],
    "dress": [
        Area("M300 126 C282 126 266 116 258 96 L262 160 L300 170", 0.6, "half"),
        Area("M300 160 C272 150 258 120 256 74 L240 74 C240 110 226 140 212 158 C224 190 232 214 234 246 L300 252", 1.0, "half"),
        Area("M300 246 L234 242 C214 330 170 430 128 516 C180 536 240 544 300 544", 1.0, "half"),
        Area("M234 236 L366 236 L367 260 L233 260 Z", 0.86),
        Line("M134 502 C190 522 410 522 466 502", 0.8, 2, dash=True),
        Fold("M262 262 C244 350 212 440 186 524", 18, 0.26, "both"), Fold("M290 262 C284 350 268 450 254 540", 13, 0.2),
        Fold("M318 262 C326 350 342 450 352 536", 13, 0.2), Fold("M246 270 C224 350 190 430 160 510", 16, 0.26, light=True),
        Fold("M280 270 C270 360 246 450 228 530", 12, 0.18, light=True), Fold("M236 190 C250 210 256 226 258 240", 10, 0.2, "both"),
    ],
    "shirt-dress": [
        BACK_NECK,
        Area("M182 128 C150 146 126 180 108 222 C126 240 150 252 172 256 C186 246 204 238 224 236 L214 128 Z", 0.96, "both"),
        Line("M118 214 C136 230 158 242 180 246", 0.78, 2.5, "both"),
        Area("M300 168 C278 150 258 126 248 98 C222 110 200 120 182 128 C194 170 214 220 220 276 L300 284", 1.0, "half"),
        Area("M300 276 L220 272 C206 350 178 440 156 516 C204 534 252 540 300 540", 1.0, "half"),
        Line("M289 168 L289 540", 0.8, 2), Line("M311 168 L311 540", 0.8, 2), SHIRT_COLLAR,
        Dots(tuple((300, y) for y in (196, 236, 320, 368, 416, 464)), 4.5, 1.5),
        Area("M218 264 L382 264 L383 290 L217 290 Z", 0.84),
        Area("M304 284 C322 320 326 356 318 392 L302 386 C306 354 302 322 288 290 Z", 0.8),
        Fold("M250 294 C240 370 220 450 204 526", 16, 0.24, "both"), Fold("M336 294 C342 370 352 450 360 530", 12, 0.16),
        Fold("M232 296 C218 370 200 440 184 510", 14, 0.24, light=True),
    ],
    "pleated-skirt": [
        Area("M300 116 L206 116 L202 148 C184 270 142 390 112 494 L144 506 L160 498 L192 512 L212 502 L244 516 L264 505 "
             "L300 518", 1.0, "half"),
        *(Line(f"M{300 + (x - 300) * 0.44:.0f} 146 L{x} 520", 0.72, 3, inside=True) for x in range(100, 520, 40)),
        *(Fold(f"M{300 + (x - 293) * 0.44:.0f} 150 L{x + 9} 520", 15, 0.27) for x in range(100, 520, 40)),
        *(Fold(f"M{300 + (x - 300) * 0.44 - 6:.0f} 150 L{x - 11} 520", 9, 0.28, light=True) for x in range(100, 520, 40)),
        Area("M206 112 L394 112 L398 150 L202 150 Z", 0.88),
    ],
    "mini-skirt": [
        Area("M300 130 L200 130 C188 200 168 320 156 440 C204 454 252 458 300 458", 1.0, "half"),
        Area("M300 130 L200 130 L194 166 C230 172 270 174 300 174", 0.9, "half"),
        Line("M300 174 L300 458", 1.35, 2, dash=True), Line("M312 174 L312 456", 1.35, 2, dash=True),
        Line("M194 178 C200 214 222 234 256 236 L258 176", 1.35, 2, "both", dash=True),
        Line("M158 426 C210 440 390 440 442 426", 1.35, 2, dash=True),
        *(Area(f"M{x} 124 L{x + 13} 124 L{x + 13} 176 L{x} 176 Z", 1.1) for x in (222, 365)),
        Dots(((306, 152),), 8, METAL),
        Fold("M222 250 C214 320 206 390 202 440", 18, 0.24, "both"), Fold("M262 250 C258 320 256 390 252 440", 22, 0.2, light=True),
    ],
    "jeans": [
        *JEANS, Line("M300 116 L300 232", 0.6, 3), Line("M312 116 C318 160 316 190 302 214", STITCH, 2, dash=True),
        Line("M192 122 C196 152 214 170 250 172 L254 116", STITCH, 2, "both", dash=True),
        Line("M190 96 C240 104 360 104 410 96", STITCH, 2, dash=True),
        Line("M188 130 C186 260 186 400 190 520", STITCH, 2, "both", dash=True),
        Line("M184 508 C210 514 240 514 262 508", STITCH, 2, "both", dash=True),
        *(Area(f"M{x} 78 L{x + 12} 78 L{x + 12} 122 L{x} 122 Z", 1.05) for x in (218, 370)),
        Dots(((300, 100),), 7, METAL),
        Fold("M222 210 C218 300 220 400 222 500", 30, 0.28, "both", light=True),
        Fold("M284 240 C264 320 256 410 252 510", 14, 0.28, "both"), Fold("M226 356 C240 364 254 362 266 354", 10, 0.25, "both"),
    ],
    "chino": [
        *JEANS, Line("M300 116 L300 232", 0.68, 2.5), Line("M202 118 L188 196", 0.66, 3.5, "both"),
        Line("M314 116 C320 160 316 190 302 212", 0.76, 2),
        *(Area(f"M{x} 78 L{x + 12} 78 L{x + 12} 122 L{x} 122 Z", 1.06) for x in (222, 366)),
        Dots(((300, 100),), 6, 0.6), Line("M184 500 C210 506 240 506 262 500", 0.76, 2, "both"),
        Line("M228 124 C222 250 220 390 222 512", 0.8, 2.5, "both"),
        Fold("M214 220 C208 310 208 400 208 500", 22, 0.26, "both", light=True),
        Fold("M284 240 C264 320 256 410 252 510", 14, 0.26, "both"),
    ],
    "wide-trousers": [
        Area("M300 84 L206 84 C196 140 180 220 168 300 C156 380 144 450 138 520 C186 532 240 532 278 522 C286 420 292 320 "
             "300 236", 1.0, "half"),
        Area("M300 84 L206 84 L202 112 C236 118 270 120 300 120", 0.9, "half"),
        Line("M300 120 L300 236", 0.7, 2.5), Line("M212 118 L196 190", 0.66, 3.5, "both"),
        *(Line(f"M{x} 120 L{x - 3} 176", 0.7, 2.5, "both") for x in (246, 262)),
        Line("M284 96 C268 130 262 160 268 196", RUBBER, 5, "both"),
        Line("M142 504 C188 516 240 516 279 508", 0.8, 2, "both", dash=True),
        Fold("M246 180 C230 290 214 400 204 524", 14, 0.28, "both"), Fold("M284 250 C272 340 262 430 256 524", 14, 0.22, "both"),
        Fold("M224 170 C206 280 186 390 170 510", 18, 0.26, "both", light=True),
    ],
    "sneaker": [
        Area("M112 262 C140 276 176 272 200 254 C230 262 252 286 284 306 C330 332 400 340 452 356 C486 368 502 388 504 414 "
             "L96 414 C98 360 104 310 112 262 Z"),
        Area("M112 262 C140 276 176 272 200 254 L206 268 C180 288 140 292 110 280 Z", 0.7),
        Area("M452 356 C486 368 502 388 504 414 L398 414 C398 384 416 360 452 356 Z", 1.2),
        Area("M200 254 C230 262 252 286 284 306 C318 324 360 332 398 342 L376 372 C320 362 262 336 214 290 Z", 0.92),
        *(Line(f"M{x} {y} L{x - 22} {y + 32}", "#fbfaf6", 8) for x, y in ((248, 282), (278, 300), (308, 314), (340, 324), (370, 332))),
        *(Line(f"M{x} {y} L{x - 22} {y + 32}", 0.66, 1.5) for x, y in ((254, 284), (284, 302), (314, 316), (346, 326))),
        Area("M108 300 L140 300 L144 414 L96 414 Z", 0.86),
        Line("M148 300 C160 350 200 380 260 400", 0.76, 2, dash=True), Line("M380 376 C376 390 374 402 374 414", 0.76, 2, dash=True),
        Area("M92 408 C220 414 380 414 506 408 C512 424 510 440 500 450 C380 456 220 456 100 450 C90 440 88 424 92 408 Z", RUBBER),
        Line("M94 424 C220 430 380 430 508 424", "#b5503f", 4),
        Fold("M160 320 C220 370 300 390 380 396", 22, 0.16),
    ],
    "runner": [
        Area("M104 244 C116 262 152 268 190 250 C222 262 246 292 284 308 C336 330 410 336 460 362 C492 380 504 398 502 416 "
             "L100 416 C104 360 92 300 104 244 Z"),
        Area("M104 244 C116 262 152 268 190 250 L198 266 C168 288 126 290 102 272 Z", 0.6),
        Area("M430 350 C480 366 504 390 502 416 L392 416 C392 384 404 360 430 350 Z", 0.72),
        Area("M98 320 C130 322 150 340 158 380 L170 416 L100 416 Z", 0.72),
        Area("M196 262 C226 274 250 298 284 312 C314 324 350 330 386 338 L368 366 C314 356 258 334 212 294 Z", 0.8),
        *(Line(f"M{x} {y} L{x - 18} {y + 30}", "#e8c25a", 6) for x, y in ((244, 288), (272, 304), (302, 316), (334, 325), (362, 332))),
        Area("M180 404 C214 372 246 346 268 338 L288 346 C262 364 236 388 220 410 Z", "#e8c25a"),
        Area("M240 408 C268 382 294 362 314 354 L332 360 C310 376 290 394 278 412 Z", "#e8c25a"),
        Area("M94 404 C180 420 260 396 340 408 C400 418 460 408 508 404 C520 424 508 444 488 448 L112 450 C88 444 84 420 94 404 Z",
             RUBBER),
        Area("M106 446 L496 444 L488 462 L468 454 L448 464 L424 454 L400 464 L376 454 L352 464 L328 454 L304 464 L280 454 "
             "L256 464 L232 454 L208 464 L184 454 L160 464 L136 454 L116 462 Z", "#3a3d3a"),
    ],
    "boot": [
        Area("M176 96 C220 106 268 106 312 96 C308 180 306 240 318 290 C344 332 420 336 468 366 C500 386 508 408 506 436 "
             "L156 436 C164 330 184 210 176 96 Z"),
        Area("M176 96 C220 106 268 106 312 96 L312 112 C268 122 220 122 178 112 Z", 0.62),
        Area("M212 118 C232 122 258 122 280 118 C278 190 274 250 262 304 C244 312 230 306 224 296 C222 240 220 180 212 118 Z", 0.5),
        *(Line(f"M{x} 122 L{x + (243 - x) * 0.3:.0f} 302", 0.7, 1.8, inside=True) for x in range(214, 284, 8)),
        Area("M178 92 C180 70 196 66 200 78 L198 110 L182 106 Z", 0.8),
        Line("M264 306 C290 344 330 366 372 434", 0.72, 2.5), Line("M224 298 C206 340 196 390 194 434", 0.72, 2.5),
        Area("M152 430 L508 430 C512 442 508 452 500 456 L262 456 L258 480 L150 480 C148 462 150 446 152 430 Z", 0.42),
        Line("M156 440 L506 440", 0.9, 2, dash=True),
        Fold("M330 330 C390 344 440 360 480 392", 18, 0.3, light=True), Fold("M194 130 C198 220 188 320 176 420", 16, 0.18, light=True),
        Fold("M300 130 C296 220 300 270 322 320", 18, 0.26),
    ],
    "loafer": [
        Area("M98 330 C130 320 160 318 190 322 C220 344 260 346 300 330 C352 334 420 344 466 366 C500 384 510 404 506 424 L92 424 "
             "C88 390 90 356 98 330 Z"),
        Area("M98 330 C130 320 160 318 190 322 C220 344 260 346 300 330 L312 338 C262 366 206 362 180 340 C150 336 124 340 98 348 Z", 0.55),
        Area("M300 330 C352 334 420 344 466 366 C440 364 420 372 408 390 C370 372 330 362 288 364 C286 350 290 338 300 330 Z", 1.1),
        Area("M286 344 C310 336 340 346 356 372 C362 388 358 400 350 410 L282 400 C278 380 278 360 286 344 Z", 0.86),
        Area("M296 368 L340 376 L336 388 L294 380 Z", 0.55),
        Line("M288 366 C340 364 384 376 410 396 C416 404 416 414 414 422", 0.7, 2.5, dash=True),
        Line("M150 344 C150 370 146 400 146 422", 0.7, 2.5),
        Area("M88 418 L508 418 C514 430 510 440 502 444 L190 444 L188 462 L90 462 C86 446 86 430 88 418 Z", 0.42),
        Fold("M420 370 C460 376 486 392 496 410", 14, 0.3, light=True), Fold("M170 380 C230 400 260 404 280 404", 20, 0.18),
    ],
    "espadrille": [
        Area("M98 344 C120 326 150 322 180 330 C214 352 264 352 306 330 C366 328 430 344 470 366 C500 384 508 398 506 412 L92 412 "
             "C88 384 90 362 98 344 Z"),
        Area("M98 344 C120 326 150 322 180 330 C214 352 264 352 306 330 L316 340 C264 372 200 368 172 346 C146 340 122 346 100 362 Z", 0.55),
        Line("M306 334 C300 356 302 384 312 410", 0.72, 3, dash=True), Line("M160 346 C156 366 154 390 154 410", 0.72, 3),
        Area("M88 402 C220 412 380 412 508 402 C516 420 514 440 504 450 C380 458 220 458 96 450 C84 440 82 420 88 402 Z", "#d9bf8c"),
        *(Line(f"M80 {y} C220 {y + 9} 380 {y + 9} 520 {y}", "#b4955c", 2, inside=True) for y in (416, 428, 440)),
        *(Line(f"M{x} 400 L{x - 10} 460", "#b4955c", 2, inside=True) for x in range(94, 526, 13)),
        *(Line(f"M{x} {405 + (1 - ((x - 300) / 210) ** 2) * 6:.0f} L{x + 5} {393 + (1 - ((x - 300) / 210) ** 2) * 6:.0f}", "#f1e6cf", 3)
          for x in range(100, 504, 14)),
        Fold("M360 344 C420 350 470 372 494 396", 16, 0.26, light=True), Fold("M180 384 C230 398 270 398 300 392", 18, 0.2),
    ],
    "tote": [
        Line("M218 230 C216 60 384 60 382 230", 0.62, 21, beyond=True), Line("M218 230 C216 60 384 60 382 230", 0.8, 17, beyond=True),
        Area("M300 206 L152 206 C146 310 140 410 136 512 C190 522 246 524 300 524", 1.0, "half"),
        Line("M150 230 L450 230", 0.76, 2, dash=True),
        Line("M218 300 C214 50 386 50 382 300", 0.78, 20, beyond=True), Line("M218 300 C214 50 386 50 382 300", 0.95, 16, beyond=True),
        *(Area(f"M{x} 276 L{x + 22} 276 L{x + 22} 304 L{x} 304 Z", 0.95) for x in (207, 371)),
        *(Line(f"M{x} 280 L{x + 14} 300 M{x + 14} 280 L{x} 300", 0.6, 1.8) for x in (211, 375)),
        Area("M300 350 C322 322 366 340 352 378 C344 402 318 416 300 434 C282 416 256 402 248 378 C234 340 278 322 300 350 Z", "#b5503f"),
        Fold("M190 250 C176 340 178 430 164 510", 20, 0.2), Fold("M420 250 C410 330 420 430 424 510", 22, 0.22),
        Fold("M230 440 C260 470 340 470 380 450", 18, 0.14), Fold("M222 320 C212 400 214 460 206 512", 18, 0.24, light=True),
    ],
    "scarf": [
        Area("M344 150 C378 260 392 380 386 506 L304 512 C312 390 300 270 268 170 Z", 0.88),
        Area("M256 160 C224 270 206 390 214 536 L298 532 C296 410 312 290 340 190 Z"),
        *(Line(f"M200 {y} L310 {y - 2}", 1.35, 5, inside=True) for y in (452, 470, 488)),
        Area("M300 72 C234 70 196 100 200 146 C206 196 256 224 300 224 C344 224 394 196 400 146 C404 100 366 70 300 72 Z"),
        Area("M300 96 C256 96 232 112 236 134 C244 156 276 164 300 164 C324 164 356 156 364 134 C368 112 344 96 300 96 Z", 0.5),
        Line("M206 160 C240 206 360 206 394 160", 0.76, 3), Line("M218 186 C250 216 340 220 380 190", 0.8, 2.5),
        *(Line(f"M{x} 534 L{x - 3} 566", 0.8, 4, beyond=True) for x in range(218, 300, 10)),
        *(Line(f"M{x} 510 L{x + 2} 540", 0.72, 4, beyond=True) for x in range(308, 388, 10)),
        Fold("M282 220 C252 320 240 420 244 530", 14, 0.24), Fold("M250 220 C234 320 226 420 230 530", 12, 0.24, light=True),
        Fold("M340 240 C354 330 352 420 346 500", 14, 0.24), Fold("M222 130 C236 190 364 190 378 130", 12, 0.22, light=True),
    ],
    "beanie": [
        Area("M300 92 C274 66 232 84 242 120 C246 140 354 140 358 120 C368 84 326 66 300 92 Z", 0.95),
        *(Line(f"M300 114 L{x} {y}", 0.78, 4) for x, y in ((256, 92), (270, 82), (286, 80), (314, 80), (330, 82), (344, 92), (250, 110), (350, 110))),
        Area("M300 126 C200 126 140 216 136 372 C240 392 360 392 464 372 C460 216 400 126 300 126 Z"),
        *(Line(f"M300 128 C{300 + (x - 300) * 0.8:.0f} 150 {x} 250 {x} 392", 0.8, 3.5, inside=True) for x in range(144, 470, 24)),
        Area("M122 356 C240 382 360 382 478 356 C486 390 486 424 478 452 C360 478 240 478 122 452 C114 424 114 390 122 356 Z", 1.06),
        *(Line(f"M{x} 350 L{x} 480", 0.82, 5, inside=True) for x in range(126, 480, 16)),
        Fold("M130 352 C240 380 360 380 470 352", 14, 0.3), Fold("M226 170 C196 220 180 290 176 350", 24, 0.2, light=True),
    ],
    "hat": [
        Area("M300 372 C170 366 74 380 62 412 C58 446 170 472 300 472 C430 472 542 446 538 412 C526 380 430 366 300 372 Z"),
        *(Line(f"M{300 - 220 + i * 20} {414} C{300 - 210 + i * 20} {426 + i * 5} {300 + 210 - i * 20} {426 + i * 5} {300 + 220 - i * 20} 414", 0.84, 2)
          for i in range(0, 5)),
        Line("M82 420 C160 460 440 460 518 420", 0.84, 2),
        Area("M190 398 C184 300 200 200 238 184 C262 176 280 196 300 196 C320 196 338 176 362 184 C400 200 416 300 410 398 "
             "C350 414 250 414 190 398 Z", 1.05),
        *(Line(f"M170 {y} C240 {y + 14} 360 {y + 14} 430 {y}", 0.86, 2, inside=True) for y in range(206, 350, 13)),
        *(Line(f"M{x} 180 L{300 + (x - 300) * 1.15:.0f} 400", 0.9, 1.6, inside=True) for x in range(204, 400, 13)),
        Area("M190 346 C250 362 350 362 410 346 L411 398 C350 414 250 414 189 398 Z", NAVY),
        Fold("M300 200 C296 230 298 260 300 290", 22, 0.2), Fold("M190 404 C250 420 350 420 414 404", 14, 0.35),
        Fold("M232 210 C216 260 212 300 210 340", 20, 0.26, light=True),
    ],
    "belt": [
        Area("M300 150 C170 150 92 206 92 290 C92 374 170 430 300 430 C430 430 508 374 508 290 C508 206 430 150 300 150 Z", 0.62),
        Area("M300 176 C186 176 118 222 118 282 C118 340 186 388 300 388 C414 388 482 340 482 282 C482 222 414 176 300 176 Z", hole=True),
        Area("M92 286 C98 362 180 406 300 406 C420 406 502 362 508 286 C516 296 516 318 512 342 C496 424 410 470 300 470 "
             "C190 470 104 424 88 342 C84 318 84 296 92 286 Z"),
        Line("M96 304 C112 376 190 418 300 418 C410 418 488 376 504 304", 0.7, 2, dash=True),
        Line("M94 340 C112 412 192 458 300 458 C408 458 488 412 506 340", 0.7, 2, dash=True),
        Dots(((372, 430), (400, 423), (427, 413), (453, 399)), 4, 0.3),
        Area("M236 392 L322 396 L322 482 L236 478 Z", METAL), Area("M252 408 L306 411 L306 466 L252 463 Z", 0.92),
        Line("M256 436 L320 440", METAL, 8), Area("M196 384 L216 389 L216 468 L196 463 Z", 0.8),
        Fold("M130 370 C170 420 200 436 230 440", 16, 0.26, light=True),
    ],
    "socks": [
        *(part for dx, tone in ((96, 0.8), (48, 0.9), (0, 1.0)) for part in (
            Area(f"M{154 + dx} 90 L{252 + dx} 90 C{254 + dx} 180 {250 + dx} 270 {258 + dx} 336 C{290 + dx} 372 {340 + dx} 392 {372 + dx} 424 "
                 f"C{390 + dx} 450 {376 + dx} 488 {340 + dx} 490 C{270 + dx} 488 {190 + dx} 452 {160 + dx} 398 C{146 + dx} 366 {156 + dx} 200 {154 + dx} 90 Z",
                 tone),
            *(Line(f"M{x + dx} 92 L{x + dx} 138", tone * 0.8, 3) for x in range(164, 250, 10)),
            Line(f"M{154 + dx} 142 L{252 + dx} 142", tone * 0.78, 2.5),
            Line(f"M{154 + dx} 160 L{252 + dx} 160", "#b5503f", 7), Line(f"M{154 + dx} 176 L{252 + dx} 176", "#fbfaf6", 5),
            Fold(f"M{160 + dx} 398 C{180 + dx} 430 {220 + dx} 456 {262 + dx} 472", 10, 0.12),
        )),
        Line("M150 340 C176 336 200 356 206 396 C204 412 196 424 184 430", 0.74, 3), Line("M326 396 C312 420 310 456 322 488", 0.74, 3),
        Fold("M184 190 C184 260 180 320 190 380", 20, 0.24, light=True), Fold("M236 190 C234 260 238 320 252 360", 14, 0.2),
    ],
    "sunglasses": [
        Line("M104 262 C94 200 130 176 210 172", 0.7, 9, beyond=True), Line("M496 262 C506 200 470 176 390 172", 0.7, 9, beyond=True),
        Area("M94 244 C140 226 230 226 274 246 C292 254 292 270 288 292 C280 352 246 384 190 384 C130 384 100 346 94 288 Z", 1.0, "both"),
        Area("M116 262 C156 248 222 248 258 264 C266 270 266 280 264 292 C256 342 230 364 190 364 C146 364 120 336 116 288 Z",
             "#4a5a55", "both"),
        Line("M276 262 C290 248 310 248 324 262", 1.0, 13, beyond=True), Line("M278 258 C292 246 308 246 322 258", 1.5, 2.5),
        Line("M140 336 L206 262", "#8ea39b", 11), Line("M168 350 L238 272", "#73887f", 6),
        Line("M350 336 L416 262", "#8ea39b", 11), Line("M378 350 L448 272", "#73887f", 6),
        Dots(((106, 258), (494, 258)), 3.5, METAL),
        Line("M102 242 C146 230 226 230 268 246", 1.4, 3, "both"),
    ],
}
# fmt: on
