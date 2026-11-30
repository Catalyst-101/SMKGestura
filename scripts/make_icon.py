"""Builds SMKGestura icon sizes and theme-compatible logo variants from assets/icon.png.

Reuses the provided Cyber Lime and charcoal geometric hand-tracking mark (assets/icon.png)
without altering its design. Needs Pillow.
"""

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
SOURCE_LOGO = ASSETS / "icon.png"
CANVAS_SIZE = 512
ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def _fit_square(logo: Image.Image, size: int, padding_ratio: float = 0.12) -> Image.Image:
    inner = round(size * (1.0 - 2.0 * padding_ratio))
    scale = min(inner / logo.width, inner / logo.height)
    resized = logo.resize((round(logo.width * scale), round(logo.height * scale)), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    offset = ((size - resized.width) // 2, (size - resized.height) // 2)
    canvas.paste(resized, offset, resized)
    return canvas


def main() -> None:
    if not SOURCE_LOGO.exists():
        raise FileNotFoundError(f"Logo asset not found: {SOURCE_LOGO}")

    logo = Image.open(SOURCE_LOGO).convert("RGBA")

    # Theme-compatible transparent square mark (great on dark surfaces).
    mark_256 = _fit_square(logo, 256, padding_ratio=0.06)
    mark_256.save(ASSETS / "logo_dark.png")

    # Theme-compatible charcoal-plate badge (high contrast on light surfaces, taskbars, shortcuts).
    badge_canvas = Image.new("RGBA", (CANVAS_SIZE, CANVAS_SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(badge_canvas)
    radius = round(CANVAS_SIZE * 0.18)
    draw.rounded_rectangle(
        (0, 0, CANVAS_SIZE - 1, CANVAS_SIZE - 1),
        radius=radius,
        fill=(23, 23, 23, 255),
        outline=(53, 53, 53, 255),
        width=6,
    )
    fitted = _fit_square(logo, CANVAS_SIZE, padding_ratio=0.14)
    badge_canvas.alpha_composite(fitted)

    badge_canvas.resize((256, 256), Image.LANCZOS).save(ASSETS / "logo_light.png")
    badge_canvas.save(ASSETS / "icon.ico", sizes=ICO_SIZES)


if __name__ == "__main__":
    main()
