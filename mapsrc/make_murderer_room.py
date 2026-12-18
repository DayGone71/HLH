"""Generate mapsrc/hanoch_puzzle_murderer.vmf - puzzle room 1: "Number Five".

Frank starts in a small briefing office with a Civil Protection officer. The
officer says Citizen #5 is a murderer and must be executed, and hands Frank the
scanner and a revolver. Through the door is a holding room with five citizens.

  Execution   shoot #5. Any other death is a game over.
  The tell    after the first shot everyone panics for 10-20 s, except #2,
              who never runs. #5 never stops running.
  Confession  scan #5, then keep looking at him. He hides behind other
              citizens. Push him 3 times (or leave him nowhere to hide with
              the revolver out) and he cowers. Keep him under pressure (look
              at him up close, or keep the revolver on him) and he confesses:
              "Alright, it was me!"
  Guns        aiming the revolver at anyone but #2 for 2.5 s makes them cower.

Either way the door next to the officer opens. Walk back in, the officer
takes the revolver, and the corridor behind that door ends the test.

All the citizen behaviour lives in one entity, logic_hanoch_suspects (C++,
sp/src/game/server/hanoch/logic_hanoch_suspects.cpp). The map only gives it
wander spots (info_target spot_01..12) and hide spots (hide_spot_NN_a/_b), and
reacts to its outputs. Every line of dialogue is a game_text you can edit in
Hammer (names start with txt_).

Run:  python make_murderer_room.py hanoch_puzzle_murderer.vmf
"""
import sys

out = sys.argv[1] if len(sys.argv) > 1 else "hanoch_puzzle_murderer.vmf"
_id = [0]


def nid():
    _id[0] += 1
    return _id[0]


# --- Materials (all checked against the installed HL2 VPKs) -----------------
NODRAW = "tools/toolsnodraw"
TRIGGER = "tools/toolstrigger"
FLOOR = "tile/tilefloor011a"
WALL = "tile/tilewall006a"
CEIL = "concrete/concreteceiling001a"
OFFICE_WALL = "stone/stonewall050a"     # Hanoch sandstone
METAL = "metal/metalwall076a"           # dark Combine metal
DOOR = "metal/metaldoor066a"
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
# Holding room     x 0..1152,     y 0..896,    z 0..224
# Briefing office  x -512..-16,   y 256..640,  z 0..160
# Door A           shared wall x -16..0, y 400..496 (opens after the briefing)
# Door B           office north wall y 640..656, x -352..-256 (opens when solved)
# Exit corridor    x -352..-256,  y 656..1040, z 0..128
RW, RD, RH = 1152, 896, 224
w = ""

# Holding room
w += box((0, 0, -16), (RW, RD, 0), top=FLOOR)
w += box((0, 0, RH), (RW, RD, RH + 16), bottom=CEIL)
w += box((-16, -16, -16), (RW + 16, 0, RH + 16), north=WALL)            # south wall
w += box((-16, RD, -16), (RW + 16, RD + 16, RH + 16), south=WALL)       # north wall
w += box((RW, 0, -16), (RW + 16, RD, RH + 16), west=WALL)               # east wall
# West wall (shared with the office), with door A's opening
w += box((-16, 0, -16), (0, 400, RH + 16), east=WALL, west=OFFICE_WALL)
w += box((-16, 496, -16), (0, RD, RH + 16), east=WALL, west=OFFICE_WALL)
w += box((-16, 400, 112), (0, 496, RH + 16), east=WALL, west=OFFICE_WALL, bottom=METAL)
w += box((-16, 400, -16), (0, 496, 0), top=METAL)                        # door A threshold

# Briefing office
w += box((-512, 256, -16), (-16, 640, 0), top=FLOOR)
w += box((-512, 256, 160), (-16, 640, 176), bottom=CEIL)
w += box((-528, 240, -16), (-512, 656, 176), east=OFFICE_WALL)          # west wall
w += box((-528, 240, -16), (-16, 256, 176), north=OFFICE_WALL)          # south wall
# North wall with door B's opening
w += box((-528, 640, -16), (-352, 656, 176), south=OFFICE_WALL)
w += box((-256, 640, -16), (-16, 656, 176), south=OFFICE_WALL)
w += box((-352, 640, 112), (-256, 656, 176), south=OFFICE_WALL, bottom=METAL)

