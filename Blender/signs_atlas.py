import json
import sys

from PIL import Image, ImageDraw, ImageFont

SPEC, OUTPUT = sys.argv[1], sys.argv[2]
FONT_PATH = "C:/Windows/Fonts/bahnschrift.ttf"
BACKGROUND = (18, 22, 27)
TEXT = (226, 233, 240)
CODE = (120, 132, 146)


def font(size):
    return ImageFont.truetype(FONT_PATH, size)


def arrow(draw, kind, x, y, size, color):
    half = size / 2
    shapes = {
        "left": [(x, y), (x + size, y - half), (x + size, y + half)],
        "right": [(x + size, y), (x, y - half), (x, y + half)],
        "ahead": [(x + half, y - half), (x + size, y + half), (x, y + half)],
        "down": [(x + half, y + half), (x + size, y - half), (x, y - half)],
    }
    draw.polygon(shapes[kind], fill=color)


def draw_blade(draw, sign):
    x, y, width, height = sign["x"], sign["y"], sign["width"], sign["height"]
    accent = sign["accent"]
    draw.rectangle([x, y, x + width - 1, y + height - 1], fill=BACKGROUND)
    draw.rectangle([x, y, x + 26, y + height - 1], fill=accent)
    draw.rectangle([x + 3, y + 3, x + width - 4, y + height - 4], outline=(58, 66, 76), width=3)
    label = sign["items"][0][0]
    size = 96
    while size > 40 and draw.textlength(label, font=font(size)) > width - 70:
        size -= 4
    draw.text((x + 48, y + height / 2 + 6), label, fill=TEXT, font=font(size), anchor="lm")
    draw.text((x + width - 16, y + 14), sign["code"], fill=CODE, font=font(30), anchor="rt")


def draw_hanging(draw, sign):
    x, y, width, height = sign["x"], sign["y"], sign["width"], sign["height"]
    draw.rectangle([x, y, x + width - 1, y + height - 1], fill=BACKGROUND)
    draw.rectangle([x, y, x + width - 1, y + 10], fill=sign["accent"])
    draw.rectangle([x + 3, y + 3, x + width - 4, y + height - 4], outline=(58, 66, 76), width=3)
    items = sign["items"]
    slot = (width - 40) / max(1, len(items))
    size = 64
    while size > 30 and max(draw.textlength(label, font=font(size)) for label, _ in items) + 90 > slot:
        size -= 2
    label_font = font(size)
    for index, (label, direction) in enumerate(items):
        left = x + 20 + index * slot
        middle = y + height / 2 + 8
        text_width = draw.textlength(label, font=label_font)
        if direction == "right":
            draw.text((left + 10, middle), label, fill=TEXT, font=label_font, anchor="lm")
            arrow(draw, "right", left + 26 + text_width, middle, 44, sign["accent"])
        else:
            arrow(draw, direction, left + 10, middle, 44, sign["accent"])
            draw.text((left + 70, middle), label, fill=TEXT, font=label_font, anchor="lm")
        if index:
            draw.line([left - 4, y + 34, left - 4, y + height - 26], fill=(58, 66, 76), width=3)


def main():
    with open(SPEC, encoding="utf-8") as handle:
        spec = json.load(handle)
    image = Image.new("RGB", (spec["size"], spec["size"]), BACKGROUND)
    draw = ImageDraw.Draw(image)
    for sign in spec["signs"]:
        (draw_blade if sign["kind"] == "blade" else draw_hanging)(draw, sign)
    image.save(OUTPUT)
    print("saved", OUTPUT, len(spec["signs"]), "signs")


main()
