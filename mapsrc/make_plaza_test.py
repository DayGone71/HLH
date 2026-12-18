"""Generate mapsrc/hanoch_plaza_test.vmf - lab experiment 1: the permit shield.

A small desert-city plaza (sandstone, stock HL2 content only) closed in by four
buildings. The north building is a Combine registry office whose doorway is an
energy shield. Frank has the scanner and the permit stamp.

  Citizen #1  no permit. Scan him: he walks to the shield and is turned away.
              Stamp him while he waits: he goes in.
  Citizen #2  has a permit from the start. Scan her: she walks straight in.
  Citizen #3  bystander on the west sidewalk, for trying the tools freely.
  Unit #4     Civil Protection officer by the door. Friendly.

Run:  python make_plaza_test.py hanoch_plaza_test.vmf
"""
import sys

out = sys.argv[1] if len(sys.argv) > 1 else "hanoch_plaza_test.vmf"
_id = [0]


def nid():
    _id[0] += 1
    return _id[0]


# --- Materials (all checked against the installed HL2 VPKs) -----------------
NODRAW = "tools/toolsnodraw"
SKY = "tools/toolsskybox"
PLAZA = "concrete/concretefloor028c"     # big square slabs
SIDEWALK = "concrete/concretefloor023a"  # light paving tiles
CURB = "concrete/concretewall034a"
PLINTH = "stone/stonewall050c"           # sandstone, ledge near the bottom
FACADE = "stone/stonewall050a"           # sandstone blocks
CORNICE = "stone/stonewall050b"          # sandstone, cornice at the top
FACADE_COMBINE = "stone/stonewall050i"   # sandstone with dark Combine metal strips
FRAME = "metal/metalwall076a"            # dark Combine metal
LOBBY_FLOOR = "tile/tilefloor011a"
LOBBY_WALL = "tile/tilewall006a"
LOBBY_CEIL = "concrete/concreteceiling001a"
GRAVEL = "nature/gravelfloor004a_c17"
SHIELD = "effects/com_shield003a"
TEX = 512  # texture size in pixels for vertical alignment; 0.25 scale -> 128 units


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
    """Axis-aligned brush. faces: top, bottom, west, east, north, south -> material.
    Wall textures are shifted so the texture's top edge sits on the brush's top edge
    (that is what lines the sandstone cornice up with the roof line)."""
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


def facade(a, b, face, body=FACADE, back=None):
    """A building wall split in three bands: plinth (0-128), body, cornice (top 128).
    face = the side that looks onto the plaza. back = material for the opposite side."""
    x1, y1, z1 = a
    x2, y2, z2 = b
    opp = {"north": "south", "south": "north", "east": "west", "west": "east"}[face]
    s = ""
    bands = [(z1, min(z1 + 128, z2), PLINTH)]
    if z2 - z1 > 256:
        bands.append((z1 + 128, z2 - 128, body))
        bands.append((z2 - 128, z2, CORNICE))
    elif z2 - z1 > 128:
        bands.append((z1 + 128, z2, body))
    for lo, hi, mat in bands:
        if lo < 0:
            continue
        kw = {face: mat}
        if back:
            kw[opp] = back
        s += box((x1, y1, lo), (x2, y2, hi), **kw)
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


# --- World brushes -----------------------------------------------------------
W = 768      # half size of the playable square
SH = 656     # skybox ceiling height
w = ""
# Sealing shell: skybox on every side and above, nodraw below.
w += box((-W - 16, -W - 16, SH - 16), (W + 16, W + 16, SH), SKY)
w += box((-W - 16, -W - 16, -32), (W + 16, W + 16, -16), NODRAW)
w += box((-W - 16, -W - 16, -16), (-W, W + 16, SH - 16), SKY)
w += box((W, -W - 16, -16), (W + 16, W + 16, SH - 16), SKY)
w += box((-W, -W - 16, -16), (W, -W, SH - 16), SKY)
w += box((-W, W, -16), (W, W + 16, SH - 16), SKY)

# Ground
w += box((-W, -W, -16), (W, 512, 0), top=PLAZA)
w += box((-256, 512, -16), (256, 736, 0), top=LOBBY_FLOOR)
w += box((-W, 512, -16), (-256, W, 0))
w += box((256, 512, -16), (W, W, 0))
w += box((-256, 736, -16), (256, W, 0))

# Sidewalks (8 units high, a normal step)
w += box((-576, -640, 0), (576, -512, 8), top=SIDEWALK, north=CURB)
w += box((-576, -512, 0), (-448, 512, 8), top=SIDEWALK, east=CURB)
w += box((448, -512, 0), (576, 512, 8), top=SIDEWALK, west=CURB)