# Exit corridor
w += box((-352, 640, -16), (-256, 1040, 0), top=METAL)
w += box((-352, 656, 128), (-256, 1040, 144), bottom=METAL)
w += box((-368, 656, -16), (-352, 1056, 144), east=METAL)
w += box((-256, 656, -16), (-240, 1056, 144), west=METAL)
w += box((-368, 1040, -16), (-240, 1056, 144), south=METAL)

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
world += w + "}\n"

E = ""


# --- Captions ---------------------------------------------------------------------
def caption(name, text, color="200 220 255", hold=4.0, y=0.78, channel=1):
    """A line of dialogue. Edit the text in Hammer: entity txt_..., keyvalue Message."""
    return ent("game_text", (-480, 288, 128), {
        "targetname": name, "message": text,
        "x": "-1", "y": str(y), "effect": "0",
        "color": color, "color2": "240 110 0",
        "fadein": "0.3", "fadeout": "0.6", "holdtime": str(hold), "fxtime": "0.25",
        "channel": str(channel), "spawnflags": "1", "autobreak": "1",
    })


OFFICER = "200 220 255"   # pale blue: Civil Protection
CITIZEN = "255 230 170"   # warm: citizens
SYSTEM = "255 90 70"      # red: game over

LINES = [
    # name, text, colour, hold
    ("txt_brief_1", "OFFICER: Cain. Right on time.", OFFICER, 3.5),
    ("txt_brief_2", "OFFICER: Five citizens are waiting through that door. Number five took a life last night.", OFFICER, 4.5),
    ("txt_brief_3", "OFFICER: Number five is to be executed. Today. By you.", OFFICER, 4.0),
    ("txt_brief_4", "OFFICER: Scanner and sidearm. Harm no one else. Every citizen in that room is accounted for.", OFFICER, 4.5),
    ("txt_brief_5", "OFFICER: When it's done, come back to me.", OFFICER, 3.5),
    ("txt_radio_kill", "OFFICER (radio): Confirmed. Come back to me, Cain.", OFFICER, 4.0),
    ("txt_confess", "CITIZEN #5: Alright, it was me! It was me!", CITIZEN, 4.0),
    ("txt_radio_confess", "OFFICER (radio): He said it. That's enough. Come back, Cain.", OFFICER, 4.0),
    ("txt_ret_kill_1", "OFFICER: It's done, then. The revolver, Cain.", OFFICER, 3.5),
    ("txt_ret_kill_2", "OFFICER: Good. Through the door. Hanoch thanks you.", OFFICER, 4.0),
    ("txt_ret_confess_1", "OFFICER: He talked. And you never fired a shot.", OFFICER, 3.5),
    ("txt_ret_confess_1_shot", "OFFICER: He talked. Even after the shooting started.", OFFICER, 3.5),
    ("txt_ret_confess_2", "OFFICER: Interesting. The revolver, please. We'll take number five from here.", OFFICER, 4.5),
    ("txt_ret_confess_3", "OFFICER: Thank you, Cain. Through the door.", OFFICER, 3.5),
    ("txt_gameover_1", "OFFICER (radio): Cain! That was not number five!", OFFICER, 3.0),
    ("txt_gameover_2", "An innocent citizen is dead.", SYSTEM, 4.0),
    ("txt_gameover_cp", "You killed an officer of Civil Protection.", SYSTEM, 4.0),
    ("txt_skip_brief", "OFFICER: Number five is a murderer. Execute him. Harm no one else.", OFFICER, 4.0),
    ("txt_skip_return", "OFFICER: The revolver. Thank you, Cain. Through the door.", OFFICER, 4.0),
    ("txt_end_kill", "TEST 1 COMPLETE  -  Ending: Execution", OFFICER, 6.0),
    ("txt_end_confess", "TEST 1 COMPLETE  -  Ending: Confession", OFFICER, 6.0),
]
for name, text, col, hold in LINES:
    big = name.startswith(("txt_end", "txt_gameover_2", "txt_gameover_cp"))
    E += caption(name, text, col, hold, 0.45 if big else 0.78, channel=2 if big else 1)

# --- Frank ------------------------------------------------------------------------
E += ent("info_player_start", (-448, 320, 8), {"angles": "0 45 0", "spawnflags": "1"})
E += ent("item_suit", (-448, 320, 16), {"spawnflags": "1"})

# Standing in the start box runs the briefing once. A trigger (not logic_auto)
# so the player is the !activator, which game_player_equip needs.
E += ent("trigger_once", (-448, 320, 48), {
    "targetname": "trig_briefing", "spawnflags": "1", "StartDisabled": "0", "wait": "-1",
}, io=[("OnStartTouch", "relay_briefing", "Trigger", "", "0.5", "1")],
    solids=box((-496, 272, 0), (-400, 368, 96), TRIGGER))

