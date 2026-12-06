import math
import random

from ship_furniture import (Frame, barrel, bench, booth, bunk, coffee_machine, counter, crate, desk_with_chair, fridge, locker_bank,
                            low_table, prep_table, shelf_unit, sofa, tray_stack, wall_cabinets)
from containment import TUBE_STATES
from ship_amenities import BASIN_PITCH, STALL_WIDTH, shower_stalls, towel_rail, wash_basins
from ship_cockpit import console, rack, seat
from ship_cryo import POD_ANGLES, SEALED_PODS, cryo_hub, cryo_pod
from ship_equipment import cable_reel, radio_cabinet, tank_rack
from ship_lift import CALLS, call_post
from ship_mess import floor_rings, galley_counter, mess_screen_unit, mug_shelf, round_mess_table
from ship_furniture import chair
from ship_blood import quarantine_bloodbath
from ship_medical import (BED_DECK, autopsy_table, exam_table, instrument_tray, isolation_partition, iv_stand, jar_shelf, med_bed, med_cabinet,
                          sheeted_body, specimen_tube, surgical_lamp)
from ship_props import LOCAL_ALONG, LOCAL_FORWARD, ORIGIN
from ship_rust import rust_puddle
from ship_soft import UP

SKIN = 0.1
# midway between two ceiling light panels, so the screen ring's hanger rods clear both
MESS_TABLE_X = 44.4
MESS_GALLEY_START = 11.6
MESS_GALLEY_RUNS = (("East", 51 - SKIN, (-1, 0, 0), 4.0), ("West", 36 + SKIN, (1, 0, 0), 3.4))


# The galley runs as wall features, so the walls behind them carry no ribs or trim for the shelves to cut through.
def mess_wall_features():
    return [(side[0], MESS_GALLEY_START, MESS_GALLEY_START + length) for side, _, _, length in MESS_GALLEY_RUNS]


# One big round table under a hanging screen ring, galley runs with mug shelves along both side walls, booths by the window.
def mess_hall(room, props):
    name, floor_z = room.name, room.floor_z
    for number, x in ((1, 38.4), (3, 48.6)):
        props.place(name, f"MessHall Booth {number}", "Booth", (x, 17.9, floor_z), (0, -1),
                    lambda mesh, fixtures: booth(mesh, fixtures, "Booth", ORIGIN, LOCAL_FORWARD, 0.0))
    table = (MESS_TABLE_X, 15.4, floor_z)
    props.place(name, "MessHall Round Table", "MessRoundTable", table, (0, -1),
                lambda mesh, fixtures: round_mess_table(mesh, fixtures, "Mess Table", 0.0))
    props.place(name, "MessHall Floor Rings", "MessFloorRings", table, (0, -1), floor_rings)
    props.place(name, "MessHall Screen Unit", "MessScreenUnit", table, (0, -1),
                lambda mesh, fixtures: mess_screen_unit(mesh, fixtures, room.height))
    for side, wall_x, toward, length in MESS_GALLEY_RUNS:
        props.place_run(name, f"MessHall Galley {side}", f"MessCounter{side}", (wall_x, MESS_GALLEY_START, floor_z), (0, 1, 0), length, toward,
                        lambda mesh, fixtures, length=length: galley_counter(mesh, fixtures, length))
        props.place_run(name, f"MessHall Mug Shelf {side}", f"MugShelf{side}", (wall_x, MESS_GALLEY_START, floor_z), (0, 1, 0), length, toward,
                        lambda mesh, fixtures, length=length, side=side: mug_shelf(mesh, fixtures, length, f"mugs-{side}"))
    for number, y in ((1, 12.3), (2, 13.0)):
        props.place(name, f"MessHall Coffee Machine {number}", "CoffeeMachine", (50.55, y, floor_z), (-1, 0),
                    lambda mesh, fixtures: coffee_machine(mesh))
    props.place(name, "MessHall Galley Trays", "TrayStack", (50.55, 14.6, floor_z), (-1, 0), lambda mesh, fixtures: tray_stack(mesh))


