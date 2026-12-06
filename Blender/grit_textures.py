import os
import sys

import numpy
from PIL import Image

OUT_DIR = sys.argv[1]
SIZE = 1024
rng = numpy.random.default_rng(7)


def periodic_noise(scale, octaves=5, persistence=0.5):
    total = numpy.zeros((SIZE, SIZE))
    amplitude, weight = 1.0, 0.0
    frequency_y = numpy.fft.fftfreq(SIZE)[:, None]
    frequency_x = numpy.fft.fftfreq(SIZE)[None, :]
    radius = numpy.sqrt(frequency_x ** 2 + frequency_y ** 2)
    for octave in range(octaves):
        cutoff = scale * (2 ** octave) / SIZE
        spectrum = numpy.fft.fft2(rng.standard_normal((SIZE, SIZE)))
        layer = numpy.real(numpy.fft.ifft2(spectrum * numpy.exp(-(radius / cutoff) ** 2)))
        layer = (layer - layer.mean()) / (layer.std() + 1e-9)
        total += layer * amplitude
        weight += amplitude
        amplitude *= persistence
    total /= weight
    return (total - total.min()) / (total.max() - total.min())


def scratches(count, length, darkness):
    field = numpy.zeros((SIZE, SIZE))
    for _ in range(count):
        x, y = rng.uniform(0, SIZE, 2)
        angle = rng.uniform(0, numpy.pi)
        steps = int(rng.uniform(0.3, 1.0) * length)
        for t in range(steps):
            px, py = int(x + numpy.cos(angle) * t) % SIZE, int(y + numpy.sin(angle) * t) % SIZE
            field[py, px] = max(field[py, px], darkness * rng.uniform(0.5, 1.0))
    return field


def seams(spacing, width, offset=0):
    coords = (numpy.arange(SIZE) + offset) % spacing
    line = ((coords < width) | (coords > spacing - width)).astype(float)
    return numpy.maximum(line[None, :], line[:, None])