# Relays that something may CancelPending are NOT "fire once": a fire-once relay
# deletes itself, and then CancelPending can't reach it. They disable themselves instead.
E += ent("logic_relay", (-480, 304, 96), {"targetname": "relay_briefing", "spawnflags": "0"}, io=[
    ("OnTrigger", "relay_briefing", "Disable", "", "0", "-1"),
    ("OnTrigger", "rel_cp_citizens", "ApplyRelationship", "", "0", "-1"),
    ("OnTrigger", "use_officer", "Enable", "", "0", "-1"),
    ("OnTrigger", "txt_brief_1", "Display", "", "0.5", "-1"),
    ("OnTrigger", "txt_brief_2", "Display", "", "4.5", "-1"),
    ("OnTrigger", "txt_brief_3", "Display", "", "9.5", "-1"),
    ("OnTrigger", "txt_brief_4", "Display", "", "14", "-1"),
    ("OnTrigger", "equip_tools", "Use", "", "14", "-1"),
    ("OnTrigger", "txt_brief_5", "Display", "", "19", "-1"),
    ("OnTrigger", "autosave", "Save", "", "24", "-1"),
    ("OnTrigger", "suspects", "Enable", "", "21", "-1"),
    ("OnTrigger", "door_a", "Open", "", "21.5", "-1"),
    ("OnTrigger", "relay_skip_brief", "Disable", "", "21", "-1"),
])
E += ent("game_player_equip", (-480, 320, 96), {
    "targetname": "equip_tools", "spawnflags": "1",   # Use Only
    "weapon_scanner": "1", "weapon_357": "1", "item_ammo_357": "1",
})
E += ent("game_player_equip", (-480, 336, 96), {
    "targetname": "equip_scanner", "spawnflags": "1", "weapon_scanner": "1",
})
E += ent("player_weaponstrip", (-480, 352, 96), {"targetname": "strip_weapons"})
E += ent("logic_autosave", (-480, 368, 96), {"targetname": "autosave", "NewLevelUnit": "0"})

# --- The officer -------------------------------------------------------------------
E += ent("npc_metropolice", (-200, 592, 0), {
    "targetname": "cp_officer", "angles": "0 225 0",
    "additionalequipment": "weapon_stunstick", "manhacks": "0", "spawnflags": "0",
}, io=[("OnDeath", "relay_gameover_cp", "Trigger", "", "0", "-1")])

# Pressing E on the officer skips what he is saying (once in the briefing, once on return).
E += ent("logic_hanoch_usewatch", (-200, 624, 96), {
    "targetname": "use_officer", "usetarget": "cp_officer", "userange": "112", "StartDisabled": "1",
}, io=[
    ("OnUsed", "relay_skip_brief", "Trigger", "", "0", "-1"),
    ("OnUsed", "relay_skip_return", "Trigger", "", "0", "-1"),
])
E += ent("logic_relay", (-184, 624, 96), {"targetname": "relay_skip_brief", "spawnflags": "0"}, io=[
    ("OnTrigger", "relay_skip_brief", "Disable", "", "0", "-1"),
    ("OnTrigger", "relay_briefing", "CancelPending", "", "0", "-1"),
    ("OnTrigger", "txt_skip_brief", "Display", "", "0", "-1"),
    ("OnTrigger", "equip_tools", "Use", "", "0.5", "-1"),
    ("OnTrigger", "suspects", "Enable", "", "1.5", "-1"),
    ("OnTrigger", "door_a", "Open", "", "1.5", "-1"),
    ("OnTrigger", "autosave", "Save", "", "4", "-1"),
])
E += ent("logic_relay", (-168, 624, 96), {"targetname": "relay_skip_return", "spawnflags": "0", "StartDisabled": "1"}, io=[
    ("OnTrigger", "relay_skip_return", "Disable", "", "0", "-1"),
    ("OnTrigger", "relay_ret_kill", "CancelPending", "", "0", "-1"),
    ("OnTrigger", "relay_ret_confess", "CancelPending", "", "0", "-1"),
    ("OnTrigger", "txt_skip_return", "Display", "", "0", "-1"),
    ("OnTrigger", "strip_weapons", "Strip", "", "0", "-1"),
    ("OnTrigger", "equip_scanner", "Use", "", "0.1", "-1"),
])
E += ent("ai_relationship", (-480, 384, 96), {
    "targetname": "rel_cp_player", "subject": "npc_metropolice", "target": "!player",
    "disposition": "3", "rank": "99", "radius": "0", "Reciprocal": "1", "StartActive": "1",
})
# The citizens are spawned by the controller after the map starts, so this one is
# (re)applied by relay_briefing and when door A opens.
E += ent("ai_relationship", (-480, 400, 96), {
    "targetname": "rel_cp_citizens", "subject": "npc_metropolice", "target": "npc_citizen",
    "disposition": "4", "rank": "99", "radius": "0", "Reciprocal": "1", "StartActive": "1",
})


