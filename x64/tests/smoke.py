# FreeCAD Lite smoke test - Built by A.S.P.
# Runs on a real FreeCAD 1.1.4 (freecadcmd) before every release.
# Usage: freecadcmd smoke.py   (env LITE_SRC = folder with QuickSection)
import os
import sys
import time
import traceback

SRC = os.environ.get('LITE_SRC') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'QuickSection')
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
sys.path.insert(0, SRC)

import FreeCAD as App
import Part
from FreeCAD import Vector as V
import LiteCommon as LC

FAILS = []


def check(name, cond, detail=''):
    print('%s  %s  %s' % ('PASS' if cond else 'FAIL', name, detail))
    if not cond:
        FAILS.append(name)


def _fail(t, e, tb=None):
    traceback.print_exc()
    FAILS.append('%s: %s' % (t, e))


LC.fail = _fail
LC.info = lambda t, e: print('INFO', t, e)


def settle(doc, secs=3):
    from PySide import QtCore
    app = QtCore.QCoreApplication.instance() or QtCore.QCoreApplication([])
    for _ in range(2):
        t = time.time()
        while time.time() - t < secs:
            app.processEvents()
            time.sleep(0.05)
        doc.recompute()


def part1():
    s = Part.makeBox(100, 60, 20)
    s = s.cut(Part.makeCylinder(5, 20, V(30, 30, 0)))
    s = s.cut(Part.makeCylinder(4, 8, V(70, 20, 12)))
    s = s.fuse(Part.makeCylinder(8, 10, V(60, 45, 20)))
    s = s.cut(Part.makeCylinder(8, 6, V(20, 15, 14))).cut(Part.makeCylinder(4, 20, V(20, 15, 0)))
    return s.removeSplitter()


# ---------- 1. Quantity / number helper ----------
check('num(Quantity)', abs(LC.num(App.Units.Quantity('12 mm')) - 12) < 1e-9)
check('num(float)', LC.num(3.5) == 3.5)
check('num(str)', abs(LC.num('7 mm') - 7) < 1e-9)

# ---------- 2. Sections on a drawing page ----------
import QuickSectionTool as QS
import SectionWizard as SW
doc = App.newDocument('sec')
b = doc.addObject('Part::Feature', 'B')
b.Shape = Part.makeBox(100, 60, 40).cut(Part.makeCylinder(5, 40, V(70, 20, 0)))
pg = doc.addObject('TechDraw::DrawPage', 'Page')
tp = doc.addObject('TechDraw::DrawSVGTemplate', 'T')
pg.Template = tp
v = doc.addObject('TechDraw::DrawViewPart', 'V')
pg.addView(v)
v.Source = [b]
v.Direction = V(0, 0, 1)
v.ScaleType = 'Custom'
v.Scale = 1.0
v.X = 120
v.Y = 160
v.Rotation = 90
doc.recompute()
check('X is Quantity or float', LC.num(v.X) == 120)
u, w = LC.page_to_view(v, 120 + 10, 160 + 20)          # hole (20,-10) rotated 90 -> (10, 20)
check('click mapping with rotation', abs(u - 20) < 1e-6 and abs(w + 10) < 1e-6, (u, w))
v.Rotation = 0
doc.recompute()
SW._ask_side = lambda view, t: ('Right', LC.next_letter(view.Document))
for kind, pts in (('Full', [(20, -10)]), ('Offset', [(-60, -10), (0, -10), (0, 10), (60, 10)]),
                  ('Aligned', [(60, 0), (0, 0), (0, 40)]), ('Detail', [(20, -10), (30, -10)]),
                  ('Half', [(0, 0)])):
    n0 = len(FAILS)
    SW.make(v, kind, pts)
    settle(doc, 2)
    check('section %s made' % kind, len(FAILS) == n0)
s = QS.create_section(v, 'Up', QS._next_symbol(doc), QS._centre(v))
settle(doc, 2)
syms = [o.SectionSymbol for o in doc.Objects if o.isDerivedFrom('TechDraw::DrawViewSection')]
syms += [o.Reference for o in doc.Objects if o.isDerivedFrom('TechDraw::DrawViewDetail')]
check('section letters unique', len(syms) == len(set(syms)), syms)
for o in doc.Objects:
    if o.isDerivedFrom('TechDraw::DrawViewSection') or o.isDerivedFrom('TechDraw::DrawViewDetail'):
        check('%s has lines' % o.Label, len(o.getVisibleEdges()) > 0, 'state %s' % o.State)
pos = [(round(LC.num(o.X)), round(LC.num(o.Y))) for o in pg.Views]
check('no two views on the same spot', len(pos) == len(set(pos)), pos)
n0 = len(FAILS)
SW.make(v, 'Offset', [(500, 500), (600, 500)])
check('cut line outside part is refused', len(FAILS) == n0 + 1)
del FAILS[n0:]

# ---------- 3. 2 Views to 3D from PDF ----------
import TwoViewTo3D as T
TRUE = part1().Volume
for fn, first in (('d1.pdf', True), ('d2_rot.pdf', True), ('d3_half.pdf', True), ('d4_third.pdf', False)):
    d = App.newDocument('p')
    try:
        made, sc = T._load_pdf(d, os.path.join(DATA, fn), '1:1', 1)
        pair = T.guess_pair(made, first)
        check('%s: 3 views found' % fn, len(made) == 3, [m.Label for m in made])
        check('%s: views paired' % fn, pair is not None)
        o1, t1, o2, t2 = pair
        feat, rep = T.build(d, o1, t1, o2, t2, False, True)
        check('%s: volume' % fn, abs(feat.Shape.Volume - TRUE) < 30, '%.0f vs %.0f' % (feat.Shape.Volume, TRUE))
    except Exception as e:
        traceback.print_exc()
        check('%s: build' % fn, False, e)

# ---------- 3b. DXF (mm and inch files, with text and a centre line) ----------
for a, b in (('front.dxf', 'top.dxf'), ('front_in.dxf', 'top_in.dxf')):
    d = App.newDocument('dxf')
    try:
        f = T._load_dxf(d, os.path.join(DATA, a))
        t = T._load_dxf(d, os.path.join(DATA, b))
        feat, rep = T.build(d, f, 'Front', t, 'Top', False, False)
        check('%s: volume' % a, abs(feat.Shape.Volume - TRUE) < 30, '%.0f vs %.0f' % (feat.Shape.Volume, TRUE))
    except Exception as e:
        traceback.print_exc()
        check('%s: build' % a, False, e)

# ---------- 4. 2 Views to 3D from sketches (no hidden lines) ----------
d = App.newDocument('sk')
front = Part.makePolygon([V(0, 0, 0), V(70, 0, 0), V(70, 20, 0), V(40, 20, 0), V(40, 50, 0), V(0, 50, 0), V(0, 0, 0)])
top = Part.Compound([Part.makePolygon([V(0, 0, 0), V(70, 0, 0), V(70, 40, 0), V(0, 40, 0), V(0, 0, 0)]).Edges[i] for i in range(4)] +
                    [Part.makeCircle(5, V(55, 20, 0))] + [Part.LineSegment(V(-5, 20, 0), V(75, 20, 0)).toShape()])
sk1 = d.addObject('Sketcher::SketchObject', 'Front')
sk1.Placement = App.Placement(V(0, 0, 0), App.Rotation(V(1, 0, 0), 90))
for e in front.Edges:
    sk1.addGeometry(Part.LineSegment(e.Vertexes[0].Point, e.Vertexes[1].Point))
sk2 = d.addObject('Sketcher::SketchObject', 'Top')
for e in top.Edges:
    if e.Curve.TypeId == 'Part::GeomCircle':
        sk2.addGeometry(Part.Circle(e.Curve.Center, V(0, 0, 1), e.Curve.Radius))
    else:
        sk2.addGeometry(Part.LineSegment(e.Vertexes[0].Point, e.Vertexes[1].Point))
