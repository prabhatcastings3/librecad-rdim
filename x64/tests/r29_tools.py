# r29 checks: slanted pocket, groove shapes along a drawing, chamfer all, size-only change,
# typed length / arc by radius, mm only (run from smoke.py)
import math
import os
import sys
import FreeCAD as App
from FreeCAD import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(HERE, '..', 'QuickSection'), os.path.join(HERE, '..', 'ASPModel')):
    _p = os.path.abspath(_p)
    if _p not in sys.path:
        sys.path.insert(0, _p)


def run(check):
    import ASPGeo as G
    from r26_model import _face_at, _block_body

    def T(name, fn):
        try:
            fn()
        except Exception as e:
            import traceback
            traceback.print_exc()
            check(name, False, e)

    doc = App.newDocument('R29')
    try:
        # ---- pocket: straight, slanted, slanted + corner radius
        def pocket():
            body = _block_body(doc, 200, 120, 50, 'P1')
            v0 = body.Shape.Volume
            top = _face_at(body.Tip.Shape, V(0, 0, 1))
            p = G.slot(body, top, 'Pocket', Length=60, Width=40, Depth=10, X=0, Y=0)
            check('r29 pocket straight 60x40x10', abs(v0 - body.Shape.Volume - 24000) < 1, v0 - body.Shape.Volume)
            p.Slant = 10
            doc.recompute()
            t = 10 * math.tan(math.radians(10))
            want = 10 / 6.0 * (60 * 40 + (60 - 2 * t) * (40 - 2 * t) + 4 * (60 - t) * (40 - t))
            check('r29 pocket slant 10 deg volume', abs(v0 - body.Shape.Volume - want) < 1, (v0 - body.Shape.Volume, want))
            check('r29 pocket slant label', 'walls' in p.Proxy.describe(p), p.Proxy.describe(p))
            p.CornerRadius = 4
            doc.recompute()
            check('r29 pocket slant + corner radius valid', p.isValid() and body.Shape.isValid()
                  and v0 - body.Shape.Volume < want, v0 - body.Shape.Volume)
            p.Slant = 70
            doc.recompute()
            check('r29 pocket walls meet: plain error', not p.isValid())
        T('r29 pocket', pocket)

        # ---- grooves along a drawing on the top face
        def grooves():
            for shape, setv, area in (('Square', dict(Width=10, Depth=5), 50.0),
                                      ('Round (arc bottom)', dict(Radius=6, Depth=6), math.pi * 36 / 2),
                                      ('V', dict(VAngle=90, Depth=5), 25.0)):
                body = _block_body(doc, 200, 120, 50, 'G' + shape[0])
                v0 = body.Shape.Volume
                top = _face_at(body.Tip.Shape, V(0, 0, 1))
                sk, b = G.new_sketch_on_face(doc, body.Tip, top)
                inv = sk.getGlobalPlacement().inverse()
                a, c = inv.multVec(V(40, 60, 50)), inv.multVec(V(160, 60, 50))
                G.add_polyline(sk, [(a.x, a.y), (c.x, c.y)])
                doc.recompute()
                vals = dict(Profile=shape, ExtendEnds=False)
                vals.update(setv)
                g = G.groove(body, path=(sk, []), **vals)
                cut = v0 - body.Shape.Volume
                check('r29 groove %s along a line' % shape.split()[0], g.isValid() and abs(cut - area * 120) < 0.01 * area * 120,
                      (cut, area * 120))
            # line + arc drawing: the section follows the whole drawing
            body = _block_body(doc, 200, 160, 50, 'GA')
            v0 = body.Shape.Volume
            top = _face_at(body.Tip.Shape, V(0, 0, 1))
            sk, b = G.new_sketch_on_face(doc, body.Tip, top)
            inv = sk.getGlobalPlacement().inverse()
            a, c = inv.multVec(V(30, 40, 50)), inv.multVec(V(100, 40, 50))
            ids = G.add_polyline(sk, [(a.x, a.y), (c.x, c.y)])
            d = (c.x - a.x, c.y - a.y)
            gid, epos, end, nd = G.add_arc(sk, (c.x, c.y), d, 40, 90, (ids[-1], 2))
            doc.recompute()
            g = G.groove(body, path=(sk, []), Profile='Square', Width=8, Depth=4, ExtendEnds=False)
            L = 70 + math.pi * 40 / 2
            cut = v0 - body.Shape.Volume
            check('r29 groove follows line + arc', g.isValid() and abs(cut - 32 * L) < 0.01 * 32 * L, (cut, 32 * L))
        T('r29 grooves', grooves)

        # ---- chamfer all + size-only change for chamfer / round
        def finish():
            body = _block_body(doc, 100, 60, 40, 'F1')
            v0 = body.Shape.Volume
            f = G.radius_all(body, 2, finish='Chamfer')
            check('r29 chamfer all edges', f.isValid() and f.Label.startswith('Chamfer all 2'), f.Label)
            v1 = body.Shape.Volume
            G.set_finish_size(f, 1)
            check('r29 chamfer size change 2 -> 1', abs(f.Radius.Value - 1) < 1e-9 and body.Shape.Volume > v1 and f.Label.startswith('Chamfer all 1'), f.Label)
            try:
                G.set_finish_size(f, 50)
                bad = False
            except G.UserError:
                bad = True
            check('r29 too big size taken back', bad and abs(f.Radius.Value - 1) < 1e-9 and f.isValid())
            for typ, prop, kind in (('PartDesign::Fillet', 'Radius', 'Round'), ('PartDesign::Chamfer', 'Size', 'Chamfer')):
                body2 = _block_body(doc, 100, 60, 40, 'F' + kind)
                top = _face_at(body2.Tip.Shape, V(0, 0, 1))
                sh = body2.Tip.Shape
                fe = [('Edge%d' % (i + 1)) for i, e in enumerate(sh.Edges) if any(e.isSame(x) for x in sh.getElement(top).Edges)]
                tip = body2.Tip
                o = body2.newObject(typ, kind)
                o.Base = (tip, fe)
                setattr(o, prop, 1.0)
                doc.recompute()
                G.set_finish_size(o, 3)
                check('r29 %s size change 1 -> 3' % kind, o.isValid() and abs(getattr(o, prop).Value - 3) < 1e-9 and G.finish_size(o)[0] == kind)
            check('r29 ready sizes', [s for k, s in G.READY_SIZES] == [0.5, 1.0, 2.0, 1.0, 2.0, 5.0])
        T('r29 finish', finish)

        # ---- typed drawing
        def typed():
            check('r29 typed length goes on', G.parse_step('50', (10, 0), (0, 1)) == ('line', (10.0, 50.0)))
            check('r29 typed arc', G.parse_step('R20<90') == ('arc', 20.0, 90.0) and G.parse_step('r5,-45') == ('arc', 5.0, -45.0))
            check('r29 typed point still works', G.parse_step('@10,5', (1, 1)) == ('line', (11.0, 6.0)))
            import Sketcher
            sk = doc.addObject('Sketcher::SketchObject', 'TA')
            gid, epos, end, nd = G.add_arc(sk, (0, 0), (1, 0), 10, 90)
            gid2, epos2, end2, nd2 = G.add_arc(sk, end, nd, 10, -90, (gid, epos))
            doc.recompute()
            check('r29 arc by radius ends right', abs(end[0] - 10) < 1e-9 and abs(end[1] - 10) < 1e-9 and abs(nd[1] - 1) < 1e-9
                  and abs(end2[0] - 20) < 1e-9 and abs(end2[1] - 20) < 1e-9, (end, end2))
            check('r29 arcs joined', len(sk.Constraints) == 1 and sk.solve() == 0)
        T('r29 typed', typed)
        check('r29 mm only', G.force_mm())
    finally:
        App.closeDocument(doc.Name)
