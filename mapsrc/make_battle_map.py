"""Generate mapsrc/hanoch_battle_01.vmf - Act 2 PoC, Battle Map 1 "The Overlook".

A desert river valley. Combine come from the south and Rebels from the north.
A deep river cuts the valley in two. There are three ways across:

    WEST ford     shallow gravel bar, knee-deep water
    BRIDGE        wide concrete bridge in the middle = the objective
    EAST ford     mirror of the west ford

Frank stands in a Combine observation booth on a tower at the south end,
behind glass, and runs the fight from a desk under the window. He doesn't fight.

The desk (left half = COMBINE, right half = REBELS, centre = round controls):
  Back row   three groups, left to right WEST / BRIDGE / EAST.
             In each group: yellow = SMG squad, cyan = AR2 squad, orange = shotgun squad.
             One press sends a squad of 4 down that lane. Each button can have
             one squad alive at a time.
  Front row  green/red pairs: AUTO on, AUTO off, ... ADVANCE, HOLD.
             AUTO keeps sending random squads for that side every 12-25 s.
             ADVANCE = squads follow their lane to the bridge (assault chain).
             HOLD    = squads stop and do whatever the AI wants.
  Centre     red = new round (clears the field), white = reset score, green = help.

King of the hill: a side that holds the bridge alone for 15 s wins the round.
Score (losses per side, rounds won) is shown at the top of the screen.

Only stock HL2/Mapbase entities: no C++ changes, no rebuild needed.

Run:  python make_battle_map.py hanoch_battle_01.vmf
"""
import sys

out = sys.argv[1] if len(sys.argv) > 1 else "hanoch_battle_01.vmf"
_id = [0]


def nid():
    _id[0] += 1
    return _id[0]


# --- Materials (all checked against the installed HL2 VPKs) -----------------
NODRAW = "tools/toolsnodraw"
SKY = "tools/toolsskybox"
TRIGGER = "tools/toolstrigger"
SAND = "nature/sandfloor010a"
CLIFF = "nature/cliffface001a"
BANK = "nature/dirtwall001a"
RIVERBED = "nature/rockfloor006a"
GRAVEL = "nature/rockfloor002a"
WATER = "nature/water_canals_water2"
BRIDGE_TOP = "concrete/concretefloor033a"
CONCRETE = "concrete/concretewall008a"     # Combine side cover
SANDSTONE = "stone/stonewall050a"          # Rebel side cover (old desert ruins)
SANDSTONE_TOP = "stone/stonewall050b"
COMBINE_METAL = "metal/metalwall076a"
BOOTH_WALL = "metal/citadel_metalwall072a"
BOOTH_FLOOR = "metal/metalfloor001a"
BOOTH_CEIL = "concrete/concreteceiling001a"
GLASS = "glass/combineglass001a"
BUTTON = "lights/white001"


def side(p, mat, u, v, lms):
    pts = " ".join("(%g %g %g)" % t for t in p)
    return (
        "\t\tside\n\t\t{\n"
        f'\t\t\t"id" "{nid()}"\n'
        f'\t\t\t"plane" "{pts}"\n'
        f'\t\t\t"material" "{mat}"\n'
        f'\t\t\t"uaxis" "{u} 0.25"\n'
        f'\t\t\t"vaxis" "{v} 0.25"\n'
        '\t\t\t"rotation" "0"\n'
        f'\t\t\t"lightmapscale" "{lms}"\n'
        '\t\t\t"smoothing_groups" "0"\n'
        "\t\t}\n"
    )


def box(a, b, mat=NODRAW, lms=16, **faces):
    """Axis-aligned brush. faces: top, bottom, west, east, north, south -> material."""
    x1, y1, z1 = a
    x2, y2, z2 = b
    assert x1 < x2 and y1 < y2 and z1 < z2, (a, b)
    m = {k: faces.get(k, mat) for k in ("top", "bottom", "west", "east", "north", "south")}
    UZ, VZ = "[1 0 0 0]", "[0 -1 0 0]"
    UX, VX = "[0 1 0 0]", "[0 0 -1 0]"
    UY, VY = "[1 0 0 0]", "[0 0 -1 0]"
    s = f'\tsolid\n\t{{\n\t\t"id" "{nid()}"\n'
    s += side([(x1, y2, z2), (x2, y2, z2), (x2, y1, z2)], m["top"], UZ, VZ, lms)
    s += side([(x1, y1, z1), (x2, y1, z1), (x2, y2, z1)], m["bottom"], UZ, VZ, lms)
    s += side([(x1, y2, z2), (x1, y1, z2), (x1, y1, z1)], m["west"], UX, VX, lms)
    s += side([(x2, y2, z1), (x2, y1, z1), (x2, y1, z2)], m["east"], UX, VX, lms)
    s += side([(x2, y2, z2), (x1, y2, z2), (x1, y2, z1)], m["north"], UY, VY, lms)
    s += side([(x2, y1, z1), (x1, y1, z1), (x1, y1, z2)], m["south"], UY, VY, lms)
    s += "\t}\n"
    return s


def solid_box(a, b, mat):
    """Visible on every side except the bottom (cover pieces standing on the ground)."""
    return box(a, b, mat, bottom=NODRAW)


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
            assert "," not in param, param   # commas break the I/O format
            s += f'\t\t"{out_name}" "{target},{inp},{param},{delay},{times}"\n'
        s += "\t}\n"
    s += solids
    s += "}\n"
    return s


