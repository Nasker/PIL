#!/usr/bin/env python3
"""Place the outline logo on B.SilkS using KiCad's own polygon engine."""
import pcbnew

ns = {}
exec(open('/tmp/rtp/svg2kicad.py').read().split('SLIT =')[0], ns)
groups, tx, sarea, contains_pt, area = (
    ns['groups'], ns['tx'], ns['sarea'], ns['contains_pt'], ns['area'])

BOARD = "/home/oscarmartinez/Documents/Electronics/pcb-rust-in-synth/RustInSynthPCB.kicad_pcb"
mm = pcbnew.FromMM

# ---- collect every contour across all paths, classify by containment depth
contours = []          # dict(pts, area, depth, parent)
for g in groups:
    for sp in g:
        if len(sp) >= 3 and abs(sarea(sp)) > 0.01:
            contours.append({'pts': sp, 'a': abs(sarea(sp)), 'depth': 0, 'parent': -1})

for i, c in enumerate(contours):
    containers = [j for j, o in enumerate(contours)
                  if j != i and contains_pt(o['pts'], c['pts'][0])]
    c['depth'] = len(containers)
    if containers:
        c['parent'] = min(containers, key=lambda j: contours[j]['a'])

def bbox(pts):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)

def chain(pts):
    c = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in pts:
        c.Append(mm(x), mm(y))
    c.SetClosed(True)
    return c

# ---- identify the pick band: the smallest top-level outline in the
# upper area of the artwork (teardrop apostrophe); its interior is the
# child hole contour
pick_outer_i = None
pick_area = None
for i, c in enumerate(contours):
    if c['depth'] == 0:
        x0, y0, x1, y1 = bbox(c['pts'])
        if (x1 - x0) < 200 and (y1 - y0) < 200 and (y0 + y1) / 2 < 250:
            if pick_area is None or c['a'] < pick_area:
                pick_area, pick_outer_i = c['a'], i
pick_inner = None
if pick_outer_i is not None:
    for i, c in enumerate(contours):
        if c['parent'] == pick_outer_i and c['depth'] % 2 == 1:
            pick_inner = c
            break
    # inner may sit deeper (inside other letters too): parent check by
    # smallest container already points at pick outer; fall back to it
    if pick_inner is None:
        cands = [i for i, c in enumerate(contours)
                 if c['depth'] % 2 == 1 and contains_pt(
                     contours[pick_outer_i]['pts'], c['pts'][0])]
        if cands:
            pick_inner = contours[min(cands, key=lambda i: contours[i]['a'])]

# ---- build polyset: even depth -> outline, odd depth -> hole of its parent
polyset = pcbnew.SHAPE_POLY_SET()
outer_index = {}      # contour idx -> polyset outline index
for i in sorted(range(len(contours)), key=lambda i: contours[i]['depth']):
    c = contours[i]
    if c['depth'] % 2 == 0:
        outer_index[i] = polyset.AddOutline(chain([tx(p) for p in c['pts']]))

for i, c in enumerate(contours):
    if c['depth'] % 2 == 1 and c['parent'] in outer_index:
        polyset.AddHole(chain([tx(p) for p in c['pts']]), outer_index[c['parent']])

# ---- clear the pick's interior: subtract it from everything,
# then re-add the pick band so its ring survives
if pick_inner is not None:
    hole = pcbnew.SHAPE_POLY_SET()
    hole.AddOutline(chain([tx(p) for p in pick_inner['pts']]))
    band = pcbnew.SHAPE_POLY_SET()
    band.AddOutline(chain([tx(p2) for p2 in contours[pick_outer_i]['pts']]))
    band.AddHole(chain([tx(p2) for p2 in pick_inner['pts']]), 0)
    polyset.BooleanSubtract(hole)
    polyset.BooleanAdd(band)

polyset.Simplify()

board = pcbnew.LoadBoard(BOARD)
layer = board.GetLayerID("B.SilkS")
n = 0
for i in range(polyset.OutlineCount()):
    single = pcbnew.SHAPE_POLY_SET()
    oidx = single.AddOutline(polyset.Outline(i))
    for k in range(polyset.HoleCount(i)):
        single.AddHole(polyset.Hole(i, k), oidx)
    shape = pcbnew.PCB_SHAPE(board)
    shape.SetShape(pcbnew.SHAPE_T_POLY)
    shape.SetPolyShape(single)
    shape.SetFilled(True)
    shape.SetWidth(0)
    shape.SetLayer(layer)
    board.Add(shape)
    n += 1
board.Save(BOARD)
print(f"added {n} polygons; pick interior cleared: {pick_inner is not None}")
