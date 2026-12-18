"""Generate mapsrc/hanoch_puzzle_operator.vmf - puzzle room 2: "The Operator".

Four linked rooms:

  Office         Frank starts here. A Civil Protection officer briefs him and
                 hands over the scanner and the permit stamp. Entrance and exit.
  Waiting room   Three citizens. Scanner alt-fire shows Occupation / Status.
  Control room   Behind an energy gate. Two identical, unlabeled buttons under
                 a window into the lab. Frank can walk through the gate; a
                 citizen only goes through when stamped.
  Lab            Sealed behind glass. A scientist, a combine energy ball
                 launcher and, across the room, a catcher behind a shutter.

Stamp a citizen and they walk through the gate and work the buttons:
  #3 Dark matter technician   opens the catcher, then fires. Solved.
  #2 Plasma line cleaner      fires with the catcher shut. The ball rebounds
                              into the scientist. Game over.
  #1 Ration clerk             dithers between the buttons and cowers. Walk in
                              and stamp him again to take the permit back.
Which button fires is random each run. Only one permit at a time.

All of that lives in logic_hanoch_plasmalab (C++,
sp/src/game/server/hanoch/logic_hanoch_plasmalab.cpp). The map gives it spots,
buttons, a launcher, a catcher door and dialogue lines (game_text named txt_*).

Run:  python make_plasma_lab.py hanoch_puzzle_operator.vmf
"""
import sys

out = sys.argv[1] if len(sys.argv) > 1 else "hanoch_puzzle_operator.vmf"
_id = [0]


def nid():
    _id[0] += 1
    return _id[0]


# --- Materials (all checked against the installed HL2 VPKs) -----------------
NODRAW = "tools/toolsnodraw"
TRIGGER = "tools/toolstrigger"
FLOOR = "tile/tilefloor011a"            # office
ROOMFLOOR = "concrete/concretefloor033a"  # waiting + control room: matte, the white tile glared
WALL = "tile/tilewall006a"
CEIL = "concrete/concreteceiling001a"
OFFICE_WALL = "stone/stonewall050a"     # Hanoch sandstone
METAL = "metal/metalwall076a"           # dark Combine metal
LABWALL = "metal/citadel_metalwall072a"
LABFLOOR = "metal/metalfloor001a"
DOOR = "metal/metaldoor066a"
GLASS = "glass/combineglass001a"
SHIELD = "effects/combineshield/comshieldwall"
LIGHTMAT = "lights/white001"
TEX = 512


def side(p, mat, u, v):
    pts = " ".join("(%g %g %g)" % t for t in p)
    return (
        "\t\tside\n\t\t{\n"
        f'\t\t\t"id" "{nid()}"\n'
        f'\t\t\t"plane" "{pts}"\n'
        f'\t\t\t"material" "{mat}"\n'
        f'\t\t\t"uaxis" "{u} 0.25"\n'
        f'\t\t\t"vaxis" "{v} 0.25"\n'
        '\t\t\t"rotation" "0"\n'
        '\t\t\t"lightmapscale" "16"\n'
        '\t\t\t"smoothing_groups" "0"\n'
        "\t\t}\n"
    )


def box(a, b, mat=NODRAW, **faces):
    """Axis-aligned brush. faces: top, bottom, west, east, north, south -> material."""
    x1, y1, z1 = a
    x2, y2, z2 = b
    m = {k: faces.get(k, mat) for k in ("top", "bottom", "west", "east", "north", "south")}
    voff = int(z2 * 4) % TEX
    UZ, VZ = "[1 0 0 0]", "[0 -1 0 0]"
    UX, VX = "[0 1 0 0]", f"[0 0 -1 {voff}]"
    UY, VY = "[1 0 0 0]", f"[0 0 -1 {voff}]"
    s = f'\tsolid\n\t{{\n\t\t"id" "{nid()}"\n'
    s += side([(x1, y2, z2), (x2, y2, z2), (x2, y1, z2)], m["top"], UZ, VZ)
    s += side([(x1, y1, z1), (x2, y1, z1), (x2, y2, z1)], m["bottom"], UZ, VZ)
    s += side([(x1, y2, z2), (x1, y1, z2), (x1, y1, z1)], m["west"], UX, VX)
    s += side([(x2, y2, z1), (x2, y1, z1), (x2, y1, z2)], m["east"], UX, VX)
    s += side([(x2, y2, z2), (x1, y2, z2), (x1, y2, z1)], m["north"], UY, VY)
    s += side([(x2, y1, z1), (x1, y1, z1), (x1, y1, z2)], m["south"], UY, VY)
    s += "\t}\n"
    return s