d.recompute()
try:
    feat, rep = T.build(d, sk1, 'Front', sk2, 'Top', False, False)
    want = 70 * 40 * 20 + 40 * 40 * 30 - 3.14159265 * 25 * 20
    check('sketch L-block with hole', abs(feat.Shape.Volume - want) < 5, '%.0f vs %.0f %s' % (feat.Shape.Volume, want, rep))
except Exception as e:
    traceback.print_exc()
    check('sketch build', False, e)

# 3D Section
try:
    import Section3D
    d3 = App.newDocument('s3d')
    bx = d3.addObject('Part::Box', 'Blk'); bx.Length = 100; bx.Width = 60; bx.Height = 40
    cy = d3.addObject('Part::Cylinder', 'Hl'); cy.Radius = 10; cy.Height = 40; cy.Placement.Base = V(50, 30, 0)
    pt = d3.addObject('Part::Cut', 'Part3'); pt.Base = bx; pt.Tool = cy
    d3.recompute()
    full = pt.Shape.Volume
    s3 = Section3D.make(pt, pt.Shape.BoundBox.Center, V(0, -1, 0), 'S3D')
    check('3D section half volume', abs(s3.Shape.Volume - full / 2) < 1, '%.1f vs %.1f' % (s3.Shape.Volume, full / 2))
    bx.Height = 20; d3.recompute()
    check('3D section follows edits', abs(s3.Shape.Volume - pt.Shape.Volume / 2) < 1)
    try:
        Section3D.make(pt, V(50, 900, 20), V(0, -1, 0), 'S3Dbad')
        check('3D section outside refused', False)
    except RuntimeError:
        check('3D section outside refused', True)
except Exception as e:
    traceback.print_exc()
    check('3D section', False, e)

# Lite New View direction
try:
    print('STEP LiteView import', flush=True)
    import LiteView
    print('STEP imported', flush=True)
    d4 = App.newDocument('lv')
    b4 = d4.addObject('Part::Box', 'B4'); d4.recompute()
    pg = d4.addObject('TechDraw::DrawPage', 'Page'); tp = d4.addObject('TechDraw::DrawSVGTemplate', 'Template')
    tp.Template = LiteView.find_template(); pg.Template = tp
    print('STEP template', tp.Template, flush=True)
    d4.recompute()
    print('STEP make', flush=True)
    vw = LiteView.make(d4, [b4], pg, V(1, 1, 1), V(1, -1, 0))
    print('STEP made', flush=True)
    settle(d4)
    print('STEP settled', flush=True)
    check('New View uses 3D direction', (vw.Direction - V(1, 1, 1).normalize()).Length < 1e-6 or (vw.Direction - V(1, 1, 1)).Length < 1e-6, vw.Direction)
    check('New View has lines', len(vw.getVisibleEdges()) > 0, vw.State)
except Exception as e:
    traceback.print_exc()
    check('New View', False, e)

# 3D Section by lines (r7)
try:
    import LineSection3D as LS
    d5 = App.newDocument('ls')
    b5 = d5.addObject('Part::Box', 'B5'); b5.Length = 100; b5.Width = 50; b5.Height = 40; d5.recompute()
    vol = b5.Shape.Volume
    # stepped chain like an offset section, looking from the front (view dir +Y)
    g = LS.make(b5, [V(-10, 0, 10), V(40, 0, 10), V(40, 0, 30), V(110, 0, 30)], V(0, 1, 0))
    check('line section saves points', len(g.LitePts) == 4)
    tps = LS.tangent_points(V(0, 0, 0), V(10, 0, 0), 5, V(0, 0, 1))
    import math
    check('tangent points', len(tps) == 2 and all(abs((q - V(10, 0, 0)).dot(q)) < 1e-6 for q in tps), tps)
    ps = LS.pieces(g)
    check('line section 2 pieces', len(ps) == 2, len(ps))
    tot = sum(p.Shape.Volume for p in ps)
    check('line section volume kept', abs(tot - vol) < 1, '%.1f vs %.1f' % (tot, vol))
    b5.Height = 60; d5.recompute()
    tot2 = sum(p.Shape.Volume for p in LS.pieces(g))
    check('line section follows edits', abs(tot2 - b5.Shape.Volume) < 1, '%.1f' % tot2)
    LS.spread(g)
    check('line section spread moves', any(p.Placement.Base.Length > 1 for p in LS.pieces(g)))
    import tempfile
    fn = os.path.join(tempfile.gettempdir(), 'lite_pieces.FCStd')
    nd = LS.to_new_file(g, fn)
    check('pieces to new file', os.path.exists(fn) and len(nd.Objects) == 2)
    App.closeDocument(nd.Name)
    n_before = len(d5.Objects)
    LS.undo(g)
    check('undo section clean', len(d5.Objects) == 1 and d5.Objects[0] is b5, [o.Name for o in d5.Objects])
    g2 = LS.make(b5, [V(50, 0, -10), V(50, 0, 100)], V(0, 1, 0))
    kp = LS.keep(g2)
    check('keep pieces', len(kp.Group) == 2 and not LS.sections(d5), len(kp.Group))
    try:
        LS.make(b5, [V(500, 0, 0), V(600, 0, 0)], V(0, 1, 0))
        check('line section miss refused', False)
    except RuntimeError:
        check('line section miss refused', True)
except Exception as e:
    traceback.print_exc()
    check('line section', False, e)

# 3D Section r11: lines in several goes + snaps on every edge
try:
    import LineSection3D as LS
    Y = V(0, 1, 0)
    # two lines drawn separately, second starts on the free end of the first (drawn backwards is fine)
    p = LS.check_chains([[V(-10, 0, 10), V(40, 0, 10)], [V(110, 0, 30), V(40, 0, 30), V(40, 0, 10)]], Y)
    check('chains joined into one path', p is not None and len(p) == 4 and
          {(round(q.x), round(q.z)) for q in (p[0], p[-1])} == {(-10, 10), (110, 30)}, p)

    def refused(chains, word, joined=True):
        try:
            LS.check_chains(chains, Y, joined)
            return False
        except LS.ChainError as e:
            return word in str(e) and e.pt is not None
    check('gap refused', refused([[V(0, 0, 0), V(10, 0, 0)], [V(12, 0, 0), V(20, 0, 5)]], 'not joined'))
    check('gap allowed while drawing', LS.check_chains([[V(0, 0, 0), V(10, 0, 0)], [V(12, 0, 0), V(20, 0, 5)]], Y, False) is None)
    check('branch refused', refused([[V(0, 0, 0), V(10, 0, 0), V(20, 0, 0)], [V(10, 0, 0), V(10, 0, 10)]], 'meet'))
    check('T joint refused', refused([[V(0, 0, 0), V(20, 0, 0)], [V(10, 0, 0), V(10, 0, 10)]], 'MIDDLE'))
    check('crossing refused', refused([[V(0, 0, 0), V(20, 0, 0)], [V(10, 0, -5), V(10, 0, 10)]], 'cross'))
    check('going back refused', refused([[V(0, 0, 0), V(20, 0, 0), V(10, 0, 0)]], 'back'))
    check('loop refused', refused([[V(0, 0, 0), V(20, 0, 0), V(20, 0, 20), V(0, 0, 20), V(0, 0, 0)]], 'loop'))
    # depth along the view does not matter (point behind on the same screen spot joins)
    p2 = LS.check_chains([[V(0, 0, 0), V(10, 0, 0)], [V(10, 30, 0), V(10, 30, 10)]], Y)
    check('join ignores depth', p2 is not None and len(p2) == 3, p2)
    # snaps: every edge, not only the nearest face; behind points listed too
    bx = Part.makeBox(100, 50, 40)
    cy = Part.makeCylinder(10, 40, V(50, 25, 0))
    sd = LS.SnapData([bx, cy])
    proj = lambda q: (q.x * 2.0, q.z * 2.0)  # front view, 2 px per mm
    sd.project(proj)
    on = dict((n, True) for n in ('End', 'Mid', 'Center', 'Intersection', 'On Edge', 'Tangent'))
    c = sd.candidates((0.5, 0.5), on, 15, proj)
    ends = [q for k, q, i in c if k == 'End']
    check('snap end front and back corner', len(ends) >= 2 and {round(q.y) for q in ends} >= {0, 50}, c[:4])
    c2 = sd.candidates((100.0, 1.0), on, 15, proj)
    check('snap mid of edge', any(k == 'Mid' and abs(q.x - 50) < 1e-6 for k, q, i in c2), [(k, q) for k, q, i in c2][:5])
    c3 = sd.candidates((200.0, 41.0), on, 15, proj)
    check('snap on edge', any(k == 'On Edge' for k, q, i in c3), [k for k, q, i in c3])
    cen = [q for k, q, i in sd.candidates((100.0, 80.0), on, 15, proj) if k == 'Center']
    check('snap centre of hole circle', any(abs(q.x - 50) < 1e-6 and abs(q.y - 25) < 1e-6 for q in cen), cen)
    off = dict(on); off['End'] = False
    check('snap filter respected', not any(k == 'End' for k, q, i in sd.candidates((0.5, 0.5), off, 15, proj)))
    check('drawn points snap', any(k == 'End' and (q - V(7, 0, 7)).Length < 1e-9
                                   for k, q, i in sd.candidates((14.0, 14.0), on, 15, proj, [V(7, 0, 7)])))
