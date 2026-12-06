import math
import os
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from containment import TUBE_STATES
from screen_layout import ATLAS_SIZE, CELL_HEIGHT, CELL_WIDTH, SCREENS, cell

OUTPUT = sys.argv[1]
FONT = "C:/Windows/Fonts/consolab.ttf"
PHOSPHORS = {"green": (110, 255, 150), "amber": (255, 176, 70), "red": (255, 80, 64), "cyan": (110, 230, 255)}
BACKGROUND = (6, 12, 9)
SHIP = "MCV DEADWEIGHT // REG 4471-K"
COMPUTER = "WARDEN"


def font(size):
    return ImageFont.truetype(FONT, size)


def dim(color, factor):
    return tuple(int(channel * factor) for channel in color)


def header(draw, color, title):
    draw.text((18, 14), title, fill=color, font=font(22))
    draw.line([(18, 44), (CELL_WIDTH - 18, 44)], fill=dim(color, 0.6), width=2)


def lines(draw, color, rows, top=56, size=19, step=26, alerts=()):
    for index, row in enumerate(rows):
        fill = PHOSPHORS["red"] if any(word in row for word in alerts) else color
        draw.text((18, top + index * step), row, fill=fill, font=font(size))


def screen_boot(draw, color):
    header(draw, color, f"{COMPUTER} SHIPBOARD SYSTEM 4.1")
    lines(draw, color, [SHIP, "", "MEMORY CHECK ............ OK", "HULL TELEMETRY .......... OK",
                        "CARGO LOCK C-1 ...... SEALED", "BIO MONITOR ........... ALERT", "CORPORATE LINK ...... SEVERED",
                        "", "USER: _"], alerts=("ALERT", "SEVERED"))


def screen_nav(draw, color):
    header(draw, color, "NAVIGATION // COURSE PLOT")
    for k in range(9):
        draw.line([(18 + k * 59, 56), (18 + k * 59, 300)], fill=dim(color, 0.18), width=1)
    for k in range(5):
        draw.line([(18, 56 + k * 61), (490, 56 + k * 61)], fill=dim(color, 0.18), width=1)
    points = [(40, 280), (120, 240), (210, 230), (300, 170), (380, 120), (470, 80)]
    draw.line(points, fill=color, width=3)
    for x, y in points:
        draw.rectangle([x - 4, y - 4, x + 4, y + 4], outline=color, width=2)
    draw.ellipse([455, 65, 485, 95], outline=PHOSPHORS["amber"], width=3)
    lines(draw, color, ["HEADING 114.7   BURN T-00:42:10", "DESTINATION: RELAY STATION KESS"], top=314, size=18, step=24)


def screen_sweep(draw, color):
    header(draw, color, "PROXIMITY SWEEP")
    center, radius = (345, 212), 140
    for ring in (1.0, 0.66, 0.33):
        r = radius * ring
        draw.ellipse([center[0] - r, center[1] - r, center[0] + r, center[1] + r], outline=dim(color, 0.5), width=2)
    draw.line([(center[0] - radius, center[1]), (center[0] + radius, center[1])], fill=dim(color, 0.4))
    draw.line([(center[0], center[1] - radius), (center[0], center[1] + radius)], fill=dim(color, 0.4))
    angle = math.radians(-35)
    draw.line([center, (center[0] + math.cos(angle) * radius, center[1] + math.sin(angle) * radius)], fill=color, width=3)
    for dx, dy, size in ((60, -40, 7), (-90, 30, 5), (20, 95, 9)):
        draw.ellipse([center[0] + dx - size, center[1] + dy - size, center[0] + dx + size, center[1] + dy + size], fill=color)
    lines(draw, color, ["CONTACTS: 3", "", "C1  0.4 KM", "C2  1.9 KM", "C3  INSIDE", "    HULL", "", "RECHECK"],
          top=80, size=19, step=27, alerts=("INSIDE", "HULL"))


def screen_environment(draw, color):
    header(draw, color, "ENVIRONMENT // DECK A")
    lines(draw, color, ["CABIN TEMP    19.4 C", "OXYGEN        20.6 %", "PRESSURE      101 KPA",
                        "HUMIDITY      71 %", "SCRUBBERS     NOMINAL"], size=19)
    rng = random.Random(4)
    values = [0.5 + 0.25 * math.sin(k / 3) + rng.uniform(-0.08, 0.08) for k in range(40)]
    points = [(300 + k * 5, 230 - v * 120) for k, v in enumerate(values)]
    draw.rectangle([296, 96, 498, 236], outline=dim(color, 0.5), width=2)
    draw.line(points, fill=color, width=2)
    draw.text((300, 72), "AIR QUALITY", fill=dim(color, 0.8), font=font(16))
    lines(draw, color, ["HUMIDITY RISING: CHECK DECK C VENTS"], top=330, size=17, alerts=("RISING",))


