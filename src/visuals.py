"""Fallback procedural cinematic card generator when a scene image is absent."""

from __future__ import annotations

import textwrap
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

WIDTH = 1080
HEIGHT = 1920

FONT_PATHS = {
    "en": "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "bn": "/usr/share/fonts/truetype/noto/NotoSansBengali-Bold.ttf",
}

PALETTES = [
    ((16, 26, 48), (112, 62, 34)),
    ((28, 18, 22), (140, 52, 36)),
    ((14, 34, 42), (46, 98, 110)),
    ((24, 24, 36), (120, 88, 42)),
]


def generate_fallback_card(
    output_path: Path,
    prompt_text: str,
    scene_index: int,
    language: str = "en",
) -> Path:
    """Create a moody gradient placeholder frame (1080x1920) for missing images."""
    top_rgb, bottom_rgb = PALETTES[scene_index % len(PALETTES)]
    y = np.linspace(0.0, 1.0, HEIGHT, dtype=np.float32)[:, None]
    gradient = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    for c in range(3):
        channel = top_rgb[c] * (1.0 - y) + bottom_rgb[c] * y
        gradient[:, :, c] = np.clip(channel, 0, 255).astype(np.uint8)

    img = Image.fromarray(gradient, mode="RGB")
    draw = ImageDraw.Draw(img)

    font_path = FONT_PATHS.get(language, FONT_PATHS["en"])
    try:
        label_font = ImageFont.truetype(font_path, 38)
        body_font = ImageFont.truetype(font_path, 48)
    except OSError:
        label_font = ImageFont.load_default()
        body_font = ImageFont.load_default()

    # Subtle framing ring and scene number
    draw.rectangle([70, 260, WIDTH - 70, HEIGHT - 600], outline=(255, 224, 28), width=4)
    label = f"SCENE {scene_index + 1}"
    draw.text((WIDTH // 2, 340), label, fill=(255, 224, 28), font=label_font, anchor="mm")

    wrapped = textwrap.fill(prompt_text.strip(), width=26)
    draw.multiline_text(
        (WIDTH // 2, 760),
        wrapped,
        fill=(242, 242, 242),
        font=body_font,
        anchor="mm",
        align="center",
        spacing=18,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, quality=92)
    return output_path
