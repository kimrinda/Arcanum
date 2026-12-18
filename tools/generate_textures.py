#!/usr/bin/env python3
"""Generate original painted fantasy textures for Arcanum.

Every texture is painted procedurally with Pillow from fixed seeds, so the
output is deterministic. Motifs are drawn with wrap offsets so the results
tile cleanly on both axes. No external artwork is used.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets" / "textures"

RGB = tuple[int, int, int]
RGBA = tuple[int, int, int, int]


def mix(a: RGB, b: RGB, t: float) -> RGB:
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))  # type: ignore[return-value]


def shade(color: RGB, factor: float) -> RGB:
    return tuple(max(0, min(255, round(c * factor))) for c in color)  # type: ignore[return-value]


def jitter(rng: random.Random, color: RGB, amount: int) -> RGB:
    return tuple(max(0, min(255, c + rng.randint(-amount, amount))) for c in color)  # type: ignore[return-value]


class Painter:
    """Small drawing helper that repeats every mark across tile edges."""

    def __init__(self, size: int, base: RGB) -> None:
        self.size = size
        self.img = Image.new("RGB", (size, size), base)
        self.draw = ImageDraw.Draw(self.img, "RGBA")

    def offsets(self):
        s = self.size
        for dy in (-s, 0, s):
            for dx in (-s, 0, s):
                yield dx, dy

    def ellipse(self, box, fill: RGBA, outline: RGBA | None = None, width: int = 1) -> None:
        x0, y0, x1, y1 = box
        for dx, dy in self.offsets():
            self.draw.ellipse(
                [x0 + dx, y0 + dy, x1 + dx, y1 + dy],
                fill=fill,
                outline=outline,
                width=width,
            )

    def rect(self, box, fill: RGBA, outline: RGBA | None = None, width: int = 1) -> None:
        x0, y0, x1, y1 = box
        for dx, dy in self.offsets():
            self.draw.rectangle(
                [x0 + dx, y0 + dy, x1 + dx, y1 + dy],
                fill=fill,
                outline=outline,
                width=width,
            )

    def line(self, points, fill: RGBA, width: int = 1) -> None:
        for dx, dy in self.offsets():
            moved = [(x + dx, y + dy) for x, y in points]
            self.draw.line(moved, fill=fill, width=width, joint="curve")

    def arc(self, box, start: float, end: float, fill: RGBA, width: int = 1) -> None:
        x0, y0, x1, y1 = box
        for dx, dy in self.offsets():
            self.draw.arc(
                [x0 + dx, y0 + dy, x1 + dx, y1 + dy],
                start,
                end,
                fill=fill,
                width=width,
            )

    def polygon(self, points, fill: RGBA, outline: RGBA | None = None) -> None:
        for dx, dy in self.offsets():
            moved = [(x + dx, y + dy) for x, y in points]
            self.draw.polygon(moved, fill=fill, outline=outline)

    def soft_blotches(
        self,
        rng: random.Random,
        colors: list[RGB],
        count: int,
        r_min: float,
        r_max: float,
        alpha: int,
        blur: float,
        squash: float = 0.65,
    ) -> None:
        layer = Image.new("RGBA", (self.size, self.size), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        s = self.size
        for _ in range(count):
            cx, cy = rng.uniform(0, s), rng.uniform(0, s)
            rx = rng.uniform(r_min, r_max)
            ry = rx * rng.uniform(squash, 1.0)
            color = rng.choice(colors) + (rng.randint(alpha // 2, alpha),)
            for dy in (-s, 0, s):
                for dx in (-s, 0, s):
                    d.ellipse([cx - rx + dx, cy - ry + dy, cx + rx + dx, cy + ry + dy], fill=color)
        layer = layer.filter(ImageFilter.GaussianBlur(blur))
        self.img = Image.alpha_composite(self.img.convert("RGBA"), layer).convert("RGB")
        self.draw = ImageDraw.Draw(self.img, "RGBA")

    def grain(
        self,
        rng: random.Random,
        colors: list[RGB],
        count: int,
        alpha: int = 70,
        max_len: float = 3.0,
    ) -> None:
        s = self.size
        for _ in range(count):
            x, y = rng.uniform(0, s), rng.uniform(0, s)
            angle = rng.uniform(0, math.tau)
            length = rng.uniform(0.6, max_len)
            color = rng.choice(colors) + (rng.randint(alpha // 3, alpha),)
            self.line(
                [(x, y), (x + math.cos(angle) * length, y + math.sin(angle) * length)],
                color,
                width=1,
            )

    def speckles(
        self,
        rng: random.Random,
        colors: list[RGB],
        count: int,
        r_max: float = 2.2,
        alpha: int = 110,
    ) -> None:
        s = self.size
        for _ in range(count):
            x, y = rng.uniform(0, s), rng.uniform(0, s)
            r = rng.uniform(0.5, r_max)
            color = rng.choice(colors) + (rng.randint(alpha // 3, alpha),)
            self.ellipse([x - r, y - r, x + r, y + r], color)

    def crack(
        self,
        rng: random.Random,
        color: RGB,
        alpha: int = 150,
        steps: int = 14,
        step_len: float = 7.0,
        width: int = 1,
    ) -> None:
        s = self.size
        x, y = rng.uniform(0, s), rng.uniform(0, s)
        angle = rng.uniform(0, math.tau)
        points = [(x, y)]
        for _ in range(steps):
            angle += rng.uniform(-0.75, 0.75)
            x += math.cos(angle) * step_len * rng.uniform(0.5, 1.3)
            y += math.sin(angle) * step_len * rng.uniform(0.5, 1.3)
            points.append((x, y))
            if rng.random() < 0.22:
                bx, by = x, y
                branch_angle = angle + rng.choice([-1, 1]) * rng.uniform(0.6, 1.2)
                branch = [(bx, by)]
                for _ in range(rng.randint(2, 5)):
                    branch_angle += rng.uniform(-0.5, 0.5)
                    bx += math.cos(branch_angle) * step_len * 0.7
                    by += math.sin(branch_angle) * step_len * 0.7
                    branch.append((bx, by))
                self.line(branch, color + (alpha // 2,), width=width)
        self.line(points, color + (alpha,), width=width)

    def finish(self, blur: float = 0.45) -> Image.Image:
        if blur > 0:
            self.img = self.img.filter(ImageFilter.GaussianBlur(blur))
        return self.img


def weave(p: Painter, rng: random.Random, dark: RGB, light: RGB, step: int = 4) -> None:
    s = p.size
    for i in range(0, s, step):
        p.line([(i, 0), (i, s)], dark + (42,), width=1)
        p.line([(0, i), (s, i)], light + (30,), width=1)
    for _ in range(s * 3):
        x = rng.randrange(0, s, step)
        y = rng.randrange(0, s, step)
        color = rng.choice([dark, light]) + (rng.randint(35, 80),)
        p.line([(x, y), (x + step - 1, y)], color, width=1)


def stitched_seam(
    p: Painter,
    vertical: bool,
    position: float,
    thread: RGB,
    shadow: RGB,
    dash: int = 9,
    gap: int = 6,
) -> None:
    s = p.size
    if vertical:
        p.line([(position, 0), (position, s)], shadow + (170,), width=3)
        p.line([(position - 3, 0), (position - 3, s)], shadow + (70,), width=1)
        y = 0
        while y < s:
            p.line([(position, y), (position, min(y + dash, s))], thread + (235,), width=2)
            y += dash + gap
    else:
        p.line([(0, position), (s, position)], shadow + (170,), width=3)
        p.line([(0, position - 3), (s, position - 3)], shadow + (70,), width=1)
        x = 0
        while x < s:
            p.line([(x, position), (min(x + dash, s), position)], thread + (235,), width=2)
            x += dash + gap


def bone_texture() -> Image.Image:
    rng = random.Random(1101)
    p = Painter(256, (216, 199, 164))
    p.soft_blotches(rng, [(232, 219, 187), (196, 172, 128), (226, 205, 168), (184, 158, 116)], 90, 14, 52, 70, 7)
    # Long growth striations, kept gentle so the bone reads pale at distance.
    for _ in range(46):
        x = rng.uniform(0, 256)
        wave = rng.uniform(2, 7)
        phase = rng.uniform(0, math.tau)
        points = [(x + math.sin(phase + y / 34) * wave, y) for y in range(0, 257, 16)]
        color = rng.choice([(188, 164, 120), (238, 228, 199), (202, 180, 138)])
        p.line(points, color + (rng.randint(35, 80),), width=rng.choice([1, 1, 2]))
    for _ in range(9):
        p.crack(rng, (128, 104, 72), alpha=120, steps=rng.randint(6, 13), step_len=6)
    p.speckles(rng, [(150, 124, 86), (240, 232, 205)], 650, r_max=1.7, alpha=90)
    p.grain(rng, [(170, 146, 104), (244, 238, 216)], 900, alpha=55, max_len=4)
    return p.finish(0.4)


def cloth_dark_texture() -> Image.Image:
    rng = random.Random(1202)
    p = Painter(256, (38, 42, 56))
    p.soft_blotches(rng, [(26, 29, 42), (54, 60, 78), (44, 48, 66), (31, 36, 52)], 80, 18, 60, 85, 8)
    # Soft vertical fold shading.
    for i in range(8):
        x = i * 32 + rng.uniform(-4, 4)
        p.rect([x, 0, x + 13, 256], (18, 20, 30, 52))
        p.rect([x + 13, 0, x + 19, 256], (88, 96, 120, 40))
    weave(p, rng, (16, 18, 28), (92, 102, 128), step=4)
    stitched_seam(p, True, 64, (148, 138, 112), (12, 13, 20))
    stitched_seam(p, True, 192, (148, 138, 112), (12, 13, 20))
    stitched_seam(p, False, 128, (132, 122, 100), (12, 13, 20))
    # A worn patch with its own stitching.
    p.rect([150, 158, 206, 208], (58, 54, 58, 215), outline=(16, 16, 22, 200), width=2)
    for x in range(154, 204, 10):
        p.line([(x, 162), (x + 6, 162)], (170, 156, 120, 230), width=2)
        p.line([(x, 204), (x + 6, 204)], (170, 156, 120, 230), width=2)
    for y in range(162, 206, 10):
        p.line([(154, y), (154, y + 6)], (170, 156, 120, 230), width=2)
        p.line([(202, y), (202, y + 6)], (170, 156, 120, 230), width=2)
    p.grain(rng, [(14, 15, 24), (110, 120, 148)], 800, alpha=50, max_len=3)
    return p.finish(0.35)


def leather_texture() -> Image.Image:
    rng = random.Random(1303)
    p = Painter(256, (104, 66, 38))
    p.soft_blotches(rng, [(128, 84, 46), (82, 50, 28), (142, 96, 54), (70, 42, 24)], 95, 14, 54, 80, 7)
    # Creased cell network typical of worn hide.
    for _ in range(90):
        cx, cy = rng.uniform(0, 256), rng.uniform(0, 256)
        radius = rng.uniform(9, 24)
        sides = rng.randint(5, 7)
        start = rng.uniform(0, math.tau)
        points = []
        for i in range(sides + 1):
            a = start + i * math.tau / sides
            r = radius * rng.uniform(0.75, 1.15)
            points.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        p.line(points, (56, 34, 18, rng.randint(45, 95)), width=1)
    for _ in range(26):
        x, y = rng.uniform(0, 256), rng.uniform(0, 256)
        angle = rng.uniform(0, math.tau)
        length = rng.uniform(14, 46)
        p.line(
            [(x, y), (x + math.cos(angle) * length, y + math.sin(angle) * length)],
            (196, 146, 92, rng.randint(45, 100)),
            width=rng.choice([1, 2]),
        )
    stitched_seam(p, False, 42, (222, 192, 138), (48, 28, 14), dash=10, gap=6)
    stitched_seam(p, False, 214, (222, 192, 138), (48, 28, 14), dash=10, gap=6)
    p.speckles(rng, [(52, 32, 16), (170, 116, 66)], 900, r_max=1.6, alpha=95)
    p.grain(rng, [(60, 36, 18), (188, 132, 78)], 1000, alpha=60, max_len=4)
    return p.finish(0.4)


def wood_staff_texture() -> Image.Image:
    rng = random.Random(1404)
    p = Painter(512, (96, 64, 36))
    p.soft_blotches(rng, [(122, 84, 46), (72, 46, 24), (140, 98, 56), (60, 38, 20)], 110, 24, 90, 80, 10, squash=0.35)
    # Wavy vertical grain with alternating dark and warm strands.
    for _ in range(150):
        x = rng.uniform(0, 512)
        wave = rng.uniform(2, 10)
        phase = rng.uniform(0, math.tau)
        drift = rng.uniform(-14, 14)
        points = [
            (x + math.sin(phase + y / rng.uniform(48, 90)) * wave + drift * y / 512, y)
            for y in range(0, 513, 24)
        ]
        color = rng.choice([(52, 32, 16), (150, 104, 58), (74, 48, 24), (172, 124, 72), (40, 24, 12)])
        p.line(points, color + (rng.randint(55, 130),), width=rng.choice([1, 1, 2, 2, 3]))
    # Knots with concentric rings.
    for _ in range(4):
        cx, cy = rng.uniform(0, 512), rng.uniform(0, 512)
        for ring in range(7, 0, -1):
            rx, ry = ring * rng.uniform(3.4, 4.6), ring * rng.uniform(5.2, 7.0)
            color = mix((58, 36, 18), (150, 104, 58), ring / 7)
            p.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], color + (105,), outline=(38, 22, 10, 110), width=2)
        p.ellipse([cx - 4, cy - 6, cx + 4, cy + 6], (30, 17, 8, 235))
    for _ in range(16):
        p.crack(rng, (36, 20, 9), alpha=150, steps=rng.randint(5, 11), step_len=9)
    p.speckles(rng, [(44, 26, 12), (184, 134, 80)], 1100, r_max=2.0, alpha=85)
    p.grain(rng, [(48, 30, 14), (190, 140, 84)], 1400, alpha=55, max_len=6)
    return p.finish(0.45)


def goblin_skin_texture() -> Image.Image:
    rng = random.Random(1505)
    p = Painter(256, (92, 128, 58))
    p.soft_blotches(rng, [(116, 152, 70), (68, 102, 44), (134, 164, 82), (78, 112, 62), (150, 158, 84)], 100, 14, 56, 85, 7)
    # Warts and raised bumps with a lit top and shadowed base.
    for _ in range(70):
        cx, cy = rng.uniform(0, 256), rng.uniform(0, 256)
        r = rng.uniform(2.5, 7.5)
        p.ellipse([cx - r, cy - r * 0.8 + 1.5, cx + r, cy + r * 0.8 + 1.5], (52, 78, 34, 150))
        p.ellipse([cx - r, cy - r * 0.8, cx + r, cy + r * 0.8], jitter(rng, (122, 158, 76), 14) + (205,))
        p.ellipse([cx - r * 0.45, cy - r * 0.55, cx + r * 0.1, cy - r * 0.05], (186, 208, 128, 150))
    # Pale scars and darker creases.
    for _ in range(18):
        x, y = rng.uniform(0, 256), rng.uniform(0, 256)
        angle = rng.uniform(0, math.tau)
        length = rng.uniform(10, 34)
        p.line([(x, y + 1.5), (x + math.cos(angle) * length, y + math.sin(angle) * length + 1.5)], (48, 70, 32, 130), width=2)
        p.line([(x, y), (x + math.cos(angle) * length, y + math.sin(angle) * length)], (196, 206, 150, 170), width=1)
    for _ in range(22):
        p.crack(rng, (50, 76, 34), alpha=85, steps=rng.randint(4, 8), step_len=5)
    p.speckles(rng, [(54, 82, 36), (168, 192, 104), (128, 116, 62)], 1100, r_max=1.8, alpha=105)
    p.grain(rng, [(56, 84, 38), (176, 200, 116)], 900, alpha=60, max_len=3.5)
    return p.finish(0.4)


def stone_castle_texture() -> Image.Image:
    rng = random.Random(1606)
    p = Painter(512, (74, 72, 70))
    rows, row_h, block_w, mortar = 8, 64, 256, 7
    for row in range(rows):
        offset = (row % 2) * (block_w // 2)
        for col in range(-1, 5):
            x0 = col * block_w + offset
            y0 = row * row_h
            base = shade(rng.choice([(142, 140, 134), (130, 129, 126), (152, 148, 140), (122, 122, 120), (136, 132, 124)]), rng.uniform(0.92, 1.07))
            p.rect([x0, y0, x0 + block_w, y0 + row_h], base + (255,))
            # Painted bevel: lit top and left, shadowed bottom and right.
            p.rect([x0 + mortar, y0 + mortar, x0 + block_w - mortar, y0 + mortar + 5], shade(base, 1.22) + (190,))
            p.rect([x0 + mortar, y0 + mortar, x0 + mortar + 5, y0 + row_h - mortar], shade(base, 1.14) + (160,))
            p.rect([x0 + mortar, y0 + row_h - mortar - 6, x0 + block_w - mortar, y0 + row_h - mortar], shade(base, 0.62) + (200,))
            p.rect([x0 + block_w - mortar - 6, y0 + mortar, x0 + block_w - mortar, y0 + row_h - mortar], shade(base, 0.72) + (180,))
            # Chisel strokes inside the block face.
            for _ in range(30):
                sx = x0 + rng.uniform(12, block_w - 26)
                sy = y0 + rng.uniform(11, row_h - 13)
                length = rng.uniform(8, 24)
                color = rng.choice([shade(base, 0.82), shade(base, 1.16)])
                p.line([(sx, sy), (sx + length, sy + rng.uniform(-3, 3))], color + (rng.randint(45, 95),), width=2)
            if rng.random() < 0.4:
                cx = x0 + rng.uniform(18, block_w - 18)
                cy = y0 + rng.uniform(14, row_h - 14)
                p.ellipse([cx - 9, cy - 5, cx + 9, cy + 5], shade(base, 0.78) + (90,))
    # Mortar shadow lines over the block grid.
    for row in range(rows + 1):
        y = row * row_h
        p.line([(0, y), (512, y)], (52, 50, 48, 235), width=mortar)
        offset = (row % 2) * (block_w // 2)
        for col in range(-1, 5):
            x = col * block_w + offset
            p.line([(x, y), (x, y + row_h)], (52, 50, 48, 235), width=mortar)
    p.soft_blotches(rng, [(96, 104, 76), (70, 84, 54)], 26, 10, 34, 48, 8)
    for _ in range(20):
        p.crack(rng, (54, 52, 50), alpha=150, steps=rng.randint(5, 12), step_len=8)
    p.speckles(rng, [(58, 56, 54), (178, 172, 158), (84, 102, 62)], 1800, r_max=2.2, alpha=100)
    p.grain(rng, [(62, 60, 58), (186, 180, 166)], 1800, alpha=60, max_len=4)
    return p.finish(0.4)


def roof_tile_texture() -> Image.Image:
    rng = random.Random(1707)
    p = Painter(512, (66, 38, 34))
    tile_w, tile_h = 64, 128
    for row in range(3, -1, -1):
        offset = (row % 2) * (tile_w // 2)
        for col in range(-1, 9):
            x0 = col * tile_w + offset
            y0 = row * tile_h
            base = jitter(rng, rng.choice([(148, 74, 52), (132, 62, 46), (160, 84, 56), (120, 58, 48), (142, 70, 60)]), 8)
            # Tile body with a rounded lower lip.
            p.rect([x0 + 2, y0 - 8, x0 + tile_w - 2, y0 + tile_h - 14], base + (255,))
            p.ellipse([x0 + 2, y0 + tile_h - 34, x0 + tile_w - 2, y0 + tile_h + 4], base + (255,))
            # Curved shading: dark valleys at the sides, warm crest highlight.
            p.rect([x0 + 2, y0 - 8, x0 + 11, y0 + tile_h - 8], shade(base, 0.55) + (190,))
            p.rect([x0 + tile_w - 12, y0 - 8, x0 + tile_w - 2, y0 + tile_h - 8], shade(base, 0.62) + (190,))
            p.rect([x0 + 17, y0 - 6, x0 + 27, y0 + tile_h - 16], shade(base, 1.3) + (150,))
            p.arc([x0 + 3, y0 + tile_h - 34, x0 + tile_w - 3, y0 + tile_h + 3], 15, 165, shade(base, 0.45) + (230,), width=5)
            p.arc([x0 + 6, y0 + tile_h - 36, x0 + tile_w - 6, y0 + tile_h], 25, 155, shade(base, 1.25) + (130,), width=3)
            for _ in range(7):
                sx = x0 + rng.uniform(8, tile_w - 18)
                sy = y0 + rng.uniform(2, tile_h - 14)
                p.line([(sx, sy), (sx + rng.uniform(-3, 3), sy + rng.uniform(8, 20))], shade(base, rng.choice([0.8, 1.18])) + (70,), width=2)
            if rng.random() < 0.3:
                cx, cy = x0 + rng.uniform(12, tile_w - 12), y0 + rng.uniform(18, tile_h - 8)
                p.ellipse([cx - 8, cy - 4, cx + 8, cy + 4], (92, 108, 64, 95))
    p.soft_blotches(rng, [(88, 96, 62), (70, 44, 36), (176, 104, 70)], 42, 14, 46, 55, 8)
    for _ in range(14):
        p.crack(rng, (62, 34, 28), alpha=140, steps=rng.randint(4, 9), step_len=7)
    p.speckles(rng, [(64, 36, 30), (206, 140, 100), (96, 112, 66)], 1600, r_max=2.0, alpha=95)
    p.grain(rng, [(70, 38, 32), (214, 150, 108)], 1500, alpha=55, max_len=4)
    return p.finish(0.4)


def plaster_texture() -> Image.Image:
    rng = random.Random(1808)
    p = Painter(512, (206, 188, 156))
    p.soft_blotches(rng, [(224, 208, 178), (188, 168, 134), (214, 192, 154), (176, 154, 120)], 110, 26, 96, 75, 12)
    # Broad trowel sweeps.
    for _ in range(64):
        cx, cy = rng.uniform(0, 512), rng.uniform(0, 512)
        rx, ry = rng.uniform(36, 110), rng.uniform(14, 40)
        start = rng.uniform(0, 360)
        color = rng.choice([(232, 218, 190), (182, 162, 128), (220, 200, 164)])
        p.arc([cx - rx, cy - ry, cx + rx, cy + ry], start, start + rng.uniform(50, 150), color + (rng.randint(45, 95),), width=rng.choice([3, 5, 7]))
    # Exposed undercoat patches where the plaster has worn through.
    for _ in range(7):
        cx, cy = rng.uniform(0, 512), rng.uniform(0, 512)
        radius = rng.uniform(20, 52)
        points = []
        for i in range(10):
            a = i * math.tau / 10
            r = radius * rng.uniform(0.6, 1.15)
            points.append((cx + math.cos(a) * r, cy + math.sin(a) * r * 0.72))
        p.polygon(points, (158, 134, 102, 92))
        p.line(points + [points[0]], (124, 104, 76, 110), width=2)
        for _ in range(12):
            sx, sy = cx + rng.uniform(-radius, radius) * 0.7, cy + rng.uniform(-radius, radius) * 0.45
            p.ellipse([sx - 3, sy - 2, sx + 3, sy + 2], (136, 114, 86, 80))
    # Rain streaks running down the wall.
    for _ in range(26):
        x = rng.uniform(0, 512)
        y = rng.uniform(0, 512)
        length = rng.uniform(40, 150)
        p.line([(x, y), (x + rng.uniform(-4, 4), y + length)], (150, 132, 102, rng.randint(35, 75)), width=rng.choice([3, 5]))
    for _ in range(24):
        p.crack(rng, (122, 104, 78), alpha=150, steps=rng.randint(6, 15), step_len=9)
    p.speckles(rng, [(140, 120, 90), (238, 226, 200), (104, 118, 80)], 1700, r_max=2.0, alpha=90)
    p.grain(rng, [(152, 132, 100), (242, 232, 208)], 1700, alpha=55, max_len=4)
    return p.finish(0.45)


def slime_skin_texture() -> Image.Image:
    rng = random.Random(1909)
    p = Painter(256, (64, 168, 128))
    p.soft_blotches(rng, [(92, 206, 156), (42, 138, 108), (122, 226, 176), (52, 156, 142), (150, 232, 170)], 95, 16, 58, 90, 8)
    # Suspended bubbles with a bright rim light.
    for _ in range(85):
        cx, cy = rng.uniform(0, 256), rng.uniform(0, 256)
        r = rng.uniform(2.5, 11)
        p.ellipse([cx - r, cy - r, cx + r, cy + r], (150, 238, 196, 70), outline=(210, 255, 226, 130), width=1)
        p.ellipse([cx - r * 0.55, cy - r * 0.65, cx - r * 0.1, cy - r * 0.25], (236, 255, 242, 190))
    # Glossy membrane swirls.
    for _ in range(38):
        cx, cy = rng.uniform(0, 256), rng.uniform(0, 256)
        rx, ry = rng.uniform(18, 58), rng.uniform(8, 26)
        start = rng.uniform(0, 360)
        color = rng.choice([(196, 255, 220), (34, 116, 92), (140, 236, 186)])
        p.arc([cx - rx, cy - ry, cx + rx, cy + ry], start, start + rng.uniform(60, 170), color + (rng.randint(55, 110),), width=rng.choice([2, 3]))
    p.speckles(rng, [(36, 122, 96), (190, 252, 210)], 700, r_max=1.8, alpha=95)
    p.grain(rng, [(40, 130, 102), (205, 255, 224)], 700, alpha=50, max_len=3.5)
    return p.finish(0.5)


def dark_robe_texture() -> Image.Image:
    rng = random.Random(2010)
    p = Painter(256, (30, 26, 44))
    p.soft_blotches(rng, [(20, 17, 34), (46, 38, 66), (36, 30, 56), (24, 22, 40)], 85, 18, 62, 90, 9)
    # Deep hanging folds.
    for i in range(6):
        x = i * 43 + rng.uniform(-5, 5)
        p.rect([x, 0, x + 16, 256], (12, 10, 22, 78))
        p.rect([x + 16, 0, x + 24, 256], (86, 72, 118, 48))
    weave(p, rng, (12, 10, 22), (96, 82, 130), step=4)
    # Faint embroidered diamond lattice in muted violet thread.
    for row in range(-1, 5):
        for col in range(-1, 5):
            cx, cy = col * 64 + (row % 2) * 32, row * 64
            diamond = [(cx, cy - 15), (cx + 11, cy), (cx, cy + 15), (cx - 11, cy), (cx, cy - 15)]
            p.line(diamond, (128, 104, 168, 95), width=1)
            p.ellipse([cx - 2, cy - 2, cx + 2, cy + 2], (168, 140, 204, 130))
    # Gold trim seams.
    stitched_seam(p, True, 0, (196, 158, 84), (10, 8, 18), dash=8, gap=5)
    stitched_seam(p, True, 128, (196, 158, 84), (10, 8, 18), dash=8, gap=5)
    p.grain(rng, [(10, 8, 18), (120, 100, 160)], 800, alpha=50, max_len=3)
    return p.finish(0.35)


def wolf_fur_texture() -> Image.Image:
    rng = random.Random(2111)
    p = Painter(256, (86, 78, 70))
    p.soft_blotches(rng, [(64, 58, 52), (112, 100, 86), (96, 84, 68), (52, 48, 46), (128, 114, 94)], 80, 18, 58, 85, 8, squash=0.5)
    # Layered fur strokes flowing downward with a slight sweep.
    palette_dark = [(44, 40, 38), (58, 50, 44), (70, 60, 50)]
    palette_mid = [(102, 92, 80), (118, 104, 88), (92, 82, 72)]
    palette_light = [(168, 154, 134), (196, 182, 160), (148, 134, 116)]
    for palette, count, alpha in ((palette_dark, 900, 170), (palette_mid, 1100, 180), (palette_light, 650, 165)):
        for _ in range(count):
            x, y = rng.uniform(0, 256), rng.uniform(0, 256)
            length = rng.uniform(12, 34)
            sweep = rng.uniform(-5, 7)
            mid = (x + sweep * 0.4, y + length * 0.55)
            tip = (x + sweep, y + length)
            color = jitter(rng, rng.choice(palette), 10)
            p.line([(x, y), mid, tip], color + (rng.randint(alpha // 2, alpha),), width=rng.choice([1, 1, 2]))
    # Dark guard hair tips scattered over the coat.
    for _ in range(320):
        x, y = rng.uniform(0, 256), rng.uniform(0, 256)
        length = rng.uniform(6, 14)
        p.line([(x, y), (x + rng.uniform(-2, 3), y + length)], (30, 28, 28, rng.randint(120, 200)), width=1)
    p.grain(rng, [(40, 36, 34), (205, 192, 170)], 600, alpha=45, max_len=3)
    return p.finish(0.3)


def spider_chitin_texture() -> Image.Image:
    rng = random.Random(2212)
    p = Painter(256, (34, 28, 40))
    p.soft_blotches(rng, [(24, 20, 32), (52, 40, 62), (42, 34, 52), (30, 36, 44)], 80, 16, 54, 90, 8)
    # Overlapping armor plates in staggered rows.
    plate_w, plate_h = 64, 42
    for row in range(7):
        offset = (row % 2) * (plate_w // 2)
        for col in range(-1, 5):
            x0 = col * plate_w + offset
            y0 = row * plate_h - 8
            base = jitter(rng, rng.choice([(48, 38, 58), (40, 34, 50), (56, 44, 64), (36, 38, 52)]), 6)
            p.ellipse([x0 + 2, y0, x0 + plate_w - 2, y0 + plate_h + 16], base + (255,))
            p.arc([x0 + 4, y0 + 2, x0 + plate_w - 4, y0 + plate_h + 14], 20, 160, shade(base, 0.5) + (235,), width=4)
            p.arc([x0 + 8, y0 + 4, x0 + plate_w - 8, y0 + plate_h + 8], 200, 335, shade(base, 1.9) + (150,), width=3)
            # Violet sheen streak across the plate.
            sx = x0 + rng.uniform(14, 30)
            p.line([(sx, y0 + 8), (sx + rng.uniform(6, 14), y0 + plate_h - 4)], (150, 118, 196, rng.randint(55, 105)), width=3)
            for _ in range(5):
                px = x0 + rng.uniform(10, plate_w - 10)
                py = y0 + rng.uniform(8, plate_h)
                p.ellipse([px - 1.6, py - 1.6, px + 1.6, py + 1.6], (16, 12, 22, 170))
    # Fine bristles along plate edges.
    for _ in range(420):
        x, y = rng.uniform(0, 256), rng.uniform(0, 256)
        angle = rng.uniform(math.pi * 0.15, math.pi * 0.85)
        length = rng.uniform(4, 10)
        p.line([(x, y), (x + math.cos(angle) * length, y + math.sin(angle) * length)], (12, 10, 16, rng.randint(110, 190)), width=1)
    p.speckles(rng, [(14, 11, 20), (140, 112, 184)], 650, r_max=1.6, alpha=95)
    p.grain(rng, [(14, 11, 20), (160, 130, 205)], 650, alpha=50, max_len=3)
    return p.finish(0.35)


TEXTURES = {
    "bone.png": bone_texture,
    "cloth_dark.png": cloth_dark_texture,
    "leather.png": leather_texture,
    "wood_staff.png": wood_staff_texture,
    "goblin_skin.png": goblin_skin_texture,
    "stone_castle.png": stone_castle_texture,
    "roof_tile.png": roof_tile_texture,
    "plaster.png": plaster_texture,
    "slime_skin.png": slime_skin_texture,
    "dark_robe.png": dark_robe_texture,
    "wolf_fur.png": wolf_fur_texture,
    "spider_chitin.png": spider_chitin_texture,
}


def save_texture(name: str, image: Image.Image) -> Path:
    # A 192 color palette keeps the painted look while holding file size down
    # for fast loading on phones.
    quantized = image.quantize(colors=192, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
    path = OUT_DIR / name
    quantized.save(path, format="PNG", optimize=True)
    return path


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    total = 0
    for name, builder in TEXTURES.items():
        image = builder()
        path = save_texture(name, image)
        size = path.stat().st_size
        total += size
        print(f"{name}: {image.width}x{image.height}, {size} bytes")
    print(f"total: {total} bytes ({total / 1024:.1f} KiB)")


if __name__ == "__main__":
    main()
