"""Compose creature Move and Attack tiles into one labeled contact sheet.

Usage:
  python3 compose_creature_contact.py [tile_dir] [output_png]
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

TILE_DIR = os.path.expanduser(
    sys.argv[1] if len(sys.argv) > 1 else "/tmp/arcanum-creature-tiles")
OUTPUT = os.path.expanduser(
    sys.argv[2] if len(sys.argv) > 2
    else "~/workspace/your_files/arcanum-creature-monsters-contact.png")
SHOTS = [
    ("slime_move.png", "Slime - Move"),
    ("slime_attack.png", "Slime - Attack"),
    ("bat_move.png", "Bat - Move"),
    ("bat_attack.png", "Bat - Attack"),
    ("dire-wolf_move.png", "Dire Wolf - Move"),
    ("dire-wolf_attack.png", "Dire Wolf - Attack"),
    ("giant-spider_move.png", "Giant Spider - Move"),
    ("giant-spider_attack.png", "Giant Spider - Attack"),
    ("mimic_move.png", "Mimic - Move"),
    ("mimic_attack.png", "Mimic - Attack"),
    ("stone-golem_move.png", "Stone Golem - Move"),
    ("stone-golem_attack.png", "Stone Golem - Attack"),
]
COLS = 4
CELL_W, CELL_H, LABEL_H = 560, 440, 38
rows = (len(SHOTS) + COLS - 1) // COLS
sheet = Image.new("RGB", (COLS * CELL_W, rows * (CELL_H + LABEL_H)),
                  (16, 18, 26))
draw = ImageDraw.Draw(sheet)
try:
    font = ImageFont.truetype(
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
except OSError:
    font = ImageFont.load_default()
for i, (filename, label) in enumerate(SHOTS):
    path = os.path.join(TILE_DIR, filename)
    if not os.path.exists(path):
        raise SystemExit("missing tile " + path)
    img = Image.open(path).convert("RGB")
    img.thumbnail((CELL_W, CELL_H))
    x = (i % COLS) * CELL_W + (CELL_W - img.width) // 2
    y = (i // COLS) * (CELL_H + LABEL_H)
    sheet.paste(img, (x, y))
    draw.text(((i % COLS) * CELL_W + 16, y + CELL_H + 7), label,
              fill=(238, 231, 214), font=font)
os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
sheet.save(OUTPUT)
print("WROTE", OUTPUT, sheet.size)