def lounge(room, props):
    name, floor_z = room.name, room.floor_z
    for number, x in enumerate((67.0, 73.0), start=1):
        props.place(name, f"Lounge Sofa {number}", "Sofa3", (x, 15.0, floor_z), (0, 1),
                    lambda mesh, fixtures: sofa(mesh, fixtures, "Sofa", ORIGIN, LOCAL_FORWARD, 3, 0.0))
        props.place(name, f"Lounge Coffee Table {number}", "LowTable", (x, 16.9, floor_z), (0, 1),
                    lambda mesh, fixtures: low_table(mesh, fixtures, ORIGIN, LOCAL_FORWARD, 1.2, 0.6))
    for side, x, facing in (("West", 65.1, (1, 0)), ("East", 74.9, (-1, 0))):
        props.place(name, f"Lounge Armchair {side}", "Armchair", (x, 17.6, floor_z), facing,
                    lambda mesh, fixtures: sofa(mesh, fixtures, "Armchair", ORIGIN, LOCAL_FORWARD, 1, 0.0))
    props.place(name, "Lounge Shelf", "ShelfLounge", (64 + SKIN, 13.2, floor_z), (1, 0),
                lambda mesh, fixtures: shelf_unit(mesh, fixtures, ORIGIN, LOCAL_FORWARD, 1.6, 1.8, "lounge-shelf"))


def galley(room, props):
    name, floor_z = room.name, room.floor_z
    props.place_run(name, "Galley Sink Counter", "GalleyCounterSink", (21 + SKIN, 12.3, floor_z), (0, 1, 0), 7.6, (1, 0, 0),
                    lambda mesh, fixtures: counter(mesh, fixtures, ORIGIN, LOCAL_ALONG, 7.6, LOCAL_FORWARD, sink_at=3.0))
    props.place_run(name, "Galley Stove Counter", "GalleyCounterStove", (21 + SKIN + 0.66, 20 - SKIN, floor_z), (1, 0, 0), 3.6, (0, -1, 0),
                    lambda mesh, fixtures: counter(mesh, fixtures, ORIGIN, LOCAL_ALONG, 3.6, LOCAL_FORWARD, stove_at=1.8))
    props.place_run(name, "Galley Wall Cabinets", "GalleyWallCabinets", (21 + SKIN, 12.3, floor_z), (0, 1, 0), 6.9, (1, 0, 0),
                    lambda mesh, fixtures: wall_cabinets(mesh, ORIGIN, LOCAL_ALONG, 6.9, LOCAL_FORWARD, 1.5))
    props.place(name, "Galley Fridge", "Fridge", (27 - SKIN, 19.1, floor_z), (-1, 0),
                lambda mesh, fixtures: fridge(mesh, fixtures, ORIGIN, LOCAL_ALONG, LOCAL_FORWARD))
    props.place(name, "Galley Prep Table", "PrepTable", (24.4, 15.6, floor_z), (0, 1),
                lambda mesh, fixtures: prep_table(mesh, fixtures, ORIGIN, LOCAL_FORWARD, 1.8, "galley-pots"))
    props.place(name, "Galley Shelf", "ShelfGalley", (27 - SKIN, 13.6, floor_z), (-1, 0),
                lambda mesh, fixtures: shelf_unit(mesh, fixtures, ORIGIN, LOCAL_FORWARD, 1.4, 1.9, "galley-shelf"))
    rust_puddle(room.rust, random.Random("galley-sink"), (21.95, 15.3, floor_z), 0.3)


def cabin(room, props):
    x0, y0, x1, y1 = room.rect
    name, floor_z = room.name, room.floor_z
    props.place(name, f"{name} Desk", "CabinDesk", ((x0 + x1) / 2, y1 - SKIN, floor_z), (0, -1),
                lambda mesh, fixtures: desk_with_chair(mesh, fixtures, "Desk", ORIGIN, LOCAL_FORWARD, 0.0, "crew"))
    props.place(name, f"{name} Bunk", "Bunk", (x0 + SKIN, 15.2, floor_z), (1, 0),
                lambda mesh, fixtures: bunk(mesh, fixtures, "Bunk", ORIGIN, LOCAL_FORWARD, 0.0))
    props.place_run(name, f"{name} Lockers", "Lockers2", (x1 - SKIN, 12.6, floor_z), (0, 1, 0), 1.0, (-1, 0, 0),
                    lambda mesh, fixtures: locker_bank(mesh, fixtures, ORIGIN, LOCAL_ALONG, 2, LOCAL_FORWARD))