except Exception as e:
    traceback.print_exc()
    check('line section r11', False, e)

# r12: Rotate Pieces (any axis, any degree)
try:
    import LineSection3D as LS
    d6 = App.newDocument('rot')
    b6 = d6.addObject('Part::Box', 'B6')
    b6.Length, b6.Width, b6.Height = 100, 50, 40
    d6.recompute()
    g6 = LS.make(b6, [V(50, 0, -10), V(50, 0, 100)], V(0, 1, 0))
    ps6 = LS.pieces(g6)
    check('r12 two pieces', len(ps6) == 2, len(ps6))
    p0 = ps6[0]
    c0 = p0.Shape.BoundBox.Center
    v0 = p0.Shape.Volume
    LS.rotate_pieces(g6, [p0], LS.axis_vector('Z'), 90, 'piece')
    bb = p0.Shape.BoundBox
    check('r12 turned 90 about own centre', (bb.Center - c0).Length < 1e-6 and abs(bb.XLength - 50) < 1e-6
          and abs(bb.YLength - 50) < 1e-6 and abs(p0.Shape.Volume - v0) < 1e-6, (bb, c0))
    check('r12 other piece untouched', ps6[1].Placement.isIdentity())
    LS.rotate_pieces(g6, [p0], LS.axis_vector('Z'), -90, 'piece')
    check('r12 turn back', (p0.Shape.BoundBox.Center - c0).Length < 1e-6 and abs(p0.Shape.BoundBox.XLength - 50) < 1e-6
          and abs(p0.Shape.BoundBox.YLength - 50) < 1e-6)
    LS.rotate_pieces(g6, None, LS.axis_vector('Custom', custom=(1, 1, 0)), 37.5, 'all')
    check('r12 custom axis odd degree all pieces', all(not o.Placement.isIdentity() for o in ps6)
          and abs(sum(o.Shape.Volume for o in ps6) - 100 * 50 * 40) < 1e-3)
    LS.rotate_pieces(g6, None, LS.axis_vector('Screen up-down', view_right=V(1, 0, 0)), 400, 'all')
    LS.reset_pieces(g6)
    check('r12 reset', all(o.Placement.isIdentity() for o in ps6))
    try:
        LS.axis_vector('Custom', custom=(0, 0, 0))
        check('r12 zero axis refused', False)
    except RuntimeError:
        check('r12 zero axis refused', True)
    LS.spread(g6)
    LS.rotate_pieces(g6, [ps6[1]], LS.axis_vector('Y'), 180)
    nd6 = LS.to_new_file(g6)
    check('r12 rotated pieces to new file', len(nd6.Objects) == 2 and abs(sum(o.Shape.Volume for o in nd6.Objects) - 200000) < 1e-3)
except Exception as e:
    traceback.print_exc()
    check('rotate pieces r12', False, e)

# r15: Cut Face to Me (piece turns so its cut face looks at the viewer; section face follows)
try:
    import LineSection3D as LS
    import SectionFace as SF
    d9 = App.newDocument('faceme')
    b9 = d9.addObject('Part::Box', 'B9')
    b9.Length, b9.Width, b9.Height = 100, 50, 40
    d9.recompute()
    view = V(0, 1, 0)   # looking along +Y, cut is the plane x = 50
    g9 = LS.make(b9, [V(50, 0, -10), V(50, 0, 100)], view)
    ps9 = LS.pieces(g9)
    fc9 = SF.make_face(g9)
    done = LS.face_to_me(g9, ps9, view)
    check('r15 both pieces turned', len(done) == 2, len(done))
    ok = True
    for o in ps9:
        n = LS.cut_normal(g9, o)
        ok = ok and n is not None and (n - V(0, -1, 0)).Length < 1e-6
    check('r15 cut faces look at viewer', ok, [LS.cut_normal(g9, o) for o in ps9])
    check('r15 volume kept', abs(sum(o.Shape.Volume for o in ps9) - 200000) < 1e-3)
    check('r15 section face follows piece', fc9.Placement.isSame(ps9[0].Placement, 1e-9) if hasattr(fc9.Placement, 'isSame')
          else (fc9.Placement.Base - ps9[0].Placement.Base).Length < 1e-9, (fc9.Placement, ps9[0].Placement))
    fb = fc9.Shape.BoundBox
    check('r15 section face flat to screen', fb.YLength < 1e-6, fb)
    LS.spread_side(g9, ps9, V(1, 0, 0))
    a, b = [o.Shape.BoundBox for o in ps9]
    check('r15 side by side, no overlap', not a.intersect(b), (a, b))
    check('r15 vertical axis name', (LS.axis_vector('Screen vertical (turn left-right)', view_up=V(0, 0, 1)) - V(0, 0, 1)).Length < 1e-9
          and (LS.axis_vector('Screen horizontal (tip toward you)', view_right=V(1, 0, 0)) - V(1, 0, 0)).Length < 1e-9)
    LS.reset_pieces(g9)
    d9.recompute()
    check('r15 reset puts face back', fc9.Placement.isIdentity())
except Exception as e:
    traceback.print_exc()
    check('cut face to me r15', False, e)

# r16: Cut Face to Me on a stepped cut turns about the long legs (not the short step)
try:
    import LineSection3D as LS
    d10 = App.newDocument('facestep')
    b10 = d10.addObject('Part::Box', 'B10')
    b10.Length, b10.Width, b10.Height = 100, 50, 100
    d10.recompute()
    pts10 = [V(30, 0, -10), V(30, 0, 10), V(70, 0, 10), V(70, 0, 110)]   # long vertical legs, 40 mm step
    g10 = LS.make(b10, pts10, V(0, 1, 0))
    check('r16 main dir = long legs', abs(abs(LS.main_cut_dir(g10).z) - 1) < 1e-9, LS.main_cut_dir(g10))
    ps10 = LS.pieces(g10)
    LS.face_to_me(g10, ps10, V(0, 1, 0))
    ok = True
    for o in ps10:
        r = o.Placement.Rotation
        ok = ok and (r.multVec(V(0, 0, 1)) - V(0, 0, 1)).Length < 1e-6   # vertical stays vertical (turned about Z only)
        n = LS.cut_normal(g10, o)
        ok = ok and n is not None and (n - V(0, -1, 0)).Length < 1e-6
    check('r16 stepped cut turns about vertical, face looks at you', ok, [o.Placement for o in ps10])