def io(out_name, target, inp, param="", delay=0, times=-1):
    return (out_name, target, inp, param, str(delay), str(times))


# =============================================================================
# Layout (units). +Y = north. Combine south, Rebels north.
# =============================================================================
XF = 1792            # field half width (cliffs beyond)
YN = 2304            # north field edge
YS = -2848           # south field edge (tower and south cliff behind)
RIVER = 192          # river runs along X, from y -192 to +192
FORD_X = (1152, 1408)
BRIDGE_W = 224       # bridge half width
TOP = 1536           # sky height

# Booth tower
TX = 512             # tower half width
TY1, TY2 = -2848, -2304
FLOOR = 448          # booth floor height
CEIL = 656
WIN_Z = (500, 630)   # window opening
WIN_X = 448

w = ""
# --- Sealing shell (sky on every side and above) ---
SX1, SX2, SY1, SY2, SZ1 = -XF - 272, XF + 272, YS - 240, YN + 272, -208
w += box((SX1, SY1, TOP), (SX2, SY2, TOP + 16), SKY)
w += box((SX1, SY1, SZ1 - 16), (SX2, SY2, SZ1), NODRAW)
w += box((SX1 - 16, SY1, SZ1 - 16), (SX1, SY2, TOP + 16), SKY)
w += box((SX2, SY1, SZ1 - 16), (SX2 + 16, SY2, TOP + 16), SKY)
w += box((SX1, SY1 - 16, SZ1 - 16), (SX2, SY1, TOP + 16), SKY)
w += box((SX1, SY2, SZ1 - 16), (SX2, SY2 + 16, TOP + 16), SKY)

# --- Cliffs around the valley ---
CL = 640
w += box((SX1, SY1, SZ1), (-XF, SY2, CL), NODRAW, lms=64, east=CLIFF, top=CLIFF)
w += box((XF, SY1, SZ1), (SX2, SY2, CL), NODRAW, lms=64, west=CLIFF, top=CLIFF)
w += box((-XF, YN, SZ1), (XF, SY2, CL), NODRAW, lms=64, south=CLIFF, top=CLIFF)
w += box((-XF, SY1, SZ1), (XF, YS, CL), NODRAW, lms=64, north=CLIFF, top=CLIFF)

# --- Ground: two banks, the river channel between them ---
w += box((-XF, YS, SZ1), (XF, -RIVER, 0), NODRAW, lms=32, top=SAND, north=BANK)
w += box((-XF, RIVER, SZ1), (XF, YN, 0), NODRAW, lms=32, top=SAND, south=BANK)
w += box((-XF, -RIVER, SZ1), (XF, RIVER, -160), NODRAW, lms=32, top=RIVERBED)
# Water: top face only, the rest nodraw
w += box((-XF, -RIVER, -160), (XF, RIVER, -8), NODRAW, top=WATER)
# Fords: gravel bars 16 below the banks (one normal step), water 8 deep on top
for sx in (-1, 1):
    fx1, fx2 = sorted((sx * FORD_X[0], sx * FORD_X[1]))
    w += box((fx1, -RIVER, -160), (fx2, RIVER, -16), NODRAW, top=GRAVEL, west=BANK, east=BANK)
# Bridge: deck 16 above the banks (one step), low railings = crouch cover
w += box((-BRIDGE_W, -256, -24), (BRIDGE_W, 256, 16), CONCRETE, top=BRIDGE_TOP)
w += solid_box((-BRIDGE_W, -256, 16), (-BRIDGE_W + 16, 256, 56), CONCRETE)
w += solid_box((BRIDGE_W - 16, -256, 16), (BRIDGE_W, 256, 56), CONCRETE)
for px in (-144, 144):
    w += box((px - 32, -32, -160), (px + 32, 32, -24), CONCRETE)

# --- Cover. Listed for the south (Combine) bank; mirrored to the north bank. ---
# (x1, y1, x2, y2, height)
COVER_S = [
    # river-bank lip: low wall along the bank, gaps at the fords and the bridge
    (-1760, -240, -1472, -216, 40), (-1088, -240, -288, -216, 40),
    (288, -240, 1088, -216, 40), (1472, -240, 1760, -216, 40),
    # ruined pump houses (west and east), walls with gaps
    (-900, -900, -800, -876, 160), (-660, -900, -560, -876, 160),
    (-900, -644, -760, -620, 160), (-680, -644, -560, -620, 160),
    (-900, -876, -876, -700, 160), (-584, -820, -560, -644, 160),
    (560, -900, 660, -876, 160), (800, -900, 900, -876, 160),
    (560, -644, 680, -620, 160), (760, -644, 900, -620, 160),
    (876, -876, 900, -700, 160), (560, -820, 584, -644, 160),
    # tall broken walls
    (-420, -1124, -200, -1100, 144), (200, -1124, 420, -1100, 144),
    (-1480, -700, -1260, -676, 144), (1260, -700, 1480, -676, 144),
    # low walls (crouch cover)
    (-1520, -1540, -1330, -1524, 48), (1330, -1540, 1520, -1524, 48),
    (-1100, -1380, -940, -1364, 48), (940, -1380, 1100, -1364, 48),
    (-360, -560, -200, -544, 48), (200, -560, 360, -544, 48),
    (-96, -1560, 96, -1544, 48),
    (-1680, -1100, -1540, -1084, 48), (1540, -1100, 1680, -1084, 48),
    # blocks
    (-320, -800, -256, -736, 64), (256, -840, 320, -776, 64),
    (-300, -1330, -236, -1266, 64), (70, -1460, 134, -1396, 64),
    (-1620, -440, -1556, -376, 64), (1556, -440, 1620, -376, 64),
    (-1020, -460, -956, -396, 64), (956, -480, 1020, -416, 64),
]