# Gravel planters
for px in (-288, 288):
    w += box((px - 64, 0, 0), (px + 64, 128, 24), top=GRAVEL, north=CURB, south=CURB, east=CURB, west=CURB)

# Perimeter buildings
w += facade((-W, -W, 0), (W, -640, 384), "north")                    # south block
w += facade((-W, -640, 0), (-576, 512, 448), "east")                 # west block
w += facade((576, -640, 0), (W, 512, 512), "west")                   # east block

# North block: Registry office. Facade slab with a doorway, lobby behind it.
DOOR = 72   # half width of the opening (frame included)
w += facade((-W, 512, 0), (-DOOR, 528, 512), "south", FACADE_COMBINE, back=LOBBY_WALL)
w += facade((DOOR, 512, 0), (W, 528, 512), "south", FACADE_COMBINE, back=LOBBY_WALL)
w += box((-DOOR, 512, 128), (DOOR, 528, 384), south=FACADE_COMBINE, north=LOBBY_WALL)
w += box((-DOOR, 512, 384), (DOOR, 528, 512), south=CORNICE)
# Lobby shell (x -256..256, y 528..736, z 0..176)
w += box((-W, 528, 0), (-256, W, 512), east=LOBBY_WALL)
w += box((256, 528, 0), (W, W, 512), west=LOBBY_WALL)
w += box((-256, 736, 0), (256, W, 512), south=LOBBY_WALL)
w += box((-256, 528, 176), (256, 736, 512), bottom=LOBBY_CEIL)
# Combine door frame, sticking out 12 units in front of the facade
w += box((-72, 500, 0), (-56, 532, 128), FRAME)
w += box((56, 500, 0), (72, 532, 128), FRAME)
w += box((-72, 500, 112), (72, 532, 128), FRAME)
# Header slab above the frame between 128 and the facade body is covered by the facade brush.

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

# --- Entities ----------------------------------------------------------------
E = ""

# Frank
E += ent("info_player_start", (0, -576, 8), {"angles": "0 90 0", "spawnflags": "1"})
E += ent("item_suit", (0, -576, 16), {"spawnflags": "1"})
E += ent("weapon_scanner", (0, -576, 24), {"spawnflags": "0"})
E += ent("weapon_stamp", (0, -576, 32), {"spawnflags": "0"})

# The shield: a func_brush the player can never pass. NPCs whose class matches
# "excludednpc" ignore it physically; WHO may route through it is decided by the
# node links further down.
E += ent("func_brush", (0, 516, 56), {
    "targetname": "lobby_shield",
    "Solidity": "0",
    "excludednpc": "npc_citizen",
    "invert_exclusion": "0",
    "solidbsp": "0",
    "StartDisabled": "0",
    "rendermode": "0",
    "renderamt": "255",
    "rendercolor": "255 255 255",
    "disableshadows": "1",
    "disablereceiveshadows": "1",
    "vrad_brush_cast_shadows": "0",
}, solids=box((-56, 514, 0), (56, 518, 112), NODRAW, north=SHIELD, south=SHIELD))

# One filter is the single source of truth for "has a permit".
E += ent("filter_activator_context", (-96, 448, 160), {
    "targetname": "filter_has_permit",
    "ResponseContext": "permit:1",
    "any": "0",
    "Negated": "0",
}, io=[
    ("OnPass", "!activator", "FireUser4", "", "0", "-1"),
    ("OnPass", "snd_gate_pass", "PlaySound", "", "0", "-1"),
    ("OnFail", "snd_gate_deny", "PlaySound", "", "0", "-1"),
])

# Node links through the doorway only work for NPCs that pass filter_has_permit.
# The controller finds every link crossing its box and replaces it with a copy
# of the template link below.
E += ent("info_node_link_filtered", (0, 448, 200), {
    "targetname": "permit_link_template",
    "damagefilter": "filter_has_permit",
    "Usage": "0",
    "initialstate": "1",
    "startnode": "0",
    "endnode": "0",
    "linktype": "1",
    "AllowUse": "",
    "InvertAllow": "0",
    "spawnflags": "0",
})
E += ent("point_template", (32, 448, 200), {
    "targetname": "tpl_permit_link",
    "Template01": "permit_link_template",
    "spawnflags": "0",
})
E += ent("info_template_link_controller", (0, 516, 0), {
    "targetname": "permit_link_ctrl",
    "ReferenceTemplate": "tpl_permit_link",
    "initialstate": "1",
    "AllowUse": "",
    "InvertAllow": "0",
    "useairlinkradius": "0",
    "mins": "-64 -24 -16",
    "maxs": "64 24 128",
})

