import os
import sys

import numpy
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rust_layout import ATLAS_SIZE, BLOOD_POOLS, BLOOD_RUNS, PUDDLES, STREAKS, cell

OUTPUT = sys.argv[1]
RUST_DARK = numpy.array([58, 30, 16], dtype=float) / 255
RUST_ORANGE = numpy.array([138, 70, 30], dtype=float) / 255
RUST_PIT = numpy.array([34, 18, 10], dtype=float) / 255
BLOOD_DRIED = numpy.array([38, 5, 4], dtype=float) / 255
BLOOD_THIN = numpy.array([92, 12, 9], dtype=float) / 255


def smooth_noise(rng, height, width, scale):
    coarse = rng.random((max(2, height // scale + 2), max(2, width // scale + 2)))
    image = Image.fromarray((coarse * 255).astype(numpy.uint8)).resize((width, height), Image.BICUBIC)
    return numpy.asarray(image, dtype=float) / 255


def streak(rng, width, height):
    columns = numpy.arange(width)[None, :]
    rows = numpy.arange(height)[:, None]
    depth = rows / height
    spread = width * (0.05 + 0.3 * numpy.sqrt(depth)) * (0.8 + 0.4 * smooth_noise(rng, height, 1, 60))
    edge_noise = smooth_noise(rng, height, width, 28) * 0.5 + 0.75
    stain = numpy.exp(-((columns - width / 2) / spread) ** 2 * edge_noise)
    stain *= numpy.clip(1 - depth / rng.uniform(0.7, 0.95), 0, 1) ** 1.3
    alpha = stain * (0.5 + 0.3 * smooth_noise(rng, height, width, 24))
    source = numpy.exp(-((columns - width / 2) / (width * 0.08)) ** 2) * numpy.exp(-((rows - 34) / 24.0) ** 2)
    alpha = numpy.maximum(alpha, source * 0.85)
    for _ in range(rng.integers(3, 6)):
        center = width / 2 + rng.normal(0, width * 0.12)
        length = rng.uniform(0.3, 0.8) * height
        run_width = rng.uniform(6, 14)
        wobble = smooth_noise(rng, height, 1, 60)[:, 0] * 8 - 4
        drift = width / 2 + (center - width / 2) * numpy.sqrt(numpy.clip(rows / length, 0, 1))
        offset = (columns - drift - wobble[:, None]) / (run_width * (1 - 0.5 * numpy.clip(rows / length, 0, 1)))
        fade = numpy.clip(1 - rows / length, 0, 1) ** 0.6
        alpha = numpy.maximum(alpha, numpy.exp(-offset ** 2) * fade * rng.uniform(0.6, 0.85))
        bead = numpy.exp(-((columns - center - wobble[int(min(length, height - 1))]) ** 2 + (rows - length * 0.96) ** 2) / (run_width * 0.7) ** 2)
        alpha = numpy.maximum(alpha, bead * 0.4)
    edges = numpy.clip(rows / 60.0, 0, 1) * numpy.clip(numpy.minimum(columns, width - 1 - columns) / 24.0, 0, 1)
    return numpy.clip(alpha * edges, 0, 0.9)


# Rust on a floor is corrosion, not a stain: a broken patch that frays into islands and flecks, pitted darker inside,
# with no smooth outline or tide ring (those read as a dried puddle).
def puddle(rng, size):
    rows, columns = numpy.mgrid[0:size, 0:size]
    stretch = rng.uniform(1.0, 1.5)
    radius = numpy.hypot((rows - size / 2) * stretch, columns - size / 2) / (size / 2)
    body = 0.55 * smooth_noise(rng, size, size, 48) + 0.3 * smooth_noise(rng, size, size, 16) + 0.15 * smooth_noise(rng, size, size, 5)
    reach = numpy.clip((0.95 - radius) / 0.55, 0, 1)
    patch = numpy.clip((body * (0.35 + 0.65 * reach) - 0.38) / 0.06, 0, 1)
    flecks = numpy.clip((smooth_noise(rng, size, size, 3) - 0.78) / 0.05, 0, 1) * numpy.clip((1.0 - radius) / 0.4, 0, 1)
    alpha = numpy.maximum(patch * (0.6 + 0.3 * smooth_noise(rng, size, size, 9)), flecks * 0.55)
    pits = numpy.clip((smooth_noise(rng, size, size, 4) - 0.6) / 0.15, 0, 1) * patch
    return numpy.clip(alpha, 0, 0.92), pits


def rust_colour(rng, alpha, pits):
    height, width = alpha.shape
    mix = smooth_noise(rng, height, width, 10)[..., None]
    colour = RUST_DARK * (1 - mix) + RUST_ORANGE * mix
    colour = colour * (1 - pits[..., None] * 0.7) + RUST_PIT * pits[..., None] * 0.7
    return numpy.dstack((colour, alpha))


# Blood spilled over an edge: a solid band where it pours over, one main run reaching the bottom and thinner runs that
# stop short with a bead at their tips.
def blood_run(rng, width, height):
    rows, columns = numpy.mgrid[0:height, 0:width]
    band_depth = height * (0.05 + 0.1 * smooth_noise(rng, 1, width, 14))
    alpha = numpy.clip((band_depth - rows) / 2.0, 0, 1) * numpy.clip((width * 0.36 - abs(columns - width / 2)) / 2.5, 0, 1)
    runs = [(width / 2 + rng.normal(0, width * 0.06), height, rng.uniform(11, 15))]
    runs += [(width / 2 + rng.normal(0, width * 0.22), rng.uniform(0.25, 0.7) * height, rng.uniform(4, 8)) for _ in range(rng.integers(2, 4))]
    for center, length, run_width in runs:
        wobble = smooth_noise(rng, height, 1, 40)[:, 0] * 6 - 3
        taper = 1 - 0.35 * numpy.clip(rows / length, 0, 1)
        body = numpy.clip((run_width * taper - abs(columns - center - wobble[:, None])) / 2.0, 0, 1) * (rows <= length)
        tip = min(int(length) - 1, height - 1)
        bead = numpy.clip((run_width * 0.9 - numpy.hypot(columns - center - wobble[tip], rows - tip + run_width * 0.4)) / 2.0, 0, 1)
        alpha = numpy.maximum(alpha, numpy.maximum(body, bead * (length < height)))
    return numpy.clip(alpha, 0, 0.95)


# A pool with lobed edges and a spray of droplets around it, thinner and lighter toward its rim.
def blood_pool(rng, size):
    rows, columns = numpy.mgrid[0:size, 0:size]
    radius = numpy.hypot((rows - size / 2) * rng.uniform(1.3, 1.6), columns - size / 2) / (size / 2)
    edge = 0.3 + 0.4 * smooth_noise(rng, size, size, 36) + 0.12 * smooth_noise(rng, size, size, 12)
    pool = numpy.clip((edge - radius) / 0.025, 0, 1)
    drops = numpy.zeros((size, size))
    for _ in range(rng.integers(10, 18)):
        angle, distance = rng.uniform(0, 2 * numpy.pi), rng.uniform(0.55, 0.92) * size / 2
        drop_radius = rng.uniform(1.5, 5.0)
        cx, cy = size / 2 + numpy.cos(angle) * distance, size / 2 + numpy.sin(angle) * distance
        drops = numpy.maximum(drops, numpy.clip((drop_radius - numpy.hypot(columns - cx, rows - cy)) / 1.5, 0, 1))
    thickness = numpy.clip((edge - radius) / 0.2, 0, 1)
    return numpy.clip(numpy.maximum(pool, drops), 0, 0.96), thickness


def blood_colour(rng, alpha, thickness):
    height, width = alpha.shape
    thickness = numpy.clip(thickness * (0.8 + 0.4 * smooth_noise(rng, height, width, 12)), 0, 1)[..., None]
    colour = BLOOD_THIN * (1 - thickness) + BLOOD_DRIED * thickness
    return numpy.dstack((colour, alpha))


def colourise(rng, alpha):
    height, width = alpha.shape
    mix = smooth_noise(rng, height, width, 24)[..., None]
    colour = RUST_DARK * (1 - mix) + RUST_ORANGE * mix
    colour = colour * (0.75 + 0.25 * alpha[..., None])
    return numpy.dstack((colour, alpha))


def main():
    rng = numpy.random.default_rng(17)
    atlas = numpy.zeros((ATLAS_SIZE, ATLAS_SIZE, 4))
    for index in range(STREAKS):
        x, y, (width, height) = cell("streak", index)
        atlas[y:y + height, x:x + width] = colourise(rng, streak(rng, width, height))
    for index in range(PUDDLES):
        x, y, (width, height) = cell("puddle", index)
        atlas[y:y + height, x:x + width] = rust_colour(rng, *puddle(rng, width))
    for index in range(BLOOD_RUNS):
        x, y, (width, height) = cell("blood_run", index)
        run = blood_run(rng, width, height)
        atlas[y:y + height, x:x + width] = blood_colour(rng, run, numpy.full_like(run, 0.6))
    for index in range(BLOOD_POOLS):
        x, y, (width, height) = cell("blood_pool", index)
        atlas[y:y + height, x:x + width] = blood_colour(rng, *blood_pool(rng, width))
    Image.fromarray((numpy.clip(atlas, 0, 1) * 255).astype(numpy.uint8), "RGBA").save(OUTPUT)
    print("saved", OUTPUT)


main()
