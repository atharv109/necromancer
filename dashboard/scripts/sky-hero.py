"""Build the hero sky and transparent moon from the painted sky plate."""
from pathlib import Path

import numpy as np
from PIL import Image

ART = Path(__file__).resolve().parents[1] / 'public' / 'art'
MOON_X, MOON_Y = 290, 152


def smoothstep(start, end, value):
    t = np.clip((value - start) / (end - start), 0, 1)
    return t * t * (3 - 2 * t)


def mask_image(mask):
    return Image.fromarray(np.round(255 * mask).astype(np.uint8))


def save(image, name):
    image.save(ART / f'{name}.webp', quality=87, method=6)


plate = Image.open(ART / 'sky.png').convert('RGB')
width, height = plate.size
rows, cols = np.ogrid[:height, :width]
distance = np.hypot(cols - MOON_X, rows - MOON_Y)

# Feather the painted rim and some of its glow into the surrounding sky.
moon = plate.copy()
moon.putalpha(mask_image(1 - smoothstep(105, 148, distance)))
moon = moon.crop(moon.getbbox())
save(moon, 'moon-hero')
save(moon.resize((160, 160), Image.Resampling.LANCZOS), 'mobile/moon-hero')

# Continue the diagonal cloud strokes with clean paint from the same rows.
clean_paint = plate.crop((650, 0, 1300, height))
plate.paste(clean_paint, (0, 0), mask_image(1 - smoothstep(180, 325, distance[:, :650])))

canvas_height = round(width * 9 / 16)
headroom = canvas_height - height
fade = (canvas_height + 3) // 4
clouds = plate.crop((530, 0, 1620, 360))
clouds = clouds.resize((width, headroom + fade), Image.Resampling.LANCZOS)

sky = Image.new('RGB', (width, canvas_height))
sky.paste(clouds, (0, 0))
ramp = mask_image(smoothstep(0, fade, np.arange(height)[:, None])).resize((width, height))
sky.paste(plate, (0, headroom), ramp)
save(sky, 'sky-hero')
save(sky.resize((1080, round(canvas_height * 1080 / width)), Image.Resampling.LANCZOS), 'mobile/sky-hero')