# Gate sounds
E += ent("ambient_generic", (0, 500, 96), {
    "targetname": "snd_gate_pass", "message": "buttons/combine_button5.wav",
    "health": "10", "radius": "1250", "pitch": "100", "pitchstart": "100", "spawnflags": "48",
})
E += ent("ambient_generic", (0, 500, 96), {
    "targetname": "snd_gate_deny", "message": "buttons/combine_button_locked.wav",
    "health": "10", "radius": "1250", "pitch": "100", "pitchstart": "100", "spawnflags": "48",
})
E += ent("ambient_generic", (0, 516, 56), {
    "targetname": "snd_shield_hum", "message": "ambient/machines/combine_shield_loop3.wav",
    "health": "6", "radius": "640", "pitch": "100", "pitchstart": "100", "spawnflags": "0",
})

# Citizens. Every NPC has a citizen ID (ResponseContext "citizenid:N").
CIT = {
    1: dict(pos=(-160, -256, 0), yaw=270, ctx="citizenid:1", model="models/humans/group01/male_07.mdl",
            queue=(-32, 456, 0), lobby=(-96, 600, 0)),
    2: dict(pos=(160, -256, 0), yaw=270, ctx="citizenid:2,permit:1", model="models/humans/group01/female_02.mdl",
            queue=(32, 456, 0), lobby=(96, 600, 0)),
}
for n, c in CIT.items():
    E += ent("npc_citizen", c["pos"], {
        "targetname": f"citizen_{n}",
        "angles": f"0 {c['yaw']} 0",
        "citizentype": "4",          # Unique: use the model below
        "model": c["model"],
        "ResponseContext": c["ctx"],
        "spawnflags": "1048576",     # Not commandable
        "additionalequipment": "0",
    }, io=[
        ("OnUser1", f"relay_queue_{n}", "Trigger", "", "0", "-1"),     # scanned
        ("OnUser2", f"relay_waiting_{n}", "Trigger", "", "0", "-1"),   # stamped: permit granted
        ("OnUser4", f"ss_enter_{n}", "BeginSequence", "", "0", "-1"),  # cleared at the gate
        ("OnUser4", f"relay_waiting_{n}", "Disable", "", "0", "-1"),
    ])
    # First scan sends them to the gate (once).
    E += ent("logic_relay", (c["queue"][0], c["queue"][1] - 48, 160), {
        "targetname": f"relay_queue_{n}", "spawnflags": "1", "StartDisabled": "0",
    }, io=[("OnTrigger", f"ss_queue_{n}", "BeginSequence", "", "0", "-1")])
    # Walk to the gate.
    E += ent("scripted_sequence", c["queue"], {
        "targetname": f"ss_queue_{n}",
        "angles": "0 90 0",
        "m_iszEntity": f"citizen_{n}",
        "m_iszIdle": "", "m_iszEntry": "", "m_iszPlay": "", "m_iszPostIdle": "",
        "m_fMoveTo": "1",            # Walk
        "m_flRadius": "0", "m_flRepeat": "0", "onplayerdeath": "0",
        "spawnflags": "132",         # 4 Repeatable + 128 Don't teleport at end
    }, io=[
        ("OnEndSequence", "filter_has_permit", "TestEntity", f"citizen_{n}", "0.5", "-1"),
        ("OnEndSequence", f"relay_waiting_{n}", "Enable", "", "0", "-1"),
    ])
    # While waiting at the gate, a fresh permit re-runs the check.
    E += ent("logic_relay", (c["queue"][0], c["queue"][1] - 48, 176), {
        "targetname": f"relay_waiting_{n}", "spawnflags": "2", "StartDisabled": "1",
    }, io=[("OnTrigger", "filter_has_permit", "TestEntity", f"citizen_{n}", "0.6", "-1")])
    # Walk inside.
    E += ent("scripted_sequence", c["lobby"], {
        "targetname": f"ss_enter_{n}",
        "angles": "0 90 0",
        "m_iszEntity": f"citizen_{n}",
        "m_iszIdle": "", "m_iszEntry": "", "m_iszPlay": "", "m_iszPostIdle": "",
        "m_fMoveTo": "1",
        "m_flRadius": "0", "m_flRepeat": "0", "onplayerdeath": "0",
        "spawnflags": "132",
    })

E += ent("npc_citizen", (-488, 128, 8), {
    "targetname": "citizen_3", "angles": "0 0 0", "citizentype": "4",
    "model": "models/humans/group01/male_03.mdl",
    "ResponseContext": "citizenid:3", "spawnflags": "1048576", "additionalequipment": "0",
})
E += ent("npc_metropolice", (136, 440, 0), {
    "targetname": "cp_unit_4", "angles": "0 225 0",
    "ResponseContext": "citizenid:4",
    "additionalequipment": "weapon_stunstick", "manhacks": "0", "spawnflags": "0",
})