def mirror(c):
    x1, y1, x2, y2, h = c
    return (x1, -y2, x2, -y1, h)


COVER = []
for c in COVER_S:
    x1, y1, x2, y2, h = c
    COVER.append(c)
    w += solid_box((x1, y1, 0), (x2, y2, h), CONCRETE)
for c in COVER_S:
    m = mirror(c)
    x1, y1, x2, y2, h = m
    COVER.append(m)
    top = SANDSTONE_TOP if h > 100 else SANDSTONE
    w += box((x1, y1, 0), (x2, y2, h), SANDSTONE, bottom=NODRAW, top=top)

# --- Booth tower at the south end ---
# Solid tower block below the booth floor; the north face looks onto the field.
w += box((-TX, TY1, 0), (TX, TY2, FLOOR), SANDSTONE, lms=32, north=COMBINE_METAL, top=BOOTH_FLOOR, bottom=NODRAW)
# Booth walls (room interior: x -480..480, y -2816..-2336, z 448..656)
w += box((-TX, TY1, FLOOR), (-480, TY2, CEIL), SANDSTONE, east=BOOTH_WALL, north=COMBINE_METAL)
w += box((480, TY1, FLOOR), (TX, TY2, CEIL), SANDSTONE, west=BOOTH_WALL, north=COMBINE_METAL)
w += box((-480, TY1, FLOOR), (480, -2816, CEIL), SANDSTONE, north=BOOTH_WALL)
# North wall with the window opening
w += box((-480, -2336, FLOOR), (480, TY2, WIN_Z[0]), COMBINE_METAL, south=BOOTH_WALL)
w += box((-480, -2336, WIN_Z[1]), (480, TY2, CEIL), COMBINE_METAL, south=BOOTH_WALL)
w += box((-480, -2336, WIN_Z[0]), (-WIN_X, TY2, WIN_Z[1]), COMBINE_METAL, south=BOOTH_WALL)
w += box((WIN_X, -2336, WIN_Z[0]), (480, TY2, WIN_Z[1]), COMBINE_METAL, south=BOOTH_WALL)
# Roof
w += box((-TX, TY1, CEIL), (TX, TY2, CEIL + 16), COMBINE_METAL, bottom=BOOTH_CEIL)
# The desk under the window
DESK_Y = (-2400, -2336)
DESK_TOP = FLOOR + 40
w += box((-456, DESK_Y[0], FLOOR), (456, DESK_Y[1], DESK_TOP), COMBINE_METAL, bottom=NODRAW)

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
    '\t"skyname" "sky_day01_04"\n\t"maxpropscreenwidth" "-1"\n'
    '\t"detailvbsp" "detail.vbsp"\n\t"detailmaterial" "detail/detailsprites"\n'
)
world += w + "}\n"

# =============================================================================
# Entities
# =============================================================================
E = ""

# --- Frank -------------------------------------------------------------------
PLAYER = (0, -2560, FLOOR + 8)
E += ent("info_player_start", PLAYER, {"angles": "0 90 0", "spawnflags": "1"})
E += ent("item_suit", (0, -2560, FLOOR + 16), {"spawnflags": "1"})   # HUD + zoom

# Window glass: solid, unbreakable
E += ent("func_brush", (0, -2320, (WIN_Z[0] + WIN_Z[1]) / 2), {
    "targetname": "booth_glass", "Solidity": "2", "solidbsp": "0", "StartDisabled": "0",
    "rendermode": "0", "renderamt": "255", "rendercolor": "255 255 255",
    "disableshadows": "1", "disablereceiveshadows": "1", "vrad_brush_cast_shadows": "0",
    "spawnflags": "2",
}, solids=box((-WIN_X, -2324, WIN_Z[0]), (WIN_X, -2316, WIN_Z[1]), NODRAW, north=GLASS, south=GLASS))

# --- Factions ------------------------------------------------------------------
SIDES = {
    "cmb": dict(name="COMBINE", sign=-1, color="80 160 255"),
    "reb": dict(name="REBELS", sign=1, color="255 150 40"),
}
LANES = {"west": "WEST ford", "bridge": "BRIDGE", "east": "EAST ford"}
LOADOUTS = {
    "smg": dict(label="SMG", weapon="weapon_smg1", color="255 220 60"),
    "ar2": dict(label="AR2", weapon="weapon_ar2", color="60 230 255"),
    "sg": dict(label="shotgun", weapon="weapon_shotgun", color="255 120 30"),
}
SQUAD = 4
LIVE_CAP = 4   # live NPCs per button (= one squad at a time)

# Waypoints per lane on the Combine side (y < 0); the Rebel side mirrors y.
# First entry = spawn, then assault stages; every lane ends at the bridge.
LANE_PATH = {
    "west":   [(-1280, -2000), (-1280, -1180), (-1280, -330), (-1280, 380), (-640, 430)],
    "bridge": [(0, -1980), (0, -1220), (0, -420)],
    "east":   [(1280, -2000), (1280, -1180), (1280, -330), (1280, 380), (640, 430)],
}
OBJ_SPOTS = [(-120, -48), (120, -48), (-120, 48), (120, 48), (0, -120), (0, 120)]


