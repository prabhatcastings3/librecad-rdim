# r24 Shop Tools checks (run from smoke.py)
import os
import tempfile
import FreeCAD as App
import Part
from FreeCAD import Vector as V


def run(check):
    import ShopTools as S
    tmp = tempfile.mkdtemp()
    # Fit limits against ISO 286 values
    for txt, up, dn in (('80 F7', 0.030, 0.060), ('37 N7', -0.008, -0.033), ('25 H7', 0.021, 0.0),
                        ('25 g6', -0.007, -0.020), ('50 k6', 0.018, 0.002), ('50 p6', 0.042, 0.026),
                        ('40 K7', 0.007, -0.018), ('40 M7', 0.0, -0.025), ('40 P7', -0.017, -0.042),
                        ('12 h9', 0.0, -0.043), ('30 JS7', 0.0105, -0.0105)):
        r = S.fit_text(txt)
        hi, lo = max(up, dn), min(up, dn)
        check('r24 fit %s' % txt, abs(r['upper'] - hi) < 1e-6 and abs(r['lower'] - lo) < 1e-6,
              '%+.3f/%+.3f' % (r['upper'], r['lower']))
    check('r24 fit parse D80F7', S.parse_fit('\u230080F7')[0] == 80.0)

    # Close Outline: square with a 3 mm gap and a corner that just misses
    e = [Part.LineSegment(V(0, 0, 0), V(47, 0, 0)).toShape(),
         Part.LineSegment(V(50, 0, 0), V(50, 30, 0)).toShape(),
         Part.LineSegment(V(50, 30, 0), V(0, 30, 0)).toShape(),
         Part.LineSegment(V(0, 30, 0), V(0, 0.6, 0)).toShape()]
    out, n, left = S.close_outline(e, 5.0)
    check('r24 close outline joins gaps', S.closes(out) and not left, '%d joins, %d left' % (n, len(left)))
    out2, n2, left2 = S.close_outline(e, 0.3)
    check('r24 close outline leaves big gaps', not S.closes(out2) and len(left2) >= 2)
    doc = App.newDocument('r24')
    f = doc.addObject('Part::Feature', 'PDFView')
    f.Shape = Part.Compound(e)
    ok, added, left, res = S.close_object(f, 5.0)
    check('r24 close object', ok and res == f)

    # Bore from Section: section of a housing D100 x 60 with stepped bore D40 (0-20) and D30 (20-60)
    pts = [V(0, 0, 0), V(50, 0, 0), V(50, 60, 0), V(15, 60, 0), V(15, 20, 0), V(20, 20, 0), V(20, 0, 0)]
    right = [Part.LineSegment(V(20, 0, 0), V(50, 0, 0)).toShape(), Part.LineSegment(V(50, 0, 0), V(50, 60, 0)).toShape(),
             Part.LineSegment(V(50, 60, 0), V(15, 60, 0)).toShape(), Part.LineSegment(V(15, 60, 0), V(15, 20, 0)).toShape(),
             Part.LineSegment(V(15, 20, 0), V(20, 20, 0)).toShape(), Part.LineSegment(V(20, 20, 0), V(20, 0, 0)).toShape()]
    mirror = []
    for x in right:
        a, b = x.Vertexes[0].Point, x.Vertexes[1].Point
        mirror.append(Part.LineSegment(V(-a.x, a.y, 0), V(-b.x, b.y, 0)).toShape())
    sec = doc.addObject('Part::Feature', 'Section')
    sec.Shape = Part.Compound(right + mirror)
    half, bore, base, d = S.section_profiles(right + mirror)
    check('r24 section axis found', abs(base.x) < 1.5 and abs(d.y) > 0.99, '%s %s' % (base, d))
    t = S.bore_from_section(doc, sec, mode='turned')
    vol = 3.14159265 * (50 ** 2 * 60 - 20 ** 2 * 20 - 15 ** 2 * 40)
    check('r24 turned part from section', abs(t.Shape.Volume - vol) / vol < 0.03, '%.0f vs %.0f' % (t.Shape.Volume, vol))
    blank = doc.addObject('Part::Feature', 'Blank')
    blank.Shape = Part.makeCylinder(50, 60)
    top_circle = [x for x in blank.Shape.Edges if 'Circle' in x.Curve.TypeId and x.Curve.Center.z > 59][0]
    b = S.bore_from_section(doc, sec, target=blank, circle=top_circle, mode='bore')
    check('r24 bore cut into part', b.Shape.isValid() and abs(b.Shape.Volume - vol) / vol < 0.03,
          '%.0f vs %.0f' % (b.Shape.Volume, vol))

    # Raw casting: box 100x60x20 with top face +3 mm and a D10 hole filled
    box = doc.addObject('Part::Feature', 'Machined')
    box.Shape = Part.makeBox(100, 60, 20).cut(Part.makeCylinder(5, 20, V(30, 30, 0))).cut(Part.makeCylinder(15, 20, V(70, 30, 0)))
    top = [x for x in box.Shape.Faces if 'Plane' in x.Surface.TypeId and abs(x.CenterOfMass.z - 20) < 1e-6][0]
    big = [x for x in box.Shape.Faces if 'Cylinder' in x.Surface.TypeId and abs(x.Surface.Radius - 15) < 1e-6][0]
    raw, w = S.raw_casting(doc, box, [top, big], 3.0, 12.0, 'Cast iron')
    exp = 100 * 60 * 23 - 3.14159265 * (12 ** 2 * 20) - 3.14159265 * (15 ** 2 * 3)
    check('r24 raw casting volume', raw.Shape.isValid() and abs(raw.Shape.Volume - exp) / exp < 0.01,
          '%.0f vs %.0f, %.2f kg' % (raw.Shape.Volume, exp, w['kg']))

    # Operation sheet
    part = Part.makeBox(100, 60, 20)
    for x in (20, 80):
        part = part.cut(Part.makeCylinder(4.25, 20, V(x, 30, 0)))
    part = part.cut(Part.makeCylinder(20, 12, V(50, 30, 8)))
    rows = S.operation_list(part)
    txt = ' | '.join(' '.join(map(str, r)) for r in rows)
    check('r24 op sheet holes', any('Drill' in r[2] and '8.50' in r[3] and r[4] == 2 for r in rows), txt)
    check('r24 op sheet bore', any(r[2] == 'Bore' and '40.00' in r[3] and '12.0 deep' in r[3] for r in rows), txt)
    p = S.write_pdf(os.path.join(tmp, 'ops.pdf'), 'Operation Sheet', S.OP_COLS, rows, ('Part: test',))
    check('r24 op sheet pdf', open(p, 'rb').read(5) == b'%PDF-' and os.path.getsize(p) > 800)
    x = S.write_xlsx(os.path.join(tmp, 'ops.xlsx'), 'Operation Sheet', S.OP_COLS, rows, ('Part: test',))
    import zipfile
    check('r24 op sheet xlsx', 'xl/worksheets/sheet1.xml' in zipfile.ZipFile(x).namelist())

    # Balloons + inspection rows + fit on a drawing dimension + batch export (DXF)
    try:
        import TechDraw
        pg = doc.addObject('TechDraw::DrawPage', 'Page')
        tp = doc.addObject('TechDraw::DrawSVGTemplate', 'Template')
        pg.Template = tp
        vobj = doc.addObject('Part::Feature', 'PlateObj')
        vobj.Shape = part
        view = doc.addObject('TechDraw::DrawViewPart', 'View')
        pg.addView(view)
        view.Source = [vobj]
        view.Direction = V(0, 0, 1)
        doc.recompute()
        try:
            from PySide import QtCore
            import time
            app = QtCore.QCoreApplication.instance() or QtCore.QCoreApplication([])
            t0 = time.time()
            while time.time() - t0 < 3:
                app.processEvents()
                time.sleep(0.05)
        except Exception:
            pass
        doc.recompute()
        dims = []
        for i, (typ, ref) in enumerate((('DistanceX', 'Edge0'), ('DistanceY', 'Edge1'))):
            dm = doc.addObject('TechDraw::DrawViewDimension', 'Dimension')
            dm.Type = typ
            dm.References2D = [(view, ref)]
            dm.X, dm.Y = 10.0 * i, 30.0 - 10.0 * i
            pg.addView(dm)
            dims.append(dm)
        doc.recompute()
        raw = abs(float(dims[0].getRawValue()))
        r = S.fit_on_dimension(dims[0], 'h9' if raw > 0 else '100 h9')
        check('r24 fit on dimension', abs(LS(dims[0].UnderTolerance) - r['lower']) < 1e-9 and 'h9' in dims[0].FormatSpec,
              dims[0].FormatSpec)
        rows = S.auto_balloon(pg)
        balls = [o for o in doc.Objects if o.TypeId == 'TechDraw::DrawViewBalloon']
        check('r24 auto balloon', len(rows) == 2 and len(balls) == 2, '%d rows %d balloons' % (len(rows), len(balls)))
        ir = S.inspection_rows(rows)
        check('r24 inspection rows', len(ir) == 2 and len(ir[0]) == len(S.INSPECT_COLS), str(ir))
        rows2 = S.auto_balloon(pg)
        balls2 = [o for o in doc.Objects if o.TypeId == 'TechDraw::DrawViewBalloon']
        check('r24 balloons not doubled', len(balls2) == 2, len(balls2))
        written, probs = S.batch_export(doc, os.path.join(tmp, 'out'), pdf=False, dxf=True)
        check('r24 batch export dxf', len(written) == 1 and os.path.getsize(written[0]) > 200, '%s %s' % (written, probs))
    except Exception as e:
        import traceback
        traceback.print_exc()
        check('r24 drawing tools', False, e)
    App.closeDocument(doc.Name)


def LS(q):
    try:
        return float(q.getValueAs('mm'))
    except Exception:
        return float(q)