def lockers(room, props):
    name, floor_z = room.name, room.floor_z
    for instance, design, start, along, count, toward in (("Lockers South Wall", "Lockers18", (4.75, SKIN), (1, 0, 0), 18, (0, 1, 0)),
                                                         ("Lockers West Wall", "Lockers10", (4 + SKIN, 1.0), (0, 1, 0), 10, (1, 0, 0))):
        props.place_run(name, instance, design, (start[0], start[1], floor_z), along, count * 0.5, toward,
                        lambda mesh, fixtures, count=count: locker_bank(mesh, fixtures, ORIGIN, LOCAL_ALONG, count, LOCAL_FORWARD))
    for instance, design, position, facing, length in (("Lockers Bench South", "Bench3m", (9.6, 2.4), (0, -1), 3.0),
                                                       ("Lockers Bench West", "Bench2m4", (6.4, 4.2), (-1, 0), 2.4)):
        props.place(name, instance, design, (position[0], position[1], floor_z), facing,
                    lambda mesh, fixtures, length=length: bench(mesh, fixtures, "Bench", Frame(ORIGIN, LOCAL_FORWARD), length, 0.0, 3))


CRATES = (("Crate A", (28.2, 18.9, 0.0), (1.0, 1.0, 0.9), (0, -1), True), ("Crate A Top", (28.2, 18.9, 0.9), (0.8, 0.8, 0.7), (1, -0.2), False),
          ("Crate B", (29.45, 19.2, 0.0), (0.9, 0.8, 0.8), (0, -1), True), ("Crate C", (35.0, 18.7, 0.0), (1.0, 1.0, 1.0), (-1, 0), True))


def lift_lobby(room, props):
    name, floor_z = room.name, room.floor_z
    for instance, position, size, facing, stripe in CRATES:
        design = "Crate" + "x".join(f"{round(extent * 100)}" for extent in size) + ("" if stripe else "Plain")
        props.place(name, f"LiftLobby {instance}", design, (position[0], position[1], floor_z + position[2]), facing,
                    lambda mesh, fixtures, size=size, stripe=stripe: crate(mesh, fixtures, ORIGIN, size, LOCAL_FORWARD, stripe))
    for number, position in enumerate(((35.3, 12.4), (34.8, 11.9), (35.35, 13.05)), start=1):
        props.place(name, f"LiftLobby Barrel {number}", "Barrel", (position[0], position[1], floor_z), (0, 1),
                    lambda mesh, fixtures: barrel(mesh, fixtures, ORIGIN))
    _, _, (x, y), facing = CALLS[0]
    props.place(name, "LiftLobby Call Post", "LiftCallPost", (x, y, floor_z), facing, call_post)


# The comms console still picks up a far-off channel: radio chatter heard only by someone standing at it.
COMMS_CHATTER = ("CommsChatter.ogg", 0.65, 1.0, 4.0)


def comms_console(mesh, fixtures):
    console(mesh, fixtures, ORIGIN, LOCAL_ALONG, 3.0, LOCAL_FORWARD, 0.8, 0.72, 0.18, 47, screens=((0.8, "comms"), (2.2, "sweep")))
    mesh.sounds.append((ORIGIN + LOCAL_ALONG * 0.8 + UP * 1.1, *COMMS_CHATTER))


def comms(room, props):
    name, floor_z = room.name, room.floor_z
    props.place_run(name, "Comms Console", "CommsConsole", (71.0, 1.1, floor_z), (0, 1, 0), 3.0, (1, 0, 0), comms_console)
    for number, y in enumerate((1.9, 3.3), start=1):
        props.place(name, f"Comms Seat {number}", "BridgeSeat", (71.7, y, floor_z), (-1, 0),
                    lambda mesh, fixtures: seat(mesh, fixtures, "Chair", ORIGIN, LOCAL_FORWARD, 0.0))
    props.place(name, "Comms Rack North", "CommsRackNorth", (71.05, 8.5 - SKIN, floor_z), (0, -1),
                lambda mesh, fixtures: rack(mesh, fixtures, ORIGIN, LOCAL_FORWARD, 1.6, 71))
    props.place(name, "Comms Rack East", "CommsRackEast", (76 - SKIN, 7.0, floor_z), (-1, 0),
                lambda mesh, fixtures: rack(mesh, fixtures, ORIGIN, LOCAL_FORWARD, 1.6, 73))
    props.place(name, "Comms Transmitter", "RadioCabinet", (76 - SKIN, 2.2, floor_z), (-1, 0),
                lambda mesh, fixtures: radio_cabinet(mesh, fixtures, 79))
    props.place(name, "Comms Cable Reel", "CableReel", (74.2, 1.3, floor_z), (0.3, 1), cable_reel)