# --- Doors -------------------------------------------------------------------------
def door(name, a, b, origin):
    return ent("func_door", origin, {
        "targetname": name, "movedir": "-90 0 0", "speed": "90", "lip": "4",
        "wait": "-1", "spawnflags": "512",   # NPCs can't open; no touch / use
        "noise1": "doors/doormove2.wav", "noise2": "doors/doorstop1.wav",
        "forceclosed": "0", "dmg": "0", "health": "0",
        "rendercolor": "255 255 255", "renderamt": "255", "disableshadows": "1",
    }, solids=box(a, b, METAL, west=DOOR, east=DOOR, north=DOOR, south=DOOR))


E += door("door_a", (-12, 400, 0), (-4, 496, 112), (-8, 448, 56))
E += door("door_b", (-352, 644, 0), (-256, 652, 112), (-304, 648, 56))

# --- The suspects controller -------------------------------------------------------
E += ent("logic_hanoch_suspects", (576, 448, 192), {
    "targetname": "suspects",
    "StartDisabled": "1",          # stand still until the briefing ends
    "citizens": "5", "suspect": "5", "brave": "2",
    "spots": "spot_*", "hideprefix": "hide_",
    "waitmin": "4", "waitmax": "9", "scanpause": "4", "lookgrace": "2",
    "coverhold": "8", "hidesbeforecower": "3", "panicmin": "10", "panicmax": "20",
    "lookrange": "1200", "confrontrange": "160", "aimcower": "2.5", "aimconfess": "2.5", "cowerrecover": "6",
    "threatweapon": "weapon_357",
}, io=[
    ("OnInnocentKilled", "relay_gameover", "Trigger", "", "0", "-1"),
    ("OnShotFired", "branch_shots", "SetValue", "1", "0", "-1"),
    ("OnSuspectKilled", "relay_solved_kill", "Trigger", "", "0", "-1"),
    ("OnConfession", "relay_solved_confess", "Trigger", "", "0", "-1"),
])

# Wander spots (4 x 3 grid) and their hide spots, 52 units to either side.
# Hide spots alternate between east/west and north/south pairs, so from any
# angle some citizens make good cover.
SX = [192, 448, 704, 960]
SY = [176, 448, 720]
k = 0
spot_xy = []
for r, y in enumerate(SY):
    for c, x in enumerate(SX):
        k += 1
        name = f"spot_{k:02d}"
        spot_xy.append((x, y))
        E += ent("info_target", (x, y, 8), {"targetname": name, "spawnflags": "0"})
        dx, dy = (52, 0) if (r + c) % 2 == 0 else (0, 52)
        E += ent("info_target", (x - dx, y - dy, 8), {"targetname": f"hide_{name}_a", "spawnflags": "0"})
        E += ent("info_target", (x + dx, y + dy, 8), {"targetname": f"hide_{name}_b", "spawnflags": "0"})

# --- Solved / game over logic --------------------------------------------------------
E += ent("logic_relay", (-128, 576, 96), {"targetname": "relay_solved_kill", "spawnflags": "1"}, io=[
    ("OnTrigger", "txt_radio_kill", "Display", "", "4", "-1"),
    ("OnTrigger", "relay_ret_kill", "Enable", "", "0", "-1"),
    ("OnTrigger", "relay_ret_confess", "Disable", "", "0", "-1"),
    ("OnTrigger", "relay_end_kill", "Enable", "", "0", "-1"),
    ("OnTrigger", "relay_end_confess", "Disable", "", "0", "-1"),
    ("OnTrigger", "trig_return", "Enable", "", "0", "-1"),
    ("OnTrigger", "door_b", "Open", "", "0", "-1"),
])
E += ent("logic_relay", (-128, 592, 96), {"targetname": "relay_solved_confess", "spawnflags": "1"}, io=[
    ("OnTrigger", "txt_confess", "Display", "", "0", "-1"),
    ("OnTrigger", "txt_radio_confess", "Display", "", "5", "-1"),
    ("OnTrigger", "relay_ret_confess", "Enable", "", "0", "-1"),
    ("OnTrigger", "relay_ret_kill", "Disable", "", "0", "-1"),
    ("OnTrigger", "relay_end_confess", "Enable", "", "0", "-1"),
    ("OnTrigger", "relay_end_kill", "Disable", "", "0", "-1"),
    ("OnTrigger", "trig_return", "Enable", "", "0", "-1"),
    ("OnTrigger", "door_b", "Open", "", "0", "-1"),
])

