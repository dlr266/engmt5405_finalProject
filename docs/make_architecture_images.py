"""Make the two README versions of the architecture picture.

    uv run python docs/make_architecture_images.py

Run it after you export a new PNG from docs/architecture.drawio over docs/architecture.png.
It reads docs/architecture.png and writes two files, both with a see-through background:
  docs/architecture.png        dark lines and words, for GitHub's light theme
  docs/architecture-dark.png   light lines and words, for GitHub's dark theme
"""
import colorsys
from pathlib import Path

import numpy as np
from PIL import Image

DOCS = Path(__file__).resolve().parent
DARKEST, LIGHTEST = 0.10, 0.92     # lightness range of the dark version (0 is black, 1 is white)


def page_colour(pixels):
    """The page colour is the colour of the top left pixel. Pillow and numpy come with Streamlit and pandas."""
    return pixels[0, 0, :3]


def see_through_page(pixels, page):
    """Return the picture with every pixel of the page colour made fully see-through."""
    is_page = (pixels[:, :, :3] == page).all(axis=2)
    result = pixels.copy()
    result[:, :, 3] = np.where(is_page, 0, 255)
    return result


def flip_lightness(pixels):
    """Turn light colours dark and dark colours light. Each colour keeps its hue (blue stays blue)."""
    colours, where = np.unique(pixels[:, :, :3].reshape(-1, 3), axis=0, return_inverse=True)
    flipped = np.empty_like(colours)
    for i, (red, green, blue) in enumerate(colours / 255.0):
        hue, lightness, saturation = colorsys.rgb_to_hls(red, green, blue)
        new_lightness = DARKEST + (1.0 - lightness) * (LIGHTEST - DARKEST)
        flipped[i] = [round(value * 255) for value in colorsys.hls_to_rgb(hue, new_lightness, saturation)]
    result = pixels.copy()
    result[:, :, :3] = flipped[where.reshape(-1)].reshape(pixels.shape[0], pixels.shape[1], 3)
    return result


def main():
    pixels = np.array(Image.open(DOCS / "architecture.png").convert("RGBA"))
    light = see_through_page(pixels, page_colour(pixels))
    dark = flip_lightness(light)
    Image.fromarray(light).save(DOCS / "architecture.png", optimize=True)
    Image.fromarray(dark).save(DOCS / "architecture-dark.png", optimize=True)
    print("wrote docs/architecture.png and docs/architecture-dark.png")


if __name__ == "__main__":
    main()