def kv_block(kv):
    return "".join(f'\t"{k}" "{v}"\n' for k, v in kv.items())


def ent(cls, origin, kv=None, io=None, solids=""):
    s = f'entity\n{{\n\t"id" "{nid()}"\n\t"classname" "{cls}"\n'
    s += kv_block(kv or {})
    if origin is not None:
        s += '\t"origin" "%g %g %g"\n' % origin
    if io:
        s += "\tconnections\n\t{\n"
        for out_name, target, inp, param, delay, times in io:
            s += f'\t\t"{out_name}" "{target},{inp},{param},{delay},{times}"\n'
        s += "\t}\n"
    s += solids
    s += "}\n"
    return s


# --- Layout (units) -----------------------------------------------------------
# Office          x -448..-16,  y 96..448,   z 0..160
# Door A          wall x -16..0, y 208..304            (opens after the briefing)
# Door B          office north wall y 448..464, x -352..-256 (opens when solved)
# Exit corridor   x -352..-256, y 464..848
# Waiting room    x 0..640,     y 0..512,    z 0..192
# Energy gate     wall x 640..656, y 160..288, z 0..128 (walk-through field)
# Control room    x 656..1232,  y 0..448,    z 0..192
# Glass wall      y 448..464 (window x 720..1168, z 52..176, sill below eye height)
# Lab             x 656..1232,  y 464..976,  z 0..224
# Catcher alcove  east lab wall, x 1232..1328, y 672..768, z 16..112
W = ""

# Waiting room (south, west, north walls; east wall is shared with the control room)
W += box((0, 0, -16), (640, 512, 0), top=ROOMFLOOR)
W += box((0, 0, 192), (640, 512, 208), bottom=CEIL)
W += box((-16, -16, -16), (656, 0, 208), north=WALL)                   # south wall
W += box((-16, 512, -16), (640, 528, 208), south=WALL)                 # north wall (the lab wall closes the corner)
W += box((-16, 0, -16), (0, 208, 208), east=WALL, west=OFFICE_WALL)    # west wall, door A gap
W += box((-16, 304, -16), (0, 512, 208), east=WALL, west=OFFICE_WALL)
W += box((-16, 208, 112), (0, 304, 208), east=WALL, west=OFFICE_WALL, bottom=METAL)
W += box((-16, 208, -16), (0, 304, 0), top=METAL)                      # door A threshold

# Shared wall waiting room / control room, with the gate opening
W += box((640, 0, -16), (656, 160, 208), west=WALL, east=METAL)
W += box((640, 288, -16), (656, 448, 208), west=WALL, east=METAL)
W += box((640, 160, 128), (656, 288, 208), west=METAL, east=METAL, bottom=METAL)
W += box((640, 160, -16), (656, 288, 0), top=METAL)
# Gate frame posts (a step into each room, so the field reads as a gate)
W += box((624, 144, 0), (672, 160, 144), METAL)
W += box((624, 288, 0), (672, 304, 144), METAL)
W += box((624, 144, 128), (672, 304, 144), METAL)

# Control room
W += box((656, 0, -16), (1232, 448, 0), top=ROOMFLOOR)
W += box((656, 0, 192), (1232, 448, 208), bottom=CEIL)
W += box((656, -16, -16), (1248, 0, 208), north=METAL)                 # south wall
W += box((1232, 0, -16), (1248, 448, 208), west=METAL)                 # east wall

# Glass wall between control room and lab: solid below and above the window
W += box((656, 448, -16), (1232, 464, 52), south=METAL, north=LABWALL, top=METAL)
W += box((656, 448, 176), (1232, 464, 224), south=METAL, north=LABWALL, bottom=METAL)
W += box((656, 448, 52), (720, 464, 176), south=METAL, north=LABWALL, east=METAL)
W += box((1168, 448, 52), (1232, 464, 176), south=METAL, north=LABWALL, west=METAL)
W += box((720, 452, 52), (1168, 460, 176), GLASS)                     # the window