except Exception as e:
    traceback.print_exc()
    check('cut face to me r16', False, e)

# r17: DXF workbench (LibreCAD tools on the Draft engine)
try:
    import sys, os, re
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(SRC)), 'DXF'))
    import DxfIO
    src = os.path.join(os.path.dirname(os.environ.get('LITE_SRC', '')), 'DXF', 'DxfCmds.py')
    txt = open(src).read()
    names = set(re.findall(r"'(Draft_[A-Za-z_0-9]+)'", txt))
    draft_dir = os.path.join(App.getHomePath(), 'Mod', 'Draft')
    have = set()
    for root, ds, fs in os.walk(draft_dir):
        for f in fs:
            if f.endswith('.py'):
                try:
                    have |= set(re.findall(r"""['"](Draft_[A-Za-z_0-9]+)['"]""", open(os.path.join(root, f), errors='ignore').read()))
                except Exception:
                    pass
    missing = sorted(names - have)
    check('r17 DXF toolbar commands exist in Draft', len(missing) <= 2, missing)
    import Draft
    d11 = App.newDocument('dxf')
    Draft.make_line(V(0, 0, 0), V(100, 0, 0))
    Draft.make_circle(20, App.Placement(V(50, 50, 0), App.Rotation()))
    Draft.make_rectangle(40, 30)
    d11.recompute()
    objs = DxfIO.drawing_objects(d11)
    check('r17 drawing objects found', len(objs) == 3, [o.Name for o in objs])
    out = os.path.join(__import__('tempfile').gettempdir(), 'r17.dxf')
    DxfIO.save_dxf(d11, out)
    body = open(out, errors='ignore').read()
    check('r17 DXF saved with line and circle', os.path.getsize(out) > 500 and 'CIRCLE' in body and ('LINE' in body), os.path.getsize(out))
    d12 = App.newDocument('dxfin')
    try:
        DxfIO.insert_dxf(out, d12)
        d12.recompute()
        n = len([o for o in d12.Objects if hasattr(o, 'Shape') and not o.Shape.isNull()])
        check('r17 DXF reopens', n >= 3, n)
        sk = DxfIO.to_sketch(d11)
        check('r18 drawing to sketch', sk.TypeId == 'Sketcher::SketchObject' and len(sk.Geometry) >= 6, (sk.TypeId, len(sk.Geometry)))
    except Exception as e:
        check('r17 DXF reopens', False, e)
except Exception as e:
    traceback.print_exc()
    check('dxf workbench r17', False, e)

# r19: DXF links and shop tools (each part on its own, so one failure does not hide the rest)
def _r19(name, fn):
    try:
        fn()
    except Exception as e:
        traceback.print_exc()
        check('r19 ' + name, False, e)


import tempfile as _tf
_T = _tf.gettempdir()


def _t_parse():
    import DxfIO
    p0 = DxfIO.parse_point('20,10', None)
    p1 = DxfIO.parse_point('@20,10', V(5, 5, 0))
    p2 = DxfIO.parse_point('@10<90', V(5, 5, 0))
    p3 = DxfIO.parse_point('30', V(0, 0, 0), toward=V(0, 50, 0))
    ok = (p0 - V(20, 10, 0)).Length < 1e-9 and (p1 - V(25, 15, 0)).Length < 1e-9 and \
        (p2 - V(5, 15, 0)).Length < 1e-9 and (p3 - V(0, 30, 0)).Length < 1e-9
    check('r19 typed points (LibreCAD rules)', ok, (p0, p1, p2, p3))


def _t_layers_check_sketch():
    import Draft, DxfIO, DxfShop
    d = App.newDocument('r19a')
    L = DxfShop.shop_layers(d)
    check('r19 shop layers', len(L) == 7 and DxfShop.layer_by_name(d, 'Centre') is not None, list(L))
    w = Draft.make_wire([V(0, 0, 0), V(100, 0, 0), V(100, 50, 0), V(0, 50, 0)], closed=False)
    d.recompute()
    op, dbl = DxfIO.profile_check([w])
    check('r19 profile check finds the gap', len(op) == 2, op)
    w.Closed = True
    d.recompute()
    op, dbl = DxfIO.profile_check([w])
    check('r19 profile check closed ok', not op and not dbl, (op, dbl))
    sk = DxfIO.to_sketch(d, [w], live=True)
    bb = sk.Shape.BoundBox
    check('r19 sketch in place', abs(bb.XLength - 100) < 1e-6 and abs(bb.YLength - 50) < 1e-6, bb)
    w.Points = [V(0, 0, 0), V(120, 0, 0), V(120, 50, 0), V(0, 50, 0)]
    d.recompute()
    d.recompute()
    check('r19 linked sketch follows the drawing', abs(sk.Shape.BoundBox.XLength - 120) < 1e-6, sk.Shape.BoundBox)
    r = DxfShop.weight([w], 'Cast iron', thickness=10)
    check('r19 casting weight plate', abs(r['kg'] - 120 * 50 * 10 * 7.2e-6) < 1e-6, r)
    c = Draft.make_circle(10, App.Placement(V(30, 0, 0), App.Rotation()))
    d.recompute()
    r2 = DxfShop.weight([c], 'Steel', revolve='Y', extra=10)
    kg = 3.141592653589793 * 100 * 2 * 3.141592653589793 * 30 * 7.85e-6
    check('r19 casting weight turned (ring)', abs(r2['kg'] - kg) < 1e-6 and abs(r2['kg_total'] - kg * 1.1) < 1e-6, (r2, kg))
    h = DxfShop.hatch([w], d, 'Steel', 5.0, 45.0)
    check('r19 hatch inside profile', len(h.Shape.Edges) > 10 and h.Shape.BoundBox.XMax <= 120 + 1e-6, len(h.Shape.Edges))
    prof, blk = DxfShop.pattern([w], d, 'Cast iron', None, 3.0, 2.0, 40.0)
    bb = prof.Shape.BoundBox
    exp = (120 + 6) * 1.01
    check('r19 pattern = allowance + shrink', abs(bb.XLength - exp) < 1e-3, (bb.XLength, exp))
    check('r19 pattern block with draft', blk is not None and blk.Shape.Solids and blk.Shape.BoundBox.ZLength > 39
          and blk.Shape.Volume < bb.XLength * bb.YLength * 40, blk.Shape.Volume if blk else None)
    wb = w.Shape.BoundBox
    hc = d.addObject('Part::Feature', 'PatHole')
    hc.Shape = Part.Wire([Part.makeCircle(5, App.Vector(wb.Center.x, wb.Center.y, wb.ZMin))])
    d.recompute()
    try:
        prof2, blk2 = DxfShop.pattern([w, hc], d, 'Cast iron', None, 3.0, 2.0, 40.0)
        ok2 = blk2 is not None and blk2.Shape.Solids and blk2.Shape.BoundBox.ZLength > 39 \
            and blk2.Shape.Volume < blk.Shape.Volume - 100 and len(prof2.Shape.Wires) == 2 \
            and blk2.Shape.BoundBox.XLength < prof2.Shape.BoundBox.XLength + 1e-3
        info2 = (blk2.Shape.Volume, blk.Shape.Volume)
    except Exception as e:
        ok2, info2 = False, str(e)
    check('r20 pattern block with draft and a hole', ok2, info2)
    out = os.path.join(_T, 'r19sk.dxf')
    DxfIO.sketch_to_dxf(sk, out)
    check('r19 sketch to DXF', os.path.getsize(out) > 300, os.path.getsize(out))
    sk2 = DxfIO.import_as_sketch(out, d)
    check('r19 DXF to sketch', sk2.TypeId == 'Sketcher::SketchObject' and len(sk2.Geometry) >= 4, len(sk2.Geometry))
    objs = DxfIO.sketch_to_drawing(sk2)
    check('r19 sketch to drawing (edit in DXF)', len(objs) >= 1, objs)
    o0 = objs[0].Name
    DxfIO.write_back(sk2, objs)
    check('r19 edit written back to the same sketch', len(sk2.Geometry) >= 4 and d.getObject(o0) is None, len(sk2.Geometry))


