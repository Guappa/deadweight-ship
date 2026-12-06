import json
import sys

from PIL import Image, ImageDraw, ImageFont

SPEC, OUTPUT = sys.argv[1], sys.argv[2]
FONT_PATH = "C:/Windows/Fonts/bahnschrift.ttf"
BACKGROUND = (18, 22, 27)
BAND = (26, 31, 38)
HULL, HULL_EDGE = (28, 33, 40), (70, 78, 88)
ROOM, DROP, DROP_LINES = (44, 52, 61), (12, 14, 17), (60, 66, 74)
OUTLINE, RULE = (150, 160, 172), (58, 66, 76)
TEXT, DIM_TEXT = (226, 233, 240), (120, 132, 146)
HERE, HERE_FILL = (217, 160, 64), (92, 68, 32)
MARKER, MARKER_RINGS = (235, 72, 56), ((120, 40, 34), (180, 56, 44))
LIFT, LIFT_FILL = (138, 184, 255), (30, 44, 64)
# each plan is drawn at this multiple of its cell and scaled down, so thin lines and small type come out smooth
SUPERSAMPLE = 2
# layout in the cell's own pixels
MARGIN, HEADER, FOOTER = 28, 70, 70
SMALLEST_LABEL, LARGEST_LABEL = 9, 17
MARKER_CLEARANCE = 22


def px(value):
    return value * SUPERSAMPLE


def font(size):
    return ImageFont.truetype(FONT_PATH, px(size))


# Plan metres to pixels, turned so the way the reader faces is up: north for a plan on a north wall, south otherwise.
def projection(spec, width, height):
    xs, ys = [x for x, _ in spec["hull"]], [y for _, y in spec["hull"]]
    left, right, bottom, top = min(xs), max(xs), min(ys), max(ys)
    area_width, area_height = width - 2 * px(MARGIN), height - px(HEADER + FOOTER + 2 * MARGIN)
    scale = min(area_width / (right - left), area_height / (top - bottom))
    x_offset = px(MARGIN) + (area_width - (right - left) * scale) / 2
    y_offset = px(HEADER + MARGIN) + (area_height - (top - bottom) * scale) / 2
    if spec["northUp"]:
        return lambda x, y: (x_offset + (x - left) * scale, y_offset + (top - y) * scale)
    return lambda x, y: (x_offset + (right - x) * scale, y_offset + (y - bottom) * scale)


def rect_points(rect):
    x0, y0, x1, y1 = rect
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def box_of(points):
    xs, ys = [x for x, _ in points], [y for _, y in points]
    return min(xs), min(ys), max(xs), max(ys)


def overlaps(first, second):
    return first[0] < second[2] and second[0] < first[2] and first[1] < second[3] and second[1] < first[3]


# Where a room's label goes: the whole room, or beside whatever is drawn over it (the marker, a lift, a ladder), in the
# largest strip left. A drop's hatching stays readable under a label, and stepping round the hold's two would squeeze it.
def label_box(room, obstacles):
    for obstacle in obstacles:
        if not overlaps(obstacle, room):
            continue
        x0, y0, x1, y1 = room
        strips = [(x0, y0, max(x0, obstacle[0]), y1), (min(x1, obstacle[2]), y0, x1, y1),
                  (x0, y0, x1, max(y0, obstacle[1])), (x0, min(y1, obstacle[3]), x1, y1)]
        room = max(strips, key=lambda strip: (strip[2] - strip[0]) * (strip[3] - strip[1]))
    return room