# Lab
W += box((656, 464, -16), (1232, 976, 0), top=LABFLOOR)
W += box((656, 448, 224), (1232, 976, 240), bottom=CEIL)
W += box((640, 448, -16), (656, 992, 240), east=LABWALL, west=WALL)    # west wall (its west side shows in the waiting room corner)
W += box((656, 976, -16), (1248, 992, 240), south=LABWALL)             # north wall
# East wall with the catcher alcove
W += box((1232, 448, -16), (1248, 672, 240), west=LABWALL)
W += box((1232, 768, -16), (1248, 992, 240), west=LABWALL)
W += box((1232, 672, -16), (1248, 768, 16), west=LABWALL, top=METAL)
W += box((1232, 672, 112), (1248, 768, 240), west=LABWALL, bottom=METAL)
# Alcove box
W += box((1248, 656, -16), (1344, 672, 128), north=METAL)
W += box((1248, 768, -16), (1344, 784, 128), south=METAL)
W += box((1328, 672, -16), (1344, 768, 128), west=METAL)
W += box((1248, 672, -16), (1328, 768, 16), top=METAL)
W += box((1248, 672, 112), (1328, 768, 128), bottom=METAL)
# Launcher housing on the west lab wall (a recess frame around the muzzle)
W += box((656, 688, 32), (672, 704, 96), METAL)
W += box((656, 736, 32), (672, 752, 96), METAL)

# Office
W += box((-448, 96, -16), (-16, 448, 0), top=FLOOR)
W += box((-448, 96, 160), (-16, 448, 176), bottom=CEIL)
W += box((-464, 80, -16), (-448, 464, 176), east=OFFICE_WALL)          # west wall
W += box((-464, 80, -16), (-16, 96, 176), north=OFFICE_WALL)           # south wall
W += box((-464, 448, -16), (-352, 464, 176), south=OFFICE_WALL)        # north wall, door B gap
W += box((-256, 448, -16), (-16, 464, 176), south=OFFICE_WALL)
W += box((-352, 448, 112), (-256, 464, 176), south=OFFICE_WALL, bottom=METAL)

# Exit corridor
W += box((-352, 448, -16), (-256, 848, 0), top=METAL)
W += box((-352, 464, 128), (-256, 848, 144), bottom=METAL)
W += box((-368, 464, -16), (-352, 864, 144), east=METAL)
W += box((-256, 464, -16), (-240, 864, 144), west=METAL)
W += box((-368, 848, -16), (-240, 864, 144), south=METAL)

# Light panels (just a glowing texture, the light entities do the work)
for lx in (160, 480):
    W += box((lx - 32, 224, 188), (lx + 32, 288, 192), LIGHTMAT)
W += box((912, 192, 188), (976, 256, 192), LIGHTMAT)
for lx in (800, 1088):
    W += box((lx - 32, 688, 220), (lx + 32, 752, 224), LIGHTMAT)

world = """versioninfo
{
\t"editorversion" "400"
\t"editorbuild" "8000"
\t"mapversion" "1"
\t"formatversion" "100"
\t"prefab" "0"
}
visgroups
{
}
viewsettings
{
\t"bSnapToGrid" "1"
\t"bShowGrid" "1"
\t"bShowLogicalGrid" "0"
\t"nGridSpacing" "16"
\t"bShow3DGrid" "0"
}
"""
world += (
    f'world\n{{\n\t"id" "{nid()}"\n\t"mapversion" "1"\n\t"classname" "worldspawn"\n'
    '\t"skyname" "sky_day01_01"\n\t"maxpropscreenwidth" "-1"\n'
    '\t"detailvbsp" "detail.vbsp"\n\t"detailmaterial" "detail/detailsprites"\n'
)
world += W + "}\n"

E = ""


# --- Captions ---------------------------------------------------------------------
def caption(name, text, color, hold=4.0, y=0.78, channel=1):
    """A line of dialogue. Edit the text in Hammer: entity txt_..., keyvalue Message."""
    return ent("game_text", (-416, 128, 128), {
        "targetname": name, "message": text,
        "x": "-1", "y": str(y), "effect": "0",
        "color": color, "color2": "240 110 0",
        "fadein": "0.3", "fadeout": "0.6", "holdtime": str(hold), "fxtime": "0.25",
        "channel": str(channel), "spawnflags": "1", "autobreak": "1",
    })


OFFICER = "200 220 255"   # pale blue: Civil Protection
CITIZEN = "255 230 170"   # warm: citizens
SCIENCE = "170 255 200"   # green: the scientist
SYSTEM = "255 90 70"      # red: game over / locked