def medbay(room, props):
    name, floor_z = room.name, room.floor_z
    for number, y in enumerate((2.0, 5.4), start=1):
        props.place(name, f"Medbay Bed {number}", "MedBed", (61.5 - SKIN, y, floor_z), (-1, 0), med_bed)
        props.place(name, f"Medbay Drip {number}", "IVStand", (60.6, y - 0.75, floor_z), (0, 1), iv_stand)
    props.place(name, "Medbay Exam Table", "ExamTable", (56.8, 3.8, floor_z), (0, 1), exam_table)
    props.place(name, "Medbay Surgical Lamp", "SurgicalLamp", (56.8, 3.8, floor_z), (0, 1),
                lambda mesh, fixtures: surgical_lamp(mesh, fixtures, room.height))
    props.place(name, "Medbay Instrument Tray", "InstrumentTray", (57.9, 2.6, floor_z), (0, 1), instrument_tray)
    for number, x in enumerate((54.3, 55.6), start=1):
        props.place(name, f"Medbay Cabinet {number}", f"MedCabinet{number}", (x, 8.5 - SKIN, floor_z), (0, -1),
                    lambda mesh, fixtures, number=number: med_cabinet(mesh, fixtures, f"med-cabinet-{number}"))


# The crew's sleepers radiate from a central hub, the gap between two of them left open toward the door.
def hypersleep(room, props):
    name, floor_z = room.name, room.floor_z
    x0, y0, x1, y1 = room.rect
    hub = ((x0 + x1) / 2, (y0 + y1) / 2 + 0.1, floor_z)
    props.place(name, "Hypersleep Hub", "CryoHub", hub, (0, -1), cryo_hub)
    for number, degrees in enumerate(POD_ANGLES, start=1):
        sealed = (number - 1) in SEALED_PODS
        facing = (math.cos(math.radians(degrees)), math.sin(math.radians(degrees)))
        props.place(name, f"Hypersleep Pod {number}", "CryoPodSealed" if sealed else "CryoPodOpen", hub, facing,
                    lambda mesh, fixtures, sealed=sealed: cryo_pod(mesh, fixtures, sealed))


def showers(room, props):
    name, floor_z = room.name, room.floor_z
    count = 4
    props.place(name, "Showers Stalls", f"ShowerStalls{count}", (14.3 + count * STALL_WIDTH / 2, 20 - SKIN, floor_z), (0, -1),
                lambda mesh, fixtures: shower_stalls(mesh, fixtures, count))
    props.place(name, "Showers Basins", "WashBasins2", (13 + SKIN, 12.7 + BASIN_PITCH, floor_z), (1, 0),
                lambda mesh, fixtures: wash_basins(mesh, fixtures, 2))
    props.place(name, "Showers Bench", "Bench3m", (17.0, 15.4, floor_z), (1, 0),
                lambda mesh, fixtures: bench(mesh, fixtures, "Bench", Frame(ORIGIN, LOCAL_FORWARD), 3.0, 0.0, 3))
    props.place(name, "Showers Towel Rail", "TowelRail", (21 - SKIN, 15.5, floor_z), (-1, 0), towel_rail)


def dissection(room, props):
    name, floor_z = room.name, room.floor_z
    table = (22.75, 3.6, floor_z)
    props.place(name, "Dissection Table", "AutopsyTable", table, (0, 1), autopsy_table)
    props.place(name, "Dissection Body", "SheetedBody", table, (0, 1), sheeted_body)
    props.place(name, "Dissection Surgical Lamp", "SurgicalLamp", table, (0, 1), lambda mesh, fixtures: surgical_lamp(mesh, fixtures, room.height))
    props.place(name, "Dissection Instrument Tray", "InstrumentTray", (24.3, 2.6, floor_z), (0, 1), instrument_tray)
    props.place_run(name, "Dissection Sink Counter", "LabSinkCounter", (27 - SKIN, 1.2, floor_z), (0, 1, 0), 2.4, (-1, 0, 0),
                    lambda mesh, fixtures: counter(mesh, fixtures, ORIGIN, LOCAL_ALONG, 2.4, LOCAL_FORWARD, sink_at=1.2))
    props.place(name, "Dissection Jar Shelf", "JarShelf", (27 - SKIN, 4.9, floor_z), (-1, 0), lambda mesh, fixtures: jar_shelf(mesh, fixtures, "jars"))