def ground_z(x, y):
    """Floor height at a point: bridge deck, ford bar or bank."""
    if abs(y) <= 256 and abs(x) <= BRIDGE_W:
        return 16
    if abs(y) < RIVER:
        return -16   # only fords are used inside the river
    return 0


def side_pt(s, p):
    return (p[0], p[1] * (1 if s == "cmb" else -1))


# --- NPC templates and makers ---------------------------------------------------------
NPC_FLAGS = 256 + 512 + 1024 + 2048 + 8192   # long range, fade corpse, always think, template, no weapon drop
for s, sd in SIDES.items():
    for lane in LANES:
        sx, sy = side_pt(s, LANE_PATH[lane][0])
        yaw = 90 if s == "cmb" else 270
        for lo, ld in LOADOUTS.items():
            tname = f"{s}_{lane}_{lo}"
            death_io = [io("OnDeath", f"cnt_{s}_losses", "Add", "1")]
            if s == "cmb":
                kv = {
                    "targetname": tname, "angles": f"0 {yaw} 0",
                    "model": "models/combine_soldier.mdl",
                    "skin": "1" if lo == "sg" else "0",
                    "additionalequipment": ld["weapon"],
                    "NumGrenades": "2", "tacticalvariant": "0",
                    "squadname": f"sq_{s}_{lane}",
                    "Relationship": "player D_LI 0",      # Frank is on their side
                    "spawnflags": str(NPC_FLAGS),
                }
                E += ent("npc_combine_s", (sx, sy, 16), kv, io=death_io)
            else:
                kv = {
                    "targetname": tname, "angles": f"0 {yaw} 0",
                    "citizentype": "3",                   # Rebel
                    "expressiontype": "0",
                    "additionalequipment": ld["weapon"],
                    "squadname": f"sq_{s}_{lane}",
                    "Relationship": "player D_HT 0",      # hostile to Frank, low priority
                    "ammosupplier": "0",
                    "spawnflags": str(NPC_FLAGS + 1048576),  # + not commandable
                }
                E += ent("npc_citizen", (sx, sy, 16), kv, io=death_io)
            E += ent("npc_template_maker", (sx, sy, 8), {
                "targetname": f"mk_{tname}", "angles": f"0 {yaw} 0",
                "TemplateName": tname, "radius": "192",
                "MaxNPCCount": "0", "MaxLiveChildren": str(LIVE_CAP),
                "SpawnFrequency": "-1", "StartDisabled": "1",
                "spawnflags": "32",   # infinite children; spawning only on input
            })

# --- Assault chains (lanes) ------------------------------------------------------------
# Each stage has several assault points with the same name, so a squad spreads out.
# Each stage also has rally points that start the chain from there: when a squad gets
# ADVANCE again after HOLD, it picks its nearest rally point and carries on from there.
AP_OFFSETS = [(-56, -40), (56, -40), (-56, 40), (56, 40)]
for s in SIDES:
    for lane, path in LANE_PATH.items():
        stages = [side_pt(s, p) for p in path]
        n_ap = len(stages) - 1
        for i, (px, py) in enumerate(stages):
            nxt = f"ap_{s}_{lane}_{i + 1}" if i < n_ap else f"ap_{s}_obj"
            # rally points: 8 at the spawn, 4 at every other stage
            offs = AP_OFFSETS + [(-120, 0), (120, 0), (0, -96), (0, 96)] if i == 0 else AP_OFFSETS
            for ox, oy in offs:
                E += ent("assault_rallypoint", (px + ox, py + oy, ground_z(px + ox, py + oy) + 4), {
                    "targetname": f"rp_{s}_{lane}", "angles": "0 %d 0" % (90 if s == "cmb" else 270),
                    "assaultpoint": nxt, "assaultdelay": "0", "rallysequence": "",
                    "priority": "1", "forcecrouch": "0", "urgent": "0", "strict": "0",
                })
            if i == 0:
                continue
            for ox, oy in AP_OFFSETS:
                E += ent("assault_assaultpoint", (px + ox, py + oy, ground_z(px + ox, py + oy) + 4), {
                    "targetname": f"ap_{s}_{lane}_{i}", "angles": "0 %d 0" % (90 if s == "cmb" else 270),
                    "assaultgroup": "",
                    "nextassaultpoint": nxt if i < n_ap else f"ap_{s}_obj",
                    "assaulttimeout": "3", "clearoncontact": "0",
                    "allowdiversion": "1", "allowdiversionradius": "0",
                    "nevertimeout": "0", "strict": "0", "forcecrouch": "0", "urgent": "0",
                    "assaulttolerance": "64",
                })
        # one assault goal per side and lane; it also picks up squads spawned later
        E += ent("ai_goal_assault", (stages[0][0], stages[0][1], 64), {
            "targetname": f"goal_{s}_{lane}",
            "actor": f"{s}_{lane}_*", "SearchType": "0",
            "rallypoint": f"rp_{s}_{lane}", "AssaultCue": "3",   # don't wait for a cue
            "RallySelectMethod": "0", "StartActive": "1",
        })
    # Objective: the bridge deck
    for ox, oy in OBJ_SPOTS:
        E += ent("assault_assaultpoint", (ox, oy, 20), {
            "targetname": f"ap_{s}_obj", "angles": "0 %d 0" % (90 if s == "cmb" else 270),
            "assaultgroup": "", "nextassaultpoint": "",
            "assaulttimeout": "3", "clearoncontact": "0",
            "allowdiversion": "1", "allowdiversionradius": "0",
            "nevertimeout": "0", "strict": "0", "forcecrouch": "0", "urgent": "0",
            "assaulttolerance": "48",
        })