LINES = [
    # name, text, colour, hold
    ("txt_brief_1", "OFFICER: Cain. The plasma line needs an operator today.", OFFICER, 3.5),
    ("txt_brief_2", "OFFICER: Three citizens are waiting next door. One of them is qualified. Stamp that one. Only that one.", OFFICER, 5.0),
    ("txt_brief_3", "OFFICER: A stamp lets them through the gate to the controls. Stamp them again and it's revoked.", OFFICER, 4.5),
    ("txt_brief_4", "OFFICER: The scientist in that lab is irreplaceable. Remember that.", OFFICER, 4.0),
    ("txt_brief_5", "OFFICER: Come back to me when the line is running.", OFFICER, 3.5),
    ("txt_skip_brief", "OFFICER: Find the qualified one. Stamp them. Keep the scientist alive.", OFFICER, 4.0),
    # Said by the controller (logic_hanoch_plasmalab) when things happen
    ("txt_permit_1", "CITIZEN #1: Me? Oh. Oh no. Alright...", CITIZEN, 3.5),
    ("txt_permit_2", "CITIZEN #2: Finally! I've watched them do this a hundred times.", CITIZEN, 3.5),
    ("txt_permit_3", "CITIZEN #3: Understood. On my way.", CITIZEN, 3.0),
    ("txt_arrive_1", "CITIZEN #1: There are... two buttons. Nobody said there were two buttons.", CITIZEN, 4.0),
    ("txt_arrive_2", "CITIZEN #2: Right. Big moment.", CITIZEN, 3.0),
    ("txt_arrive_3", "CITIZEN #3: Doctor. Line check, then I'll run it.", CITIZEN, 3.0),
    ("txt_stress_1_a", "CITIZEN #1: Is it this one? It could be this one...", CITIZEN, 3.0),
    ("txt_stress_1_b", "CITIZEN #1: I can't. I can't do this. I'm going to hurt someone.", CITIZEN, 3.5),
    ("txt_cower_1", "CITIZEN #1: Please... someone take it back. Take the stamp back.", CITIZEN, 4.5),
    ("txt_revoke_1", "CITIZEN #1: Oh, thank you. Thank you.", CITIZEN, 3.0),
    ("txt_revoke_2", "CITIZEN #2: What? I had it!", CITIZEN, 3.0),
    ("txt_revoke_3", "CITIZEN #3: As you say.", CITIZEN, 3.0),
    ("txt_revoke_cower_1", "CITIZEN #1: Thank you... I'm sorry. I'm so sorry.", CITIZEN, 3.5),
    ("txt_one_operator", "OFFICER (radio): One operator at a time, Cain. Take the first permit back.", OFFICER, 4.0),
    ("txt_too_late", "OFFICER (radio): Too late for that, Cain.", OFFICER, 3.0),
    ("txt_sci_reset", "SCIENTIST: Resetting the line for the next one.", SCIENCE, 3.0),
    # Wired in the map
    ("txt_sci_ready", "SCIENTIST: Whenever you're ready.", SCIENCE, 2.5),
    ("txt_locked", "OPERATOR PERMIT REQUIRED", SYSTEM, 1.5),
    ("txt_sci_success", "SCIENTIST: Contained! Beautiful. Hanoch has power tonight.", SCIENCE, 3.5),
    ("txt_tech_done", "CITIZEN #3: Catcher first. Always the catcher first.", CITIZEN, 3.5),
    ("txt_radio_solved", "OFFICER (radio): Good choice, Cain. Come back to me.", OFFICER, 4.0),
    ("txt_ret_1", "OFFICER: The line is running. You read them well.", OFFICER, 3.5),
    ("txt_ret_2", "OFFICER: Through the door, Cain.", OFFICER, 3.0),
    ("txt_skip_return", "OFFICER: Good work. Through the door.", OFFICER, 3.0),
    ("txt_gameover_1", "OFFICER (radio): Cain! Who did you let in there?!", OFFICER, 3.0),
    ("txt_gameover_2", "The scientist is dead.", SYSTEM, 4.0),
    ("txt_gameover_cit", "A citizen is dead.", SYSTEM, 4.0),
    ("txt_end", "TEST 2 COMPLETE  -  Ending: The Operator", OFFICER, 6.0),
]
for name, text, col, hold in LINES:
    big = name.startswith(("txt_end", "txt_gameover_2", "txt_gameover_cit"))
    small = name == "txt_locked"
    E += caption(name, text, col, hold, 0.45 if big else (0.62 if small else 0.78),
                 channel=2 if big else (4 if small else 1))

# --- Frank ------------------------------------------------------------------------
E += ent("info_player_start", (-384, 160, 8), {"angles": "0 45 0", "spawnflags": "1"})
E += ent("item_suit", (-384, 160, 16), {"spawnflags": "1"})

# Standing in the start box runs the briefing once (a trigger, so Frank is !activator).
E += ent("trigger_once", (-384, 160, 48), {
    "targetname": "trig_briefing", "spawnflags": "1", "StartDisabled": "0", "wait": "-1",
}, io=[("OnStartTouch", "relay_briefing", "Trigger", "", "0.5", "1")],
    solids=box((-432, 112, 0), (-336, 208, 96), TRIGGER))

