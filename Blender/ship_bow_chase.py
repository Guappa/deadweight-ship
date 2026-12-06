import json

from ship_brood import STINGER_HIT
from ship_deck_c import DECK_C, SEAL_DOOR_X, SEAL_HEADER, SEAL_JAMB, SKIN
from ship_lift import direction_to_unity, to_unity

# Deck C's climax, in the forward corridor past the reactor, in plan coordinates and seconds from the trigger. Something
# growls in the dark at the corridor's far end; then it charges, seen only as the dead ceiling lights flash on over it one
# after another, each closer; the seal door slams down in front of it and it pounds on the door. The door stays shut until
# the event resets, when it grinds open again, so the next player can set it off.
# walking in from the reactor sets it off: the first stretch of the corridor, this deep
TRIGGER_DEPTH, TRIGGER_HEIGHT = 2.0, 2.4
# the growl's clip swells at 0.6 s and dies by 2.8 s, before the charge
GROWL_X, GROWL_HEIGHT = 86.6, 1.6
# The charge's clip lands a footfall every STEP seconds from FIRST_STEP into it (fitted to its hits). The creature's gait
# is sped up to plant a foot on the same beat, at every multiple of STEP from the event's start, and the clip is cued so its
# first footfall lands on one; the run starts with it.
FIRST_STEP, STEP = 0.219, 0.324
CHARGE_CUE = 9 * STEP - FIRST_STEP
# it stops with its head just short of the seal door
RUN_FROM, RUN_TO, RUN_START, RUN_END = 86.8, 74.0, CHARGE_CUE, 5.8
# a lamp's double blink round a footfall, the one nearest the moment the creature passes under it, so each glimpse lands
# with a step; the last lamp, past where it stops, catches it at the door
BLINK = ((-0.04, 0.04), (0.09, 0.24))
LAST_FLASH = 5.62
FLICKER_CUE = 3.0
# the door drops in an eighth of a second and lands with the slam's hit, 0.1 s into its clip, and the stinger's
SLAM, SLAM_SECONDS, SLAM_SOUND_LEAD = 5.85, 0.12, 0.1
POUNDING_CUE = 6.6
# the impacts in the pounding's clip: each a jump of 40 dB or more within 40 ms, as seconds from its start and its peak
# level in dB; the clip's quiet knocks and the swell at 6.6 s are no blows
POUNDS = ((0.32, -17.9), (1.01, -13.2), (1.58, -15.2), (2.20, -17.9), (3.34, -15.7), (4.45, -16.6), (5.45, -14.7), (6.18, -14.7))
# the reopening's clip clunks 0.2 s in and grinds on to 2.6 s; the door rises over the grind
REOPEN, REOPEN_SOUND_LEAD, REOPEN_SECONDS = 60.0, 0.2, 2.4
SECONDS = 64.0
# the door is a stack of slats stowed inside the frame's header, each dropping to its place; they overlap and alternate
# front and back so no two share a plane
SLATS, SLAT_HEIGHT, SLAT_THICKNESS, SLAT_STAGGER = 6, 0.49, 0.04, 0.06


def flash_times(lamp_xs):
    footfalls = []
    step = CHARGE_CUE + FIRST_STEP
    while step < RUN_END:
        footfalls.append(step)
        step += STEP
    times = []
    for x in lamp_xs:
        under = RUN_START + (RUN_FROM - x) / (RUN_FROM - RUN_TO) * (RUN_END - RUN_START)
        if under >= RUN_END:
            times.append(LAST_FLASH)
            continue
        pick = min((footfall for footfall in footfalls if footfall not in times), key=lambda footfall: abs(footfall - under))
        times.append(pick)
    return times


def write_bow_chase(path, corridor):
    x0, y0, x1, y1 = corridor.rect
    middle = (y0 + y1) / 2
    landing = SLAM + SLAM_SECONDS
    dead = sorted((center for center, lit in corridor.light_panels if not lit and center[0] > SEAL_DOOR_X), key=lambda center: -center[0])
    lamps, windows = [], []
    for (x, y), start in zip(dead, flash_times([x for x, _ in dead])):
        # each blink as its on and off moment, one after another (Unity's JSON reader takes no lists of lists)
        blinks = [moment for on, off in BLINK for moment in (start + on, start + off)]
        lamps.append({"position": to_unity((x, y, DECK_C + 3.0)), "blinks": blinks})
        windows += [blinks[index:index + 2] for index in range(0, len(blinks), 2)]
    door_low, door_high = y0 + SKIN + 0.005 + SEAL_JAMB, y1 - SKIN - 0.005 - SEAL_JAMB
    route = [{"time": time, "position": to_unity((x, middle, DECK_C)), "heading": direction_to_unity((-1, 0, 0)), "up": [0, 1, 0]}
             for time, x in ((0.0, RUN_FROM), (RUN_START, RUN_FROM), (RUN_END, RUN_TO))]
    corners = [to_unity((x0 + 0.2, y0 + SKIN, DECK_C)), to_unity((x0 + 0.2 + TRIGGER_DEPTH, y1 - SKIN, DECK_C + TRIGGER_HEIGHT))]
    entry = {
        "seconds": SECONDS,
        "triggerMin": [min(a, b) for a, b in zip(*corners)], "triggerMax": [max(a, b) for a, b in zip(*corners)],
        "route": route, "stepSeconds": STEP, "visible": [moment for window in sorted(windows) for moment in window], "lamps": lamps,
        "growl": to_unity((GROWL_X, middle, DECK_C + GROWL_HEIGHT)), "chargeCue": CHARGE_CUE, "flickerCue": FLICKER_CUE,
        "flicker": to_unity(((SEAL_DOOR_X + x1) / 2, middle, DECK_C + 2.2)), "stingerCue": landing - STINGER_HIT,
        "doorCenter": to_unity((SEAL_DOOR_X, (door_low + door_high) / 2, DECK_C)), "doorWidth": door_high - door_low + 0.2,
        "doorHeight": SEAL_HEADER, "slats": SLATS, "slatHeight": SLAT_HEIGHT, "slatThickness": SLAT_THICKNESS, "slatStagger": SLAT_STAGGER,
        "slam": SLAM, "slamSeconds": SLAM_SECONDS, "slamCue": landing - SLAM_SOUND_LEAD,
        "poundingCue": POUNDING_CUE, "pounds": [POUNDING_CUE + time for time, _ in POUNDS], "poundLevels": [level for _, level in POUNDS],
        "reopen": REOPEN, "reopenSeconds": REOPEN_SECONDS, "reopenCue": REOPEN - REOPEN_SOUND_LEAD,
    }
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(entry, handle, indent=1)
    return len(lamps)
