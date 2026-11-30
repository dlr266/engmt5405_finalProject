"""Make the two README versions of the architecture picture.

    uv run python docs/make_architecture_images.py

Run it after you export a new PNG from docs/architecture.drawio over docs/architecture.png.
It reads docs/architecture.png and writes two files:
  docs/architecture.png        dark lines and words on a see-through background, for the report and slides
  docs/architecture-dark.png   light lines and words on a dark card with round corners, for the README.
                               A dark card reads well on GitHub's light theme and on its dark theme.
"""
import colorsys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

DOCS = Path(__file__).resolve().parent
DARKEST, LIGHTEST = 0.10, 0.92     # lightness range of the dark version (0 is black, 1 is white)
CARD_COLOUR = (13, 17, 23)         # the page colour of GitHub's dark theme, so the card blends in there
CARD_CORNER = 64                   # radius of the card's round corners, in pixels of the picture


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


def on_a_card(pixels):
    """Put the picture on a solid dark card with round corners."""
    picture = Image.fromarray(pixels)
    card = Image.new("RGBA", picture.size, CARD_COLOUR + (255,))
    card.alpha_composite(picture)
    corners = Image.new("L", picture.size, 0)
    ImageDraw.Draw(corners).rounded_rectangle([0, 0, picture.size[0] - 1, picture.size[1] - 1], CARD_CORNER, fill=255)
    card.putalpha(corners)
    return card


def main():
    pixels = np.array(Image.open(DOCS / "architecture.png").convert("RGBA"))
    light = see_through_page(pixels, page_colour(pixels))
    dark = on_a_card(flip_lightness(light))
    Image.fromarray(light).save(DOCS / "architecture.png", optimize=True)
    dark.save(DOCS / "architecture-dark.png", optimize=True)
    print("wrote docs/architecture.png and docs/architecture-dark.png")


if __name__ == "__main__":
    main()