def screen_crew(draw, color):
    header(draw, color, "CREW MANIFEST")
    rows = [("CAPTAIN", "BRIDGE"), ("1ST OFFICER", "BRIDGE"), ("2ND ENGINEER", "MEDBAY"), ("CHIEF ENGINEER", "DECK B"),
            ("SCIENCE OFFICER", "LAB"), ("CARGO MASTER", "DECK C"), ("MEDIC", "MEDBAY")]
    for index, (role, place) in enumerate(rows):
        y = 58 + index * 30
        draw.text((18, y), role, fill=color, font=font(18))
        draw.text((230, y), place, fill=dim(color, 0.75), font=font(18))
        draw.text((350, y), "NO SIGNAL", fill=PHOSPHORS["red"], font=font(18))
    lines(draw, color, ["CREW 7 // LIFE SIGNS 6"], top=330, size=20, alerts=("6",))


def screen_comms(draw, color):
    header(draw, color, "COMMS LOG")
    lines(draw, color, ["03:14  SIGNAL RECEIVED", "       SOURCE: UNKNOWN", "       BEARING 211 MARK 4",
                        "03:15  PATTERN REPEATS 11.2 S", "03:22  REPORT SENT TO CORP", "04:01  REPLY: CHANGE COURSE.",
                        "       RECOVER SOURCE.", "       BONUS VOID IF REFUSED"], alerts=("VOID",))
    rng = random.Random(9)
    for k in range(60):
        h = rng.randint(4, 30)
        draw.line([(20 + k * 8, 352 - h), (20 + k * 8, 352)], fill=dim(color, 0.7), width=4)


def screen_cargo(draw, color):
    header(draw, color, "CARGO MANIFEST // HOLD C")
    lines(draw, color, ["ITEM 0088  ORE SLURRY     38.0 T", "ITEM 0089  ORE SLURRY     38.0 T",
                        "ITEM 0090  MACHINE PARTS   4.2 T", "ITEM 0091  CLASSIFIED     41.2 T",
                        "", "ITEM 0091: DO NOT OPEN", "ITEM 0091: TEMP RISING", "ITEM 0091: LOCK HOLDING"],
          size=18, alerts=("0091:",))


def screen_medbay(draw, color):
    header(draw, color, "PATIENT RECORD")
    lines(draw, color, ["PATIENT   2ND ENGINEER", "ADMITTED  22:40 SHIP TIME", "SYMPTOMS  FEVER, SPASMS",
                        "          LOSS OF APPETITE", "SCAN      FOREIGN MASS", "          LOWER ABDOMEN", "",
                        "STATUS    SEDATED", "MASS      GROWING"], size=18, step=25, alerts=("FOREIGN", "GROWING"))


def screen_containment(draw, color):
    header(draw, color, "SPECIMEN CONTAINMENT")
    rows = [(f"TUBE {number:02d}", state) for number, state in enumerate(TUBE_STATES, start=1)]
    for index, (tube, state) in enumerate(rows):
        y = 60 + index * 40
        fill = PHOSPHORS["red"] if state in ("ACTIVITY", "SEAL BREACH", "EMPTY") else color
        draw.text((18, y), tube, fill=color, font=font(20))
        level = {"STABLE": 0.8, "ACTIVITY": 0.95, "EMPTY": 0.0, "SEAL BREACH": 0.3}[state]
        draw.rectangle([130, y + 4, 290, y + 22], outline=dim(color, 0.6), width=2)
        draw.rectangle([132, y + 6, 132 + int(156 * level), y + 20], fill=dim(fill, 0.8))
        draw.text((305, y), state, fill=fill, font=font(20))


def screen_quarantine(draw, color):
    draw.rectangle([14, 14, CELL_WIDTH - 14, CELL_HEIGHT - 14], outline=color, width=6)
    draw.text((CELL_WIDTH / 2, 120), "QUARANTINE", fill=color, font=font(56), anchor="mm")
    draw.text((CELL_WIDTH / 2, 185), "IN EFFECT", fill=color, font=font(40), anchor="mm")
    draw.text((CELL_WIDTH / 2, 270), "DOORS SEALED BY ORDER OF", fill=dim(color, 0.85), font=font(20), anchor="mm")
    draw.text((CELL_WIDTH / 2, 300), "SCIENCE OFFICER", fill=dim(color, 0.85), font=font(20), anchor="mm")


def screen_autopsy(draw, color):
    header(draw, color, "DISSECTION LOG // L-2")
    lines(draw, color, ["SPECIMEN   LATCHER, ADULT", "LENGTH     0.61 M", "PLATES     DORSAL, INTACT",
                        "LIMBS      6, HOOKED", "", "NOTE: NERVE CLUSTER STILL", "RESPONSIVE 9 HRS AFTER DEATH.",
                        "NOTE: DO NOT WORK ALONE."], size=18, step=25, alerts=("RESPONSIVE", "ALONE"))


