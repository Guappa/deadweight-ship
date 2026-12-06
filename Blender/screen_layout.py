ATLAS_SIZE = 2048
CELL_WIDTH, CELL_HEIGHT = 512, 384
COLUMNS = ATLAS_SIZE // CELL_WIDTH
SCREENS = ("boot", "nav", "sweep", "environment", "crew", "comms", "cargo", "medbay", "containment", "quarantine",
           "autopsy", "airlock", "signin", "schematic", "readout", "power")


def cell(name):
    index = SCREENS.index(name)
    return (index % COLUMNS) * CELL_WIDTH, (index // COLUMNS) * CELL_HEIGHT


def uv_rect(name, inset=4):
    x, y = cell(name)
    u0, u1 = (x + inset) / ATLAS_SIZE, (x + CELL_WIDTH - inset) / ATLAS_SIZE
    v1 = 1 - (y + inset) / ATLAS_SIZE
    v0 = 1 - (y + CELL_HEIGHT - inset) / ATLAS_SIZE
    return u0, v0, u1, v1