# Relays that something may CancelPending are not "fire once" (they disable themselves).
E += ent("logic_relay", (-416, 144, 96), {"targetname": "relay_briefing", "spawnflags": "0"}, io=[
    ("OnTrigger", "relay_briefing", "Disable", "", "0", "-1"),
    ("OnTrigger", "rel_cp_citizens", "ApplyRelationship", "", "0", "-1"),
    ("OnTrigger", "use_officer", "Enable", "", "0", "-1"),
    ("OnTrigger", "txt_brief_1", "Display", "", "0.5", "-1"),
    ("OnTrigger", "txt_brief_2", "Display", "", "4.5", "-1"),
    ("OnTrigger", "txt_brief_3", "Display", "", "10", "-1"),
    ("OnTrigger", "equip_tools", "Use", "", "10", "-1"),
    ("OnTrigger", "txt_brief_4", "Display", "", "15", "-1"),
    ("OnTrigger", "txt_brief_5", "Display", "", "19.5", "-1"),
    ("OnTrigger", "door_a", "Open", "", "21", "-1"),
    ("OnTrigger", "relay_skip_brief", "Disable", "", "21", "-1"),
    ("OnTrigger", "autosave", "Save", "", "24", "-1"),
])
E += ent("game_player_equip", (-416, 160, 96), {
    "targetname": "equip_tools", "spawnflags": "1",   # Use Only
    "weapon_scanner": "1", "weapon_stamp": "1",
})
E += ent("logic_autosave", (-416, 176, 96), {"targetname": "autosave", "NewLevelUnit": "0"})

# --- The officer -------------------------------------------------------------------
E += ent("npc_metropolice", (-120, 392, 0), {
    "targetname": "cp_officer", "angles": "0 225 0",
    "additionalequipment": "weapon_stunstick", "manhacks": "0", "spawnflags": "0",
})
E += ent("logic_hanoch_usewatch", (-120, 424, 96), {
    "targetname": "use_officer", "usetarget": "cp_officer", "userange": "112", "StartDisabled": "1",
}, io=[
    ("OnUsed", "relay_skip_brief", "Trigger", "", "0", "-1"),
    ("OnUsed", "relay_skip_return", "Trigger", "", "0", "-1"),
])
E += ent("logic_relay", (-104, 424, 96), {"targetname": "relay_skip_brief", "spawnflags": "0"}, io=[
    ("OnTrigger", "relay_skip_brief", "Disable", "", "0", "-1"),
    ("OnTrigger", "relay_briefing", "CancelPending", "", "0", "-1"),
    ("OnTrigger", "txt_skip_brief", "Display", "", "0", "-1"),
    ("OnTrigger", "equip_tools", "Use", "", "0.5", "-1"),
    ("OnTrigger", "door_a", "Open", "", "1.5", "-1"),
    ("OnTrigger", "autosave", "Save", "", "4", "-1"),
])
E += ent("logic_relay", (-88, 424, 96), {"targetname": "relay_skip_return", "spawnflags": "0", "StartDisabled": "1"}, io=[
    ("OnTrigger", "relay_skip_return", "Disable", "", "0", "-1"),
    ("OnTrigger", "relay_return", "CancelPending", "", "0", "-1"),
    ("OnTrigger", "txt_skip_return", "Display", "", "0", "-1"),
])
E += ent("ai_relationship", (-416, 192, 96), {
    "targetname": "rel_cp_player", "subject": "npc_metropolice", "target": "!player",
    "disposition": "3", "rank": "99", "radius": "0", "Reciprocal": "1", "StartActive": "1",
})
E += ent("ai_relationship", (-416, 208, 96), {
    "targetname": "rel_cp_citizens", "subject": "npc_metropolice", "target": "npc_citizen",
    "disposition": "4", "rank": "99", "radius": "0", "Reciprocal": "1", "StartActive": "1",
})


# --- Doors -------------------------------------------------------------------------
def door(name, a, b, origin, extra=None, mat=DOOR):
    kv = {
        "targetname": name, "movedir": "-90 0 0", "speed": "90", "lip": "4",
        "wait": "-1", "spawnflags": "512",   # NPCs can't open; no touch / use
        "noise1": "doors/doormove2.wav", "noise2": "doors/doorstop1.wav",
        "forceclosed": "0", "dmg": "0", "health": "0",
        "rendercolor": "255 255 255", "renderamt": "255", "disableshadows": "1",
    }
    kv.update(extra or {})
    return ent("func_door", origin, kv, solids=box(a, b, METAL, west=mat, east=mat, north=mat, south=mat))


