import math
import random
import sys

import numpy
from PIL import Image, ImageFilter

OUTPUT = sys.argv[1]
WIDTH, HEIGHT = 4096, 2048
rng = random.Random(42)

sky = numpy.zeros((HEIGHT, WIDTH, 3), dtype=numpy.float32)

columns = numpy.linspace(0, 2 * math.pi, WIDTH, endpoint=False)
rows = numpy.linspace(-math.pi / 2, math.pi / 2, HEIGHT)
longitude, latitude = numpy.meshgrid(columns, rows)
band = numpy.exp(-((latitude - 0.25 * numpy.sin(longitude * 1.0 + 0.6)) / 0.22) ** 2)
haze = numpy.zeros_like(band)
for frequency, weight in ((2, 0.5), (5, 0.3), (11, 0.2)):
    phase = rng.uniform(0, 10)
    haze += weight * (0.5 + 0.5 * numpy.sin(longitude * frequency + phase) * numpy.cos(latitude * frequency * 1.7 + phase * 0.7))
nebula = band * haze
sky[..., 0] += nebula * 0.050
sky[..., 1] += nebula * 0.035
sky[..., 2] += nebula * 0.075

for _ in range(14000):
    x = rng.randrange(WIDTH)
    latitude_sample = math.asin(rng.uniform(-1, 1))
    y = int((latitude_sample / math.pi + 0.5) * (HEIGHT - 1))
    brightness = rng.random() ** 6 * 1.6 + 0.08
    tint = rng.choice(((1.0, 0.95, 0.88), (0.85, 0.9, 1.0), (1.0, 1.0, 1.0), (1.0, 0.85, 0.75)))
    radius = 1 if brightness < 0.9 else 2
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            falloff = math.exp(-(dx * dx + dy * dy) / max(0.5, radius * 0.8))
            yy, xx = y + dy, (x + dx) % WIDTH
            if 0 <= yy < HEIGHT:
                sky[yy, xx] += [c * brightness * falloff for c in tint]

image = Image.fromarray((numpy.clip(sky, 0, 1) ** (1 / 1.1) * 255).astype(numpy.uint8))
image.save(OUTPUT)
print("saved", OUTPUT, image.size)