# --- HUD texts -----------------------------------------------------------------------
def game_text(name, chan, x, y, hold, color, msg=""):
    return ent("game_text", (0, -2700, FLOOR + 32 + 8 * chan), {
        "targetname": name, "message": msg, "channel": str(chan),
        "x": str(x), "y": str(y), "effect": "0",
        "fadein": "0.1", "fadeout": "0.5", "holdtime": str(hold), "fxtime": "0",
        "color": color, "color2": "240 110 0", "spawnflags": "1",
    })


E += game_text("txt_score", 1, -1, 0.03, 100000, "255 225 170")
E += game_text("txt_status", 2, -1, 0.09, 5, "255 255 255")
E += game_text("txt_feedback", 3, -1, 0.80, 3, "200 255 200")
HELP = ("BATTLE MAP 1 - THE OVERLOOK/n/n"
        "Left half of the desk = COMBINE.  Right half = REBELS./n"
        "Back row: three groups = WEST ford / BRIDGE / EAST ford./n"
        "   yellow = SMG squad   cyan = AR2 squad   orange = shotgun squad/n"
        "Front row: green AUTO on - red AUTO off ... green ADVANCE - red HOLD/n"
        "Centre: red = new round   white = reset score   green = this help/n/n"
        "Hold the bridge alone for 15 seconds to win the round./n"
        "Zoom key = binoculars.")
assert len(HELP) < 500
E += game_text("txt_help", 4, 0.03, 0.30, 30, "255 255 255", HELP)


def say(name, text, delay=0):
    """I/O pair: set a game_text's text, then show it."""
    return [io("OnPressed", name, "SetText", text, delay), io("OnPressed", name, "Display", "", delay + 0.02)]


# --- Score ------------------------------------------------------------------------------
E += ent("logic_format", (64, -2700, FLOOR + 32), {
    "targetname": "fmt_score",
    "SetInputValue": "COMBINE   losses {0}   rounds {2}          REBELS   losses {1}   rounds {3}",
    "SetParameter0": "0", "SetParameter1": "0", "SetParameter2": "0", "SetParameter3": "0",
}, io=[
    io("OutFormattedValue", "txt_score", "SetText", "", 0),
    io("OutFormattedValue", "txt_score", "Display", "", 0.02),
])
for s, param in (("cmb", 0), ("reb", 1)):
    E += ent("math_counter", (96, -2700, FLOOR + 32 + 8 * param), {
        "targetname": f"cnt_{s}_losses", "startvalue": "0", "min": "0", "max": "99999",
    }, io=[io("OutValue", "fmt_score", f"SetParameter{param}", "", 0),
           io("OutValue", "fmt_score", "GetFormattedValue", "", 0.02)])
    E += ent("math_counter", (128, -2700, FLOOR + 32 + 8 * param), {
        "targetname": f"cnt_{s}_wins", "startvalue": "0", "min": "0", "max": "99999",
    }, io=[io("OutValue", "fmt_score", f"SetParameter{param + 2}", "", 0),
           io("OutValue", "fmt_score", "GetFormattedValue", "", 0.02)])

# --- Objective: hold the bridge --------------------------------------------------------
E += ent("prop_static", (0, 0, 16), {
    "model": "models/props_c17/lamppost03a_off.mdl", "angles": "0 0 0", "solid": "6",
    "skin": "0", "fademindist": "-1", "fadescale": "1", "disableshadows": "0",
})
E += ent("env_sprite", (0, 0, 200), {
    "targetname": "obj_glow", "model": "sprites/glow01.spr", "scale": "1.2",
    "rendermode": "9", "renderamt": "255", "rendercolor": "255 255 255",
    "GlowProxySize": "16", "framerate": "10", "spawnflags": "1",
})
E += ent("filter_activator_class", (-64, 0, 160), {
    "targetname": "flt_cmb", "filterclass": "npc_combine_s", "Negated": "0"})
E += ent("filter_activator_class", (64, 0, 160), {
    "targetname": "flt_reb", "filterclass": "npc_citizen", "Negated": "0"})
CAP_BOX = ((-BRIDGE_W + 16, -128, 17), (BRIDGE_W - 16, 128, 128))
for s, branches in (("cmb", ["br_cmb"]), ("reb", ["br_reb_a", "br_reb_b"])):
    on = [io("OnStartTouchAll", b, "SetValue", "1") for b in branches]
    off = [io("OnEndTouchAll", b, "SetValue", "0") for b in branches]
    E += ent("trigger_multiple", (0, 0, 72), {
        "targetname": f"trig_cap_{s}", "spawnflags": "2",   # NPCs only
        "filtername": f"flt_{s}", "wait": "0.2", "StartDisabled": "0",
    }, io=on + off + [io("OnStartTouchAll", "relay_eval", "Trigger", "", 0.05),
                      io("OnEndTouchAll", "relay_eval", "Trigger", "", 0.05)],
        solids=box(CAP_BOX[0], CAP_BOX[1], TRIGGER))