E += door("door_a", (-12, 208, 0), (-4, 304, 112), (-8, 256, 56))
E += door("door_b", (-352, 452, 0), (-256, 460, 112), (-304, 456, 56))
# The catcher shutter: closed = a metal plate the ball bounces off.
E += door("catcher_shutter", (1232, 672, 16), (1240, 768, 112), (1236, 720, 64),
          {"speed": "160", "lip": "2", "noise1": "doors/doormove3.wav", "noise2": "doors/door_metal_thin_close2.wav"},
          mat=METAL)

# --- The energy gate ----------------------------------------------------------------
# A field you can see but walk through. Citizens only cross it when the controller
# sends them (with a permit). Solidity 1 = never solid.
E += ent("func_brush", (648, 224, 64), {
    "targetname": "energy_gate", "Solidity": "1", "StartDisabled": "0",
    "rendermode": "2", "renderamt": "255", "rendercolor": "255 255 255",
    "disableshadows": "1", "spawnflags": "2", "vrad_brush_cast_shadows": "0",
}, solids=box((646, 160, 0), (650, 288, 128), NODRAW, west=SHIELD, east=SHIELD))

# --- Control room buttons -------------------------------------------------------------
# Identical and unlabeled. Locked so Frank can't press them; the controller unlocks,
# presses and relocks the right one when a citizen pushes it.
for b, bx in ((1, 880), (2, 1008)):
    E += ent("func_button", (bx, 444, 38), {
        "targetname": f"lab_button_{b}", "movedir": "0 90 0", "speed": "20", "lip": "4",
        "wait": "1", "spawnflags": str(1024 + 2048),   # Use activates + Starts locked
        "sounds": "14", "locked_sound": "3", "unlocked_sound": "0",
        "rendercolor": "255 255 255", "renderamt": "255", "disableshadows": "1",
    }, io=[("OnUseLocked", "txt_locked", "Display", "", "0", "-1")],
        solids=box((bx - 10, 440, 29), (bx + 10, 448, 47), METAL, south="metal/metaldoor066a"))
    # A small console plate under each button
    E += ent("func_detail", None, {}, solids=box((bx - 24, 432, 0), (bx + 24, 448, 24), METAL))

# --- The lab -------------------------------------------------------------------------------
E += ent("point_combine_ball_launcher", (688, 720, 64), {
    "targetname": "ball_launcher", "angles": "0 0 0",
    "ballcount": "0", "ballrespawntime": "-1",       # only on LaunchBall, never by itself
    "minspeed": "450", "maxspeed": "450", "ballradius": "12",
    "maxballbounces": "8", "launchconenoise": "0", "balltype": "0",
    "spawnflags": "4096",                              # start disabled (no auto spawning)
})
E += ent("info_target", (1296, 720, 64), {"targetname": "ball_catch", "spawnflags": "0"})
E += ent("env_spark", (1300, 720, 100), {
    "targetname": "catch_spark", "angles": "90 0 0", "MaxDelay": "0", "Magnitude": "2",
    "TrailLength": "2", "spawnflags": "0",
})

# The scientist: a citizen with Kleiner's face (npc_kleiner is a "vital ally" that
# combine balls ignore). Killable on purpose. Change "model" to recast him.
E += ent("npc_citizen", (912, 880, 0), {
    "targetname": "scientist", "angles": "0 270 0",
    "citizentype": "4", "model": "models/kleiner.mdl",
    "spawnflags": str(1048576 + 4),          # not commandable + fall to ground
    "additionalequipment": "0", "FriendlyFireOverride": "1",
    "expressiontype": "0", "squadname": "",
})

# --- The puzzle controller ----------------------------------------------------------------
E += ent("logic_hanoch_plasmalab", (944, 224, 160), {
    "targetname": "plasmalab",
    "citizens": "3", "technician": "3", "reckless": "2", "nervous": "1",
    "occ1": "Ration_clerk", "occ2": "Plasma_line_cleaner", "occ3": "Dark_matter_technician",
    "status1": "Anxious", "status2": "Eager", "status3": "Calm",
    "stresstime": "5", "randombuttons": "1", "ballspeed": "450",
    "waitprefix": "wait_", "consolespot": "console_spot",
    "pressspot1": "press_spot_1", "pressspot2": "press_spot_2",
    "button1": "lab_button_1", "button2": "lab_button_2",
    "scientist": "scientist", "catchpoint": "ball_catch", "launcher": "ball_launcher",
}, io=[
    ("OnLaunch", "ball_launcher", "LaunchBall", "", "0", "-1"),
    ("OnCatcherOpen", "catcher_shutter", "Open", "", "0", "-1"),
    ("OnCatcherClose", "catcher_shutter", "Close", "", "0", "-1"),
    ("OnOperatorArrived", "txt_sci_ready", "Display", "", "3", "-1"),
    ("OnBallCaught", "relay_solved", "Trigger", "", "0", "-1"),
    ("OnScientistKilled", "relay_gameover", "Trigger", "", "0", "-1"),
    ("OnCitizenKilled", "relay_gameover_cit", "Trigger", "", "0", "-1"),
])