def screen_airlock(draw, color):
    header(draw, color, "AIRLOCK A-1")
    lines(draw, color, ["OUTER DOOR ........ SEALED", "INNER DOOR ........ OPEN", "CHAMBER ........... 101 KPA",
                        "", "CYCLE ............. LOCKED", "OVERRIDE .......... BRIDGE ONLY"], size=19, step=30,
          alerts=("LOCKED",))


def screen_signin(draw, color):
    draw.text((CELL_WIDTH / 2, 90), COMPUTER, fill=dim(color, 0.8), font=font(34), anchor="mm")
    draw.rectangle([136, 160, 376, 222], fill=color)
    draw.text((CELL_WIDTH / 2, 191), "SIGN IN", fill=BACKGROUND, font=font(30), anchor="mm")
    draw.text((CELL_WIDTH / 2, 300), SHIP, fill=dim(color, 0.6), font=font(16), anchor="mm")


def screen_schematic(draw, color):
    header(draw, color, "DECK A // SCHEMATIC")
    hull = [(30, 140), (380, 140), (480, 200), (380, 260), (30, 260)]
    draw.polygon(hull, outline=color, width=3)
    draw.line([(30, 200), (430, 200)], fill=dim(color, 0.7), width=2)
    for x in range(70, 380, 45):
        draw.line([(x, 140), (x, 190)], fill=dim(color, 0.5), width=2)
        draw.line([(x, 210), (x, 260)], fill=dim(color, 0.5), width=2)
    draw.rectangle([250, 214, 286, 256], fill=PHOSPHORS["red"])
    lines(draw, color, ["RED: MOTION, NO CREW TAG"], top=300, size=18, alerts=("RED",))


def screen_readout(draw, color):
    header(draw, color, "SYSTEM LOAD")
    rng = random.Random(3)
    for k in range(8):
        y = 62 + k * 36
        level = rng.uniform(0.2, 0.95)
        draw.text((18, y), f"BUS {k + 1}", fill=color, font=font(18))
        draw.rectangle([110, y + 3, 490, y + 21], outline=dim(color, 0.5), width=2)
        draw.rectangle([112, y + 5, 112 + int(376 * level), y + 19], fill=dim(color, 0.75))


def screen_power(draw, color):
    header(draw, color, "REACTOR // DECK B")
    lines(draw, color, ["CORE TEMP     612 K", "OUTPUT        74 %", "COOLANT       NOMINAL",
                        "SHIELDING     NOMINAL", "", "MAINT. HATCH B-4", "OPENED 02:51 // NO CREW TAG"],
          size=19, step=27, alerts=("NO CREW",))


DESIGNS = {
    "boot": ("amber", screen_boot), "nav": ("green", screen_nav), "sweep": ("green", screen_sweep),
    "environment": ("green", screen_environment), "crew": ("amber", screen_crew), "comms": ("green", screen_comms),
    "cargo": ("amber", screen_cargo), "medbay": ("cyan", screen_medbay), "containment": ("green", screen_containment),
    "quarantine": ("red", screen_quarantine), "autopsy": ("cyan", screen_autopsy), "airlock": ("amber", screen_airlock),
    "signin": ("green", screen_signin), "schematic": ("cyan", screen_schematic), "readout": ("green", screen_readout),
    "power": ("amber", screen_power),
}


def render_cell(name):
    phosphor, design = DESIGNS[name]
    image = Image.new("RGB", (CELL_WIDTH, CELL_HEIGHT), BACKGROUND)
    design(ImageDraw.Draw(image), PHOSPHORS[phosphor])
    glow = image.filter(ImageFilter.GaussianBlur(6))
    image = ImageChops.add(image, ImageChops.multiply(glow, Image.new("RGB", image.size, (150, 150, 150))))
    scanlines = Image.new("RGB", image.size, (255, 255, 255))
    scan_draw = ImageDraw.Draw(scanlines)
    for y in range(0, CELL_HEIGHT, 3):
        scan_draw.line([(0, y), (CELL_WIDTH, y)], fill=(150, 150, 150))
    image = ImageChops.multiply(image, scanlines)
    vignette = Image.new("L", image.size, 0)
    ImageDraw.Draw(vignette).rounded_rectangle([0, 0, CELL_WIDTH - 1, CELL_HEIGHT - 1], radius=40, fill=255)
    vignette = vignette.filter(ImageFilter.GaussianBlur(18))
    return Image.composite(image, Image.new("RGB", image.size, (0, 0, 0)), vignette)


def main():
    atlas = Image.new("RGB", (ATLAS_SIZE, ATLAS_SIZE), (0, 0, 0))
    for name in SCREENS:
        atlas.paste(render_cell(name), cell(name))
    atlas.save(OUTPUT)
    print("saved", OUTPUT, len(SCREENS), "screens")


main()
