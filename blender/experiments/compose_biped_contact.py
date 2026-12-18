"""Compose biped monster review renders into one labeled contact sheet.

Usage:
  python3 compose_biped_contact.py <render_dir> <output_png>
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

RENDER_DIR = os.path.expanduser(sys.argv[1])
OUTPUT = os.path.expanduser(sys.argv[2])
ROWS = [
    ("goblin", "Goblin"),
    ("skeleton-enemy", "Skeleton Enemy"),
    ("dark-mage", "Dark Mage"),
    ("orc", "Orc"),
]
COLS = [
    ("front", "Front"),
    ("three_quarter", "Three Quarter"),
    ("attack", "Attack"),
]
CELL_W, CELL_H, LABEL_H = 430, 529, 36
sheet = Image.new("RGB", (len(COLS) * CELL_W,
                          len(ROWS) * (CELL_H + LABEL_H)), (18, 18, 26))
draw = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 21)
except OSError:
    font = ImageFont.load_default()
for r, (key, label) in enumerate(ROWS):
    for c, (shot, shot_label) in enumerate(COLS):
        path = os.path.join(RENDER_DIR, "%s_%s.png" % (key, shot))
        if not os.path.exists(path):
            continue
        img = Image.open(path).convert("RGB")
        img.thumbnail((CELL_W, CELL_H))
        x = c * CELL_W + (CELL_W - img.width) // 2
        y = r * (CELL_H + LABEL_H)
        sheet.paste(img, (x, y))
        draw.text((c * CELL_W + 14, y + CELL_H + 7),
                  "%s - %s" % (label, shot_label),
                  fill=(235, 228, 210), font=font)
os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
sheet.save(OUTPUT)
print("WROTE", OUTPUT, sheet.size)