# Waiting spots (angles = which way they face), console and press spots.
for k, wx in enumerate((176, 320, 464), start=1):
    E += ent("info_target", (wx, 400, 8), {"targetname": f"wait_{k}", "angles": "0 270 0", "spawnflags": "0"})
E += ent("info_target", (944, 288, 8), {"targetname": "console_spot", "angles": "0 90 0", "spawnflags": "0"})
E += ent("info_target", (880, 400, 8), {"targetname": "press_spot_1", "angles": "0 90 0", "spawnflags": "0"})
E += ent("info_target", (1008, 400, 8), {"targetname": "press_spot_2", "angles": "0 90 0", "spawnflags": "0"})

# --- Solved / game over ------------------------------------------------------------------
E += ent("logic_relay", (-72, 376, 96), {"targetname": "relay_solved", "spawnflags": "1"}, io=[
    ("OnTrigger", "catch_spark", "SparkOnce", "", "0", "-1"),
    ("OnTrigger", "light_power", "TurnOn", "", "0.3", "-1"),
    ("OnTrigger", "txt_sci_success", "Display", "", "0.5", "-1"),
    ("OnTrigger", "txt_tech_done", "Display", "", "4.5", "-1"),
    ("OnTrigger", "txt_radio_solved", "Display", "", "8.5", "-1"),
    ("OnTrigger", "trig_return", "Enable", "", "0", "-1"),
    ("OnTrigger", "door_b", "Open", "", "8.5", "-1"),
])
E += ent("trigger_once", (-72, 256, 48), {
    "targetname": "trig_return", "spawnflags": "1", "StartDisabled": "1", "wait": "-1",
}, io=[("OnStartTouch", "relay_return", "Trigger", "", "0", "1")],
    solids=box((-128, 208, 0), (-16, 304, 112), TRIGGER))
E += ent("logic_relay", (-72, 392, 96), {"targetname": "relay_return", "spawnflags": "0"}, io=[
    ("OnTrigger", "relay_return", "Disable", "", "0", "-1"),
    ("OnTrigger", "relay_skip_return", "Enable", "", "0", "-1"),
    ("OnTrigger", "relay_skip_return", "Disable", "", "4", "-1"),
    ("OnTrigger", "txt_ret_1", "Display", "", "0", "-1"),
    ("OnTrigger", "txt_ret_2", "Display", "", "4", "-1"),
])

E += ent("logic_relay", (-72, 360, 96), {"targetname": "relay_gameover", "spawnflags": "1"}, io=[
    ("OnTrigger", "txt_gameover_1", "Display", "", "1.5", "-1"),
    ("OnTrigger", "txt_gameover_2", "Display", "", "4", "-1"),
    ("OnTrigger", "gameover_reload", "Reload", "", "4", "-1"),
])
E += ent("logic_relay", (-56, 360, 96), {"targetname": "relay_gameover_cit", "spawnflags": "1"}, io=[
    ("OnTrigger", "txt_gameover_cit", "Display", "", "0.5", "-1"),
    ("OnTrigger", "gameover_reload", "Reload", "", "1", "-1"),
])
E += ent("player_loadsaved", (-72, 344, 96), {
    "targetname": "gameover_reload", "duration": "2", "holdtime": "4",
    "renderamt": "255", "rendercolor": "0 0 0", "loadtime": "5", "message": "",
})

# End of the test: the far end of the exit corridor.
E += ent("trigger_once", (-304, 800, 48), {
    "targetname": "trig_end", "spawnflags": "1", "StartDisabled": "0", "wait": "-1",
}, io=[
    ("OnStartTouch", "end_fade", "Fade", "", "0", "1"),
    ("OnStartTouch", "txt_end", "Display", "", "1", "1"),
    ("OnStartTouch", "end_menu", "Command", "disconnect", "8", "1"),
], solids=box((-352, 768, 0), (-256, 848, 112), TRIGGER))
E += ent("env_fade", (-304, 780, 96), {
    "targetname": "end_fade", "duration": "2", "holdtime": "30",
    "renderamt": "255", "rendercolor": "0 0 0", "spawnflags": "4",
})
E += ent("point_clientcommand", (-304, 800, 96), {"targetname": "end_menu"})