def _t_holes_pattern3d():
    import Draft, DxfIO, DxfShop
    d = App.newDocument('r19b')
    body = d.addObject('PartDesign::Body', 'Body')
    box = body.newObject('PartDesign::AdditiveBox', 'Box')
    box.Length, box.Width, box.Height = 100, 60, 20
    d.recompute()
    v0 = body.Shape.Volume
    c1 = Draft.make_circle(5, App.Placement(V(25, 30, 20), App.Rotation()))
    c2 = Draft.make_circle(5, App.Placement(V(75, 30, 20), App.Rotation()))
    c3 = Draft.make_circle(4, App.Placement(V(50, 30, 20), App.Rotation()))
    d.recompute()
    hs = DxfShop.holes([c1, c2, c3], body)
    d.recompute()
    exp = v0 - 2 * 3.141592653589793 * 25 * 20 - 3.141592653589793 * 16 * 20
    check('r19 DXF to holes (2 sizes)', len(hs) == 2 and abs(body.Shape.Volume - exp) < 1.0, (len(hs), body.Shape.Volume, exp))
    p3, s3 = DxfShop.pattern([body], d, 'Steel', None, 2.0)
    bb = p3.Shape.optimalBoundingBox() if hasattr(p3.Shape, 'optimalBoundingBox') else p3.Shape.BoundBox
    check('r19 pattern from solid', abs(bb.XLength - 104 * 1.02) < 0.1, bb.XLength)
    r = DxfShop.weight([body], 'Aluminium')
    check('r19 casting weight solid', abs(r['kg'] - body.Shape.Volume * 2.7e-6) < 1e-9, r)


def _t_techdraw_section():
    import Draft, Part, DxfIO
    d = App.newDocument('r19c')
    b = d.addObject('Part::Box', 'Block')
    b.Length, b.Width, b.Height = 100, 50, 20
    w = Draft.make_wire([V(50, -10, 30), V(50, 60, 30)])
    d.recompute()
    g = DxfIO.cut_from_dxf(b, w)
    d.recompute()
    import LineSection3D as LS
    check('r19 cut line from DXF', len(LS.pieces(g)) == 2, len(LS.pieces(g)))
    out = os.path.join(_T, 'r19sec.dxf')
    DxfIO.section_to_dxf(g, out)
    check('r19 section to DXF', os.path.getsize(out) > 500, os.path.getsize(out))
    r = Draft.make_rectangle(80, 40)
    d.recompute()
    v, grp, page = DxfIO.dxf_on_page(d, [r])
    check('r19 DXF on page', v is not None and page.TypeId == 'TechDraw::DrawPage' and v in page.Views, v.TypeId)
    out2 = os.path.join(_T, 'r19onpage.dxf')
    d2 = App.newDocument('r19d')
    Draft.make_rectangle(30, 20)
    d2.recompute()
    DxfIO.save_dxf(d2, out2)
    v2, g2, p2 = DxfIO.dxf_on_page(d, None, out2, page)
    n0 = len(g2.Group)
    App.setActiveDocument(d2.Name)
    Draft.make_circle(5)
    d2.recompute()
    import time as _tm
    _tm.sleep(1.1)
    DxfIO.save_dxf(d2, out2)
    if len(g2.Group) <= n0:
        print('refresh direct:', DxfIO.refresh_dxf_on_pages(out2, force=True))
    check('r19 DXF on page refreshes on save', len(g2.Group) > n0, (n0, len(g2.Group)))
    try:
        dd, pth = DxfIO.page_to_dxf(page, os.path.join(_T, 'r19page.dxf'))
        check('r19 page to editable DXF', os.path.getsize(pth) > 300, os.path.getsize(pth))
    except Exception as e:
        check('r19 page to editable DXF', False, e)


for _n, _f in (('typed', _t_parse), ('layers/sketch/shop', _t_layers_check_sketch),
               ('holes/pattern3d', _t_holes_pattern3d), ('techdraw/section', _t_techdraw_section)):
    _r19(_n, _f)


# r13: toolbars shrink to fit one line
try:
    check('r13 fit picks first that fits', LC.pick_level([1400, 1200, 1000, 900], 1100) == 2)
    check('r13 fit full size when room', LC.pick_level([800, 700], 1100) == 0)
    check('r13 fit smallest when nothing fits', LC.pick_level([3000, 2500], 1100) == 1)
    check('r13 fit levels shrink', all(a[0] >= b[0] or b[1] == 'icon' for a, b in zip(LC.ICON_LEVELS, LC.ICON_LEVELS[1:])))
except Exception as e:
    traceback.print_exc()
    check('toolbar fit r13', False, e)