# The largest type that fits the box on one line, else on two, else its last word alone (a cabin's number); a space too
# small for any goes unlabelled.
def fit_label(draw, label, box_width, box_height):
    words = label.split()
    layouts = [[label]]
    if len(words) > 1:
        layouts += [[" ".join(words[:len(words) // 2]), " ".join(words[len(words) // 2:])], [words[-1]]]
    for size in range(LARGEST_LABEL, SMALLEST_LABEL - 1, -1):
        for lines in layouts:
            widest = max(draw.textlength(line, font=font(size)) for line in lines)
            if widest <= box_width - px(4) and px(size) * 1.15 * len(lines) <= box_height - px(4):
                return lines, size
    return None, None


def draw_label(draw, label, box, color):
    x0, y0, x1, y1 = box
    lines, size = fit_label(draw, label, x1 - x0, y1 - y0)
    if not lines:
        return
    step = px(size) * 1.15
    for index, line in enumerate(lines):
        draw.text(((x0 + x1) / 2, (y0 + y1) / 2 + (index - (len(lines) - 1) / 2) * step), line, fill=color, font=font(size), anchor="mm")


def hatch(image, points, color, spacing):
    x0, y0, x1, y1 = box_of(points)
    mask = Image.new("L", image.size, 0)
    ImageDraw.Draw(mask).polygon(points, fill=255)
    lines = Image.new("L", image.size, 0)
    line_draw = ImageDraw.Draw(lines)
    start = x0 - (y1 - y0)
    while start < x1:
        line_draw.line([(start, y1), (start + (y1 - y0), y0)], fill=255, width=px(1))
        start += spacing
    clipped = Image.new("L", image.size, 0)
    clipped.paste(lines, (0, 0), mask)
    image.paste(color, (0, 0, image.size[0], image.size[1]), clipped)


def draw_header(draw, spec, width):
    band = px(HEADER - 14)
    draw.rectangle([0, 0, width, band], fill=BAND)
    draw.rectangle([0, band, width, band + px(3)], fill=HERE)
    title = f"DECK {spec['deck']}"
    draw.text((px(MARGIN), band / 2), title, fill=TEXT, font=font(36), anchor="lm")
    draw.text((px(MARGIN) + draw.textlength(title, font=font(36)) + px(16), band / 2 + px(2)), spec["title"], fill=DIM_TEXT,
              font=font(20), anchor="lm")
    box, gap = px(34), px(8)
    for index, letter in enumerate(reversed(spec["decks"])):
        right = width - px(MARGIN) - index * (box + gap)
        top = (band - box) / 2
        current = letter == spec["deck"]
        draw.rectangle([right - box, top, right, top + box], fill=HERE if current else None, outline=HERE if current else DIM_TEXT,
                       width=px(2))
        draw.text((right - box / 2, top + box / 2 + px(1)), letter, fill=BACKGROUND if current else DIM_TEXT, font=font(22), anchor="mm")


def draw_footer(draw, spec, width, height):
    top = height - px(FOOTER)
    middle = top + px(FOOTER) / 2
    draw.line([(px(MARGIN), top), (width - px(MARGIN), top)], fill=RULE, width=px(2))
    left = px(MARGIN)
    draw.ellipse([left, middle - px(9), left + px(18), middle + px(9)], fill=MARKER)
    left += px(30)
    draw.text((left, middle), "YOU ARE HERE:", fill=DIM_TEXT, font=font(22), anchor="lm")
    left += draw.textlength("YOU ARE HERE:", font=font(22)) + px(10)
    draw.text((left, middle), spec["here"], fill=HERE, font=font(28), anchor="lm")
    draw.text((width - px(MARGIN), middle), f"MCV DEADWEIGHT // {spec['code']}", fill=DIM_TEXT, font=font(18), anchor="rm")


def draw_marker(draw, point):
    x, y = point
    for radius, color in zip((px(20), px(13)), MARKER_RINGS):
        draw.ellipse([x - radius, y - radius, x + radius, y + radius], outline=color, width=px(3))
    draw.ellipse([x - px(7), y - px(7), x + px(7), y + px(7)], fill=MARKER)


def draw_plan(spec):
    width, height = px(spec["width"]), px(spec["height"])
    image = Image.new("RGB", (width, height), BACKGROUND)
    draw = ImageDraw.Draw(image)
    to_pixels = projection(spec, width, height)
    project = lambda points: [to_pixels(*point) for point in points]
    draw.polygon(project(spec["hull"]), fill=HULL, outline=HULL_EDGE, width=px(2))
    spaces = [(space, project(space["outline"])) for space in spec["spaces"]]
    marks = [(mark["kind"], project(rect_points(mark["rect"]))) for mark in spec["marks"]]
    for space, points in spaces:
        draw.polygon(points, fill=HERE_FILL if space["here"] else ROOM)
    for kind, points in marks:
        if kind == "drop":
            draw.polygon(points, fill=DROP)
            hatch(image, points, DROP_LINES, px(7))
    for space, points in spaces:
        if not space["here"]:
            draw.polygon(points, outline=OUTLINE, width=px(1))
    for x0, y0, x1, y1 in spec["openings"]:
        draw.line([to_pixels(x0, y0), to_pixels(x1, y1)], fill=ROOM, width=px(3))
    for space, points in spaces:
        if space["here"]:
            draw.polygon(points, outline=HERE, width=px(2))
    for kind, points in marks:
        if kind == "lift":
            draw.polygon(points, fill=LIFT_FILL, outline=LIFT, width=px(2))
            draw_label(draw, "LIFT", box_of(points), LIFT)
        elif kind == "ladder":
            draw.polygon(points, outline=TEXT, width=px(1))
            draw.line([points[0], points[2]], fill=TEXT, width=px(1))
            draw.line([points[1], points[3]], fill=TEXT, width=px(1))
    marker_x, marker_y = to_pixels(*spec["marker"])
    obstacles = [box_of(points) for kind, points in marks if kind != "drop"]
    obstacles.append((marker_x - px(MARKER_CLEARANCE), marker_y - px(MARKER_CLEARANCE), marker_x + px(MARKER_CLEARANCE), marker_y + px(MARKER_CLEARANCE)))
    for space, points in spaces:
        draw_label(draw, space["label"], label_box(box_of(points), obstacles), HERE if space["here"] else TEXT)
    draw_marker(draw, to_pixels(*spec["marker"]))
    draw_header(draw, spec, width)
    draw_footer(draw, spec, width, height)
    return image.resize((spec["width"], spec["height"]), Image.LANCZOS)


def main():
    with open(SPEC, encoding="utf-8") as handle:
        spec = json.load(handle)
    atlas = Image.new("RGB", (spec["size"], spec["size"]), BACKGROUND)
    for plan in spec["plans"]:
        atlas.paste(draw_plan(plan), (plan["x"], plan["y"]))
    atlas.save(OUTPUT)
    print("saved", OUTPUT, len(spec["plans"]), "plans")


main()