CAP_TIME = 15
# Who is on the bridge decides what happens. Every change re-evaluates from scratch.
E += ent("logic_relay", (0, -64, 160), {"targetname": "relay_eval", "spawnflags": "0", "StartDisabled": "0"}, io=[
    io("OnTrigger", "timer_cap_cmb", "Disable"),
    io("OnTrigger", "timer_cap_reb", "Disable"),
    io("OnTrigger", "br_cmb", "Test", "", 0.02),
])
E += ent("logic_branch", (-32, -96, 160), {"targetname": "br_cmb", "InitialValue": "0"}, io=[
    io("OnTrue", "br_reb_a", "Test"), io("OnFalse", "br_reb_b", "Test")])
E += ent("logic_branch", (0, -96, 160), {"targetname": "br_reb_a", "InitialValue": "0"}, io=[
    io("OnTrue", "txt_status", "SetText", "THE BRIDGE IS CONTESTED"),
    io("OnTrue", "txt_status", "Display", "", 0.02),
    io("OnTrue", "obj_glow", "Color", "255 255 255"),
    io("OnFalse", "timer_cap_cmb", "Enable"),
    io("OnFalse", "txt_status", "SetText", f"Combine are taking the bridge - {CAP_TIME} s"),
    io("OnFalse", "txt_status", "Display", "", 0.02),
    io("OnFalse", "obj_glow", "Color", SIDES["cmb"]["color"]),
])
E += ent("logic_branch", (32, -96, 160), {"targetname": "br_reb_b", "InitialValue": "0"}, io=[
    io("OnTrue", "timer_cap_reb", "Enable"),
    io("OnTrue", "txt_status", "SetText", f"Rebels are taking the bridge - {CAP_TIME} s"),
    io("OnTrue", "txt_status", "Display", "", 0.02),
    io("OnTrue", "obj_glow", "Color", SIDES["reb"]["color"]),
    io("OnFalse", "obj_glow", "Color", "255 255 255"),
])
for s, sd in SIDES.items():
    E += ent("logic_timer", (sd["sign"] * 48, -128, 160), {
        "targetname": f"timer_cap_{s}", "RefireTime": str(CAP_TIME), "StartDisabled": "1",
        "UseRandomTime": "0",
    }, io=[io("OnTimer", f"relay_win_{s}", "Trigger")])
    E += ent("logic_relay", (sd["sign"] * 48, -160, 160), {
        "targetname": f"relay_win_{s}", "spawnflags": "0", "StartDisabled": "0"}, io=[
        io("OnTrigger", "relay_eval", "Disable"),
        io("OnTrigger", "timer_cap_cmb", "Disable"),
        io("OnTrigger", "timer_cap_reb", "Disable"),
        io("OnTrigger", "trig_cap_cmb", "Disable", "", 0.05),
        io("OnTrigger", "trig_cap_reb", "Disable", "", 0.05),
        io("OnTrigger", "timer_auto_cmb", "Disable"),
        io("OnTrigger", "timer_auto_reb", "Disable"),
        io("OnTrigger", f"cnt_{s}_wins", "Add", "1"),
        io("OnTrigger", "obj_glow", "Color", sd["color"], 0.1),
        io("OnTrigger", "txt_status", "SetText", f"{sd['name']} HOLD THE BRIDGE - ROUND OVER/n(red button = new round)", 0.1),
        io("OnTrigger", "txt_status", "Display", "", 0.12),
        io("OnTrigger", "snd_win", "PlaySound"),
    ])
E += ent("ambient_generic", (0, -2600, FLOOR + 96), {
    "targetname": "snd_win", "message": "ambient/alarms/warningbell1.wav",
    "health": "10", "radius": "1250", "pitch": "100", "pitchstart": "100", "spawnflags": "49",
})

# New round: clear the field, reset the objective
E += ent("logic_relay", (0, -2700, FLOOR + 96), {"targetname": "relay_new_round", "spawnflags": "0"}, io=[
    io("OnTrigger", "cmb_*", "Kill"),
    io("OnTrigger", "reb_*", "Kill"),
    io("OnTrigger", "timer_cap_cmb", "Disable"),
    io("OnTrigger", "timer_cap_reb", "Disable"),
    io("OnTrigger", "br_cmb", "SetValue", "0", 0.2),
    io("OnTrigger", "br_reb_a", "SetValue", "0", 0.2),
    io("OnTrigger", "br_reb_b", "SetValue", "0", 0.2),
    io("OnTrigger", "trig_cap_cmb", "Enable", "", 0.5),
    io("OnTrigger", "trig_cap_reb", "Enable", "", 0.5),
    io("OnTrigger", "relay_eval", "Enable", "", 0.4),
    io("OnTrigger", "obj_glow", "Color", "255 255 255", 0.5),
    io("OnTrigger", "txt_status", "SetText", "NEW ROUND - the bridge is open", 0.5),
    io("OnTrigger", "txt_status", "Display", "", 0.52),
])

# --- Auto mode: a timer per side sends a random squad ----------------------------------
for s, sd in SIDES.items():
    E += ent("logic_timer", (sd["sign"] * 200, -2700, FLOOR + 96), {
        "targetname": f"timer_auto_{s}", "UseRandomTime": "1",
        "LowerRandomBound": "12", "UpperRandomBound": "25", "RefireTime": "15",
        "StartDisabled": "1",
    }, io=[io("OnTimer", f"case_auto_{s}", "PickRandom")])
    case_kv = {"targetname": f"case_auto_{s}"}
    case_io = []
    n = 0
    for lane in LANES:
        for lo in LOADOUTS:
            n += 1
            case_kv[f"Case{n:02d}"] = str(n)
            case_io.append(io(f"OnCase{n:02d}", f"mk_{s}_{lane}_{lo}", "SpawnMultiple", str(SQUAD)))
    E += ent("logic_case", (sd["sign"] * 232, -2700, FLOOR + 96), case_kv, io=case_io)


