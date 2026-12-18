"""Give a real texture to every nodraw face the player can actually see.

The map scripts build walls from boxes and leave the faces they don't name as
tools/toolsnodraw. That is right for faces buried in other walls, but wrong for
the sides of door and window openings (they showed as bright smears), and for
faces that lie flush with another wall's face (the engine may pick the nodraw one
and the wall turns see-through).

How it works: the map is cut into 8-unit cubes. Starting from every point entity
(player start, NPCs, lights, spots...), it floods through all cubes not inside a
world brush. Doors don't block the flood. Every nodraw face with flooded cubes in
front of it gets a texture: the texture of a flush face of another brush if there
is one, otherwise the brush's own most common texture.

Usage:  python fix_hidden_faces.py map.vmf     (rewrites the file in place)
The map scripts call fix(path) on their output, so normally you don't run it.
"""
import re
import sys
from collections import Counter, deque

NODRAW = "tools/toolsnodraw"
CELL = 8
FALLBACK = "metal/metalwall076a"

SOLID_RE = re.compile(r'(\tsolid\n\t\{\n.*?\n\t\}\n)', re.S)
SIDE_RE = re.compile(
    r'(\t\tside\n\t\t\{\n\t\t\t"id" "\d+"\n\t\t\t"plane" "([^"]+)"\n\t\t\t"material" ")([^"]+)(")')
PT_RE = re.compile(r'\(([-\d.e]+) ([-\d.e]+) ([-\d.e]+)\)')


def parse_box(solid_text):
    pts = [tuple(float(v) for v in p) for p in PT_RE.findall(solid_text)]
    xs, ys, zs = zip(*pts)
    return (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))


def face_info(plane, box):
    """Which side of the box this plane is: (axis, sign) e.g. (0, +1) = east."""
    p = [tuple(float(v) for v in t) for t in PT_RE.findall(plane)]
    a, b, c = p
    u = [b[i] - a[i] for i in range(3)]
    v = [c[i] - a[i] for i in range(3)]
    n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
    axis = max(range(3), key=lambda i: abs(n[i]))
    coord = a[axis]
    sign = +1 if abs(coord - box[axis + 3]) < abs(coord - box[axis]) else -1
    return axis, sign


