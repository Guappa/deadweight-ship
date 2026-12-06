import math
import random

from mathutils import Vector

from rust_layout import BLOOD_POOLS, BLOOD_RUNS, uv_rect
from ship_rust import DECAL_LIFT, decal
from ship_soft import UP
from ship_walls import KICK_HEIGHT, TRIM_DEPTH, TRIM_HEIGHT, TRIM_Z

# a stain overlapping another on the same surface sits one step further out, clear of the z-fight scan's tolerance
LAYER_STEP = 0.0015


class Stains:
    def __init__(self, mesh, origin, seed):
        self.mesh, self.origin, self.rng, self.placed = mesh, Vector(origin), random.Random(seed), {}

    # The lowest layer no overlapping stain on this surface already uses, so stacks stay as thin as the overlaps need.
    def lift(self, surface, center, reach):
        placed = self.placed.setdefault(surface, [])
        taken = {layer for other, other_reach, layer in placed if (other - center).length < reach + other_reach}
        layer = next(layer for layer in range(len(placed) + 1) if layer not in taken)
        placed.append((center, reach, layer))
        return DECAL_LIFT + layer * LAYER_STEP

    def floor(self, center, half_length, half_width, angle=None, z=0.0):
        angle = self.rng.uniform(0, math.pi) if angle is None else angle
        along = Vector((math.cos(angle), math.sin(angle), 0))
        across = UP.cross(along)
        flat = Vector((center[0], center[1], 0))
        middle = flat + UP * (z + self.lift(("floor", round(z, 3)), flat, math.hypot(half_length, half_width))) - self.origin
        decal(self.mesh, [middle - along * half_length - across * half_width, middle + along * half_length - across * half_width,
                          middle + along * half_length + across * half_width, middle - along * half_length + across * half_width],
              uv_rect("blood_pool", self.rng.randrange(BLOOD_POOLS)))

    def wall(self, point, normal, half_width, half_height, uv):
        point, normal = Vector(point), Vector(normal).normalized()
        right = UP.cross(normal).normalized()
        surface = (tuple(round(c, 3) for c in normal), round(point.dot(normal), 3))
        middle = point - self.origin + normal * self.lift(surface, point, math.hypot(half_width, half_height))
        decal(self.mesh, [middle - right * half_width - UP * half_height, middle + right * half_width - UP * half_height,
                          middle + right * half_width + UP * half_height, middle - right * half_width + UP * half_height], uv)

    # A splatter with blood run down the wall below it. On a room wall (banded) the splatter sits wholly above the trim,
    # whose face would hide part of it; a run crossing the trim carries on over its face, and stops above the kick plate.
    def splatter(self, point, normal, size, run_length, banded=True):
        point, floor = Vector(point), self.origin.z
        trim_bottom, trim_top = floor + TRIM_Z, floor + TRIM_Z + TRIM_HEIGHT
        if banded:
            point.z = max(point.z, trim_top + 0.02 + size * 0.8)
        self.wall(point, normal, size, size * 0.8, uv_rect("blood_pool", self.rng.randrange(BLOOD_POOLS)))
        if run_length <= 0:
            return
        top = point.z - size * 0.2
        bottom = max(top - run_length, floor + KICK_HEIGHT + 0.05) if banded else top - run_length
        uv = uv_rect("blood_run", self.rng.randrange(BLOOD_RUNS))
        self.wall(Vector((point.x, point.y, (top + bottom) / 2)), normal, size * 0.45, (top - bottom) / 2, uv)
        if banded and bottom < trim_bottom and top > trim_top:
            u0, v0, u1, v1 = uv
            share = lambda z: v0 + (v1 - v0) * (z - bottom) / (top - bottom)
            on_trim = Vector((point.x, point.y, (trim_bottom + trim_top) / 2)) + Vector(normal).normalized() * TRIM_DEPTH
            self.wall(on_trim, normal, size * 0.45, TRIM_HEIGHT / 2, (u0, share(trim_bottom), u1, share(trim_top)))


# The isolation cell after something got loose in it: the floor awash with pools, a drag trail from the strapped bed to
# the cell door, every wall sprayed and dripping, smears down the inside of the glass and the mattress soaked through.
# Everything is given in deck plan coordinates and laid out relative to where this prop is placed.
def quarantine_bloodbath(mesh, fixtures, origin, cell, glass_y, door_x, bed_top, ribs):
    x0, y0, x1, y1 = cell
    stains = Stains(mesh.decal, origin, "quarantine-bloodbath")
    rng = stains.rng
    for _ in range(11):
        stains.floor((rng.uniform(x0 + 0.5, x1 - 0.5), rng.uniform(y0 + 0.4, y1 - 0.35)), rng.uniform(0.45, 0.95), rng.uniform(0.35, 0.7))
    start, end = Vector((bed_top[0] - 0.7, bed_top[1] + 0.5, 0)), Vector((door_x, glass_y - 0.35, 0))
    heading = math.atan2(end.y - start.y, end.x - start.x)
    steps = 7
    for step in range(steps):
        point = start.lerp(end, step / (steps - 1))
        stains.floor((point.x + rng.uniform(-0.08, 0.08), point.y), 0.34, 0.17, angle=heading)
    stains.floor((door_x, glass_y - 0.3), 0.6, 0.45)
    stains.floor((bed_top[0], bed_top[1]), 0.35, 0.24, z=bed_top[2])
    clear_of_ribs = lambda value, reach: all(abs(value - rib) > reach + 0.12 for rib in ribs)
    x = x0 + 0.3
    while x < x1 - 0.3:
        size = rng.uniform(0.28, 0.5)
        if clear_of_ribs(x, size):
            stains.splatter((x, y0, rng.uniform(1.1, 2.0)), (0, 1, 0), size, rng.uniform(0.5, 1.1))
        x += rng.uniform(0.45, 0.8)
    for wall_x, normal in ((x0, (1, 0, 0)), (x1, (-1, 0, 0))):
        for y, height in ((rng.uniform(1.75, 1.95), rng.uniform(1.2, 1.7)), (rng.uniform(2.4, 2.6), rng.uniform(1.8, 2.15))):
            stains.splatter((wall_x, y, height), normal, rng.uniform(0.28, 0.42), rng.uniform(0.6, 1.1))
    for x, height in ((door_x - 0.4, 1.45), (door_x + 0.15, 1.1), (door_x + 1.6, 1.25), (x0 + 1.2, 1.7), (x1 - 1.0, 1.55)):
        stains.splatter((x, glass_y, height), (0, -1, 0), rng.uniform(0.22, 0.36), rng.uniform(0.7, 1.15), banded=False)
