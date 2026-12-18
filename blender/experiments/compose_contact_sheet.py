"""Compose labeled review renders into one contact sheet PNG.

Usage:
  python3 compose_contact_sheet.py <render_dir> <output_png>
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

RENDER_DIR = os.path.expanduser(sys.argv[1])
OUTPUT = os.path.expanduser(sys.argv[2])
SHOTS = [
    ("review_front.png", "Front"),
    ("review_side.png", "Side"),
    ("review_back.png", "Back"),
    ("review_hero.png", "Three quarter"),
    ("review_walk.png", "Walk"),
    ("review_strafe.png", "Strafe left"),
    ("review_cast.png", "Cast"),
    ("review_ward.png", "Ward"),
    ("review_death.png", "Death"),
]
COLS = 3
CELL_W, CELL_H, LABEL_H = 420, 525, 34
rows = (len(SHOTS) + COLS - 1) // COLS
sheet = Image.new("RGB", (COLS * CELL_W, rows * (CELL_H + LABEL_H)),
                  (18, 18, 26))
draw = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
except OSError:
    font = ImageFont.load_default()
for i, (filename, label) in enumerate(SHOTS):
    path = os.path.join(RENDER_DIR, filename)
    if not os.path.exists(path):
        continue
    img = Image.open(path).convert("RGB")
    img.thumbnail((CELL_W, CELL_H))
    x = (i % COLS) * CELL_W + (CELL_W - img.width) // 2
    y = (i // COLS) * (CELL_H + LABEL_H)
    sheet.paste(img, (x, y))
    draw.text(((i % COLS) * CELL_W + 14, y + CELL_H + 6), label,
              fill=(235, 228, 210), font=font)
sheet.save(OUTPUT)
print("WROTE", OUTPUT, sheet.size)
