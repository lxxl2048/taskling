"""The app icon (tray and shortcuts): black square, orange frame, orange check mark."""
from PIL import Image, ImageDraw

BACKGROUND = "#0A0A0A"
ORANGE = "#FF6A00"
ICO_SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (256, 256)]


def draw_icon(size=256):
    """Return the icon as a PIL image of size x size pixels."""
    image = Image.new("RGB", (size, size), BACKGROUND)
    draw = ImageDraw.Draw(image)
    edge = round(size * 0.14)
    stroke = max(2, round(size * 0.1))
    draw.rectangle([edge, edge, size - edge - 1, size - edge - 1], outline=ORANGE, width=stroke)
    tick = [(size * 0.3, size * 0.52), (size * 0.45, size * 0.68), (size * 0.72, size * 0.34)]
    draw.line(tick, fill=ORANGE, width=stroke, joint="curve")
    return image


def save_ico(path):
    """Write a multi-size .ico file (used for the desktop and Start menu shortcuts)."""
    draw_icon(256).save(path, sizes=ICO_SIZES)