# --- The desk: buttons ------------------------------------------------------------------
def button(name, x, y, color, outputs):
    """A small glowing button on the desk top, pressed with USE."""
    hw = 10
    return ent("func_button", (x, y, DESK_TOP + 2), {
        "targetname": name, "spawnflags": "1025",   # don't move + use activates
        "speed": "5", "wait": "0.6", "lip": "0", "sounds": "0",
        "rendermode": "0", "renderamt": "255", "rendercolor": color,
        "renderfx": "0", "health": "0", "locked_sound": "0", "unlocked_sound": "0",
        "movedir": "0 0 0", "disablereceiveshadows": "0",
    }, io=outputs + [io("OnPressed", "snd_click", "PlaySound")],
        solids=box((x - hw, y - hw, DESK_TOP), (x + hw, y + hw, DESK_TOP + 4), BUTTON))


E += ent("ambient_generic", (0, -2380, DESK_TOP + 16), {
    "targetname": "snd_click", "message": "buttons/button14.wav",
    "health": "8", "radius": "600", "pitch": "100", "pitchstart": "100", "spawnflags": "49",
})

BACK_Y, FRONT_Y = -2362, -2388
GREEN, RED, WHITE = "60 255 90", "255 40 40", "235 235 235"
for s, sd in SIDES.items():
    sg = sd["sign"]
    # back row: lanes x loadouts
    for gi, lane in enumerate(LANES):
        gx = (-368 + 128 * gi) if s == "cmb" else (112 + 128 * gi)
        for bi, (lo, ld) in enumerate(LOADOUTS.items()):
            bx = gx + (bi - 1) * 32
            E += button(f"btn_{s}_{lane}_{lo}", bx, BACK_Y, ld["color"],
                        [io("OnPressed", f"mk_{s}_{lane}_{lo}", "SpawnMultiple", str(SQUAD))]
                        + say("txt_feedback", f"{sd['name']}: {ld['label']} squad sent to the {LANES[lane]}"))
    # front row: auto on/off, advance/hold
    xs = (-392, -344, -168, -120) if s == "cmb" else (120, 168, 344, 392)
    E += button(f"btn_{s}_auto_on", xs[0], FRONT_Y, GREEN,
                [io("OnPressed", f"timer_auto_{s}", "Enable"),
                 io("OnPressed", f"case_auto_{s}", "PickRandom")]
                + say("txt_feedback", f"{sd['name']}: AUTO on - squads every 12-25 s"))
    E += button(f"btn_{s}_auto_off", xs[1], FRONT_Y, RED,
                [io("OnPressed", f"timer_auto_{s}", "Disable")]
                + say("txt_feedback", f"{sd['name']}: AUTO off"))
    E += button(f"btn_{s}_advance", xs[2], FRONT_Y, GREEN,
                [io("OnPressed", f"goal_{s}_*", "Activate")]
                + say("txt_feedback", f"{sd['name']}: ADVANCE - squads push down their lanes to the bridge"))
    E += button(f"btn_{s}_hold", xs[3], FRONT_Y, RED,
                [io("OnPressed", f"goal_{s}_*", "Deactivate")]
                + say("txt_feedback", f"{sd['name']}: HOLD - no orders. Squads do what the AI wants"))

# centre controls
E += button("btn_new_round", 0, BACK_Y, RED,
            [io("OnPressed", "relay_new_round", "Trigger")]
            + say("txt_feedback", "Field cleared - new round"))
E += button("btn_reset_score", -18, FRONT_Y, WHITE,
            [io("OnPressed", "cnt_cmb_losses", "SetValue", "0"),
             io("OnPressed", "cnt_reb_losses", "SetValue", "0"),
             io("OnPressed", "cnt_cmb_wins", "SetValue", "0"),
             io("OnPressed", "cnt_reb_wins", "SetValue", "0")]
            + say("txt_feedback", "Score reset"))
E += button("btn_help", 18, FRONT_Y, GREEN, [io("OnPressed", "txt_help", "Display")])

# Map start: show the score line and the help
E += ent("logic_auto", (0, -2700, FLOOR + 128), {"spawnflags": "1"}, io=[
    io("OnMapSpawn", "fmt_score", "GetFormattedValue", "", 1),
    io("OnMapSpawn", "txt_help", "Display", "", 1.5),
])

# --- Node graph --------------------------------------------------------------------------
def blocked(x, y):
    for (x1, y1, x2, y2, h) in COVER:
        if x1 - 40 <= x <= x2 + 40 and y1 - 40 <= y <= y2 + 40:
            return True
    if abs(x) <= 80 and abs(y) <= 48:          # lamppost on the bridge
        return True
    if abs(y) < RIVER + 24:                    # river: only bridge and fords
        on_bridge = abs(x) <= BRIDGE_W - 40
        on_ford = FORD_X[0] + 32 <= abs(x) <= FORD_X[1] - 32
        return not (on_bridge or on_ford)
    if abs(y) <= 256 + 24 and BRIDGE_W - 40 < abs(x) <= BRIDGE_W + 40:   # bridge railings
        return True
    return False