# Where each numbered tube stands, which way its plaque faces and what floats in it; its state comes from the containment
# table the screen draws.
SPECIMEN_TUBE_SPOTS = (((29.5, 2.6), (0, 1), "cocoon"), ((32.0, 2.6), (0, 1), "tail"), ((34.5, 2.6), (0, 1), "mass"),
                       ((37.0, 2.6), (0, 1), "cocoon"), ((29.5, 6.0), (0, -1), None), ((38.5, 6.0), (0, -1), None))
TUBE_BUILD_STATES = {"STABLE": "stable", "ACTIVITY": "activity", "EMPTY": "empty", "SEAL BREACH": "breach"}


def specimen_hall(room, props, atlas):
    name, floor_z = room.name, room.floor_z
    for number, (((x, y), facing, contents), screen_state) in enumerate(zip(SPECIMEN_TUBE_SPOTS, TUBE_STATES, strict=True), start=1):
        state = TUBE_BUILD_STATES[screen_state]
        plaque = atlas.add("blade", "science", [[f"TUBE {number:02d}", ""]], f"SC-{number:02d}")
        props.place(name, f"SpecimenHall Tube {number:02d}", f"SpecimenTube{number:02d}", (x, y, floor_z), facing,
                    lambda mesh, fixtures, state=state, plaque=plaque, contents=contents:
                    specimen_tube(mesh, fixtures, room.height, state, plaque, contents))


# the isolation wall's line across the room, where its door sits along it, its glass's cell-side face, and the bed inside
ISOLATION_WALL_Y, ISOLATION_DOOR_AT, ISOLATION_GLASS_OFFSET, ISOLATION_BED_X = 3.2, 0.6, 0.004, 47.2


def quarantine(room, props):
    name, floor_z = room.name, room.floor_z
    x0, _, x1, _ = room.rect
    middle = (x0 + x1) / 2
    props.place(name, "Quarantine Isolation Wall", "IsolationWall", (middle, ISOLATION_WALL_Y, floor_z), (0, 1),
                lambda mesh, fixtures: isolation_partition(mesh, fixtures, x1 - x0 - 2 * SKIN, ISOLATION_DOOR_AT, room.height + 0.05))
    props.place(name, "Quarantine Bed", "IsolationBed", (ISOLATION_BED_X, SKIN, floor_z), (0, 1), lambda mesh, fixtures: med_bed(mesh, fixtures, straps=True))
    origin = (middle, ISOLATION_WALL_Y / 2, floor_z)
    props.place(name, "Quarantine Blood", "QuarantineBlood", origin, (0, 1),
                lambda mesh, fixtures: quarantine_bloodbath(
                    mesh, fixtures, origin, (x0 + SKIN, SKIN, x1 - SKIN, ISOLATION_WALL_Y - 0.06), ISOLATION_WALL_Y - ISOLATION_GLASS_OFFSET,
                    middle + ISOLATION_DOOR_AT, (ISOLATION_BED_X, SKIN + 1.2, floor_z + BED_DECK + 0.13),
                    [x0 + 1.2 + 2.4 * k for k in range(4)]))
    props.place(name, "Quarantine Observer Chair", "Chair", (43.2, 4.3, floor_z), (0, -1),
                lambda mesh, fixtures: chair(mesh, fixtures, "Chair", ORIGIN, LOCAL_FORWARD, 0.0))


def airlock(room, props):
    name, floor_z = room.name, room.floor_z
    props.place_run(name, "Airlock Suit Lockers", "Lockers6", (0.6, 13 - SKIN, floor_z), (1, 0, 0), 3.0, (0, -1, 0),
                    lambda mesh, fixtures: locker_bank(mesh, fixtures, ORIGIN, LOCAL_ALONG, 6, LOCAL_FORWARD))
    props.place(name, "Airlock Oxygen Rack", "TankRack", (2.0, 7 + SKIN, floor_z), (0, 1), tank_rack)


LAYOUTS = {"MessHall": mess_hall, "Lounge": lounge, "Galley": galley, "CabinA": cabin, "CabinB": cabin, "CabinC": cabin,
           "CabinD": cabin, "Lockers": lockers, "LiftLobby": lift_lobby, "Comms": comms, "Medbay": medbay, "Hypersleep": hypersleep,
           "Showers": showers, "Dissection": dissection, "Quarantine": quarantine, "Airlock": airlock}


def furnish(rooms_by_name, props, atlas):
    for name, layout in LAYOUTS.items():
        layout(rooms_by_name[name], props)
    specimen_hall(rooms_by_name["SpecimenHall"], props, atlas)
