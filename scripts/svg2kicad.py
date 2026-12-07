#!/usr/bin/env python3
"""Convert a solid-silhouette SVG to KiCad gr_poly blocks on a target layer."""
import re, sys, math, uuid

SVG = "/tmp/rtp/outline2.svg"
TARGET_W_MM = 55.0       # overall artwork width on board
CX, CY = 140.0, 135.5    # placement centre on board (mm)
LAYER = "B.SilkS"
MIRROR_X = True          # bottom side -> mirror so it reads right from the back

src = open(SVG).read()
paths = re.findall(r'<path[^>]*\bd="([^"]+)"', src)

TOKEN = re.compile(r'[MLCQZmlcqz]|-?\d*\.?\d+(?:e-?\d+)?')

def parse_path(d):
    """Return list of subpaths; each subpath = list of (x,y) flattened pts."""
    toks = TOKEN.findall(d)
    subs, cur, i, cmd = [], [], 0, None
    px = py = 0.0
    def num():
        nonlocal i; v = float(toks[i]); i += 1; return v
    while i < len(toks):
        t = toks[i]
        if t.isalpha():
            cmd = t; i += 1
            if cmd in 'Zz':
                if cur: subs.append(cur); cur = []
            continue
        if cmd in 'Mm':
            x, y = num(), num()
            if cmd == 'm': x, y = px + x, py + y
            if cur: subs.append(cur)
            cur = [(x, y)]; px, py = x, y; cmd = 'l' if cmd == 'm' else 'L'
        elif cmd in 'Ll':
            x, y = num(), num()
            if cmd == 'l': x, y = px + x, py + y
            cur.append((x, y)); px, py = x, y
        elif cmd in 'Cc':
            x1, y1, x2, y2, x, y = num(), num(), num(), num(), num(), num()
            if cmd == 'c':
                x1 += px; y1 += py; x2 += px; y2 += py; x += px; y += py
            p0 = (px, py)
            for k in range(1, 17):
                t_ = k / 16.0; mt = 1 - t_
                bx = mt**3*p0[0] + 3*mt*mt*t_*x1 + 3*mt*t_*t_*x2 + t_**3*x
                by = mt**3*p0[1] + 3*mt*mt*t_*y1 + 3*mt*t_*t_*y2 + t_**3*y
                cur.append((bx, by))
            px, py = x, y
        elif cmd in 'Qq':
            x1, y1, x, y = num(), num(), num(), num()
            if cmd == 'q': x1 += px; y1 += py; x += px; y += py
            p0 = (px, py)
            for k in range(1, 13):
                t_ = k / 12.0; mt = 1 - t_
                cur.append((mt*mt*p0[0] + 2*mt*t_*x1 + t_*t_*x,
                            mt*mt*p0[1] + 2*mt*t_*y1 + t_*t_*y))
            px, py = x, y
        else:
            i += 1  # unknown token
    if cur: subs.append(cur)
    return subs

def sarea(poly):
    return sum(poly[i][0]*poly[(i+1) % len(poly)][1] - poly[(i+1) % len(poly)][0]*poly[i][1]
               for i in range(len(poly))) / 2

def area(poly):
    return abs(sarea(poly))