def fix(path, verbose=True):
    text = open(path, newline="").read()
    nl = "\r\n" if "\r\n" in text else "\n"
    text = text.replace("\r\n", "\n")

    # world block = from 'world' up to the first 'entity'
    w0 = text.index("\nworld\n")
    e0 = text.find("\nentity\n", w0)
    world = text[w0:e0]

    # func_detail entities count as solid too
    details = [(m.start(), m.end()) for m in re.finditer(r'entity\n\{\n\t"id" "\d+"\n\t"classname" "func_detail"\n.*?\n\}\n', text[e0:], re.S)]

    solids = []   # (box, text, absolute start)
    for m in SOLID_RE.finditer(world):
        solids.append((parse_box(m.group(1)), m.group(1), w0 + m.start(1)))
    for ds, de in details:
        block = text[e0 + ds:e0 + de]
        for m in SOLID_RE.finditer(block):
            solids.append((parse_box(m.group(1)), m.group(1), e0 + ds + m.start(1)))

    # Seeds: every point entity origin
    seeds = [tuple(float(x) for x in o.split())
             for o in re.findall(r'"origin" "([-\d.e]+ [-\d.e]+ [-\d.e]+)"', text[e0:])]

    mins = [min(b[0][i] for b in solids) - CELL for i in range(3)]
    maxs = [max(b[0][i + 3] for b in solids) + CELL for i in range(3)]
    dims = [int((maxs[i] - mins[i]) // CELL) + 1 for i in range(3)]

    def cell_of(p):
        return tuple(int((p[i] - mins[i]) // CELL) for i in range(3))

    def center(c):
        return tuple(mins[i] + (c[i] + 0.5) * CELL for i in range(3))

    solid = bytearray(dims[0] * dims[1] * dims[2])

    def idx(c):
        return (c[0] * dims[1] + c[1]) * dims[2] + c[2]

    for box, _, _ in solids:
        lo = [max(0, int((box[i] - mins[i]) // CELL)) for i in range(3)]
        hi = [min(dims[i] - 1, int((box[i + 3] - mins[i]) // CELL)) for i in range(3)]
        for x in range(lo[0], hi[0] + 1):
            cx = mins[0] + (x + 0.5) * CELL
            if not (box[0] < cx < box[3]):
                continue
            for y in range(lo[1], hi[1] + 1):
                cy = mins[1] + (y + 0.5) * CELL
                if not (box[1] < cy < box[4]):
                    continue
                for z in range(lo[2], hi[2] + 1):
                    cz = mins[2] + (z + 0.5) * CELL
                    if box[2] < cz < box[5]:
                        solid[idx((x, y, z))] = 1

    air = bytearray(len(solid))
    q = deque()
    for s in seeds:
        c = cell_of(s)
        if all(0 <= c[i] < dims[i] for i in range(3)) and not solid[idx(c)] and not air[idx(c)]:
            air[idx(c)] = 1
            q.append(c)
    while q:
        c = q.popleft()
        for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            n = (c[0] + d[0], c[1] + d[1], c[2] + d[2])
            if not all(0 <= n[i] < dims[i] for i in range(3)):
                continue   # reached the edge of the box: the map leaks, stop there
            k = idx(n)
            if solid[k] or air[k]:
                continue
            air[k] = 1
            q.append(n)

    # Visible textured faces, for copying onto flush nodraw faces
    textured = []   # (axis, sign, coord, rect, material)
    parsed = []
    for box, stext, start in solids:
        sides = []
        for m in SIDE_RE.finditer(stext):
            axis, sign = face_info(m.group(2), box)
            sides.append((m, axis, sign))
            if m.group(3) != NODRAW and not m.group(3).startswith("tools/"):
                coord = box[axis + 3] if sign > 0 else box[axis]
                o = [i for i in range(3) if i != axis]
                rect = (box[o[0]], box[o[1]], box[o[0] + 3], box[o[1] + 3])
                textured.append((axis, sign, coord, rect, m.group(3)))
        parsed.append((box, stext, start, sides))

    def visible(box, axis, sign):
        coord = box[axis + 3] if sign > 0 else box[axis]
        o = [i for i in range(3) if i != axis]
        out = coord + sign * CELL * 0.5
        a0, a1 = box[o[0]], box[o[0] + 3]
        b0, b1 = box[o[1]], box[o[1] + 3]
        a = a0 + CELL / 2
        while a < a1:
            b = b0 + CELL / 2
            while b < b1:
                p = [0, 0, 0]
                p[axis], p[o[0]], p[o[1]] = out, a, b
                c = cell_of(p)
                if all(0 <= c[i] < dims[i] for i in range(3)) and air[idx(c)]:
                    return (a, b)
                b += CELL
            a += CELL
        return None

    edits = []   # (absolute pos of material, length, new material)
    for box, stext, start, sides in parsed:
        own = Counter(m.group(3) for m, _, _ in sides if not m.group(3).startswith("tools/"))
        for m, axis, sign in sides:
            if m.group(3) != NODRAW:
                continue
            hit = visible(box, axis, sign)
            if not hit:
                continue
            coord = box[axis + 3] if sign > 0 else box[axis]
            mat = None
            for t_axis, t_sign, t_coord, rect, t_mat in textured:
                if t_axis == axis and t_sign == sign and abs(t_coord - coord) < 0.01 \
                        and rect[0] <= hit[0] <= rect[2] and rect[1] <= hit[1] <= rect[3]:
                    mat = t_mat
                    break
            if not mat:
                mat = own.most_common(1)[0][0] if own else FALLBACK
            edits.append((start + m.start(3), len(m.group(3)), mat, box, axis, sign))

    for pos, length, mat, box, axis, sign in sorted(edits, reverse=True):
        text = text[:pos] + mat + text[pos + length:]
    if verbose:
        names = {(0, 1): "east", (0, -1): "west", (1, 1): "north", (1, -1): "south", (2, 1): "top", (2, -1): "bottom"}
        for _, _, mat, box, axis, sign in sorted(edits):
            print("  textured %s face of brush %s with %s" % (names[(axis, sign)], tuple(int(v) for v in box), mat))
        print("fix_hidden_faces: %d faces textured" % len(edits))
    open(path, "w", newline="").write(text.replace("\n", nl))
    return len(edits)


if __name__ == "__main__":
    for p in sys.argv[1:]:
        fix(p)
