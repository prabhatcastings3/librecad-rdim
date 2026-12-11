# r26 ASP Model checks (run from smoke.py, or alone: freecadcmd r26_model.py)
import os
import sys
import math
import tempfile
import traceback
import FreeCAD as App
import Part
from FreeCAD import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(HERE, '..', 'QuickSection'), os.path.join(HERE, '..', 'ASPModel')):
    _p = os.path.abspath(_p)
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _close(a, b, tol=1e-3):
    return abs(a - b) <= tol * max(1.0, abs(b))


def _face_at(shape, normal, pick=max):
    """Name of the flat face with this normal, farthest along it."""
    best = None
    for i, f in enumerate(shape.Faces):
        try:
            u0, u1, v0, v1 = f.ParameterRange
            n = f.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
        except Exception:
            continue
        if n.dot(normal) > 0.999:
            d = f.CenterOfMass.dot(normal)
            if best is None or d > best[0]:
                best = (d, 'Face%d' % (i + 1))
    return best[1]


def _block_body(doc, L=100.0, W=60.0, H=40.0, name='Blk'):
    import ASPGeo as G
    b = doc.addObject('Part::Feature', name)
    b.Shape = Part.makeBox(L, W, H)
    body = G.auto_body(doc, b)
    doc.recompute()
    return body


