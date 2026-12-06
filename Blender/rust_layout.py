ATLAS_SIZE = 1024
STREAK_SIZE = (256, 512)
PUDDLE_SIZE = (256, 256)
BLOOD_RUN_SIZE = (128, 256)
BLOOD_POOL_SIZE = (256, 256)
STREAKS, PUDDLES = 4, 4
BLOOD_RUNS, BLOOD_POOLS = 4, 2
BLOOD_ROW = STREAK_SIZE[1] + PUDDLE_SIZE[1]


def cell(kind, index):
    if kind == "streak":
        return index * STREAK_SIZE[0], 0, STREAK_SIZE
    if kind == "blood_run":
        return index * BLOOD_RUN_SIZE[0], BLOOD_ROW, BLOOD_RUN_SIZE
    if kind == "blood_pool":
        return BLOOD_RUNS * BLOOD_RUN_SIZE[0] + index * BLOOD_POOL_SIZE[0], BLOOD_ROW, BLOOD_POOL_SIZE
    return index * PUDDLE_SIZE[0], STREAK_SIZE[1], PUDDLE_SIZE


def uv_rect(kind, index, inset=2):
    x, y, (width, height) = cell(kind, index)
    u0, u1 = (x + inset) / ATLAS_SIZE, (x + width - inset) / ATLAS_SIZE
    v1 = 1 - (y + inset) / ATLAS_SIZE
    v0 = 1 - (y + height - inset) / ATLAS_SIZE
    return u0, v0, u1, v1
