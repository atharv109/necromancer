"""Build small contact-sheet evidence images from the raw turntable PNGs.

Run from dashboard/: uv run --with pillow python -I scripts/evidence-contacts.py
Writes ../runs/meshy-evidence/contacts/<model>.png (rows: lod full/mid/far,
cols: close a/b/c + field-distance) and ../runs/meshy-evidence/contacts/ghost.png.
"""
from pathlib import Path

from PIL import Image

SRC = Path(__file__).resolve().parents[2] / "runs" / "meshy-evidence"
LODS = ["full", "mid", "far"]
CLOSE = ["a", "b", "c"]
MODELS = ["headstone-gothic", "lantern", "obelisk", "celtic-cross", "slab-cracked", "gate", "crypt"]
CELL = 240

out = SRC / "contacts"
out.mkdir(parents=True, exist_ok=True)

for model in MODELS:
    cols = CLOSE + ["d"]
    sheet = Image.new("RGB", (CELL * len(cols), CELL * len(LODS)), (23, 18, 38))
    for row, lod in enumerate(LODS):
        for col, angle in enumerate(cols):
            path = SRC / "lods" / f"{model}-{lod}-{angle}.png"
            img = Image.open(path).convert("RGB")
            s = CELL / min(img.size)
            img = img.resize((int(img.width * s), int(img.height * s)))
            img = img.crop((0, 0, min(CELL, img.width), min(CELL, img.height)))
            sheet.paste(img, (col * CELL, row * CELL))
    sheet.save(out / f"{model}.png")
    print(f"contacts/{model}.png")

# ghost: three angles side by side
ghost = SRC / "ghost"
sheet = Image.new("RGB", (CELL * 3, CELL), (23, 18, 38))
for col, angle in enumerate(["a", "b", "c"]):
    img = Image.open(ghost / f"ghost-{angle}.png").convert("RGB")
    s = CELL / img.height
    img = img.resize((int(img.width * s), CELL))
    img = img.crop(((img.width - CELL) // 2, 0, (img.width - CELL) // 2 + CELL, CELL))
    sheet.paste(img, (col * CELL, 0))
sheet.save(out / "ghost.png")
print("contacts/ghost.png")