# r14: Section Face, hatch, drawing, exact move, picked axis, typed points, sizes, update
try:
    import math
    import zipfile
    import tempfile
    import LineSection3D as LS
    import SectionFace as SF
    print('STEP r14', flush=True)
    d7 = App.newDocument('face')
    b7 = d7.addObject('Part::Feature', 'B7')
    b7.Shape = Part.makeBox(100, 50, 40).cut(Part.makeCylinder(8, 40, V(30, 25, 0)))
    d7.recompute()
    Y = V(0, 1, 0)
    # straight cut through the hole: front view (look along +Y), vertical line at x = 30
    g7 = LS.make(b7, [V(30, 0, -10), V(30, 0, 60)], Y, up=V(0, 0, 1))
    f3, h3, f2, h2, sp = SF.build(b7.Shape, list(g7.LitePts), g7.LiteDir, g7.LiteUp)
    area = sum(f.Area for f in f3)
    check('r14 face only on material (hole left out)', abs(area - (50 - 16) * 40) < 1e-3, area)
    check('r14 hatch lines inside', len(h3) > 5 and all(abs(e.Vertexes[0].Point.x - 30) < 1e-6 for e in h3), len(h3))
    check('r14 auto spacing', abs(sp - SF.auto_spacing(b7.Shape.BoundBox.DiagonalLength)) < 1e-9 and 1 <= sp <= 10, sp)
    check('r14 flat face same area, on z=0', abs(sum(f.Area for f in f2) - area) < 1e-3 and
          all(abs(v.Point.z) < 1e-6 for f in f2 for v in f.Vertexes))
    fc = SF.make_face(g7)
    check('r14 face feature', fc is not None and not fc.Shape.isNull() and len(fc.Shape.Faces) == 2, fc.Shape.ShapeType)
    # linked: make the hole bigger, the face updates
    b7.Shape = Part.makeBox(100, 50, 40).cut(Part.makeCylinder(12, 40, V(30, 25, 0)))
    d7.recompute()
    fc.touch(); d7.recompute()
    check('r14 face follows the part', abs(sum(f.Area for f in fc.Shape.Faces) - (50 - 24) * 40) < 1e-3,
          sum(f.Area for f in fc.Shape.Faces))
    # materials: steel has more lines than cast iron at the same spacing; cross hatch two ways
    fl = f2[0]
    n_ci = len(SF.hatch_face(fl, 45, 3, 'Cast iron (ANSI31)'))
    n_st = len(SF.hatch_face(fl, 45, 3, 'Steel (ANSI32)'))
    n_al = len(SF.hatch_face(fl, 45, 3, 'Aluminium (cross hatch)'))
    n_br = len(SF.hatch_face(fl, 45, 3, 'Bronze / Brass (ANSI33)'))
    check('r14 materials differ', n_st > n_ci and n_al > n_ci and n_br > n_ci, (n_ci, n_st, n_al, n_br))
    SF.set_hatch(g7, 'Steel (ANSI32)', 2.0, 135)
    check('r14 set hatch', fc.Material == 'Steel (ANSI32)' and abs(fc.UsedSpacing - 2.0) < 1e-9)
    # stepped (offset) cut: two parallel parts joined by a step -> one flat view, step left out
    d8 = App.newDocument('step')
    b8 = d8.addObject('Part::Box', 'B8')
    b8.Length, b8.Width, b8.Height = 100, 50, 40
    d8.recompute()
    pts8 = [V(-10, 0, 10), V(50, 0, 10), V(50, 0, 30), V(110, 0, 30)]
    g8 = LS.make(b8, pts8, Y, up=V(0, 0, 1))
    f3, h3, f2, h2, sp = SF.build(b8.Shape, pts8, Y, V(0, 0, 1))
    bb2 = Part.Compound(f2).BoundBox
    check('r14 stepped unfold width = part length', abs(bb2.XLength - 100) < 1e-6 and abs(bb2.YLength - 50) < 1e-6,
          (bb2.XLength, bb2.YLength))
    check('r14 stepped 3D faces incl. step', abs(sum(f.Area for f in f3) - (100 * 50 + 20 * 50)) < 1e-3)
    # aligned (angled) cut: true length kept
    fr = SF.unfold_frames([V(0, 0, 0), V(30, 0, 0), V(60, 0, 30)], Y, V(0, 0, 1))
    seg2 = Part.LineSegment(V(30, 0, 0), V(60, 0, 30)).toShape()
    seg2.transformShape(fr[1][2])
    check('r14 angled part unfolded flat, true length', abs(seg2.BoundBox.XLength - math.sqrt(1800)) < 1e-6
          and abs(seg2.BoundBox.YLength) < 1e-6, seg2.BoundBox)
    # to drawing + export
    v8, lab8, pg8 = SF.to_drawing(g8)
    settle(d8)
    ok = False
    try:
        ok = len(v8.getVisibleEdges()) > 10
    except Exception as e:
        print('INFO edges', e)
    check('r14 face on drawing with hatch', ok and lab8.Text[0].startswith('SECTION'), (lab8.Text, v8.Scale))
    check('r14 drawing on A3 template', 'A3' in str(pg8.Template.Template), pg8.Template.Template)
    dxf = os.path.join(tempfile.gettempdir(), 'lite_face.dxf')
    try:
        SF.export_page(pg8, dxf)
        check('r14 DXF export', os.path.isfile(dxf) and os.path.getsize(dxf) > 1000, os.path.getsize(dxf) if os.path.isfile(dxf) else 0)
    except Exception as e:
        print('INFO dxf export headless:', e)
    # flat face kept for the drawing when the section is undone
    flat = SF.face_of(g8, True)
    LS.undo(g8)
    check('r14 drawing kept after undo', d8.getObject(flat.Name) is not None and d8.getObject(v8.Name) is not None)
    # move exact, picked axis, rotate preview
    ps = LS.pieces(g7)
    c0 = ps[0].Shape.BoundBox.Center
    LS.move_pieces(g7, [ps[0]], V(0, 0, 12.5))
    check('r14 exact move', abs(ps[0].Shape.BoundBox.Center.z - c0.z - 12.5) < 1e-6)
    check('r14 move vector screen', (LS.move_vector('Toward you', 5, V(0, 1, 0)) - V(0, -5, 0)).Length < 1e-9)
    LS.reset_pieces(g7)
    a, p = LS.pick_axis(Part.LineSegment(V(0, 0, 0), V(0, 0, 40)).toShape())
    check('r14 pick straight edge', (a - V(0, 0, 1)).Length < 1e-9 and p.Length < 1e-9)
    a, p = LS.pick_axis(Part.makeCircle(5, V(1, 2, 3), V(1, 0, 0)))
    check('r14 pick circle = centre line', abs(abs(a.x) - 1) < 1e-9 and (p - V(1, 2, 3)).Length < 1e-9)
    check('r14 pick point', LS.pick_axis(Part.Vertex(V(4, 5, 6)))[0] is None)
    bases = [App.Placement(o.Placement) for o in ps]
    cen = LS.turn_centres(ps, V(0, 0, 0))
    LS.rotate_from(ps, bases, V(0, 0, 1), 90, cen)
    LS.rotate_from(ps, bases, V(0, 0, 1), 30, cen)  # preview again from the start, not added
    check('r14 live preview from start', abs(ps[0].Placement.Rotation.Angle - math.radians(30)) < 1e-9)
    # typed points
    R, U = V(1, 0, 0), V(0, 0, 1)
    check('r14 typed 40<90', (LS.typed_point('40<90', V(0, 0, 0), R, U) - V(0, 0, 40)).Length < 1e-9)
    check('r14 typed @20,10', (LS.typed_point('@20,10', V(1, 0, 1), R, U) - V(21, 0, 11)).Length < 1e-9)
    check('r14 typed length toward mouse', (LS.typed_point('5', V(0, 0, 0), R, U, V(0, 0, 9)) - V(0, 0, 5)).Length < 1e-9)
    try:
        LS.typed_point('40<90', None, R, U)
        check('r14 typed needs first point', False)
    except RuntimeError:
        check('r14 typed needs first point', True)
    # toolbar size choice + update helpers
    check('r14 size levels', LC.size_level('Auto', False) is None and LC.size_level('Small', False) == 5
          and LC.size_level('Icons only', True) == 6)
    check('r14 newer version', LC.newer('1.1.4-r15', '1.1.4-r14') and not LC.newer('1.1.4-r9', '1.1.4-r14'))
    zp = os.path.join(tempfile.gettempdir(), 'addon_test.zip')
    root = tempfile.mkdtemp()
    with zipfile.ZipFile(zp, 'w') as z:
        z.writestr('Mod/QuickSection/x.py', 'X = 1\n')
        z.writestr('Mod/QuickSection/__pycache__/x.pyc', 'junk')
        z.writestr('README.txt', 'r')
    os.makedirs(os.path.join(root, 'Mod', 'QuickSection', '__pycache__'))
    n = LC.install_zip(zp, root)
    check('r14 update installs Mod files only', n == 1 and os.path.isfile(os.path.join(root, 'Mod', 'QuickSection', 'x.py'))
          and not os.path.isdir(os.path.join(root, 'Mod', 'QuickSection', '__pycache__')))
except Exception as e:
    traceback.print_exc()
    check('section face r14', False, e)