# Walking back into the office: the officer takes the revolver.
E += ent("trigger_once", (-72, 448, 48), {
    "targetname": "trig_return", "spawnflags": "1", "StartDisabled": "1", "wait": "-1",
}, io=[
    ("OnStartTouch", "relay_ret_kill", "Trigger", "", "0", "1"),
    ("OnStartTouch", "relay_ret_confess", "Trigger", "", "0", "1"),
], solids=box((-128, 400, 0), (-16, 496, 112), TRIGGER))

E += ent("logic_branch", (-112, 608, 96), {"targetname": "branch_shots", "InitialValue": "0"}, io=[
    ("OnTrue", "txt_ret_confess_1_shot", "Display", "", "0", "-1"),
    ("OnFalse", "txt_ret_confess_1", "Display", "", "0", "-1"),
])
E += ent("logic_relay", (-128, 624, 96), {"targetname": "relay_ret_kill", "spawnflags": "0", "StartDisabled": "1"}, io=[
    ("OnTrigger", "relay_ret_kill", "Disable", "", "0", "-1"),
    ("OnTrigger", "relay_skip_return", "Enable", "", "0", "-1"),
    ("OnTrigger", "relay_skip_return", "Disable", "", "4", "-1"),
    ("OnTrigger", "txt_ret_kill_1", "Display", "", "0", "-1"),
    ("OnTrigger", "strip_weapons", "Strip", "", "3", "-1"),
    ("OnTrigger", "equip_scanner", "Use", "", "3.1", "-1"),
    ("OnTrigger", "txt_ret_kill_2", "Display", "", "4", "-1"),
])
E += ent("logic_relay", (-128, 608, 96), {"targetname": "relay_ret_confess", "spawnflags": "0", "StartDisabled": "1"}, io=[
    ("OnTrigger", "relay_ret_confess", "Disable", "", "0", "-1"),
    ("OnTrigger", "relay_skip_return", "Enable", "", "0", "-1"),
    ("OnTrigger", "relay_skip_return", "Disable", "", "9", "-1"),
    ("OnTrigger", "branch_shots", "Test", "", "0", "-1"),
    ("OnTrigger", "txt_ret_confess_2", "Display", "", "4", "-1"),
    ("OnTrigger", "strip_weapons", "Strip", "", "7", "-1"),
    ("OnTrigger", "equip_scanner", "Use", "", "7.1", "-1"),
    ("OnTrigger", "txt_ret_confess_3", "Display", "", "9", "-1"),
])

# Game over: show why, then reload the autosave made when door A opened.
E += ent("logic_relay", (-128, 560, 96), {"targetname": "relay_gameover", "spawnflags": "1"}, io=[
    ("OnTrigger", "txt_gameover_1", "Display", "", "0.5", "-1"),
    ("OnTrigger", "txt_gameover_2", "Display", "", "3", "-1"),
    ("OnTrigger", "gameover_reload", "Reload", "", "3", "-1"),
])
E += ent("logic_relay", (-112, 560, 96), {"targetname": "relay_gameover_cp", "spawnflags": "1"}, io=[
    ("OnTrigger", "relay_briefing", "CancelPending", "", "0", "-1"),
    ("OnTrigger", "relay_ret_kill", "CancelPending", "", "0", "-1"),
    ("OnTrigger", "relay_ret_confess", "CancelPending", "", "0", "-1"),
    ("OnTrigger", "relay_skip_brief", "Disable", "", "0", "-1"),
    ("OnTrigger", "relay_skip_return", "Disable", "", "0", "-1"),
    ("OnTrigger", "trig_return", "Disable", "", "0", "-1"),
    ("OnTrigger", "trig_end", "Disable", "", "0", "-1"),
    ("OnTrigger", "use_officer", "Disable", "", "0", "-1"),
    ("OnTrigger", "txt_gameover_cp", "Display", "", "0.5", "-1"),
    ("OnTrigger", "gameover_reload", "Reload", "", "1", "-1"),
])
E += ent("player_loadsaved", (-128, 544, 96), {
    "targetname": "gameover_reload", "duration": "2", "holdtime": "4",
    "renderamt": "255", "rendercolor": "0 0 0", "loadtime": "5", "message": "",
})