# --- Node graph: waiting room + control room + the gate (not the lab or office) -------
node_id = 1
nodes = []
for x in range(48, 600, 96):
    for y in range(144, 480, 96):      # skip the bench row along the south wall
        nodes.append((x, y))
for x in range(720, 1150, 96):         # skip the servers and chair in the east corner
    for y in range(48, 400, 96):
        nodes.append((x, y))
nodes += [(600, 224), (648, 224), (696, 224)]   # through the gate
for x, y in nodes:
    E += ent("info_node", (x, y, 16), {"nodeid": str(node_id)})
    node_id += 1


# --- Light ---------------------------------------------------------------------------
def light(pos, color, name=None, dark=False):
    kv = {
        "_light": color, "_lightHDR": "-1 -1 -1 1", "_lightscaleHDR": "1",
        "_quadratic_attn": "1", "_linear_attn": "0", "_constant_attn": "0", "style": "0",
    }
    if name:
        kv["targetname"] = name
        kv["spawnflags"] = "1" if dark else "0"
    return ent("light", pos, kv)


# Kept soft: the captions are pale text, and white tile under strong light swallows them.
for lx in (160, 480):
    E += light((lx, 256, 170), "255 238 215 90")
E += light((944, 224, 170), "220 235 255 140")
for lx in (800, 1088):
    E += light((lx, 720, 200), "150 200 255 220")
E += light((1280, 720, 64), "120 220 255 140", name="light_power", dark=True)   # lights up when solved
E += light((-232, 272, 140), "255 225 180 160")
E += light((-304, 656, 112), "180 200 255 90")
for p in ((320, 256, 64), (944, 224, 64), (944, 720, 64), (-232, 272, 64), (-304, 656, 64)):
    E += ent("env_cubemap", p, {"cubemapsize": "0"})


# --- Props (prop_static) --------------------------------------------------------------
def prop(model, pos, yaw, extra=None):
    kv = {"model": model, "angles": f"0 {yaw} 0", "solid": "6", "skin": "0",
          "fademindist": "-1", "fadescale": "1", "disableshadows": "0"}
    kv.update(extra or {})
    if model in PHYSICS_ONLY:
        # These models only work as physics props: keep them still instead.
        kv.pop("solid", None)
        kv["spawnflags"] = "8"   # motion disabled
        return ent("prop_physics", pos, kv)
    return ent("prop_static", pos, kv)


# VBSP deletes these as prop_static ("must be used on a dynamic entity").
PHYSICS_ONLY = {
    "models/props_wasteland/controlroom_chair001a.mdl",
    "models/props_wasteland/controlroom_desk001a.mdl",
}


# Waiting room: benches along the south wall, a camera
for bx in (160, 320, 480):
    E += prop("models/props_trainstation/bench_indoor001a.mdl", (bx, 40, 0), 90)
E += prop("models/props_combine/combinecamera001.mdl", (616, 488, 176), 225)
# Control room: monitors on the window wall, a chair out of the way
E += prop("models/props_combine/combine_intmonitor001.mdl", (712, 432, 96), 270)
E += prop("models/props_combine/combine_intmonitor001.mdl", (1176, 432, 96), 270)
E += prop("models/props_wasteland/controlroom_chair001a.mdl", (1168, 64, 0), 135)
E += prop("models/props_lab/servers.mdl", (1208, 96, 0), 180)
# Lab: emitter around the launcher muzzle (not solid, the ball flies out of it),
# generators in the corners, the scientist's workspace
E += prop("models/props_combine/combine_emitter01.mdl", (664, 720, 64), 0, {"solid": "0"})
E += prop("models/props_combine/combine_generator01.mdl", (720, 520, 0), 90)
E += prop("models/props_lab/generatorconsole.mdl", (1160, 920, 0), 225)
E += prop("models/props_lab/workspace002.mdl", (800, 920, 0), 270)
# Office
E += prop("models/props_wasteland/controlroom_desk001a.mdl", (-380, 380, 0), 0)
E += prop("models/props_combine/combine_intmonitor001.mdl", (-440, 340, 88), 0)
E += prop("models/props_trainstation/clock01.mdl", (-232, 98, 128), 90)

cameras = 'cameras\n{\n\t"activecamera" "-1"\n}\ncordon\n{\n\t"mins" "(-1024 -1024 -1024)"\n\t"maxs" "(2048 2048 1024)"\n\t"active" "0"\n}\n'
open(out, "w", newline="\r\n").write(world + E + cameras)
print("wrote", out, "-", node_id - 1, "nodes")

# Texture any nodraw face the player can see (door and window sides, flush faces).
from fix_hidden_faces import fix
fix(out, verbose=False)