# Combine friendly; Civil Protection leaves citizens alone.
E += ent("ai_relationship", (-64, -576, 64), {
    "targetname": "rel_cp_player", "subject": "npc_metropolice", "target": "!player",
    "disposition": "3", "rank": "99", "radius": "0", "Reciprocal": "1", "StartActive": "1",
})
E += ent("ai_relationship", (-64, -576, 80), {
    "targetname": "rel_cp_citizens", "subject": "npc_metropolice", "target": "npc_citizen",
    "disposition": "4", "rank": "99", "radius": "0", "Reciprocal": "1", "StartActive": "1",
})

# --- Node graph ------------------------------------------------------------------
# Keep nodes out of the planters (x1, y1, x2, y2, with a margin)
blocked = [(-352, -64, -224, 192), (224, -64, 352, 192)]
node_id = 1
nodes = []
for x in range(-448, 449, 128):
    for y in range(-512, 385, 128):
        if any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in blocked):
            continue
        z = 8 if (x <= -448 or x >= 448 or y <= -512) else 0
        nodes.append((x, y, z))
nodes += [(0, 448, 0), (-64, 448, 0), (0, 568, 0), (-128, 600, 0), (128, 600, 0),
          (-176, 680, 0), (176, 680, 0)]
for (x, y, z) in nodes:
    E += ent("info_node", (x, y, z + 16), {"nodeid": str(node_id)})
    node_id += 1

# --- Light -------------------------------------------------------------------
E += ent("light_environment", (0, 0, 600), {
    "angles": "0 135 0", "pitch": "-55",
    "_light": "255 226 186 500", "_lightHDR": "-1 -1 -1 1", "_lightscaleHDR": "1",
    "_ambient": "150 160 185 110", "_ambientHDR": "-1 -1 -1 1", "_AmbientScaleHDR": "1",
    "SunSpreadAngle": "3",
})
for lx in (-128, 128):
    E += ent("light", (lx, 640, 160), {
        "_light": "255 236 210 160", "_lightHDR": "-1 -1 -1 1", "_lightscaleHDR": "1",
        "_quadratic_attn": "1", "_linear_attn": "0", "_constant_attn": "0", "style": "0",
    })
E += ent("light_spot", (0, 508, 104), {
    "angles": "-90 0 0", "pitch": "-90",
    "_light": "110 165 255 220", "_lightHDR": "-1 -1 -1 1", "_lightscaleHDR": "1",
    "_inner_cone": "35", "_cone": "65", "_exponent": "1", "_distance": "0",
    "_quadratic_attn": "1", "_linear_attn": "0", "_constant_attn": "0", "style": "0",
})
E += ent("env_cubemap", (0, -128, 64), {"cubemapsize": "0"})
E += ent("env_cubemap", (0, 640, 64), {"cubemapsize": "0"})

# --- Props (prop_static: no physics, baked lighting, cheapest) -------------------
def prop(model, pos, yaw, extra=None):
    kv = {"model": model, "angles": f"0 {yaw} 0", "solid": "6", "skin": "0",
          "fademindist": "-1", "fadescale": "1", "disableshadows": "0"}
    kv.update(extra or {})
    return ent("prop_static", pos, kv)


for (x, y) in ((-480, -320), (-480, 320), (480, -320), (480, 320), (-320, -544), (320, -544)):
    E += prop("models/props_c17/lamppost03a_off.mdl", (x, y, 8), 0 if x < 0 else 180)
E += prop("models/props_c17/bench01a.mdl", (-528, -48, 8), 0)
E += prop("models/props_c17/bench01a.mdl", (-528, 224, 8), 0)
E += prop("models/props_trainstation/trashcan_indoor001a.mdl", (-536, 88, 8), 0)
E += prop("models/props_trainstation/trashcan_indoor001a.mdl", (536, -96, 8), 180)
E += prop("models/props_combine/combine_lock01.mdl", (88, 510, 52), 270)
E += prop("models/props_wasteland/controlroom_desk001a.mdl", (0, 690, 0), 270)
E += prop("models/props_wasteland/controlroom_filecabinet001a.mdl", (224, 716, 0), 270)
E += prop("models/props_trainstation/bench_indoor001a.mdl", (-232, 632, 0), 0)
E += prop("models/props_combine/combine_intmonitor001.mdl", (-160, 728, 72), 270)
E += prop("models/props_trainstation/clock01.mdl", (0, 734, 136), 270)

cameras = 'cameras\n{\n\t"activecamera" "-1"\n}\ncordon\n{\n\t"mins" "(-1024 -1024 -1024)"\n\t"maxs" "(1024 1024 1024)"\n\t"active" "0"\n}\n'
open(out, "w", newline="\r\n").write(world + E + cameras)
print("wrote", out, "-", node_id - 1, "nodes")