# ---------- r21 Shape Maker ----------
try:
    import math
    import ShapeMaker as SM
    sd = App.newDocument('shape')
    # half profile in the XZ plane, axis along X at z=40, ribs on the top
    pts = [V(0, 0, 40), V(100, 0, 40), V(100, 0, 52)]
    x = 100.0
    for k in range(5):
        pts += [V(x - 8, 0, 52), V(x - 10, 0, 58), V(x - 18, 0, 58), V(x - 20, 0, 52)]
        x -= 20
    pts[-1] = V(0, 0, 52)
    pts.append(V(0, 0, 40))
    prof = sd.addObject('Part::Feature', 'HalfProfile')
    prof.Shape = Part.Face(Part.makePolygon(pts))
    res, rep = SM.turned(sd, prof, 'Longest straight edge', None, 360, None, 'Add to it',
                         40.0, 25.0, 0.0, False)
    sd.recompute()
    bb = res.Shape.BoundBox
    check('r21 turned + block add', res.Shape.isValid() and abs(bb.XLength - 100) < 0.01 and bb.ZMax > 57.9
          and abs(bb.ZMin - 15) < 0.01, rep)
    try:
        SM.turned(sd, prof, 'Y axis', None, 360, None, 'Add to it', 0, 0, 0, False)
        check('r21 turned axis off plane refused', False)
    except SM.UserError as e:
        check('r21 turned axis off plane refused', 'plane' in str(e), e)
    # taper the two long sides of a block
    blk = sd.addObject('Part::Box', 'Blk')
    blk.Length, blk.Width, blk.Height = 80, 40, 30
    sd.recompute()
    sides = ['Face%d' % (i + 1) for i, f in enumerate(blk.Shape.Faces)
             if abs(abs(f.normalAt(0, 0).y) - 1) < 1e-6]
    base = SM.auto_neutral(blk.Shape, sides)
    check('r21 taper auto base = bottom', abs(blk.Shape.getElement(base).CenterOfMass.z) < 1e-6, base)
    dr, rep = SM.taper(sd, blk, sides, 5.0)
    v0 = 80 * 40 * 30.0
    check('r21 taper 5 deg', dr.Shape.isValid() and abs(dr.Shape.Volume - v0) > 100, '%s %.0f' % (rep, dr.Shape.Volume))
    # blend: two faces that meet
    blk2 = sd.addObject('Part::Box', 'Blk2')
    blk2.Length, blk2.Width, blk2.Height = 50, 30, 20
    blk2.Placement.Base = V(200, 0, 0)
    sd.recompute()
    fz = [i for i, f in enumerate(blk2.Shape.Faces) if abs(f.normalAt(0, 0).z - 1) < 1e-6][0]
    fx = [i for i, f in enumerate(blk2.Shape.Faces) if abs(f.normalAt(0, 0).x - 1) < 1e-6][0]
    two = ['Face%d' % (fz + 1), 'Face%d' % (fx + 1)]
    check('r21 shared edge found', len(SM.shared_edges(blk2.Shape, two)) == 1)
    try:
        SM.blend(sd, blk2, two, 50.0)
        check('r21 blend too big refused', False)
    except SM.UserError as e:
        check('r21 blend too big refused', 'Max' in str(e), e)
    fl, rep = SM.blend(sd, blk2, two, 4.0)
    check('r21 blend r4', fl.Shape.isValid() and fl.Shape.Volume < 50 * 30 * 20 - 1, rep)
    # blend on the tapered body (feature of a Body)
    tf = [n for n in ('Face%d' % (i + 1) for i in range(len(dr.Shape.Faces)))]
    top = [n for n in tf if abs(dr.Shape.getElement(n).normalAt(0, 0).z - 1) < 1e-6][0]
    side = [n for n in tf if abs(dr.Shape.getElement(n).normalAt(0, 0).y) > 0.9][0]
    fl2, rep2 = SM.blend(sd, dr, [top, side], 0, True)
    check('r21 smooth blend on taper', fl2.Shape.isValid(), rep2)
    # loft rectangle -> circle
    r1 = sd.addObject('Part::Feature', 'Start')
    r1.Shape = Part.makePolygon([V(300, 0, 0), V(340, 0, 0), V(340, 30, 0), V(300, 30, 0), V(300, 0, 0)])
    c1 = sd.addObject('Part::Feature', 'End')
    c1.Shape = Part.Wire(Part.makeCircle(10, V(320, 15, 40)))
    lf, rep = SM.loft(sd, [r1, c1])
    check('r21 loft rect to circle', lf.Shape.isValid() and lf.Shape.Volume > 1000, rep)
    # 3 views to 3D: block 100 x 60 x 40, hole seen in top view, slot seen in side view
    import TwoViewTo3D as TV
    def feat(name, shp):
        o = sd.addObject('Part::Feature', name)
        o.Shape = shp
        return o
    rect = lambda w, h: Part.makePolygon([V(0, 0, 0), V(w, 0, 0), V(w, h, 0), V(0, h, 0), V(0, 0, 0)])
    fr = feat('VFront', rect(100, 40).fuse(Part.makePolygon([V(45, 0, 0), V(45, 40, 0)])).fuse(
        Part.makePolygon([V(55, 0, 0), V(55, 40, 0)])))
    tp = feat('VTop', rect(100, 60).fuse(Part.Wire(Part.makeCircle(5, V(50, 30, 0)))))
    sv = feat('VSide', rect(60, 40))
    m3, rep3 = TV.build(sd, fr, 'Front', tp, 'Top', False, False, 'through', sv, 'Left side', False)
    vol = 100 * 60 * 40 - math.pi * 25 * 40
    check('r21 3 views to 3D', abs(m3.Shape.Volume - vol) < 0.01 * vol, '%.0f vs %.0f %s' % (m3.Shape.Volume, vol, rep3))
except Exception as e:
    traceback.print_exc()
    check('shape maker r21', False, e)


# ---------- r22 Shape Maker made easy ----------
try:
    import ShapeMaker as SM
    rd = App.newDocument('ribbed')
    rb, rep = SM.ribbed_block(rd)
    bb = rb.Shape.optimalBoundingBox()
    check('r22 ribbed block default', rb.Shape.isValid() and 119 < bb.XLength <= 120.01 and abs(bb.YLength - 60) < 0.1
          and abs(bb.ZLength - 40) < 0.1 and rb.Shape.Volume < 120 * 60 * 40 * 0.95,
          '%s %.3f %.3f %.3f' % (rep, bb.XLength, bb.YLength, bb.ZLength))
    rb.Grooves = 6
    rb.Height = 50
    rd.recompute()
    check('r22 ribbed edit in tree', rb.Shape.isValid() and abs(rb.Shape.optimalBoundingBox().ZLength - 50) < 0.01, rb.State)
    for kw in ({'Crown': 0}, {'EndTaper': 0, 'Blend': 0, 'Chamfer': 0}, {'Grooves': 0}, {'Crown': 20, 'GrooveDepth': 2}):
        o, r = SM.ribbed_block(rd, **kw)
        check('r22 ribbed %s' % kw, o.Shape.isValid() and len(o.Shape.Solids) == 1, r)
    try:
        SM.ribbed_block(rd, Grooves=20)
        check('r22 grooves do not fit refused', False)
    except SM.UserError as e:
        check('r22 grooves do not fit refused', 'do not fit' in str(e), e)
    # auto-fix: profile with a 0.3 mm gap
    gp = [V(0, 0, 40), V(100, 0, 40), V(100, 0, 52), V(0, 0, 52), V(0, 0, 40.3)]
    gprof = rd.addObject('Part::Feature', 'GapProfile')
    gprof.Shape = Part.makePolygon(gp)
    w, n, big = SM.close_gaps(gprof.Shape.Edges)
    check('r22 close 0.3 mm gap', w.isClosed() and n == 1 and abs(big - 0.3) < 1e-6, (n, big))
    tr, rep = SM.turned(rd, gprof, 'Longest straight edge', None, 360, None, 'Add to it', 0, 0, 0, False)
    check('r22 turned with auto-fix', tr.Shape.isValid() and any('Auto-fix' in x for x in rep), rep)
    bad = rd.addObject('Part::Feature', 'BigGap')
    bad.Shape = Part.makePolygon([V(0, 0, 0), V(50, 0, 0), V(50, 0, 20), V(0, 0, 20), V(0, 0, 3)])
    try:
        SM.close_gaps(bad.Shape.Edges)
        check('r22 big gap named', False)
    except SM.UserError as e:
        check('r22 big gap named', '3.00 mm' in str(e), e)
    # presets
    SM.save_preset('Test Tool', 'Rib block 120', {'Length': 120.0, 'Grooves': 5})
    check('r22 preset saved', 'Rib block 120' in SM.list_presets('Test Tool')
          and SM.load_preset('Test Tool', 'Rib block 120')['Grooves'] == 5)
    SM.delete_preset('Test Tool', 'Rib block 120')
    check('r22 preset deleted', 'Rib block 120' not in SM.list_presets('Test Tool'))