def run(check):
    import ShapeMaker as SM
    import ASPGeo as G
    import ASPCheck as C

    def T(name, fn):
        try:
            fn()
        except Exception as e:
            traceback.print_exc()
            check('r26 ' + name, False, '%s: %s' % (type(e).__name__, e))

    doc = App.newDocument('r26')

    # 1. Auto Body: Shape Maker part becomes the base feature, sketch on its face needs no copy
    def t_auto_body():
        o, rep = SM.ribbed_block(doc, None, body=True)
        b = G.body_of(o)
        check('r26 auto body: ribbed block is base feature', b is not None and b.BaseFeature == o and b.Tip is not None,
              b.Label if b else 'no body')
        top = _face_at(b.Tip.Shape, V(0, 0, -1))   # bottom face is flat
        sk, b2 = G.new_sketch_on_face(doc, b.Tip, top)
        sup = getattr(sk, 'AttachmentSupport', None) or getattr(sk, 'Support', None)
        check('r26 auto body: sketch on base face, same body', b2 == b and sup and sup[0][0] == b.Tip and G.body_of(sk) == b)
        loose = doc.addObject('Part::Feature', 'Loose')
        loose.Shape = Part.makeBox(30, 30, 30, V(300, 0, 0))
        doc.recompute()
        sk2, b3 = G.new_sketch_on_face(doc, loose, 'Face6')
        check('r26 auto body: outside solid wrapped (no copy dialog)', b3.BaseFeature == loose and G.body_of(sk2) == b3)
        n = G.project_face_edges(sk2, b3.Tip, 'Face6')
        check('r26 snap to edges: 4 edges projected', n == 4, n)
        G.add_polyline(sk2, [(0, 0), (10, 0), (10, 10)], close=False)
        sk2.addGeometry(Part.LineSegment(V(10, 10.3, 0), V(0, 0.2, 0)), False)
        joined = G.auto_close(sk2, 0.5)
        doc.recompute()
        check('r26 easy sketch: auto close joins gaps', joined == 2 and not G.open_ends(sk2), joined)
        p = G.parse_point('50<17', (10, 0))
        check('r26 typed point length<angle', _close(p[0], 10 + 50 * math.cos(math.radians(17))) and _close(p[1], 50 * math.sin(math.radians(17))))
        check('r26 typed point @dx,dy', G.parse_point('@5,-2', (1, 1)) == (6.0, -1.0))
    T('auto body', t_auto_body)

    # 2. Direction picker
    def t_direction():
        kw = dict(grooves=2, pitch=12.0)
        a = SM.ribbed_shape(120, 60, 40, along='Length', **kw)
        b = SM.ribbed_shape(120, 60, 40, along='Width', **kw)
        c = SM.ribbed_shape(60, 120, 40, along='Length', **kw)
        bb = b.optimalBoundingBox()
        check('r26 direction: Width keeps L x W box', abs(bb.XLength - 120) < 0.5 and abs(bb.YLength - 60) < 0.5
              and abs(bb.XMin) < 0.5 and abs(bb.YMin + 30) < 0.5, '%s' % bb)
        check('r26 direction: Width = same part turned', _close(b.Volume, c.Volume) and not _close(a.Volume, b.Volume, 1e-6))
        # crown runs along Y now: the top centre line along Y is straight (same height at both ends)
        o, rep = SM.ribbed_block(doc, None, RunsAlong='Width', Grooves=0, EndTaper=0, Blend=0, Chamfer=0)
        s = o.Shape
        zline = [s.common(Part.makeBox(1, 1, 100, V(59.5, y, -1))).BoundBox.ZMax for y in (-20, 0, 20)]
        zx = [s.common(Part.makeBox(1, 1, 100, V(x, -0.5, -1))).BoundBox.ZMax for x in (10, 60, 110)]
        check('r26 direction: curve runs along width', max(zline) - min(zline) < 1e-3 and zx[1] - zx[0] > 1, '%s %s' % (zline, zx))
        check('r26 direction: old default Length', o.RunsAlong == 'Width' and SM.ribbed_block(doc, None)[0].RunsAlong == 'Length')
        # an r25 file (no RunsAlong) opens as before
        d0 = App.newDocument('r25file')
        old, rep = SM.ribbed_block(d0, None)
        v_old = old.Shape.Volume
        old.removeProperty('RunsAlong')
        old_name = old.Name
        fn = os.path.join(tempfile.mkdtemp(), 'r25.FCStd')
        d0.saveAs(fn)
        App.closeDocument(d0.Name)
        d3 = App.openDocument(fn)
        o3 = d3.getObject(old_name)
        o3.touch()
        d3.recompute()
        check('r26 direction: old file opens, Length kept', getattr(o3, 'RunsAlong', None) == 'Length' and _close(o3.Shape.Volume, v_old))
        App.closeDocument(d3.Name)
        App.setActiveDocument(doc.Name)
        ar = SM.arrow_shape(120, 60, 40, 'Width')
        check('r26 direction: preview arrow along Y', ar.BoundBox.YLength > ar.BoundBox.XLength)
    T('direction', t_direction)

    # 3a. End cut 17 deg and inset 26.416
    def t_endcut():
        body = _block_body(doc, 100, 60, 40)
        v0 = body.Shape.Volume
        end = _face_at(body.Tip.Shape, V(1, 0, 0))
        f = G.end_cut(body, end, angle=17.0)
        doc.recompute()
        want = 0.5 * 40 * 40 * math.tan(math.radians(17)) * 60
        check('r26 end cut 17 deg', _close(v0 - body.Shape.Volume, want), '%.2f vs %.2f' % (v0 - body.Shape.Volume, want))
        check('r26 history: Cut end 17', 'Cut end 17' in C.describe(f), C.describe(f))
        body2 = _block_body(doc, 100, 60, 40, 'Blk2')
        f2 = G.end_cut(body2, _face_at(body2.Tip.Shape, V(1, 0, 0)), inset=26.416)
        doc.recompute()
        check('r26 end cut inset 26.416', _close(100 * 60 * 40 - body2.Shape.Volume, 0.5 * 40 * 26.416 * 60))
        check('r26 end cut top length', _close(body2.Shape.BoundBox.XMax, 100) and
              _close(max(v.Point.x for v in body2.Shape.Vertexes if v.Point.z > 39.99), 100 - 26.416))
        sizes = C.key_sizes(f2)
        check('r26 sizes list for edit', any(p == 'Inset' for p, l, v, u in sizes))
        ok = C.set_size(f2, 'Inset', 10.0)
        check('r26 edit size recompute', ok and _close(100 * 60 * 40 - body2.Shape.Volume, 0.5 * 40 * 10 * 60))
    T('end cut', t_endcut)

    # 3b. Slot / pocket / step
    def t_slot():
        body = _block_body(doc, 200, 100, 50, 'SlotBlk')
        v0 = body.Shape.Volume
        top = _face_at(body.Tip.Shape, V(0, 0, 1))
        G.slot(body, top, 'Pocket', Length=60, Width=20, Depth=10)
        doc.recompute()
        check('r26 pocket by size', _close(v0 - body.Shape.Volume, 60 * 20 * 10))
        v1 = body.Shape.Volume
        top = _face_at(body.Tip.Shape, V(0, 0, 1))
        G.slot(body, top, 'Slot (round ends)', Length=40, Width=14, Depth=5, X=-60)
        doc.recompute()
        check('r26 slot round ends', _close(v1 - body.Shape.Volume, (26 * 14 + math.pi * 49) * 5), v1 - body.Shape.Volume)
        v2 = body.Shape.Volume
        top = _face_at(body.Tip.Shape, V(0, 0, 1))
        G.slot(body, top, 'Step at edge', Length=0, Width=15, Depth=8, StepSide='Right')
        doc.recompute()
        check('r26 step at edge', _close(v2 - body.Shape.Volume, 15 * 100 * 8), v2 - body.Shape.Volume)
    T('slot', t_slot)

    # 3c. Groove by section along a line
    def t_groove():
        body = _block_body(doc, 100, 60, 40, 'GrvBlk')
        v0 = body.Shape.Volume
        ln = doc.addObject('Part::Feature', 'GrooveLine')
        ln.Shape = Part.LineSegment(V(0, 30, 40), V(100, 30, 40)).toShape()
        doc.recompute()
        g = G.groove(body, path=(ln, ['Edge1']), Profile='V', Width=10, Depth=5)
        doc.recompute()
        check('r26 groove V along line', _close(v0 - body.Shape.Volume, 0.5 * 10 * 5 * 100, 1e-2), v0 - body.Shape.Volume)
        v1 = body.Shape.Volume
        g.Profile = 'Square'
        doc.recompute()
        check('r26 groove square (edit)', _close(v0 - body.Shape.Volume, 10 * 5 * 100, 1e-2), v0 - body.Shape.Volume)
        body2 = _block_body(doc, 100, 60, 40, 'GrvBlk2')
        e = None
        for i, ed in enumerate(body2.Tip.Shape.Edges):
            m = G.edge_mid(ed)
            if abs(m.z - 40) < 1e-6 and abs(m.y - 60) < 1e-6:
                e = 'Edge%d' % (i + 1)
        G.groove(body2, edge=e, Profile='Square', Width=10, Depth=4)
        doc.recompute()
        check('r26 groove along part edge (rebate)', _close(100 * 60 * 40 - body2.Shape.Volume, 5 * 4 * 100, 1e-2),
              100 * 60 * 40 - body2.Shape.Volume)
    T('groove', t_groove)

    # 4. Holes & bolt pattern
    def t_holes():
        th = G.parse_thread('1.25-7 UNC')
        check('r26 thread 1.25-7 UNC', _close(th['tap'], 1.1094 * 25.4, 1e-3) and _close(th['major'], 31.75), th)
        check('r26 thread 1-1/4-7 same', _close(G.parse_thread('1-1/4-7')['tap'], th['tap']))
        check('r26 thread M12', G.parse_thread('M12')['tap'] == 10.2 and G.parse_thread('M12x1.25')['tap'] == 10.75)
        body = _block_body(doc, 200, 150, 50, 'HoleBlk')
        v0 = body.Shape.Volume
        top = _face_at(body.Tip.Shape, V(0, 0, 1))
        h = G.holes(body, top, HoleType='Drilled', Diameter=10, Through=True, CountX=2, CountY=2, PitchX=38.1, PitchY=101.6)
        doc.recompute()
        check('r26 hole pattern 2x2 at 38.1 x 101.6', _close(v0 - body.Shape.Volume, 4 * math.pi * 25 * 50, 1e-4),
              v0 - body.Shape.Volume)
        xs = sorted(set(round(f.Surface.Center.x, 3) for f in body.Shape.Faces if 'Cylinder' in type(f.Surface).__name__))
        check('r26 hole pattern spacing', len(xs) == 2 and _close(xs[1] - xs[0], 38.1), xs)
        check('r26 history: 4 holes', C.describe(h).startswith('4 holes'), C.describe(h))
        v1 = body.Shape.Volume
        top = _face_at(body.Tip.Shape, V(0, 0, 1))
        h2 = G.holes(body, top, HoleType='Tapped', Thread='1.25-7 UNC', Depth=30, DrillPoint=False, Positions='60,0')
        doc.recompute()
        r = 1.1094 * 25.4 / 2
        check('r26 tapped 1.25-7 UNC drill', _close(v1 - body.Shape.Volume, math.pi * r * r * 30, 1e-3), C.describe(h2))
        v2 = body.Shape.Volume
        top = _face_at(body.Tip.Shape, V(0, 0, 1))
        G.holes(body, top, HoleType='Counterbore', Diameter=11, CBoreDia=18, CBoreDepth=11, Through=True, Positions='-70,-50')
        doc.recompute()
        want = math.pi * 5.5 ** 2 * (50 - 11) + math.pi * 81 * 11
        check('r26 counterbore hole', _close(v2 - body.Shape.Volume, want, 1e-3), v2 - body.Shape.Volume)
        v3 = body.Shape.Volume
        top = _face_at(body.Tip.Shape, V(0, 0, 1))
        G.holes(body, top, HoleType='Helicoil core', Thread='1.25-7 UNC', Depth=20, DrillPoint=False, Positions='-60,40')
        doc.recompute()
        hd = G.parse_thread('1.25-7 UNC')['helicoil']
        check('r26 helicoil core', hd > 31.75 and _close(v3 - body.Shape.Volume, math.pi * (hd / 2) ** 2 * 20, 1e-3), hd)
    T('holes', t_holes)

    # 6. Finish tools
    def t_finish():
        body = _block_body(doc, 100, 60, 40, 'RadBlk')
        top = body.Tip.Shape
        skip = [n for n in ('Edge%d' % (i + 1) for i in range(len(top.Edges)))
                if abs(G.edge_mid(top.getElement(n)).z) < 1e-6][:4]
        ra = G.radius_all(body, 3.0, skip)
        doc.recompute()
        s = body.Shape
        nb = [f for f in s.Faces if 'Cylinder' in type(f.Surface).__name__ or 'Sphere' in type(f.Surface).__name__]
        check('r26 radius all edges', s.isValid() and len(nb) >= 8 and s.Volume < 100 * 60 * 40, '%d round faces' % len(nb))
        ra.Radius = 50
        doc.recompute()
        check('r26 radius too big is reported', C.is_failed(ra))
        ra.Radius = 3
        doc.recompute()

        body2 = _block_body(doc, 100, 60, 40, 'ShellBlk')
        top = _face_at(body2.Tip.Shape, V(0, 0, 1))
        sh = G.shell(body2, 5.0, [top])
        bb = body2.Shape.BoundBox
        want = 100 * 60 * 40 - 90 * 50 * 35
        check('r26 shell 5 mm open top', _close(body2.Shape.Volume, want, 1e-3) and _close(bb.XLength, 100),
              '%.1f vs %.1f' % (body2.Shape.Volume, want))

        body3 = _block_body(doc, 100, 60, 40, 'DraftBlk')
        d = G.casting_draft(body3, 3.0)
        bb = body3.Shape.BoundBox
        check('r26 draft for casting', body3.Shape.isValid() and body3.Shape.Volume < 100 * 60 * 40 - 1 and
              (_close(bb.XLength, 100, 1e-6) or bb.XLength > 100), '%.1f, %s' % (body3.Shape.Volume, bb))

        # rib in the corner of an L bracket
        b = doc.addObject('Part::Feature', 'LBracket')
        b.Shape = Part.makeBox(100, 60, 10).fuse(Part.makeBox(100, 10, 60)).removeSplitter()
        body4 = G.auto_body(doc, b)
        ln = doc.addObject('Part::Feature', 'RibLine')
        ln.Shape = Part.LineSegment(V(50, 10, 50), V(50, 50, 10)).toShape()
        doc.recompute()
        v0 = body4.Shape.Volume
        G.rib(body4, (ln, ['Edge1']), 8.0)
        doc.recompute()
        check('r26 rib', _close(body4.Shape.Volume - v0, 0.5 * 40 * 40 * 8, 1e-3), body4.Shape.Volume - v0)

        body5 = _block_body(doc, 50, 60, 40, 'HalfBlk')
        G.mirror_half(body5, 'YZ plane (X=0)')
        doc.recompute()
        check('r26 mirror half', _close(body5.Shape.Volume, 2 * 50 * 60 * 40) and _close(body5.Shape.BoundBox.XMin, -50))
    T('finish', t_finish)

    # 8. Push / pull
    def t_pushpull():
        body = _block_body(doc, 100, 60, 40, 'PPBlk')
        top = _face_at(body.Tip.Shape, V(0, 0, 1))
        pp = G.push_pull(body, top, 10.0)
        doc.recompute()
        check('r26 pull +10', _close(body.Shape.Volume, 100 * 60 * 50) and _close(body.Shape.BoundBox.ZMax, 50))
        pp.Distance = -5
        doc.recompute()
        check('r26 push -5', _close(body.Shape.Volume, 100 * 60 * 35))
    T('push pull', t_pushpull)

    # 11. Library, pads
    def t_library():
        body = _block_body(doc, 200, 150, 50, 'LibBlk')
        v0 = body.Shape.Volume
        top = _face_at(body.Tip.Shape, V(0, 0, 1))
        fp = C.place_from_library('Riser pad', body, top)
        doc.recompute()
        check('r26 library riser pad', _close(body.Shape.Volume - v0, math.pi * 40 ** 2 * 15, 1e-3))
        top = _face_at(body.Tip.Shape, V(0, 1, 0))
        lug = C.place_from_library('Lifting lug', body, top)
        doc.recompute()
        check('r26 library lifting lug', not C.is_failed(lug) and body.Shape.BoundBox.YMax > 150 + 60, body.Shape.BoundBox)
        top = _face_at(body.Tip.Shape, V(0, 0, 1))
        hc = C.place_from_library('Helicoil core 1.25-7 UNC', body, top, x=60, y=30)
        doc.recompute()
        check('r26 library helicoil core', not C.is_failed(hc) and 'helicoil' in C.describe(hc), C.describe(hc))
        n = C.save_to_library('My holes test', hc)
        check('r26 library save own', 'My holes test' in C.library())
        C.delete_from_library(n)
    T('library', t_library)

    # 16. Booleans, patterns, sweep, loft, revolve, thread, pipe, surface
    def t_complex():
        b1 = _block_body(doc, 100, 100, 20, 'BoolA')
        c = doc.addObject('Part::Feature', 'Cyl')
        c.Shape = Part.makeCylinder(20, 50, V(50, 50, -10))
        b2 = G.auto_body(doc, c)
        doc.recompute()
        G.combine(b1, b2, 'Subtract')
        doc.recompute()
        check('r26 subtract body', _close(b1.Shape.Volume, 100 * 100 * 20 - math.pi * 400 * 20, 1e-4))
        b3 = _block_body(doc, 100, 100, 20, 'BoolB')
        G.combine(b3, b2, 'Keep common')
        doc.recompute()
        check('r26 intersect body', _close(b3.Shape.Volume, math.pi * 400 * 20, 1e-4))

        body = _block_body(doc, 200, 60, 20, 'PatBlk')
        top = _face_at(body.Tip.Shape, V(0, 0, 1))
        h = G.holes(body, top, Diameter=10, Through=True, PosFrom='Face corner', Positions='20,30')
        v1 = body.Shape.Volume
        G.pattern(body, h, 'Linear', Count=4, Spacing=40, Direction='X')
        doc.recompute()
        check('r26 linear pattern', _close(v1 - body.Shape.Volume, 3 * math.pi * 25 * 20, 1e-4), v1 - body.Shape.Volume)
        v2 = body.Shape.Volume
        G.pattern(body, h, 'Polar', Count=2, Direction='Z', Centre=V(100, 30, 0), TotalAngle=360)
        doc.recompute()
        check('r26 polar pattern', _close(v2 - body.Shape.Volume, math.pi * 25 * 20, 1e-4))

        c1 = doc.addObject('Part::Circle', 'C1')
        c1.Radius = 10
        c2 = doc.addObject('Part::Circle', 'C2')
        c2.Radius = 20
        c2.Placement.Base = V(0, 0, 50)
        doc.recompute()
        lf = G.loft(doc, [c1, c2])
        doc.recompute()
        want = math.pi * 50 / 3 * (100 + 200 + 400)
        check('r26 loft', _close(lf.Shape.Volume, want, 1e-3) and G.body_of(lf) is not None, lf.Shape.Volume)
        c3 = doc.addObject('Part::Circle', 'C3')
        c3.Radius = 5
        path = doc.addObject('Part::Feature', 'SweepPath')
        path.Shape = Part.LineSegment(V(0, 0, 0), V(0, 0, 80)).toShape()
        c3.Placement.Base = V(300, 0, 0)
        path.Placement.Base = V(300, 0, 0)
        doc.recompute()
        sw = G.sweep(doc, [c3], path, ['Edge1'])
        doc.recompute()
        check('r26 sweep', _close(sw.Shape.Volume, math.pi * 25 * 80, 1e-3), sw.Shape.Volume)
        prof = doc.addObject('Part::Feature', 'RevProf')
        prof.Shape = Part.Face(Part.makePolygon([V(10, 0, 0), V(20, 0, 0), V(20, 0, 30), V(10, 0, 30), V(10, 0, 0)]))
        doc.recompute()
        rv = G.revolve(doc, prof)
        doc.recompute()
        check('r26 revolve', _close(rv.Shape.Volume, math.pi * (400 - 100) * 30, 1e-3))
        th = G.thread(doc, 'M10', 10.0)
        doc.recompute()
        check('r26 thread M10', th.Shape.isValid() and math.pi * 4.19 ** 2 * 10 < th.Shape.Volume < math.pi * 25 * 10,
              th.Shape.Volume)
        pl = doc.addObject('Part::Feature', 'PipePath')
        pl.Shape = Part.Wire([Part.LineSegment(V(0, 0, 0), V(100, 0, 0)).toShape()])
        doc.recompute()
        pp = G.pipe(doc, pl, ['Edge1'], 20, 14)
        doc.recompute()
        check('r26 pipe', _close(pp.Shape.Volume, math.pi * (100 - 49) * 100, 1e-3))
        l1 = doc.addObject('Part::Feature', 'Crv1')
        l1.Shape = Part.LineSegment(V(0, 0, 0), V(100, 0, 0)).toShape()
        l2 = doc.addObject('Part::Feature', 'Crv2')
        l2.Shape = Part.LineSegment(V(0, 50, 10), V(100, 50, 10)).toShape()
        doc.recompute()
        sf = G.curve_surface(doc, [l1, l2], 'Auto', 2.0)
        doc.recompute()
        area = 100 * math.hypot(50, 10)
        check('r26 surface from curves -> solid', sf.Shape.Solids and _close(sf.Shape.Volume, area * 2, 1e-2), sf.Shape.Volume)
    T('complex', t_complex)

    # 13. Check & Fix
    def t_check():
        d2 = App.newDocument('r26check')
        import Sketcher
        sk = d2.addObject('Sketcher::SketchObject', 'OpenSketch')
        G.add_polyline(sk, [(0, 0), (50, 0), (50, 30), (0, 30)])
        sk.addGeometry(Part.LineSegment(V(0, 30, 0), V(0, 0.4, 0)), False)
        sk.addConstraint(Sketcher.Constraint('Coincident', 2, 2, 3, 1))
        d2.recompute()
        loose = d2.addObject('Part::Feature', 'LooseSolid')
        loose.Shape = Part.makeBox(10, 10, 10, V(200, 0, 0))
        thin = d2.addObject('Part::Feature', 'ThinPart')
        thin.Shape = Part.makeBox(100, 60, 40).cut(Part.makeBox(98.5, 50, 30, V(0, 5, 10)))
        d2.recompute()
        b = G.auto_body(d2, thin)
        d2.recompute()
        iss = C.check(d2, thin=3.0)
        kinds = [i.kind for i in iss]
        check('r26 check finds open sketch', 'open sketch' in kinds, iss)
        check('r26 check finds solid outside body', any(i.kind == 'outside body' and i.obj == loose for i in iss))
        tw = [i for i in iss if i.kind == 'thin wall']
        check('r26 check finds thin wall 1.5', tw and '1.50 mm' in tw[0].text, [i.text for i in tw])
        res = C.fix_all(iss)
        d2.recompute()
        iss2 = C.check(d2, thin=3.0)
        kinds2 = [i.kind for i in iss2]
        check('r26 fix closes sketch + wraps solid', 'open sketch' not in kinds2 and 'outside body' not in kinds2, iss2)
        hist = C.history(d2)
        check('r26 history lists bodies', any('Base shape' in t for o, t, f, bl in hist), [t for o, t, f, bl in hist])
        App.closeDocument(d2.Name)
    T('check', t_check)

    # 19. Import & fix (STL -> solid, STEP)
    def t_import():
        tmp = tempfile.mkdtemp()
        stl = os.path.join(tmp, 'box.stl')
        box = Part.makeBox(20, 30, 40)
        mesh = box.tessellate(0.1)
        with open(stl, 'w') as fh:
            fh.write('solid box\n')
            for a, b, c in mesh[1]:
                p = [mesh[0][a], mesh[0][b], mesh[0][c]]
                fh.write(' facet normal 0 0 0\n  outer loop\n')
                for q in p:
                    fh.write('   vertex %f %f %f\n' % (q.x, q.y, q.z))
                fh.write('  endloop\n endfacet\n')
            fh.write('endsolid box\n')
        tris = G.read_stl(stl)
        check('r26 stl reader', len(tris) == 12, len(tris))
        objs, notes = G.import_file(doc, stl)
        o = objs[0]
        check('r26 import STL -> solid', o.Shape.Solids and _close(o.Shape.Volume, 24000, 1e-3) and G.body_of(o) is not None,
              notes)
        stp = os.path.join(tmp, 'p.step')
        Part.makeCylinder(10, 20).exportStep(stp)
        objs, notes = G.import_file(doc, stp)
        check('r26 import STEP + repair', objs[0].Shape.isValid() and _close(objs[0].Shape.Volume, math.pi * 100 * 20, 1e-3))
    T('import', t_import)

    # 10, 17. Drawing numbers and command search
    def t_text():
        check('r26 parse dim', C.parse_dim('\u00d825.4') == 25.4 and C.parse_dim('2X \u00d810') == 10 and C.parse_dim('R12') == 12
              and C.parse_dim('1.250', inch=True) == 31.75 and C.parse_dim('45\u00b0', inch=True) == 45
              and C.parse_dim('26.416\u00b10.1') == 26.416 and C.parse_dim('1-1/4', True) == 31.75
              and C.parse_dim('1/2-13 UNC') is None)
        tmp = tempfile.mkdtemp()
        p = os.path.join(tmp, 't.dxf')
        with open(p, 'w') as fh:
            fh.write('0\nSECTION\n2\nENTITIES\n0\nTEXT\n8\n0\n10\n12.5\n20\n30\n40\n3.5\n1\n%%c25.4\n'
                     '0\nDIMENSION\n8\n0\n10\n0\n20\n0\n11\n50\n21\n5\n42\n101.6\n1\n<>\n0\nENDSEC\n0\nEOF\n')
        tx = C.dxf_texts(p)
        check('r26 dxf texts', ('\u00d825.4', 12.5, 30.0) in tx and any(t == '101.6' for t, x, y in tx), tx)
        items = [('ASP_Holes', 'Holes & Bolt Pattern', 'Drill, tap ...'), ('ASP_EndCut', 'End Cut', 'angle'),
                 ('PartDesign_Hole', 'Hole', 'PD hole'), ('ASP_Shell', 'Shell', 'hollow')]
        r = C.rank_commands('hol', items)
        check('r26 command search', r and set(r[:2]) == {'ASP_Holes', 'PartDesign_Hole'} and 'ASP_EndCut' not in r, r)
        check('r26 command search words', C.rank_commands('end cut', items)[0] == 'ASP_EndCut')
        check('r26 smart toolbar kinds', C.selection_kind([]) == 'none' and 'ASP_PushPull' in C.CONTEXT['face'])
    T('text', t_text)

    # 12. history marks failed
    def t_history():
        hist = C.history(doc)
        texts = [t for o, t, f, b in hist]
        check('r26 history plain English', any(t.startswith('Cut end 17') for t in texts) and any('holes' in t for t in texts),
              texts[:12])
        check('r26 history no failed', not [t for o, t, f, b in hist if f], [t for o, t, f, b in hist if f])
    T('history', t_history)

    try:
        App.closeDocument(doc.Name)
    except Exception:
        pass


if __name__ == '__main__':
    FAILS = []

    def _check(name, cond, detail=''):
        print('%s  %s  %s' % ('PASS' if cond else 'FAIL', name, detail))
        if not cond:
            FAILS.append(name)
    run(_check)
    print('R26 RESULT: %s' % ('PASS' if not FAILS else 'FAIL ' + ', '.join(FAILS)))
    open(os.environ.get('LITE_RESULT', '/tmp/r26-result.txt'), 'w').write('PASS\n' if not FAILS else 'FAIL\n' + '\n'.join(FAILS))