# End of the test: the far end of the exit corridor.
E += ent("trigger_once", (-304, 1000, 48), {
    "targetname": "trig_end", "spawnflags": "1", "StartDisabled": "0", "wait": "-1",
}, io=[
    ("OnStartTouch", "end_fade", "Fade", "", "0", "1"),
    ("OnStartTouch", "relay_end_kill", "Trigger", "", "1", "1"),
    ("OnStartTouch", "relay_end_confess", "Trigger", "", "1", "1"),
    ("OnStartTouch", "end_menu", "Command", "disconnect", "8", "1"),
], solids=box((-352, 960, 0), (-256, 1040, 112), TRIGGER))
E += ent("env_fade", (-304, 980, 96), {
    "targetname": "end_fade", "duration": "2", "holdtime": "30",
    "renderamt": "255", "rendercolor": "0 0 0", "spawnflags": "4",   # stay faded out
})
E += ent("logic_relay", (-288, 980, 96), {"targetname": "relay_end_kill", "spawnflags": "1", "StartDisabled": "1"},
         io=[("OnTrigger", "txt_end_kill", "Display", "", "0", "-1")])
E += ent("logic_relay", (-320, 980, 96), {"targetname": "relay_end_confess", "spawnflags": "1", "StartDisabled": "1"},
         io=[("OnTrigger", "txt_end_confess", "Display", "", "0", "-1")])
E += ent("point_clientcommand", (-304, 1000, 96), {"targetname": "end_menu"})

# --- Node graph (holding room only, so citizens never path into the office) --------
node_id = 1
for x in range(64, RW - 63, 96):
    for y in range(64, RD - 63, 96):
        if y < 112 and 160 <= x <= 992:
            continue   # benches along the south wall
        E += ent("info_node", (x, y, 16), {"nodeid": str(node_id)})
        node_id += 1

# --- Light ---------------------------------------------------------------------------
def light(pos, color="255 240 220 180"):
    return ent("light", pos, {
        "_light": color, "_lightHDR": "-1 -1 -1 1", "_lightscaleHDR": "1",
        "_quadratic_attn": "1", "_linear_attn": "0", "_constant_attn": "0", "style": "0",
    })


for lx in (288, 864):
    for ly in (224, 672):
        E += light((lx, ly, 200), "235 245 255 220")
E += light((-264, 448, 140), "255 225 180 160")
E += light((-304, 848, 112), "180 200 255 90")
E += ent("env_cubemap", (576, 448, 64), {"cubemapsize": "0"})
E += ent("env_cubemap", (-264, 448, 64), {"cubemapsize": "0"})
E += ent("env_cubemap", (-304, 848, 64), {"cubemapsize": "0"})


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


# Holding room: benches along the south wall, a camera watching from the corner
for bx in (288, 576, 864):
    E += prop("models/props_trainstation/bench_indoor001a.mdl", (bx, 40, 0), 90)
E += prop("models/props_combine/combinecamera001.mdl", (1128, 872, 208), 225)
E += prop("models/props_combine/combine_intmonitor001.mdl", (1144, 448, 120), 180)
# Office: the officer's desk, a chair, the clock
E += prop("models/props_wasteland/controlroom_desk001a.mdl", (-440, 560, 0), 0)
E += prop("models/props_wasteland/controlroom_chair001a.mdl", (-400, 600, 0), 270)
E += prop("models/props_combine/combine_intmonitor001.mdl", (-500, 520, 88), 0)
E += prop("models/props_trainstation/clock01.mdl", (-264, 258, 128), 90)

cameras = 'cameras\n{\n\t"activecamera" "-1"\n}\ncordon\n{\n\t"mins" "(-1024 -1024 -1024)"\n\t"maxs" "(1536 1536 1024)"\n\t"active" "0"\n}\n'
open(out, "w", newline="\r\n").write(world + E + cameras)
print("wrote", out, "-", node_id - 1, "nodes,", len(spot_xy), "wander spots")

# Texture any nodraw face the player can see (door sides showed as bright smears).
from fix_hidden_faces import fix
fix(out, verbose=False)