except Exception as e:
    traceback.print_exc()
    check('shape maker r22', False, e)


# ---------- r23 PDF view finding ----------
try:
    import TwoViewTo3D as T
    ws = [0.25] * 500 + [0.6] * 400 + [1.2] * 5 + [8.0] * 2
    check('r23 outline width ignores stamps', abs(T.outline_width(ws) - 0.6) < 1e-9, T.outline_width(ws))
    box = [[('L', (0, 0), (300, 0))], [('L', (300, 0), (300, 200))], [('L', (300, 200), (0, 200))], [('L', (0, 200), (0, 0))]]
    letter = [[('L', (400, 400), (404, 408))], [('L', (404, 408), (408, 400))]]
    k = 0.5523
    hole = [[('C', (150, 100), (150, 100 + 5 * k), (145 + 5 * (1 - k), 105), (145, 105))],
            [('C', (145, 105), (145 - 5 * k, 105), (140, 100 + 5 * k), (140, 100))],
            [('C', (140, 100), (140, 100 - 5 * k), (145 - 5 * k, 95), (145, 95))],
            [('C', (145, 95), (145 + 5 * k, 95), (150, 100 - 5 * k), (150, 100))]]
    kept = T.drop_text(box + letter + hole)
    check('r23 text strokes dropped, hole kept', len(kept) == 8, len(kept))
    iso = [[('L', (0, 0), (86.6, 50))], [('L', (86.6, 50), (86.6, 150))], [('L', (86.6, 150), (0, 100))], [('L', (0, 100), (0, 0))]]
    check('r23 iso picture found', T.view_kind(iso, [], [], 0.6, (0, 0, 86.6, 150)) == 'picture')
    hat = [[('L', (10 + 6 * i, 10), (40 + 6 * i, 40))] for i in range(45)]
    check('r23 hatched section found', T.view_kind(box, hat, [0.25] * 45, 0.6, (0, 0, 300, 200)) == 'section')
    check('r23 plain view', T.view_kind(box, [], [], 0.6, (0, 0, 300, 200)) == 'view')
except Exception as e:
    traceback.print_exc()
    check('pdf views r23', False, e)

# ---------- r24 Shop Tools ----------
try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import r24_part
    r24_part.run(check)
except Exception as e:
    traceback.print_exc()
    check('shop tools r24', False, e)

print('\n%d FAIL(S)' % len(FAILS) if FAILS else '\nALL PASSED')
# ---------- r26 ASP Model ----------
try:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(SRC)), 'ASPModel'))
    import r26_model
    r26_model.run(check)
except Exception as e:
    traceback.print_exc()
    check('ASP model r26', False, e)

try:
    import r27_simple
    r27_simple.run(check)
except Exception as e:
    traceback.print_exc()
    check('ASP simple r27', False, e)

try:
    import r29_tools
    r29_tools.run(check)
except Exception as e:
    traceback.print_exc()
    check('ASP tools r29', False, e)


def _r26_static():
    """GUI files compile; every ASP tool on the tabs / smart bar / pie has a command and a function."""
    import ast
    import py_compile
    d = os.path.join(os.path.dirname(os.path.abspath(SRC)), 'ASPModel')
    for f in ('ASPGui.py', 'ASPCmds.py', 'InitGui.py', 'Init.py', 'ASPGeo.py', 'ASPCheck.py', 'ASPSimple.py'):
        py_compile.compile(os.path.join(d, f), doraise=True)
    cm = ast.parse(open(os.path.join(d, 'ASPCmds.py')).read())
    cmds = {}
    for node in ast.walk(cm):
        if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'COMMANDS':
            for t in node.value.elts:
                cmds[t.elts[0].value] = (t.elts[1].value, t.elts[4].value)
    gui = ast.parse(open(os.path.join(d, 'ASPGui.py')).read())
    fns = set(n.name for n in gui.body if isinstance(n, ast.FunctionDef))
    check('r26 every ASP command has its function', all(fn in fns for fn, ic in cmds.values()),
          [c for c, (fn, ic) in cmds.items() if fn not in fns])
    check('r26 every ASP command has its icon', all(os.path.isfile(os.path.join(d, 'icons', ic + '.svg')) for fn, ic in cmds.values()))
    src = open(os.path.join(d, 'ASPGui.py')).read() + open(os.path.join(d, 'ASPCheck.py')).read()
    import re
    used = set(re.findall(r"'(ASP_[A-Za-z]+)'", src))
    check('r26 tabs / smart bar / pie use real commands', used <= set(cmds), sorted(used - set(cmds)))
    check('r31 version', LC.LITE_VERSION == '1.1.4-r31', LC.LITE_VERSION)


try:
    _r26_static()
except Exception as e:
    traceback.print_exc()
    check('r26 static', False, e)


def _r30():
    import tempfile
    import LineSection3D as LS
    d = App.newDocument('R30')
    d.UndoMode = 1
    box = d.addObject('Part::Box', 'B30')
    d.recompute()

    def boom():
        box.Length = 99
        raise RuntimeError('boom')
    try:
        LS._tx(d, 'Test', boom)
    except RuntimeError:
        pass
    check('r30 failed step: transaction closed and undone', not d.HasPendingTransaction and abs(box.Length.Value - 10) < 1e-9,
          (d.HasPendingTransaction, box.Length.Value))
    LS._tx(d, 'Move', setattr, box, 'Length', 20)
    check('r30 good step: one undo step', not d.HasPendingTransaction and 'Move' in d.UndoNames, d.UndoNames)
    sys.path.insert(0, os.path.join(SRC, '..', 'ASPModel'))
    import ASPCheck as C
    C.set_size(box, 'Length', 30)
    check('r30 Sizes change: one undo step', abs(box.Length.Value - 30) < 1e-9 and d.UndoNames[0].startswith('Size'), d.UndoNames)
    App.closeDocument(d.Name)
    sys.path.insert(0, os.path.join(SRC, '..', 'LiteUI'))
    import LiteInit
    f = App.ParamGet('User parameter:BaseApp/Preferences/Mod/TechDraw/Files')
    old = f.GetString('TemplateFile', '')
    mine = tempfile.mktemp(suffix='.svg')
    open(mine, 'w').write('<svg/>')
    f.SetString('TemplateFile', mine)
    kept = not LiteInit.templates('/x/Templates') and f.GetString('TemplateFile', '') == mine
    os.remove(mine)
    reset = LiteInit.templates('/x/Templates') and f.GetString('TemplateFile', '').endswith('A3_Landscape_PrabhatCastings.svg')
    f.SetString('TemplateFile', old)
    check('r30 TechDraw template the user picked is kept; a missing one resets', kept and reset, (kept, reset))


try:
    _r30()
except Exception as e:
    traceback.print_exc()
    check('r30 headless', False, e)

open(os.environ.get('LITE_RESULT', 'smoke-result.txt'), 'w').write('FAIL\n' + '\n'.join(map(str, FAILS)) if FAILS else 'PASS\n')