def rivets(spacing, inset, radius):
    field = numpy.zeros((SIZE, SIZE))
    for cy in list(range(inset, SIZE, spacing)) + list(range(spacing - inset, SIZE, spacing)):
        for cx in range(inset, SIZE, spacing // 4):
            y0, y1, x0, x1 = cy - radius, cy + radius + 1, cx - radius, cx + radius + 1
            patch_y, patch_x = numpy.mgrid[y0:y1, x0:x1]
            bump = numpy.clip(1 - numpy.sqrt((patch_y - cy) ** 2 + (patch_x - cx) ** 2) / radius, 0, 1)
            field[patch_y % SIZE, patch_x % SIZE] = numpy.maximum(field[patch_y % SIZE, patch_x % SIZE], bump)
    return field


def seam_grime(spacing, reach):
    coords = numpy.arange(SIZE) % spacing
    falloff = numpy.exp(-numpy.minimum(coords, spacing - coords) / reach)
    return numpy.maximum(falloff[None, :], falloff[:, None])


def to_color(base_hex, shade):
    base = numpy.array([int(base_hex[i:i + 2], 16) for i in (1, 3, 5)], dtype=float) / 255
    return numpy.clip(base[None, None, :] * shade[..., None], 0, 1)


def normal_from_height(height, strength):
    dx = numpy.roll(height, -1, axis=1) - numpy.roll(height, 1, axis=1)
    dy = numpy.roll(height, -1, axis=0) - numpy.roll(height, 1, axis=0)
    normal = numpy.dstack((-dx * strength, dy * strength, numpy.ones_like(height)))
    normal /= numpy.linalg.norm(normal, axis=2, keepdims=True)
    return (normal * 0.5 + 0.5)


def save(name, color, height, strength=6.0, alpha=None):
    pixels = numpy.clip(color, 0, 1) if alpha is None else numpy.dstack((numpy.clip(color, 0, 1), alpha))
    Image.fromarray((pixels * 255).astype(numpy.uint8)).save(os.path.join(OUT_DIR, f"{name}_Albedo.png"))
    Image.fromarray((normal_from_height(height, strength) * 255).astype(numpy.uint8)).save(os.path.join(OUT_DIR, f"{name}_Normal.png"))
    print("saved", name)


def painted_panel(name, base_hex, panel_px, grime, wear_hex, scratch_count):
    blotches = periodic_noise(3)
    speckle = periodic_noise(80, octaves=2)
    seam = seams(panel_px, 3)
    rivet = rivets(panel_px, 18, 5)
    scratch = scratches(scratch_count, 90, 0.2)
    gathered = seam_grime(panel_px, 22) * (0.5 + 0.5 * periodic_noise(8))
    wear = (periodic_noise(10) > 0.72).astype(float) * periodic_noise(40, 2)
    shade = 1.0 - 0.28 * blotches - 0.06 * speckle - 0.35 * seam - scratch * 0.3 + 0.15 * rivet - 0.22 * gathered
    shade -= grime * (0.25 * periodic_noise(6) + 0.2)
    color = to_color(base_hex, shade)
    metal = to_color(wear_hex, 0.8 + 0.3 * speckle)
    color = color * (1 - wear[..., None] * 0.7) + metal * (wear[..., None] * 0.7)
    height = -seam * 0.8 + rivet * 0.6 - scratch * 0.12 + speckle * 0.05
    save(name, color, height)


# Fitted equipment is one painted shell, so it carries no hull seams or rivets: an orange-peel finish, handling grime and
# paint worn through to metal in a few spots.
def enamel(name, base_hex, wear_hex):
    blotches = periodic_noise(4)
    peel = periodic_noise(120, octaves=2)
    handled = periodic_noise(6)
    wear = (periodic_noise(14) > 0.9).astype(float) * periodic_noise(50, 2)
    shade = 1.0 - 0.07 * blotches - 0.03 * peel - 0.08 * handled
    color = to_color(base_hex, shade)
    metal = to_color(wear_hex, 0.85 + 0.2 * peel)
    color = color * (1 - wear[..., None] * 0.35) + metal * (wear[..., None] * 0.35)
    save(name, color, peel * 0.06 - wear * 0.1, strength=4.0)


# Door leaves read as their own thing, not wall: brushed steel with vertical grain, a few pressed horizontal bands, grime
# gathered toward the bottom, scuffs at hand height and only small chips.
def door_plate(name, base_hex, wear_hex):
    rows = numpy.arange(SIZE)[:, None] / SIZE
    grain = numpy.repeat(periodic_noise(90, octaves=2)[:1, :], SIZE, axis=0) * 0.6 + periodic_noise(160, octaves=1) * 0.4
    bands = numpy.zeros((SIZE, SIZE))
    for center in (0.18, 0.5, 0.82):
        bands = numpy.maximum(bands, numpy.exp(-((rows - center) / 0.006) ** 2))
    bands = numpy.repeat(bands[:, :1], SIZE, axis=1)
    grime = numpy.clip((rows - 0.55) / 0.45, 0, 1) ** 1.5 * (0.5 + 0.5 * periodic_noise(6))
    scuff = numpy.exp(-((rows - 0.45) / 0.12) ** 2) * (periodic_noise(30, 2) > 0.62)
    chips = (periodic_noise(40) > 0.86).astype(float) * periodic_noise(80, 2)
    shade = 1.0 - 0.08 * grain - 0.25 * bands - 0.3 * grime - 0.12 * scuff - 0.05 * periodic_noise(4)
    color = to_color(base_hex, shade)
    metal = to_color(wear_hex, 0.9 + 0.2 * grain)
    color = color * (1 - chips[..., None] * 0.6) + metal * (chips[..., None] * 0.6)
    save(name, color, -bands * 0.7 + grain * 0.04 - chips * 0.1, strength=5.0)


# Moulded sleeper shells: a white composite with a few shallow panel joins, grime settled into them, age yellowing in
# broad patches and scuffs where hands and knees climb in.
def moulded_shell(name, base_hex, aged_hex):
    joins = seams(512, 2)
    settled = seam_grime(512, 18) * (0.4 + 0.6 * periodic_noise(8))
    aged = periodic_noise(3) ** 2
    scuff = (periodic_noise(24, 2) > 0.7).astype(float) * periodic_noise(60, 2)
    shade = 1.0 - 0.05 * periodic_noise(120, 2) - 0.3 * joins - 0.18 * settled - 0.1 * scuff
    color = to_color(base_hex, shade)
    color = color * (1 - aged[..., None] * 0.35) + to_color(aged_hex, shade) * (aged[..., None] * 0.35)
    save(name, color, -joins * 0.6 + periodic_noise(120, 2) * 0.04, strength=4.0)


# Sleeper padding: diamond quilting, each cell puffed between its stitch lines, a fine weave and body-shaped wear.
def quilted_padding(name, base_hex, period):
    rows, columns = numpy.mgrid[0:SIZE, 0:SIZE]
    across = ((rows + columns) % period) / period
    down = ((rows - columns) % period) / period
    puff = numpy.sin(numpy.pi * across) * numpy.sin(numpy.pi * down)
    stitch = numpy.maximum(numpy.exp(-(numpy.minimum(across, 1 - across) * period / 2.5) ** 2),
                           numpy.exp(-(numpy.minimum(down, 1 - down) * period / 2.5) ** 2))
    weave = ((rows % 4 < 2) ^ (columns % 4 < 2)).astype(float)
    worn = periodic_noise(4) ** 2
    shade = 0.78 + 0.22 * puff - 0.18 * stitch - 0.04 * weave - 0.2 * worn - 0.06 * periodic_noise(40, 2)
    save(name, to_color(base_hex, shade), puff * 0.8 - stitch * 0.4 + weave * 0.02, strength=5.0)


# A cotton sheet: a fine plain weave with no stitching, soft uneven folds and broad age yellowing, so cloth over a shape
# reads as one draped piece rather than padding.
def linen(name, base_hex, aged_hex):
    rows, columns = numpy.mgrid[0:SIZE, 0:SIZE]
    weave = ((rows % 3 == 0).astype(float) + (columns % 3 == 0).astype(float)) * 0.5
    folds = periodic_noise(3, octaves=2)
    aged = periodic_noise(2) ** 2
    shade = 0.9 + 0.1 * folds - 0.05 * weave - 0.04 * periodic_noise(60, 2)
    color = to_color(base_hex, shade)
    color = color * (1 - aged[..., None] * 0.3) + to_color(aged_hex, shade) * (aged[..., None] * 0.3)
    save(name, color, folds * 0.5 + weave * 0.02, strength=3.0)


# Small bubbles for the specimen tubes' liquid: faint rings with a bright fleck, sparse, on a clear background, tiling
# both ways so the texture can scroll up a shell forever.
def bubbles(name, count, seed):
    rows, columns = numpy.mgrid[0:SIZE, 0:SIZE]
    picker = numpy.random.default_rng(seed)
    ring_alpha = numpy.zeros((SIZE, SIZE))
    fleck = numpy.zeros((SIZE, SIZE))
    for _ in range(count):
        cx, cy, radius = picker.uniform(0, SIZE), picker.uniform(0, SIZE), picker.uniform(4, 13)
        dx = (columns - cx + SIZE / 2) % SIZE - SIZE / 2
        dy = (rows - cy + SIZE / 2) % SIZE - SIZE / 2
        distance = numpy.sqrt(dx * dx + dy * dy)
        ring_alpha = numpy.maximum(ring_alpha, numpy.exp(-((distance - radius) / 1.4) ** 2) * 0.7
                                   + (distance < radius) * 0.12)
        fleck = numpy.maximum(fleck, numpy.exp(-((dx + radius * 0.35) ** 2 + (dy - radius * 0.35) ** 2) / (0.12 * radius * radius)))
    alpha = numpy.clip(ring_alpha + fleck * 0.8, 0, 1)
    shade = 0.75 + 0.25 * fleck
    save(name, to_color("#dff5e8", shade), numpy.zeros((SIZE, SIZE)), alpha=alpha)


def floor_plate():
    plate = seams(512, 3)
    diamonds = ((numpy.sin(numpy.arange(SIZE)[:, None] * 0.25 + numpy.arange(SIZE)[None, :] * 0.25) > 0.85) |
                (numpy.sin(numpy.arange(SIZE)[:, None] * 0.25 - numpy.arange(SIZE)[None, :] * 0.25) > 0.85)).astype(float)
    dirt = periodic_noise(4)
    scuff = scratches(90, 140, 0.3)
    shade = 0.85 - 0.25 * dirt + 0.12 * diamonds - 0.4 * plate + scuff * 0.25
    save("FloorPlate", to_color("#4a4c48", shade), diamonds * 0.4 - plate - scuff * 0.2, 5.0)


def grating():
    coords = numpy.arange(SIZE)
    bars = ((coords % 64) < 10).astype(float)
    cross = ((coords % 256) < 14).astype(float)
    grid = numpy.maximum(bars[None, :], cross[:, None])
    dirt = periodic_noise(5)
    shade = 0.18 + grid * (0.65 - 0.3 * dirt) + 0.05 * periodic_noise(60, 2)
    save("Grating", to_color("#6a6c66", shade), grid, 8.0, alpha=grid)


def hazard():
    yy, xx = numpy.mgrid[0:SIZE, 0:SIZE]
    stripes = (((xx + yy) // 128) % 2).astype(float)
    chips = (periodic_noise(14) > 0.7).astype(float)
    dirt = periodic_noise(5)
    yellow = to_color("#d9a43a", 0.95 - 0.3 * dirt)
    black = to_color("#1d1c1a", 1.0 + 0.4 * dirt)
    metal = to_color("#6a6660", 0.9 + 0.2 * periodic_noise(50, 2))
    color = yellow * stripes[..., None] + black * (1 - stripes[..., None])
    color = color * (1 - chips[..., None] * 0.8) + metal * chips[..., None] * 0.8
    save("Hazard", color, -chips * 0.3 + periodic_noise(60, 2) * 0.05)


# Container walls: vertical corrugations, the paint chipped along their ridges, rust running down from the top rail and
# grime settled at the foot.
def corrugated(name, base_hex, wear_hex):
    rows, columns = numpy.mgrid[0:SIZE, 0:SIZE]
    ribs = numpy.sin(columns / SIZE * 2 * numpy.pi * 16)
    ridge = numpy.clip(ribs, 0, 1) ** 4
    streaks = numpy.repeat(periodic_noise(40, octaves=2)[:1, :], SIZE, axis=0) * numpy.clip(1 - rows / SIZE * 1.6, 0, 1)
    foot = numpy.clip((rows / SIZE - 0.75) / 0.25, 0, 1) * (0.5 + 0.5 * periodic_noise(6))
    chips = (periodic_noise(30, 2) > 0.62).astype(float) * ridge
    shade = 1.0 + 0.18 * ribs - 0.22 * periodic_noise(4) - 0.35 * streaks - 0.3 * foot - 0.05 * periodic_noise(90, 2)
    color = to_color(base_hex, shade)
    color = color * (1 - chips[..., None] * 0.7) + to_color(wear_hex, numpy.full((SIZE, SIZE), 0.9)) * (chips[..., None] * 0.7)
    save(name, color, ribs * 0.8 - chips * 0.1, strength=7.0)


# A splat of the brood's goo: a wet central pool with a ragged rim, thrown droplets and streaks radiating out, glossy
# where it pools thick. The alpha carries the shape; the event fades it out.
def goo_splat(name, base_hex, highlight_hex):
    rows, columns = numpy.mgrid[0:SIZE, 0:SIZE]
    dx, dy = (columns - SIZE / 2) / (SIZE / 2), (rows - SIZE / 2) / (SIZE / 2)
    radius, angle = numpy.sqrt(dx * dx + dy * dy), numpy.arctan2(dy, dx)
    rng = numpy.random.default_rng(29)
    rim = 0.38 + 0.08 * numpy.sin(angle * 7 + 1.3) + 0.05 * numpy.sin(angle * 13 + 0.4) + 0.06 * (periodic_noise(6) - 0.5)
    pool = numpy.clip((rim - radius) / 0.03, 0, 1)
    shape = pool
    for streak in range(9):
        direction = rng.uniform(0, 2 * numpy.pi)
        width = rng.uniform(0.02, 0.05)
        reach = rng.uniform(0.55, 0.85)
        across = numpy.abs(-dx * numpy.sin(direction) + dy * numpy.cos(direction))
        along = dx * numpy.cos(direction) + dy * numpy.sin(direction)
        taper = width * numpy.clip(1 - along / reach, 0, 1)
        shape = numpy.maximum(shape, numpy.clip((taper - across) / 0.008, 0, 1) * (along > 0))
    for drop in range(40):
        direction, distance = rng.uniform(0, 2 * numpy.pi), rng.uniform(0.45, 0.92)
        size = rng.uniform(0.008, 0.035) * (1.2 - distance)
        cx, cy = numpy.cos(direction) * distance, numpy.sin(direction) * distance
        shape = numpy.maximum(shape, numpy.clip((size - numpy.sqrt((dx - cx) ** 2 + (dy - cy) ** 2)) / 0.006, 0, 1))
    thick = numpy.clip(1 - radius / 0.4, 0, 1) * (0.6 + 0.4 * periodic_noise(12))
    gloss = (periodic_noise(30, 2) > 0.7).astype(float) * thick
    color = to_color(base_hex, 0.75 + 0.35 * thick) * (1 - gloss[..., None] * 0.6) + to_color(highlight_hex, numpy.ones((SIZE, SIZE))) * (gloss[..., None] * 0.6)
    save(name, color, thick * 0.8 + gloss * 0.2, strength=5.0, alpha=shape * (0.75 + 0.25 * thick))


# Galvanised ductwork: the zinc's spangle in faint crystal patches, lock seams with rivets, grime gathered along them.
def galvanized(name, base_hex):
    spangle = numpy.floor(periodic_noise(40, 2) * 7) / 7
    seam = seams(512, 3)
    rivet = rivets(512, 12, 4)
    gathered = seam_grime(512, 16) * (0.5 + 0.5 * periodic_noise(8))
    shade = 0.9 + 0.14 * spangle - 0.3 * seam + 0.12 * rivet - 0.2 * gathered - 0.08 * periodic_noise(4)
    save(name, to_color(base_hex, shade), -seam * 0.6 + rivet * 0.5 + spangle * 0.05, strength=4.0)


# Cold mist: soft drifting cloud with wisps through it, mostly see-through; the floor shows through its thin parts. It
# draws unlit, so its colour is the dim blue-grey of mist in a cold dark room, not white, or it glows like smoke.
def mist(name, base_hex):
    cloud = periodic_noise(3) * 0.7 + periodic_noise(8) * 0.3
    alpha = numpy.clip((cloud - 0.35) * 1.6, 0, 1) * 0.2
    save(name, to_color(base_hex, numpy.ones((SIZE, SIZE))), numpy.zeros((SIZE, SIZE)), strength=1.0, alpha=alpha)


# Frozen beef: dark lean marbled with streaks of fat, a white cap of fat in patches, dusted with frost.
def frozen_meat(name, lean_hex, fat_hex, frost_hex):
    marbling = numpy.clip(1 - numpy.abs(periodic_noise(6, 3) - 0.5) / 0.02, 0, 1) * 0.45
    fat = numpy.maximum(numpy.clip((periodic_noise(4) - 0.68) * 4, 0, 1), marbling)
    frost = numpy.clip((periodic_noise(70, 2) - 0.55) * 3, 0, 1) * 0.5 + 0.12
    lean = to_color(lean_hex, 0.8 + 0.3 * periodic_noise(30, 3))
    color = lean * (1 - fat[..., None]) + to_color(fat_hex, 0.9 + 0.1 * periodic_noise(40, 2)) * fat[..., None]
    color = color * (1 - frost[..., None]) + to_color(frost_hex, numpy.ones((SIZE, SIZE))) * frost[..., None]
    save(name, color, fat * 0.4 + frost * 0.3, strength=3.0)


# Torn flesh: raw red muscle fibres running one way, darker clotted blood pooled between them.
def torn_flesh(name, raw_hex, clot_hex):
    fibres = numpy.repeat(periodic_noise(90, octaves=2)[:1, :], SIZE, axis=0) * 0.6 + periodic_noise(16) * 0.4
    clots = numpy.clip((periodic_noise(7) - 0.55) * 4, 0, 1)
    color = to_color(raw_hex, 0.7 + 0.5 * fibres)
    color = color * (1 - clots[..., None]) + to_color(clot_hex, 0.8 + 0.2 * periodic_noise(30, 2)) * clots[..., None]
    save(name, color, fibres * 0.6 - clots * 0.2, strength=4.0)


# Potting soil: dark crumbly earth in clods, damp patches darker, grit and pale pebbles through it and a little leaf litter.
def soil(name, earth_hex, pebble_hex, litter_hex):
    clods = periodic_noise(40, 3)
    damp = numpy.clip((periodic_noise(5) - 0.5) * 2, 0, 1)
    grit = periodic_noise(160, 2)
    pebbles = numpy.clip((periodic_noise(45, 2) - 0.74) * 6, 0, 1)
    litter = numpy.clip((periodic_noise(24, 2) - 0.78) * 6, 0, 1) * (periodic_noise(8) > 0.5)
    shade = 0.45 + 0.95 * clods + 0.25 * grit - 0.35 * damp
    color = to_color(earth_hex, shade)
    color = color * (1 - pebbles[..., None]) + to_color(pebble_hex, 0.8 + 0.3 * grit) * pebbles[..., None]
    color = color * (1 - litter[..., None] * 0.8) + to_color(litter_hex, 0.8 + 0.3 * clods) * (litter[..., None] * 0.8)
    save(name, color, clods * 0.6 + pebbles * 0.5 + grit * 0.15, strength=5.0)


# An algae culture seen through glass: green murk in drifting clouds, darker clumps, bright specks of growth.
def algae_culture(name, base_hex, speck_hex):
    clouds = periodic_noise(4) * 0.6 + periodic_noise(12) * 0.4
    clumps = numpy.clip((periodic_noise(9) - 0.62) * 4, 0, 1)
    specks = numpy.clip((periodic_noise(110, 2) - 0.78) * 7, 0, 1)
    color = to_color(base_hex, 0.6 + 0.6 * clouds - 0.35 * clumps)
    color = color * (1 - specks[..., None] * 0.7) + to_color(speck_hex, numpy.ones((SIZE, SIZE))) * (specks[..., None] * 0.7)
    save(name, color, clouds * 0.3, strength=1.5)


# A single water droplet for the misters' particles: a small white dot fading out from a bright core.
DROPLET_SIZE = 64


def spray_droplet(name):
    rows, columns = numpy.mgrid[0:DROPLET_SIZE, 0:DROPLET_SIZE]
    radius = numpy.hypot(columns - DROPLET_SIZE / 2 + 0.5, rows - DROPLET_SIZE / 2 + 0.5) / (DROPLET_SIZE / 2)
    alpha = numpy.clip(1 - radius, 0, 1) ** 1.6
    pixels = numpy.dstack((numpy.ones((DROPLET_SIZE, DROPLET_SIZE, 3)), alpha))
    Image.fromarray((pixels * 255).astype(numpy.uint8)).save(os.path.join(OUT_DIR, f"{name}_Albedo.png"))
    print("saved", name)


# Bone: worn ivory with faint lengthwise grain.
def bone(name, base_hex):
    grain = numpy.repeat(periodic_noise(64, octaves=2)[:1, :], SIZE, axis=0)
    save(name, to_color(base_hex, 0.85 + 0.12 * grain + 0.06 * periodic_noise(20)), grain * 0.2, strength=2.0)


# A glaze of ice on a floor: a ragged pool whose edge feathers out to nothing, so the floor shows through it and it never
# reads as a cut-out shape; frosted crystals gather toward its edge and hairline cracks cross its middle.
# The garden's leaves: four leaf shapes, one per quarter, each standing on its stalk at the quarter's bottom edge with its
# tip toward the top (a broad leaf, a long blade, a round vine leaf, a small pointed one), cut out by alpha, with a pale
# midrib, veins running out and up from it and a darker rim.
LEAF_SHAPES = ((("#4f7d32", 0.85, 0.8, 0.2), ("#5f8a2a", 0.42, 0.6, 0.0)),
               (("#3f6e36", 0.95, 0.5, 0.4), ("#6a943a", 0.68, 0.9, 0.0)))


def leaf_atlas(name):
    half = SIZE // 2
    rows, columns = numpy.mgrid[0:half, 0:half]
    across = (columns - half / 2) / (half * 0.46)
    along = 1 - (rows - half * 0.04) / (half * 0.92)
    color = numpy.zeros((SIZE, SIZE, 3))
    alpha = numpy.zeros((SIZE, SIZE))
    for cell_row, shapes in enumerate(LEAF_SHAPES):
        for cell_column, (base_hex, width, roundness, taper) in enumerate(shapes):
            share = numpy.clip(along, 0, 1)
            stalk = 0.08
            blade = numpy.clip((share - stalk) / (1 - stalk), 0, 1)
            edge = width * numpy.sin(numpy.pi * blade) ** roundness * (1 - taper * blade)
            edge = numpy.where(share < stalk, 0.04, edge)
            inside = ((numpy.abs(across) < edge) & (along > 0) & (along < 1)).astype(float)
            veins = numpy.clip(1 - numpy.abs(((blade - numpy.abs(across) * 0.55) * 9) % 1 - 0.5) / 0.08, 0, 1) * 0.5
            rib = numpy.clip(1 - numpy.abs(across) / 0.035, 0, 1)
            rim = numpy.clip((numpy.abs(across) - edge * 0.8) / (edge * 0.2 + 1e-6), 0, 1)
            shade = 0.85 + 0.25 * numpy.maximum(veins, rib) - 0.25 * rim + 0.1 * (periodic_noise(40, 2)[:half, :half] - 0.5)
            top, left = (1 - cell_row) * half, cell_column * half
            color[top:top + half, left:left + half] = to_color(base_hex, shade)
            alpha[top:top + half, left:left + half] = inside
    save(name, color, alpha * 0.3, strength=2.0, alpha=alpha)


def ice_sheet(name, base_hex):
    rows, columns = numpy.mgrid[0:SIZE, 0:SIZE]
    dx, dy = (columns - SIZE / 2) / (SIZE / 2), (rows - SIZE / 2) / (SIZE / 2)
    radius, angle = numpy.sqrt(dx * dx + dy * dy), numpy.arctan2(dy, dx)
    rim = 0.62 + 0.07 * numpy.sin(angle * 5 + 0.7) + 0.04 * numpy.sin(angle * 11 + 2.1) + 0.18 * (periodic_noise(5) - 0.5)
    body = numpy.clip((rim - radius) / 0.3, 0, 1) ** 1.5
    crystals = numpy.clip((periodic_noise(48, 2) - 0.55) * 4, 0, 1) * numpy.clip(radius / rim, 0, 1)
    cracks = numpy.clip(1 - numpy.abs(periodic_noise(9, 3) - 0.5) / 0.012, 0, 1) * 0.6
    frost = numpy.maximum(crystals, cracks)
    color = to_color(base_hex, 0.85 + 0.3 * frost)
    save(name, color, frost * 0.5, strength=3.0, alpha=body * (0.32 + 0.4 * frost))


# Vapour for a burst pipe. The jet: a plume narrow and dense at its nozzle (v = 0), streaked along its length and soft at
# its sides, thinning out to nothing at its far end. A puff: a soft round cloud with ragged edges.
def steam_jet(name, base_hex):
    rows, columns = numpy.mgrid[0:SIZE, 0:SIZE] / SIZE
    streaks = numpy.repeat(periodic_noise(24, octaves=2)[:1, :], SIZE, axis=0) * 0.6 + periodic_noise(10) * 0.4
    across = numpy.sin(numpy.pi * columns) ** 3
    # image rows run top to bottom while a texture's v runs bottom to top, so the nozzle's v = 0 is the bottom row
    along = numpy.clip(rows, 0, 1) ** 1.3
    alpha = numpy.clip(across * along * (0.5 + 0.7 * streaks), 0, 1) * 0.33
    save(name, to_color(base_hex, numpy.ones((SIZE, SIZE))), numpy.zeros((SIZE, SIZE)), strength=1.0, alpha=alpha)


def steam_puff(name, base_hex):
    rows, columns = numpy.mgrid[0:SIZE, 0:SIZE] / SIZE
    radius = numpy.sqrt((rows - 0.5) ** 2 + (columns - 0.5) ** 2) * 2
    ragged = radius + 0.25 * (periodic_noise(6) - 0.5)
    alpha = numpy.clip(1 - ragged, 0, 1) ** 2.4 * (0.6 + 0.4 * periodic_noise(14)) * 0.7
    save(name, to_color(base_hex, numpy.ones((SIZE, SIZE))), numpy.zeros((SIZE, SIZE)), strength=1.0, alpha=alpha)


def lab_tile():
    tile = seams(256, 4)
    stains = periodic_noise(4)
    shade = 0.95 - 0.14 * stains - 0.45 * tile - 0.05 * periodic_noise(60, 2) - 0.12 * seam_grime(256, 14)
    save("LabTile", to_color("#e4e7e1", shade), -tile * 0.6)


os.makedirs(OUT_DIR, exist_ok=True)
painted_panel("CreamPanel", "#c8c1b1", 512, 0.6, "#7a776f", 0)
painted_panel("TanPanel", "#b8996e", 512, 0.5, "#6e5a44", 0)
painted_panel("DarkMetal", "#55524c", 1024, 0.4, "#8a867e", 30)
painted_panel("RustPaint", "#b85c2c", 512, 0.5, "#5c3624", 20)
enamel("Equipment", "#5f6468", "#7c7a74")
floor_plate()
grating()
hazard()
lab_tile()
door_plate("DoorPanel", "#4f5b62", "#8a9296")
moulded_shell("PodShell", "#e6e4de", "#cfc6a8")
painted_panel("ShuttleHull", "#d9d5c9", 256, 0.3, "#7f817c", 45)
painted_panel("Steel", "#8c8f8b", 512, 0.3, "#b5b8b3", 25)
painted_panel("CrateDark", "#2f3127", 512, 0.3, "#6a6c60", 20)
painted_panel("CratePaint", "#5e613f", 512, 0.35, "#8a8a6a", 25)
painted_panel("CabinetPaint", "#9b978b", 512, 0.3, "#c2bfb6", 15)
painted_panel("BarrelPaint", "#7b3e23", 512, 0.4, "#5c3624", 20)
door_plate("LockerDoor", "#505c64", "#8a9296")
corrugated("ContainerRed", "#7a3326", "#4a2a20")
corrugated("ContainerBlue", "#34506a", "#5a5650")
corrugated("ContainerGreen", "#46593b", "#5a5650")
enamel("ConsoleTrim", "#2c2f30", "#5a5c58")
enamel("PanelFace", "#1a1c1c", "#3a3c3a")
enamel("Tabletop", "#bdb7a7", "#8f8a7e")
enamel("Housing", "#b9b3a3", "#8a857a")
moulded_shell("Wrap", "#b9b4a6", "#a39b80")
quilted_padding("Leather", "#5c3524", 192)
quilted_padding("LeatherDark", "#3a2419", 192)
quilted_padding("SeatPadding", "#55585a", 160)
quilted_padding("Mattress", "#6c6b61", 160)
quilted_padding("Pillow", "#b7b3a5", 256)
quilted_padding("Blanket", "#3e5244", 320)
linen("Linen", "#d2cec2", "#c4b896")
goo_splat("GooSplat", "#4f6a1c", "#c8e070")
galvanized("DuctMetal", "#a4aaa8")
mist("Mist", "#7d8e9b")
ice_sheet("IceSheet", "#c2d3df")
leaf_atlas("Leaves")
frozen_meat("FrozenMeat", "#6b2621", "#e2d6c2", "#dfe8ee")
bone("Bone", "#d8cdb4")
soil("Soil", "#3b2a1e", "#8a7f70", "#5a4a24")
spray_droplet("SprayDroplet")
algae_culture("Algae", "#3f7a2a", "#b8e070")
painted_panel("TankBase", "#3a423f", 256, 0.5, "#8a8f88", 18)
painted_panel("Planter", "#6f6a5c", 512, 0.7, "#a59d88", 10)
torn_flesh("TornFlesh", "#9c2a22", "#3d0c0a")
steam_jet("SteamJet", "#d4dee6")
steam_puff("SteamPuff", "#c6d2db")
painted_panel("ShuttleStripe", "#9a3328", 256, 0.35, "#6a6560", 30)
quilted_padding("Padding", "#b9c6cc", 128)
quilted_padding("TanPadding", "#b48c5a", 128)
bubbles("Bubbles", 70, 31)
