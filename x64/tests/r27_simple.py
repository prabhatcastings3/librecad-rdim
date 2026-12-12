# r27 ASP Simple Mode checks: Heli-Coil table, plain names, Draw on Face cut (run from smoke.py)
import os
import sys
import FreeCAD as App
import Part
from FreeCAD import Vector as V

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (os.path.join(HERE, '..', 'QuickSection'), os.path.join(HERE, '..', 'ASPModel')):
    _p = os.path.abspath(_p)
    if _p not in sys.path:
        sys.path.insert(0, _p)


def run(check):
    import ASPGeo as G
    from r26_model import _face_at, _block_body
    check('r27 helicoil 1.25-7 core 32.9', G.parse_thread('1.25-7 UNC')['helicoil'] == 32.9
          and G.parse_thread('1-1/4-7')['helicoil'] == 32.9)
    check('r27 helicoil 1/2-13 from table', G.parse_thread('1/2-13 UNC')['helicoil'] == 13.10 and G.parse_thread('M12')['helicoil'] == 12.5)
    check('r27 helicoil dropdown row', G.helicoil_row(G.HELICOIL_NAMES[-1])[2] == 32.9 and G.helicoil_row(G.HELICOIL_NONE) is None
          and 'B18.29.1' in G.helicoil_row('1.25-7 UNC')[3])
    doc = App.newDocument('R27')
    try:
        body = _block_body(doc, 200, 120, 50)
        top = _face_at(body.Tip.Shape, V(0, 0, 1))
        v0 = body.Shape.Volume
        sk, b = G.new_sketch_on_face(doc, body.Tip, top)
        c = sk.getGlobalPlacement().inverse().multVec(body.Tip.Shape.getElement(top).CenterOfMass)
        pts = [(c.x - 20, c.y - 10), (c.x + 20, c.y - 10), (c.x + 20, c.y + 10), (c.x - 20, c.y + 10)]
        G.add_polyline(sk, pts, close=True)
        doc.recompute()
        f = G.sketch_cut(sk, 'Pull out', 10)
        check('r27 draw on face pull out', f.TypeId == 'PartDesign::Pad' and abs(body.Shape.Volume - v0 - 8000) < 1, body.Shape.Volume - v0)
        check('r27 label Pull out 10 mm', f.Label == 'Pull out 10 mm', f.Label)
        f = G.sketch_cut(sk, 'Push in', 12.7, f)
        check('r27 draw on face push in', f.TypeId == 'PartDesign::Pocket' and abs(v0 - body.Shape.Volume - 800 * 12.7) < 1,
              v0 - body.Shape.Volume)
        check('r27 label Push in 12.7 mm', f.Label == 'Push in 12.7 mm', f.Label)
        f = G.sketch_cut(sk, 'Through all', 0, f)
        check('r27 through all', abs(v0 - body.Shape.Volume - 800 * 50) < 1 and f.Label == 'Push in through all', f.Label)
        f.Label = 'My window'
        f.Type = 'Length'
        f.Length = 5
        doc.recompute()
        check('r27 user name kept', G.auto_label(f) is None and f.Label == 'My window', f.Label)
        top = _face_at(body.Tip.Shape, V(0, 0, 1))
        h = G.holes(body, top, HoleType='Helicoil core', Thread='1.25-7 UNC', Depth=20, DrillPoint=False,
                    CountX=2, CountY=2, PitchX=60, PitchY=60)
        check('r27 label 4 helicoil holes', h.Label.startswith('4 helicoil holes'), h.Label)
        check('r27 helicoil core used', abs(h.Proxy.drill(h) - 32.9) < 1e-9)
        top = _face_at(body.Tip.Shape, V(0, 0, 1))
        s = G.slot(body, top, 'Slot (round ends)', Length=100, Width=20, Depth=5, X=0, Y=0)
        check('r27 label Slot 20 wide', s.Label == 'Slot 20 wide', s.Label)
    finally:
        App.closeDocument(doc.Name)
