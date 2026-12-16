"""Generate mapsrc/hanoch_scanner_test.vmf: a closed room, 3 citizens with IDs 1-3."""
import sys
out = sys.argv[1]
_id = [0]
def nid():
    _id[0] += 1
    return _id[0]

def side(p, mat, u, v):
    pts = " ".join("(%d %d %d)" % t for t in p)
    return f'''\t\tside
\t\t{{
\t\t\t"id" "{nid()}"
\t\t\t"plane" "{pts}"
\t\t\t"material" "{mat}"
\t\t\t"uaxis" "{u} 0.25"
\t\t\t"vaxis" "{v} 0.25"
\t\t\t"rotation" "0"
\t\t\t"lightmapscale" "16"
\t\t\t"smoothing_groups" "0"
\t\t}}
'''

def box(a, b, mat):
    x1, y1, z1 = a; x2, y2, z2 = b
    UZ, VZ = "[1 0 0 0]", "[0 -1 0 0]"
    UX, VX = "[0 1 0 0]", "[0 0 -1 0]"
    UY, VY = "[1 0 0 0]", "[0 0 -1 0]"
    s = f'\tsolid\n\t{{\n\t\t"id" "{nid()}"\n'
    s += side([(x1,y2,z2),(x2,y2,z2),(x2,y1,z2)], mat, UZ, VZ)
    s += side([(x1,y1,z1),(x2,y1,z1),(x2,y2,z1)], mat, UZ, VZ)
    s += side([(x1,y2,z2),(x1,y1,z2),(x1,y1,z1)], mat, UX, VX)
    s += side([(x2,y2,z1),(x2,y1,z1),(x2,y1,z2)], mat, UX, VX)
    s += side([(x2,y2,z2),(x1,y2,z2),(x1,y2,z1)], mat, UY, VY)
    s += side([(x2,y1,z1),(x1,y1,z1),(x1,y1,z2)], mat, UY, VY)
    s += '\t}\n'
    return s

def ent(cls, origin, kv):
    s = f'entity\n{{\n\t"id" "{nid()}"\n\t"classname" "{cls}"\n'
    for k, v in kv.items():
        s += f'\t"{k}" "{v}"\n'
    s += '\t"origin" "%d %d %d"\n}\n' % origin
    return s

R, H, T = 256, 192, 16   # half-width, height, wall thickness
FLOOR = "dev/dev_measuregeneric01b"
WALL = "dev/dev_measurewall01a"
CEIL = "dev/dev_measuregeneric01"

world = '''versioninfo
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
'''
world += f'world\n{{\n\t"id" "{nid()}"\n\t"mapversion" "1"\n\t"classname" "worldspawn"\n\t"skyname" "sky_day01_01"\n\t"maxpropscreenwidth" "-1"\n\t"detailvbsp" "detail.vbsp"\n\t"detailmaterial" "detail/detailsprites"\n'
world += box((-R-T, -R-T, -T), (R+T, R+T, 0), FLOOR)       # floor
world += box((-R-T, -R-T, H), (R+T, R+T, H+T), CEIL)       # ceiling
world += box((-R-T, -R-T, 0), (-R, R+T, H), WALL)          # west
world += box((R, -R-T, 0), (R+T, R+T, H), WALL)            # east
world += box((-R, -R-T, 0), (R, -R, H), WALL)              # south
world += box((-R, R, 0), (R, R+T, H), WALL)                # north
world += '}\n'

ents = ent("info_player_start", (0, -192, 0), {"angles": "0 90 0", "spawnflags": "1"})
# Singleplayer ignores game_player_equip on spawn, so place the items where Frank spawns:
# he picks them up instantly. The suit is needed for weapon switching and the HUD.
ents += ent("item_suit", (0, -192, 8), {"spawnflags": "1"})
ents += ent("weapon_scanner", (0, -192, 16), {"spawnflags": "0"})
ents += ent("light", (0, 0, 176), {"_light": "255 244 228 350", "_lightHDR": "-1 -1 -1 1", "_quadratic_attn": "0", "_linear_attn": "1", "_constant_attn": "0", "style": "0"})
ents += ent("light", (0, -160, 128), {"_light": "255 244 228 120", "_lightHDR": "-1 -1 -1 1", "_quadratic_attn": "0", "_linear_attn": "1", "_constant_attn": "0", "style": "0"})
for i, x in enumerate((-128, 0, 128), start=1):
    ents += ent("npc_citizen", (x, 96, 0), {
        "targetname": f"citizen_{i}",
        "angles": "0 270 0",
        "citizentype": "1",          # Downtrodden
        "ResponseContext": f"citizenid:{i}",
        "spawnflags": "1048576",   # Not commandable: never joins the player squad / follows
        "additionalequipment": "0",
    })

cameras = 'cameras\n{\n\t"activecamera" "-1"\n}\ncordon\n{\n\t"mins" "(-1024 -1024 -1024)"\n\t"maxs" "(1024 1024 1024)"\n\t"active" "0"\n}\n'
open(out, "w", newline="\r\n").write(world + ents + cameras)
print("wrote", out)