def contains_pt(poly, p):
    inside = False; j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]; xj, yj = poly[j]
        if (yi > p[1]) != (yj > p[1]) and p[0] < (xj - xi) * (p[1] - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside

# collect all subpaths with their parent grouping
groups = []
for d in paths:
    groups.append(parse_path(d))

# global bounds for scaling
allpts = [p for g in groups for s in g for p in s]
x0 = min(p[0] for p in allpts); x1 = max(p[0] for p in allpts)
y0 = min(p[1] for p in allpts); y1 = max(p[1] for p in allpts)
s = TARGET_W_MM / (x1 - x0)
# recenter: keep aspect; vertical extent decides CY such that bottom = CY + h/2
def tx(p):
    x = (p[0] - (x0 + x1) / 2) * s
    y = (p[1] - (y0 + y1) / 2) * s
    if MIRROR_X: x = -x
    return (CX + x, CY + y)

def nearest_seg(poly, p):
    """Return (insert_index, point) on poly boundary closest to p."""
    best = (0, poly[0], 1e18)
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L2 = dx * dx + dy * dy
        t = 0 if L2 == 0 else max(0, min(1, ((p[0]-a[0])*dx + (p[1]-a[1])*dy) / L2))
        q = (a[0] + t * dx, a[1] + t * dy)
        d2 = (q[0]-p[0])**2 + (q[1]-p[1])**2
        if d2 < best[2]: best = (i + 1, q, d2)
    return best[0], best[1]

SLIT = 0.012  # mm half-gap of the hole slit

def triangulate(poly):
    """Ear-clipping triangulation of a simple polygon (list of (x,y))."""
    pts = list(poly)
    if len(pts) < 3: return []
    # ensure CCW orientation
    if sarea(pts) < 0: pts.reverse()
    idx = list(range(len(pts)))
    tris = []
    def cross(o, a, b):
        return (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0])
    def inside(p, a, b, c):
        d1 = cross(a, b, p); d2 = cross(b, c, p); d3 = cross(c, a, p)
        neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
        pos = (d1 > 0) or (d2 > 0) or (d3 > 0)
        return not (neg and pos)
    guard = 0
    while len(idx) > 3 and guard < 100000:
        guard += 1
        n = len(idx); clipped = False
        for i in range(n):
            i0, i1, i2 = idx[(i-1) % n], idx[i], idx[(i+1) % n]
            a, b, c = pts[i0], pts[i1], pts[i2]
            if cross(a, b, c) <= 1e-12: continue
            if any(inside(pts[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            tris.append((a, b, c))
            del idx[i]; clipped = True
            break
        if not clipped:
            del idx[0]  # degenerate; drop a vertex to make progress
    if len(idx) == 3:
        tris.append((pts[idx[0]], pts[idx[1]], pts[idx[2]]))
    return tris

polys = []
for g in groups:
    if not g: continue
    g = [sp for sp in g if len(sp) >= 3 and area(sp) > 0.01]
    if not g: continue
    # classify: holes have opposite winding to outers
    outers, holes = [], []
    for sp in g:
        (holes if sarea(sp) < 0 else outers).append(sp)
    for outer in outers:
        inner = [h for h in holes if contains_pt(outer, h[0])]
        poly = [tx(p) for p in outer]
        holed = bool(inner)
        # cut each hole into the polygon with a hairline slit
        for h in inner:
            hp = [tx(p) for p in h]
            # hole vertex closest to outer boundary
            j, q = nearest_seg(poly, hp[0])
            # find hole vertex closest to q
            k = min(range(len(hp)), key=lambda t: (hp[t][0]-q[0])**2 + (hp[t][1]-q[1])**2)
            hp = hp[k:] + hp[:k]
            # two slit edges slightly offset perpendicular
            vx, vy = hp[0][0]-q[0], hp[0][1]-q[1]
            L = math.hypot(vx, vy) or 1e-6
            nx, ny = -vy/L*SLIT, vx/L*SLIT
            q1 = (q[0]+nx, q[1]+ny); h1 = (hp[0][0]+nx, hp[0][1]+ny)
            h2 = (hp[0][0]-nx, hp[0][1]-ny); q2 = (q[0]-nx, q[1]-ny)
            poly = poly[:j] + [q1, h1] + hp + [h2, q2] + poly[j:]
        polys.append((poly, holed))

# triangulate holed polygons (KiCad unions self-intersecting slits closed)
final = []
for poly, holed in polys:
    if holed:
        final.extend(list(t) for t in triangulate(poly))
    else:
        final.append(poly)
polys = final

out = []
for poly in polys:
    pts = ' '.join(f'(xy {x:.4f} {y:.4f})' for x, y in poly)
    out.append(f'''\t(gr_poly
\t\t(pts {pts})
\t\t(stroke
\t\t\t(width 0)
\t\t\t(type solid)
\t\t)
\t\t(fill yes)
\t\t(layer "{LAYER}")
\t\t(uuid "{uuid.uuid4()}")
\t)''')

open('/tmp/rtp/logo_polys.txt', 'w').write('\n'.join(out) + '\n')
print(f"{len(polys)} polygons, scale {s:.4f} mm/pt, "
      f"art {x1-x0:.0f}x{y1-y0:.0f}pt -> {TARGET_W_MM}x{(y1-y0)*s:.1f}mm")