for s in SIDES:
    for lane, path in LANE_PATH.items():
        for i, p in enumerate(path):
            px, py = side_pt(s, p)
            offs = AP_OFFSETS + [(-120, 0), (120, 0), (0, -96), (0, 96)] if i == 0 else AP_OFFSETS
            for ox, oy in offs:
                assert not blocked(px + ox, py + oy), (s, lane, i, px + ox, py + oy)
for ox, oy in OBJ_SPOTS:
    assert not blocked(ox, oy), (ox, oy)

nodes = []
STEP = 160
x = -XF + 96
while x <= XF - 96:
    y = YS + 640   # keep clear of the tower
    while y <= YN - 96:
        if not blocked(x, y):
            nodes.append((x, y))
        y += STEP
    x += STEP
# extra nodes along the bridge and the fords, so the crossings are well linked
for yy in range(-288, 289, 96):
    for xx in (-144, -48, 48, 144):
        if not blocked(xx, yy):
            nodes.append((xx, yy))
    for fx in (-1280, 1280):
        for off in (-64, 64):
            if not blocked(fx + off, yy):
                nodes.append((fx + off, yy))
nodes = sorted(set(nodes))
for i, (nx, ny) in enumerate(nodes, 1):
    E += ent("info_node", (nx, ny, ground_z(nx, ny) + 24), {"nodeid": str(i)})

# --- Light and atmosphere -------------------------------------------------------------
E += ent("light_environment", (0, -2000, 900), {
    "angles": "0 225 0", "pitch": "-50",
    "_light": "255 228 190 550", "_lightHDR": "-1 -1 -1 1", "_lightscaleHDR": "1",
    "_ambient": "160 170 195 120", "_ambientHDR": "-1 -1 -1 1", "_AmbientScaleHDR": "1",
    "SunSpreadAngle": "3",
})
E += ent("env_fog_controller", (64, -2560, FLOOR + 128), {
    "targetname": "fog", "fogenable": "1", "fogblend": "0",
    "fogcolor": "214 196 164", "fogcolor2": "214 196 164", "fogdir": "1 0 0",
    "fogstart": "2500", "fogend": "9000", "fogmaxdensity": "0.45", "farz": "-1",
    "foglerptime": "0", "spawnflags": "1",
})
for lx in (-240, 240):
    E += ent("light", (lx, -2600, CEIL - 24), {
        "_light": "200 220 255 120", "_lightHDR": "-1 -1 -1 1", "_lightscaleHDR": "1",
        "_quadratic_attn": "1", "_linear_attn": "0", "_constant_attn": "0", "style": "0",
    })
E += ent("light", (0, -2380, DESK_TOP + 48), {
    "_light": "255 240 220 60", "_lightHDR": "-1 -1 -1 1", "_lightscaleHDR": "1",
    "_quadratic_attn": "1", "_linear_attn": "0", "_constant_attn": "0", "style": "0",
})
E += ent("env_cubemap", (0, -2560, FLOOR + 64), {"cubemapsize": "0"})
E += ent("env_cubemap", (0, -600, 96), {"cubemapsize": "0"})
E += ent("env_cubemap", (0, 600, 96), {"cubemapsize": "0"})
E += ent("env_cubemap", (-1280, 0, 48), {"cubemapsize": "0"})
E += ent("env_cubemap", (1280, 0, 48), {"cubemapsize": "0"})
E += ent("ambient_generic", (0, -2560, FLOOR + 96), {
    "message": "ambient/levels/streetwar/marching_distant1.wav",
    "health": "3", "radius": "1250", "pitch": "100", "pitchstart": "100", "spawnflags": "1",
})


# --- Props (static) -------------------------------------------------------------------
def prop(model, pos, yaw):
    return ent("prop_static", pos, {
        "model": model, "angles": f"0 {yaw} 0", "solid": "6", "skin": "0",
        "fademindist": "-1", "fadescale": "1", "disableshadows": "0"})


# Combine barricades near their spawn, junk crates near the Rebel spawn
for (bx, by) in ((-1500, -1800), (-760, -1700), (760, -1700), (1500, -1800)):
    E += prop("models/props_combine/combine_barricade_short01a.mdl", (bx, by, 0), 90)
for (bx, by) in ((-1500, 1800), (-760, 1700), (760, 1700), (1500, 1800)):
    E += prop("models/props_junk/wood_crate002a.mdl", (bx, by, 0), 15)
for (bx, by) in ((-500, -1400), (520, -1460)):
    E += prop("models/props_c17/concrete_barrier001a.mdl", (bx, by, 0), 0)
    E += prop("models/props_c17/concrete_barrier001a.mdl", (bx, -by, 0), 180)
# booth furniture
E += prop("models/props_wasteland/controlroom_chair001a.mdl", (-200, -2470, FLOOR), 90)
E += prop("models/props_wasteland/controlroom_chair001a.mdl", (200, -2470, FLOOR), 90)
E += prop("models/props_lab/servers.mdl", (-440, -2760, FLOOR), 0)
E += prop("models/props_wasteland/controlroom_filecabinet001a.mdl", (440, -2770, FLOOR), 180)
E += prop("models/props_combine/combine_intmonitor001.mdl", (0, -2806, FLOOR + 72), 90)

cameras = 'cameras\n{\n\t"activecamera" "-1"\n}\ncordon\n{\n\t"mins" "(-4096 -4096 -1024)"\n\t"maxs" "(4096 4096 2048)"\n\t"active" "0"\n}\n'
open(out, "w", newline="\r\n").write(world + E + cameras)
print("wrote", out, "-", len(nodes), "nodes")
