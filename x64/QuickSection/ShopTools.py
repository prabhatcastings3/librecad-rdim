# Shop Tools - Built by A.S.P.
# Close Outline, Bore from Section, Fit Limits, Auto Balloon + Inspection Sheet,
# Operation Sheet, Raw Casting from Machined Part, Batch Export.
import math
import os
import zipfile

import FreeCAD as App
import Part
from FreeCAD import Vector

import LiteCommon as LC

try:
    import FreeCADGui as Gui
except Exception:
    Gui = None


class UserError(Exception):
    pass


DENSITY = {'Cast iron': 7.2, 'SG iron': 7.1, 'Steel': 7.85, 'Bronze / Brass': 8.7, 'Aluminium': 2.7}


# =====================================================================
# 1. Close Outline
# =====================================================================

def _key(p, nd=2):
    return (round(p.x, nd), round(p.y, nd))


def loose_ends(edges, tol=1e-3):
    """Line ends that touch nothing else. Returns [(point, direction pointing out of the line)]."""
    ends = {}
    for e in edges:
        if e.isClosed() or len(e.Vertexes) < 2:
            continue
        for v, par, sgn in ((e.Vertexes[0].Point, e.FirstParameter, -1.0),
                            (e.Vertexes[-1].Point, e.LastParameter, 1.0)):
            k = _key(v)
            ent = ends.setdefault(k, [v, 0, None])
            ent[1] += 1
            try:
                t = e.tangentAt(par)
                t.normalize()
                ent[2] = t * sgn
            except Exception:
                ent[2] = Vector(0, 0, 0)
    out = []
    for k, (p, c, d) in ends.items():
        if c != 1:
            continue
        vx = Part.Vertex(p)
        on = 0
        for e in edges:
            try:
                if e.distToShape(vx)[0] < tol:
                    on += 1
                    if on > 1:
                        break
            except Exception:
                pass
        if on <= 1:
            out.append((p, d))
    return out


def _crosses(a, b, edges):
    """True when the straight join a-b cuts through a line of the drawing."""
    seg = Part.LineSegment(a, b).toShape()
    if seg.Length < 1e-6:
        return False
    for e in edges:
        try:
            d, pts, info = seg.distToShape(e)
        except Exception:
            continue
        if d > 1e-4:
            continue
        try:   # running along a line (doubled outline) is not crossing it
            if e.distToShape(Part.Vertex(seg.valueAt((seg.FirstParameter + seg.LastParameter) / 2.0)))[0] < 1e-3:
                continue
        except Exception:
            pass
        for p, q in pts:
            if (p - a).Length > 0.05 and (p - b).Length > 0.05:
                return True
    return False


def _connect_thin(edges, thin, tol=0.05, rounds=6):
    """Add thin lines that carry on from a loose end of the outline (outline pieces drawn thin).
    Thin pieces that still hang loose afterwards are taken out again."""
    if not thin:
        return list(edges), 0
    out = list(edges)
    pool = list(thin)
    added = []
    for _ in range(rounds):
        ends = loose_ends(out)
        if not ends:
            break
        pts = [p for p, d in ends]
        took = []
        for e in pool:
            a, b = e.Vertexes[0].Point, e.Vertexes[-1].Point
            if any((a - p).Length < tol or (b - p).Length < tol for p in pts):
                took.append(e)
        if not took:
            break
        for e in took:
            pool.remove(e)
            out.append(e)
            added.append(e)
    # prune thin pieces that dangle
    changed = True
    while changed:
        changed = False
        ends = loose_ends(out)
        pts = [p for p, d in ends]
        for e in list(added):
            a, b = e.Vertexes[0].Point, e.Vertexes[-1].Point
            if any((a - p).Length < tol or (b - p).Length < tol for p in pts):
                out.remove(e)
                added.remove(e)
                changed = True
    return out, len(added)


def close_outline(edges, maxgap=10.0, thin=None):
    """Close an outline that has gaps: 1) thin lines that carry on from loose ends,
    2) straight joins between loose ends (closest first, ends that point at each other preferred,
    never across another line). Returns (edges, joins_added, loose_left)."""
    edges, nthin = _connect_thin(edges, thin or [])
    ends = loose_ends(edges)
    pairs = []
    for i in range(len(ends)):
        for j in range(i + 1, len(ends)):
            (a, da), (b, db) = ends[i], ends[j]
            dd = (a - b).Length
            if dd < 1e-6 or dd > maxgap:
                continue
            u = (b - a)
            u.normalize()
            # facing: end a points towards b and end b points towards a
            face = 0.0
            if da.Length > 0.5:
                face += da.dot(u)
            if db.Length > 0.5:
                face -= db.dot(u)
            score = dd * (1.6 - 0.3 * face)
            pairs.append((score, i, j))
    pairs.sort()
    used = set()
    out = list(edges)
    joins = 0
    for sc, i, j in pairs:
        if i in used or j in used:
            continue
        a, b = ends[i][0], ends[j][0]
        if _crosses(a, b, out):
            continue
        used.add(i)
        used.add(j)
        out.append(Part.LineSegment(a, b).toShape())
        joins += 1
    left = [(p, d) for k, (p, d) in enumerate(ends) if k not in used]
    # 3) an end with no partner: run it to the nearest line (a T-joint that just misses)
    still = []
    for p, d in left:
        vx = Part.Vertex(p)
        best = None
        for e in out:
            if (e.Vertexes[0].Point - p).Length < 1e-6 or (e.Vertexes[-1].Point - p).Length < 1e-6:
                continue
            try:
                dist, pts, info = e.distToShape(vx)
            except Exception:
                continue
            if 1e-6 < dist <= maxgap * 0.5 and (best is None or dist < best[0]):
                best = (dist, pts[0][0])
        if best is not None and not _crosses(p, best[1], out):
            out.append(Part.LineSegment(p, best[1]).toShape())
            joins += 1
        else:
            still.append(p)
    return out, joins + nthin, still


def closes(edges):
    import TwoViewTo3D
    return TwoViewTo3D._closes(edges)


def _flat_edges(obj):
    shp = obj.Shape.copy()
    try:
        if obj.isDerivedFrom('Sketcher::SketchObject') or obj.isDerivedFrom('Part::Part2DObject'):
            shp.transformShape(obj.getGlobalPlacement().inverse().toMatrix())
    except Exception:
        pass
    return list(shp.Edges)


def mark_loose(doc, pts, name='LooseEnds'):
    """Small red rings where the outline is still open."""
    if not pts:
        return None
    rings = [Part.makeCircle(1.5, p) for p in pts]
    m = doc.addObject('Part::Feature', name)
    m.Label = 'still open here (%d)' % len(pts)
    m.Shape = Part.Compound(rings)
    try:
        m.ViewObject.LineColor = (1.0, 0.0, 0.0)
        m.ViewObject.LineWidth = 3
    except Exception:
        pass
    return m


def close_object(obj, maxgap=10.0, joins=None):
    """Close Outline on a PDF view / DXF / sketch object. joins = extra [(p, q)] picked by hand.
    The object keeps its name; its lines are replaced. Returns (closed?, added, loose_left)."""
    doc = obj.Document
    edges = _flat_edges(obj)
    thin = []
    hid = None
    for o in doc.Objects:
        if getattr(o, 'LiteHiddenOf', None) == obj:
            hid = o
    if getattr(obj, 'LiteThin', None) is not None:
        try:
            thin = list(obj.LiteThin.Shape.Edges)
        except Exception:
            thin = []
    for p, q in (joins or []):
        edges.append(Part.LineSegment(Vector(p), Vector(q)).toShape())
    out, added, left = close_outline(edges, maxgap, thin)
    for o in list(doc.Objects):
        if o.Name.startswith('LooseEnds') and getattr(o, 'Label', '').startswith('still open'):
            doc.removeObject(o.Name)
    ok = closes(out)
    if obj.TypeId == 'Part::Feature':
        obj.Shape = Part.Compound(out)
        res = obj
    else:
        res = doc.addObject('Part::Feature', 'Closed')
        res.Label = obj.Label + ' (closed)'
        res.Shape = Part.Compound(out)
    if not ok:
        mark_loose(doc, left or [p for p, d in loose_ends(out)])
    doc.recompute()
    return ok, added, left, res


# =====================================================================
# 3. Fit Limits (ISO 286)
# =====================================================================

_RANGES = (3, 6, 10, 18, 30, 50, 80, 120, 180, 250, 315, 400, 500)
_IT = {
    4: (3, 4, 4, 5, 6, 7, 8, 10, 12, 14, 16, 18, 20),
    5: (4, 5, 6, 8, 9, 11, 13, 15, 18, 20, 23, 25, 27),
    6: (6, 8, 9, 11, 13, 16, 19, 22, 25, 29, 32, 36, 40),
    7: (10, 12, 15, 18, 21, 25, 30, 35, 40, 46, 52, 57, 63),
    8: (14, 18, 22, 27, 33, 39, 46, 54, 63, 72, 81, 89, 97),
    9: (25, 30, 36, 43, 52, 62, 74, 87, 100, 115, 130, 140, 155),
    10: (40, 48, 58, 70, 84, 100, 120, 140, 160, 185, 210, 230, 250),
    11: (60, 75, 90, 110, 130, 160, 190, 220, 250, 290, 320, 360, 400),
    12: (100, 120, 150, 180, 210, 250, 300, 350, 400, 460, 520, 570, 630),
}
# shaft fundamental deviations (micron): es for d e f g h, ei for k m n p
_SHAFT = {
    'd': (-20, -30, -40, -50, -65, -80, -100, -120, -145, -170, -190, -210, -230),
    'e': (-14, -20, -25, -32, -40, -50, -60, -72, -85, -100, -110, -125, -135),
    'f': (-6, -10, -13, -16, -20, -25, -30, -36, -43, -50, -56, -62, -68),
    'g': (-2, -4, -5, -6, -7, -9, -10, -12, -14, -15, -17, -18, -20),
    'h': (0,) * 13,
    'k': (0, 1, 1, 1, 2, 2, 2, 3, 3, 4, 4, 4, 5),
    'm': (2, 4, 6, 7, 8, 9, 11, 13, 15, 17, 20, 21, 23),
    'n': (4, 8, 10, 12, 15, 17, 20, 23, 27, 31, 34, 37, 40),
    'p': (6, 12, 15, 18, 22, 26, 32, 37, 43, 50, 56, 62, 68),
}


def parse_fit(txt):
    """'80 F7', 'D80F7', '37N7', '25 h6' -> (size, letter, grade)."""
    import re
    t = txt.replace(' ', '').replace('\u2300', '').replace('\u00f8', '').replace('\u00d8', '')
    t = t.lstrip('DdRr') if re.match(r'^[DdRr]\d', t) else t
    m = re.match(r'^(\d+(?:[.,]\d+)?)([A-Za-z]{1,2})(\d{1,2})$', t)
    if not m:
        raise UserError('Type the size and fit like 80 F7, 37 N7 or 25 h6.')
    return float(m.group(1).replace(',', '.')), m.group(2), int(m.group(3))


def fit_limits(size, letter, grade):
    """Upper and lower deviation in mm for an ISO fit. Capital = hole, small = shaft."""
    if size <= 0 or size > 500:
        raise UserError('Fit table covers sizes up to 500 mm.')
    if grade not in _IT:
        raise UserError('Grade IT%d not in the table (use IT5 to IT12).' % grade)
    i = next(k for k, r in enumerate(_RANGES) if size <= r)
    it = _IT[grade][i]
    lo = letter.lower()
    hole = letter[0].isupper()
    if lo == 'js':
        up, dn = it / 2.0, -it / 2.0
    elif lo not in _SHAFT:
        raise UserError('Fit letter %s not in the table (D E F G H JS K M N P).' % letter)
    else:
        f = _SHAFT[lo][i]
        if lo == 'k' and not (4 <= grade <= 7):
            f = 0
        if not hole:
            if lo in 'defgh':
                up, dn = f, f - it
            else:
                dn, up = f, f + it
        else:
            delta = (it - _IT[grade - 1][i]) if (grade - 1) in _IT and i > 0 else 0
            if lo in 'defgh':
                dn, up = -f, -f + it
            elif lo == 'k':
                up = (-f + delta) if grade <= 8 else 0
                if i == 0:
                    up = 0
                dn = up - it
            elif lo == 'm':
                up = (-f + delta) if grade <= 8 else -f
                if i == 0:
                    up = -2
                dn = up - it
            elif lo == 'n':
                up = (-f + delta) if grade <= 8 else 0
                if i == 0:
                    up = -4
                dn = up - it
            else:  # p
                up = (-f + delta) if grade <= 7 else -f
                if i == 0:
                    up = -6
                dn = up - it
    return up / 1000.0, dn / 1000.0


def fit_text(txt):
    s, l, g = parse_fit(txt)
    up, dn = fit_limits(s, l, g)
    return {'size': s, 'fit': '%s%d' % (l, g), 'upper': up, 'lower': dn,
            'max': s + up, 'min': s + dn, 'mean': s + (up + dn) / 2.0,
            'text': '%g %s%d  =  %+.3f / %+.3f   (max %.3f, min %.3f)' % (s, l, g, up, dn, s + up, s + dn)}


def fit_on_dimension(dim, fit):
    """Put the fit and its limits on a drawing dimension. fit = 'F7' (size read from the dimension) or '80 F7'."""
    try:
        size = abs(float(dim.getRawValue()))
    except Exception:
        size = 0.0
    t = fit.strip()
    import re
    if re.match(r'^[A-Za-z]{1,2}\d{1,2}$', t.replace(' ', '')):
        if size <= 0:
            raise UserError('Could not read the size of this dimension; type it, like 80 F7.')
        t = '%g %s' % (round(size, 3), t)
    r = fit_text(t)
    try:
        dim.EqualTolerance = False
    except Exception:
        pass
    dim.OverTolerance = r['upper']
    dim.UnderTolerance = r['lower']
    spec = str(getattr(dim, 'FormatSpec', '%.2f'))
    pre = '\u2300' if ('\u2300' in spec or getattr(dim, 'Type', '') == 'Diameter') else (
        'R' if getattr(dim, 'Type', '') == 'Radius' else '')
    num = '%.0f' if abs(r['size'] - round(r['size'])) < 1e-6 else '%.2f'
    dim.FormatSpec = pre + num + ' ' + r['fit']
    try:
        dim.FormatSpecOverTolerance = '%+.3f'
        dim.FormatSpecUnderTolerance = '%+.3f'
    except Exception:
        pass
    dim.addProperty('App::PropertyString', 'LiteFit', 'Lite', 'ISO fit') if not hasattr(dim, 'LiteFit') else None
    dim.LiteFit = r['fit']
    if not hasattr(dim, 'LiteSize'):
        dim.addProperty('App::PropertyFloat', 'LiteSize', 'Lite', 'size the fit was worked out for')
    dim.LiteSize = r['size']
    return r


# =====================================================================
# 2. Bore from Section
# =====================================================================

def _faces_of(edges):
    """Every closed area of a line drawing (outer face of each connected group)."""
    import Planar
    bb = Part.Compound(edges).BoundBox
    tol = max(0.02, max(bb.XLength, bb.YLength, 1.0) * 2e-4)
    edges = [Planar._clean(e) for e in edges]
    split = Planar.split_edges(edges, tol / 2.0)
    g = Planar.Graph(split, tol)
    g.prune_loose()
    faces = []
    for comp in g.components():
        w = Planar.outer_wires(g, comp)
        if w is None:
            continue
        try:
            f = Part.Face(w)
            if f.Area > 1e-3:
                faces.append(f)
        except Exception:
            pass
    if not faces:
        raise UserError('The section has no closed outline. Run Close Outline on it first.')
    faces.sort(key=lambda f: -f.Area)
    keep = []
    for f in faces:
        if any(k.isInside(f.CenterOfMass, tol, True) and k.Area > f.Area for k in keep):
            continue
        keep.append(f)
    return keep


def _union(faces):
    u = faces[0]
    for f in faces[1:]:
        u = u.fuse(f)
    try:
        u = u.removeSplitter()
    except Exception:
        pass
    return u


def find_axis(mat):
    """Centre line of a section: the vertical or horizontal line the material mirrors best about."""
    bb = mat.BoundBox
    best = None
    for horiz in (False, True):
        lo, hi = (bb.YMin, bb.YMax) if horiz else (bb.XMin, bb.XMax)
        n = 40
        for k in range(1, n):
            c = lo + (hi - lo) * k / float(n)
            m = App.Matrix()
            if horiz:
                m.A22 = -1.0
                m.A24 = 2 * c
            else:
                m.A11 = -1.0
                m.A14 = 2 * c
            try:
                mir = mat.transformGeometry(m)
                score = mat.common(mir).Area / max(mat.Area, 1e-9)
            except Exception:
                continue
            if best is None or score > best[0]:
                best = (score, horiz, c)
    if best is None:
        raise UserError('Could not find the centre line; pick it (a line) together with the section.')
    score, horiz, c = best
    if horiz:
        return Vector(bb.XMin, c, 0), Vector(1, 0, 0), score
    return Vector(c, bb.YMin, 0), Vector(0, 1, 0), score


def section_profiles(edges, axis=None):
    """From a section drawing: (half material face, bore face, axis base, axis dir).
    The bore face is the empty space between the centre line and the material."""
    faces = _faces_of(edges)
    mat = _union(faces)
    if axis is None:
        base, d, score = find_axis(mat)
    else:
        base, d = axis
        d = Vector(d)
        d.normalize()
    n = Vector(-d.y, d.x, 0)
    bb = mat.BoundBox
    corners = [Vector(bb.XMin, bb.YMin, 0), Vector(bb.XMax, bb.YMin, 0),
               Vector(bb.XMin, bb.YMax, 0), Vector(bb.XMax, bb.YMax, 0)]
    a_lo = min((p - base).dot(d) for p in corners)
    a_hi = max((p - base).dot(d) for p in corners)
    halves = []
    for side in (1.0, -1.0):
        r_max = max(side * (p - base).dot(n) for p in corners)
        if r_max <= 1e-6:
            continue
        p0 = base + d * a_lo
        rect = Part.Face(Part.makePolygon([p0, base + d * a_hi, base + d * a_hi + n * (side * r_max),
                                           p0 + n * (side * r_max), p0]))
        half = mat.common(rect)
        if half.Area < 1e-6:
            continue
        empty = rect.cut(mat)
        axis_line = Part.LineSegment(p0, base + d * a_hi).toShape()
        bores = [f for f in empty.Faces if f.distToShape(axis_line)[0] < 1e-3]
        halves.append((half.Area, side, half, bores))
    if not halves:
        raise UserError('No material found on either side of the centre line.')
    halves.sort(key=lambda t: -t[0])
    area, side, half, bores = halves[0]
    bore = _union(bores) if bores else None
    return half, bore, base, d


def _revolve(face, base, d):
    s = face.revolve(base, d, 360)
    if s.ShapeType != 'Solid' and s.Solids:
        s = s.Solids[0] if len(s.Solids) == 1 else Part.makeCompound(s.Solids)
    return s


def _to_z(shape, base, d):
    """Move a turned shape so its centre line is the Z axis (axial start at z=0)."""
    pl = App.Placement(base, App.Rotation(d, Vector(0, 0, 1)))
    s = shape.copy()
    s.transformShape(pl.inverse().toMatrix())
    s.translate(Vector(0, 0, -s.BoundBox.ZMin))
    return s


def bore_from_section(doc, sec_obj, axis_edge=None, target=None, circle=None, mode='bore'):
    """mode 'bore': cut the turned bore into target (placed on the picked circle);
    mode 'turned': make the turned part from the section. Returns the new object."""
    edges = _flat_edges(sec_obj)
    axis = None
    if axis_edge is not None:
        a, b = axis_edge.Vertexes[0].Point, axis_edge.Vertexes[-1].Point
        axis = (Vector(a.x, a.y, 0), Vector(b.x - a.x, b.y - a.y, 0))
        edges = [e for e in edges if not e.isSame(axis_edge)]
    half, bore, base, d = section_profiles(edges, axis)
    prof = half if mode == 'turned' else bore
    if prof is None:
        raise UserError('No bore found: the material touches the centre line all along.')
    solid = _to_z(_revolve(prof, base, d), base, d)
    if mode == 'turned' or target is None:
        f = doc.addObject('Part::Feature', 'Turned' if mode == 'turned' else 'BoreShape')
        f.Label = 'Turned part from section' if mode == 'turned' else 'Bore from section'
        f.Shape = solid
        doc.recompute()
        return f
    tsh = target.Shape
    if circle is not None:
        c = circle.Curve.Center
        ax = Vector(circle.Curve.Axis)
    else:
        bb = tsh.BoundBox
        c, ax = Vector(bb.Center.x, bb.Center.y, bb.ZMax), Vector(0, 0, 1)
    ax.normalize()
    h = solid.BoundBox.ZLength
    best = None
    for flip in (1.0, -1.0):
        for start in (0.0, -h):
            s = solid.copy()
            s.translate(Vector(0, 0, start))
            s.transformShape(App.Placement(c, App.Rotation(Vector(0, 0, 1), ax * flip)).toMatrix())
            try:
                v = tsh.common(s).Volume
            except Exception:
                continue
            if best is None or v > best[0]:
                best = (v, s)
    if best is None or best[0] < 1e-6:
        raise UserError('The bore does not go into the part. Pick the round edge of the bore mouth on the part.')
    cut = tsh.cut(best[1])
    try:
        cut = cut.removeSplitter()
    except Exception:
        pass
    f = doc.addObject('Part::Feature', 'Bored')
    f.Label = target.Label + ' bored'
    f.Shape = cut
    try:
        target.ViewObject.Visibility = False
    except Exception:
        pass
    doc.recompute()
    return f


# =====================================================================
# 6. Raw Casting from Machined Part
# =====================================================================

def _cyl_info(face):
    """(radius, axis base, axis dir, z0, z1, inner?) of a cylinder face, or None."""
    s = face.Surface
    if 'Cylinder' not in s.TypeId:
        return None
    ax = Vector(s.Axis)
    ax.normalize()
    base = Vector(s.Center)
    ps = [(v.Point - base).dot(ax) for v in face.Vertexes] or [0.0]
    try:
        bb = face.BoundBox
        cs = [Vector(x, y, z) for x in (bb.XMin, bb.XMax) for y in (bb.YMin, bb.YMax) for z in (bb.ZMin, bb.ZMax)]
        ps += [(p - base).dot(ax) for p in cs]
    except Exception:
        pass
    # true axial extent from the face points
    pts = face.discretize(20) if hasattr(face, 'discretize') else []
    try:
        uv = face.ParameterRange
        samples = []
        for i in range(5):
            for j in range(5):
                u = uv[0] + (uv[1] - uv[0]) * i / 4.0
                v = uv[2] + (uv[3] - uv[2]) * j / 4.0
                samples.append(face.valueAt(u, v))
        zs = [(p - base).dot(ax) for p in samples]
        u = (uv[0] + uv[1]) / 2.0
        v = (uv[2] + uv[3]) / 2.0
        p = face.valueAt(u, v)
        nrm = face.normalAt(u, v)
        radial = p - base - ax * (p - base).dot(ax)
        inner = nrm.dot(radial) < 0
    except Exception:
        zs = ps
        inner = True
    return s.Radius, base, ax, min(zs), max(zs), inner


def raw_casting(doc, solid_obj, faces, allowance=2.0, fill_below=0.0, material='Cast iron'):
    """Machined part -> as-cast part: add allowance on the picked faces, fill small holes.
    Returns (object, weight info)."""
    sh = solid_obj.Shape.copy()
    add = []
    skipped = 0
    for f in faces:
        st = f.Surface.TypeId
        if 'Plane' in st:
            u = sum(f.ParameterRange[:2]) / 2.0
            v = sum(f.ParameterRange[2:]) / 2.0
            n = f.normalAt(u, v)
            add.append(f.extrude(n * allowance))
        elif 'Cylinder' in st:
            r, base, ax, z0, z1, inner = _cyl_info(f)
            p0 = base + ax * z0
            ln = z1 - z0
            if inner:
                ri = max(r - allowance, 0.01)
                tube = Part.makeCylinder(r + 0.001, ln, p0, ax).cut(Part.makeCylinder(ri, ln, p0, ax)) \
                    if ri > 0.011 else Part.makeCylinder(r + 0.001, ln, p0, ax)
            else:
                tube = Part.makeCylinder(r + allowance, ln, p0, ax).cut(Part.makeCylinder(r - 0.001, ln, p0, ax))
            add.append(tube)
        else:
            skipped += 1
    if fill_below > 0:
        for f in sh.Faces:
            info = _cyl_info(f)
            if info and info[5] and info[0] * 2.0 < fill_below - 1e-6:
                r, base, ax, z0, z1, inner = info
                add.append(Part.makeCylinder(r + 0.001, z1 - z0, base + ax * z0, ax))
    for a in add:
        try:
            sh = sh.fuse(a)
        except Exception:
            skipped += 1
    try:
        sh = sh.removeSplitter()
    except Exception:
        pass
    o = doc.addObject('Part::Feature', 'RawCasting')
    o.Shape = sh
    dens = DENSITY.get(material, 7.2)
    vol = sh.Volume
    fin = solid_obj.Shape.Volume
    kg = vol * dens * 1e-6
    o.Label = 'Raw casting %.2f kg (%s)' % (kg, material)
    for nm, val, tip in (('LiteAllowance', allowance, 'machining allowance mm'),
                         ('LiteWeightKg', kg, 'as-cast weight kg'),
                         ('LiteFinishKg', fin * dens * 1e-6, 'machined weight kg')):
        o.addProperty('App::PropertyFloat', nm, 'Lite', tip)
        setattr(o, nm, val)
    try:
        o.ViewObject.Transparency = 60
        o.ViewObject.ShapeColor = (0.85, 0.55, 0.2)
    except Exception:
        pass
    doc.recompute()
    return o, {'kg': kg, 'finish_kg': fin * dens * 1e-6, 'skipped': skipped,
               'removed_kg': (vol - fin) * dens * 1e-6}


# =====================================================================
# 5. Operation Sheet
# =====================================================================

_DIRS = ((Vector(0, 0, 1), 'Top (+Z)'), (Vector(0, 0, -1), 'Bottom (-Z)'),
         (Vector(1, 0, 0), 'Right (+X)'), (Vector(-1, 0, 0), 'Left (-X)'),
         (Vector(0, 1, 0), 'Back (+Y)'), (Vector(0, -1, 0), 'Front (-Y)'))


def _dir_name(v):
    for d, nm in _DIRS:
        if v.dot(d) > 0.999:
            return nm
    return 'Angled (%.2f, %.2f, %.2f)' % (v.x, v.y, v.z)


def _threads(doc):
    out = []
    for o in doc.Objects if doc else []:
        if o.TypeId == 'PartDesign::Hole' and getattr(o, 'Threaded', False):
            out.append((str(getattr(o, 'ThreadSize', '')), LC.num(o.Diameter), LC.num(getattr(o, 'Depth', 0))))
    return out


TAP_DRILL = {3: 2.5, 4: 3.3, 5: 4.2, 6: 5.0, 8: 6.8, 10: 8.5, 12: 10.2, 14: 12.0, 16: 14.0,
             18: 15.5, 20: 17.5, 22: 19.5, 24: 21.0, 27: 24.0, 30: 26.5, 36: 32.0}


def operation_list(shape, doc=None):
    """Machining steps read from a solid: faces per side, then holes and bores per side.
    Returns rows (op, setup, operation, size, qty, tool)."""
    sh = shape
    bb = sh.BoundBox
    faces = {}
    holes = {}
    for f in sh.Faces:
        st = f.Surface.TypeId
        try:
            u = sum(f.ParameterRange[:2]) / 2.0
            v = sum(f.ParameterRange[2:]) / 2.0
        except Exception:
            continue
        if 'Plane' in st:
            n = f.normalAt(u, v)
            nm = _dir_name(n)
            h = round(f.CenterOfMass.dot(n), 2)
            faces.setdefault(nm, {}).setdefault(h, 0.0)
            faces[nm][h] += f.Area
        elif 'Cylinder' in st:
            info = _cyl_info(f)
            if not info or not info[5]:
                continue
            r, base, ax, z0, z1, inner = info
            dep = z1 - z0
            # which way is the hole open?  test just past each end
            c = base + ax * ((z0 + z1) / 2.0)
            side = None
            for sgn in (1.0, -1.0):
                p = base + ax * ((z1 if sgn > 0 else z0) + sgn * 0.5)
                try:
                    if not sh.isInside(p, 1e-3, True):
                        side = ax * sgn
                        break
                except Exception:
                    pass
            if side is None:
                side = ax
            through = True
            for sgn in (1.0, -1.0):
                p = base + ax * ((z1 if sgn > 0 else z0) + sgn * 0.5)
                try:
                    if sh.isInside(p, 1e-3, True):
                        through = False
                except Exception:
                    pass
            key = (_dir_name(side), round(2 * r, 2), round(dep, 1), through)
            ctr = (round(c.x, 1), round(c.y, 1), round(c.z, 1))
            holes.setdefault(key, set()).add(ctr)
    thr = _threads(doc)
    rows = []
    order = [nm for d, nm in _DIRS]
    sides = sorted(set(list(faces) + [k[0] for k in holes]),
                   key=lambda s: order.index(s) if s in order else 99)
    op = 10
    for s in sides:
        for h, area in sorted(faces.get(s, {}).items(), key=lambda t: -t[0]):
            if area < 1.0:
                continue
            rows.append((op, s, 'Face mill', 'face at %.2f' % (h + 0.0 if abs(h) > 0.004 else 0.0), 1, 'Face mill cutter'))
            op += 10
        for (side, dia, dep, thru), ctrs in sorted(holes.items(), key=lambda t: -t[0][1]):
            if side != s:
                continue
            q = len(ctrs)
            tap = None
            for ts, td, tdep in thr:
                try:
                    m = float(ts.upper().replace('M', '').split('X')[0])
                except Exception:
                    continue
                if abs(TAP_DRILL.get(int(m), -1) - dia) < 0.3 or abs(td - dia) < 0.3:
                    tap = ts
            depth = 'thru' if thru else '%.1f deep' % dep
            if tap:
                rows.append((op, s, 'Drill (tap drill)', '\u2300%.1f %s' % (dia, depth), q, 'Drill \u2300%.1f' % dia))
                op += 10
                rows.append((op, s, 'Tap', '%s %s' % (tap, depth), q, 'Tap %s' % tap))
            elif dia <= 13.0:
                rows.append((op, s, 'Drill', '\u2300%.2f %s' % (dia, depth), q, 'Drill \u2300%.1f' % dia))
            elif dia <= 32.0:
                rows.append((op, s, 'Drill + bore', '\u2300%.2f %s' % (dia, depth), q,
                             'Drill \u2300%.0f, boring bar' % max(dia - 2.0, 1.0)))
            else:
                rows.append((op, s, 'Bore', '\u2300%.2f %s' % (dia, depth), q, 'Boring bar'))
            op += 10
    rows.append((op, '-', 'Deburr and inspect', 'all edges', 1, 'Deburr tool, gauges'))
    return rows


# =====================================================================
# 4. Auto Balloon + Inspection Sheet
# =====================================================================

def _dim_info(d):
    try:
        val = float(d.getRawValue())
    except Exception:
        val = 0.0
    if abs(val) < 1e-9 and getattr(d, 'LiteSize', 0):
        val = d.LiteSize
    typ = str(getattr(d, 'Type', ''))
    pre = {'Diameter': '\u2300', 'Radius': 'R', 'Angle': '', 'Angle3Pt': ''}.get(typ, '')
    up = LC.num(getattr(d, 'OverTolerance', 0.0))
    dn = LC.num(getattr(d, 'UnderTolerance', 0.0))
    if getattr(d, 'EqualTolerance', False) and up:
        dn = -abs(up)
    unit = 'deg' if typ.startswith('Angle') else 'mm'
    fit = str(getattr(d, 'LiteFit', '') or '')
    char = (pre + ('%g' % round(abs(val), 3)) + (' ' + fit if fit else ''))
    return {'type': typ, 'char': char, 'nominal': abs(val), 'upper': up, 'lower': dn,
            'max': abs(val) + up, 'min': abs(val) + dn, 'unit': unit}


def page_dimensions(page):
    dims = []
    for v in page.Views:
        if v.TypeId == 'TechDraw::DrawViewDimension':
            dims.append(v)
    seen = set(d.Name for d in dims)
    for o in page.Document.Objects:
        if o.TypeId == 'TechDraw::DrawViewDimension' and o.Name not in seen:
            try:
                if o.findParentPage() == page:
                    dims.append(o)
            except Exception:
                pass
    # number left to right, top to bottom on the sheet
    def pos(d):
        try:
            v = d.References2D[0][0] if d.References2D else None
            x = LC.num(v.X) + LC.num(d.X) if v else LC.num(d.X)
            y = LC.num(v.Y) + LC.num(d.Y) if v else LC.num(d.Y)
        except Exception:
            x, y = LC.num(getattr(d, 'X', 0)), LC.num(getattr(d, 'Y', 0))
        return (-round(y / 40.0), x)
    dims.sort(key=pos)
    return dims


def auto_balloon(page, offset=8.0, start=1):
    """Number every dimension of the page with a balloon. Returns rows for the inspection sheet."""
    doc = page.Document
    for o in list(doc.Objects):
        if o.TypeId == 'TechDraw::DrawViewBalloon' and getattr(o, 'LiteAuto', False):
            try:
                if o.findParentPage() == page:
                    doc.removeObject(o.Name)
            except Exception:
                pass
    rows = []
    n = start
    for d in page_dimensions(page):
        info = _dim_info(d)
        info['no'] = n
        rows.append(info)
        view = None
        try:
            view = d.References2D[0][0]
        except Exception:
            pass
        if view is not None:
            try:
                b = doc.addObject('TechDraw::DrawViewBalloon', 'Balloon')
                b.SourceView = view
                b.OriginX = LC.num(d.X)
                b.OriginY = LC.num(d.Y)
                b.X = LC.num(d.X) + offset
                b.Y = LC.num(d.Y) + offset
                b.Text = str(n)
                try:
                    b.BubbleShape = 'Circular'
                except Exception:
                    pass
                b.addProperty('App::PropertyBool', 'LiteAuto', 'Lite', 'made by Auto Balloon')
                b.LiteAuto = True
                page.addView(b)
            except Exception as e:
                LC.log('balloon %d: %s' % (n, e))
        n += 1
    doc.recompute()
    return rows


INSPECT_COLS = ('No', 'Characteristic', 'Nominal', 'Upper tol', 'Lower tol', 'Max', 'Min',
                'Actual 1', 'Actual 2', 'Actual 3', 'OK / Not OK')


def inspection_rows(rows):
    out = []
    for r in rows:
        out.append((r['no'], r['char'], '%.3f' % r['nominal'], '%+.3f' % r['upper'], '%+.3f' % r['lower'],
                    '%.3f' % r['max'], '%.3f' % r['min'], '', '', '', ''))
    return out


# =====================================================================
# Writers: CSV, XLSX (no extra library), PDF (one table)
# =====================================================================

def write_csv(path, cols, rows):
    import csv
    with open(path, 'w', newline='', encoding='utf-8-sig') as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for r in rows:
            w.writerow(r)
    return path


def _xml(s):
    return (str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;'))


def write_xlsx(path, title, cols, rows, info=()):
    """Plain Excel file: title lines, bold header, the rows."""
    def col(i):
        s = ''
        i += 1
        while i:
            i, r = divmod(i - 1, 26)
            s = chr(65 + r) + s
        return s
    lines = [[title]] + [[t] for t in info] + [[]] + [list(cols)] + [list(r) for r in rows]
    hdr = len(info) + 3
    xr = []
    for ri, line in enumerate(lines, 1):
        cells = []
        for ci, v in enumerate(line):
            ref = '%s%d' % (col(ci), ri)
            st = ' s="1"' if ri in (1, hdr) else ''
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                cells.append('<c r="%s"%s><v>%s</v></c>' % (ref, st, v))
            else:
                cells.append('<c r="%s" t="inlineStr"%s><is><t>%s</t></is></c>' % (ref, st, _xml(v)))
        xr.append('<row r="%d">%s</row>' % (ri, ''.join(cells)))
    widths = ''.join('<col min="%d" max="%d" width="%d" customWidth="1"/>' % (i + 1, i + 1, 22 if i == 1 else 12)
                     for i in range(len(cols)))
    sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             '<cols>%s</cols><sheetData>%s</sheetData></worksheet>' % (widths, ''.join(xr)))
    files = {
        '[Content_Types].xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '</Types>',
        '_rels/.rels': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>',
        'xl/workbook.xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>',
        'xl/_rels/workbook.xml.rels': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '</Relationships>',
        'xl/styles.xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
        '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
        '<borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs>'
        '<cellXfs count="2"><xf/><xf fontId="1" applyFont="1"/></cellXfs></styleSheet>',
        'xl/worksheets/sheet1.xml': sheet,
    }
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for k, v in files.items():
            z.writestr(k, v)
    return path


def _pdf_txt(s):
    s = str(s).replace('\u2300', 'Dia ').replace('\u00b1', '+/-')
    s = s.encode('latin-1', 'replace').decode('latin-1')
    return s.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


def write_pdf(path, title, cols, rows, info=(), widths=None):
    """One or more A4 landscape pages with a ruled table (Helvetica)."""
    W, H = 842, 595
    m = 30
    widths = widths or [1.0] * len(cols)
    tw = float(sum(widths))
    xs = [m]
    for w in widths:
        xs.append(xs[-1] + (W - 2 * m) * w / tw)
    rh = 18
    pages = []
    per = int((H - 2 * m - 60 - 14 * len(info)) / rh) - 1
    chunks = [rows[i:i + per] for i in range(0, max(len(rows), 1), per)] or [[]]
    for pi, chunk in enumerate(chunks):
        c = []
        y = H - m - 16
        c.append('BT /F2 15 Tf %d %d Td (%s) Tj ET' % (m, y, _pdf_txt(title)))
        c.append('BT /F1 8 Tf %d %d Td (%s) Tj ET' % (W - m - 150, y, _pdf_txt('FreeCAD Lite - Built by A.S.P.  p%d/%d' % (pi + 1, len(chunks)))))
        y -= 18
        for t in info:
            c.append('BT /F1 10 Tf %d %d Td (%s) Tj ET' % (m, y, _pdf_txt(t)))
            y -= 14
        y -= 6
        allr = [cols] + list(chunk)
        top = y
        for ri, r in enumerate(allr):
            f = 'F2' if ri == 0 else 'F1'
            if ri == 0:
                c.append('0.92 g %d %d %d %d re f 0 g' % (m, y - rh + 4, W - 2 * m, rh))
            for ci, v in enumerate(r):
                t = _pdf_txt(v)
                maxch = int((xs[ci + 1] - xs[ci] - 6) / 4.6)
                if len(t) > maxch:
                    t = t[:max(maxch - 1, 1)]
                c.append('BT /%s 9 Tf %.1f %.1f Td (%s) Tj ET' % (f, xs[ci] + 3, y - rh + 9, t))
            y -= rh
        bottom = y + 4
        c.append('0.5 w')
        yy = top + 4
        for ri in range(len(allr) + 1):
            c.append('%d %.1f m %d %.1f l S' % (m, yy, W - m, yy))
            yy -= rh
        for x in xs:
            c.append('%.1f %.1f m %.1f %.1f l S' % (x, top + 4, x, bottom))
        pages.append('\n'.join(c))
    objs = ['<< /Type /Catalog /Pages 2 0 R >>', None,
            '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>',
            '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>']
    kids = []
    for p in pages:
        objs.append('<< /Length %d >>\nstream\n%s\nendstream' % (len(p.encode('latin-1')), p))
        cid = len(objs)
        objs.append('<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Contents %d 0 R '
                    '/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>' % (W, H, cid))
        kids.append('%d 0 R' % len(objs))
    objs[1] = '<< /Type /Pages /Kids [%s] /Count %d >>' % (' '.join(kids), len(kids))
    out = b'%PDF-1.4\n'
    offs = []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        out += ('%d 0 obj\n%s\nendobj\n' % (i, o)).encode('latin-1')
    x = len(out)
    out += ('xref\n0 %d\n0000000000 65535 f \n' % (len(objs) + 1)).encode()
    for o in offs:
        out += ('%010d 00000 n \n' % o).encode()
    out += ('trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n' % (len(objs) + 1, x)).encode()
    with open(path, 'wb') as fh:
        fh.write(out)
    return path


# =====================================================================
# 7. Batch Export
# =====================================================================

def part_number(page):
    """Drawing / part number from the template fields, else the file name."""
    try:
        t = page.Template.EditableTexts
        for k in t:
            kl = k.lower()
            if any(w in kl for w in ('drawing_no', 'drawingno', 'drawing no', 'dwg', 'part_no', 'partno',
                                     'part no', 'drawingnumber', 'part_number', 'partnumber', 'document_no')):
                v = str(t[k]).strip()
                if v and not v.startswith('<'):
                    return v
    except Exception:
        pass
    return page.Document.Label


def _safe(s):
    import re
    return re.sub(r'[\\/:*?"<>|]+', '-', s).strip() or 'drawing'


def batch_export(doc, folder, pdf=True, dxf=True):
    """Every drawing page to PDF and DXF, named by part number. Returns (written, problems)."""
    pages = [o for o in doc.Objects if o.TypeId == 'TechDraw::DrawPage']
    if not pages:
        raise UserError('This file has no drawing pages.')
    os.makedirs(folder, exist_ok=True)
    doc.recompute()
    written, problems = [], []
    used = {}
    for pg in pages:
        base = _safe(part_number(pg))
        if len(pages) > 1:
            base = '%s_%s' % (base, _safe(pg.Label))
        used[base] = used.get(base, 0) + 1
        if used[base] > 1:
            base += '_%d' % used[base]
        if dxf:
            p = os.path.join(folder, base + '.dxf')
            try:
                import TechDraw
                TechDraw.writeDXFPage(pg, p)
                written.append(p)
            except Exception as e:
                problems.append('%s DXF: %s' % (pg.Label, e))
        if pdf:
            p = os.path.join(folder, base + '.pdf')
            try:
                import TechDrawGui
                TechDrawGui.exportPageAsPdf(pg, p)
                written.append(p)
            except Exception as e:
                problems.append('%s PDF: %s' % (pg.Label, e))
    return written, problems


# =====================================================================
# Windows (GUI)
# =====================================================================

def _qt():
    from PySide import QtGui, QtCore
    return QtGui, QtCore


def _sel():
    return Gui.Selection.getSelectionEx() if Gui else []


def _doc():
    d = App.ActiveDocument
    if d is None:
        raise UserError('Open or make a file first.')
    return d


def _ask_num(title, items):
    """Small form: items = [(label, value, lo, hi, step, suffix)] or (label, [choices]). Returns list or None."""
    QtGui, QtCore = _qt()
    d = QtGui.QDialog(LC.mw())
    d.setWindowTitle(title)
    lay = QtGui.QFormLayout(d)
    ws = []
    for it in items:
        if isinstance(it[1], (list, tuple)):
            w = QtGui.QComboBox()
            w.addItems(list(it[1]))
        else:
            lab, val, lo, hi, step, suf = it
            w = QtGui.QDoubleSpinBox()
            w.setRange(lo, hi)
            w.setSingleStep(step)
            w.setDecimals(2)
            w.setValue(val)
            w.setSuffix(suf)
        lay.addRow(it[0], w)
        ws.append(w)
    bb = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel)
    bb.accepted.connect(d.accept)
    bb.rejected.connect(d.reject)
    lay.addRow(bb)
    ex = getattr(d, 'exec', None) or d.exec_
    if not ex():
        return None
    return [w.currentText() if isinstance(w, QtGui.QComboBox) else w.value() for w in ws]


def _save_path(title, name, filt):
    QtGui, QtCore = _qt()
    doc = App.ActiveDocument
    folder = os.path.dirname(doc.FileName) if doc is not None and doc.FileName else os.path.expanduser('~')
    r = QtGui.QFileDialog.getSaveFileName(LC.mw(), title, os.path.join(folder, name), filt)
    p = r[0] if isinstance(r, tuple) else r
    return p or None


def _open_file(p):
    try:
        if hasattr(os, 'startfile'):
            os.startfile(p)
    except Exception:
        pass


def run_close():
    doc = _doc()
    sel = _sel()
    obj = None
    pts = []
    for s in sel:
        if obj is None and hasattr(s.Object, 'Shape') and not s.Object.Shape.Solids:
            obj = s.Object
        for sub in s.SubObjects:
            if sub.ShapeType == 'Vertex':
                pts.append(sub.Point)
    if obj is None:
        raise UserError('Click the view (PDF view, DXF or sketch) whose outline does not close.\n'
                        'Tip: also click two corner points (Ctrl+click) to join them by hand.')
    r = _ask_num('Close Outline', [('Join gaps up to', 10.0, 0.1, 100.0, 1.0, ' mm')])
    if r is None:
        return
    joins = [(pts[i], pts[i + 1]) for i in range(0, len(pts) - 1, 2)]
    ok, added, left, res = close_object(obj, r[0], joins)
    if ok:
        LC.info('Close Outline', 'Outline closed (%d joins added). Now run 2 or 3 Views to 3D again.' % added)
    else:
        LC.info('Close Outline', '%d joins added, but %d ends are still open (red rings).\n'
                'Raise the gap size, or Ctrl+click the two points of each red ring pair and run again.'
                % (added, len(left)))


def run_bore():
    doc = _doc()
    sec = axis = target = circle = None
    for s in _sel():
        o = s.Object
        if not hasattr(o, 'Shape'):
            continue
        if o.Shape.Solids:
            target = o
            for sub in s.SubObjects:
                if sub.ShapeType == 'Edge' and 'Circle' in sub.Curve.TypeId:
                    circle = sub
        else:
            sec = sec or o
            for sub in s.SubObjects:
                if sub.ShapeType == 'Edge' and 'Line' in sub.Curve.TypeId:
                    axis = sub
    if sec is None:
        raise UserError('Click the section view (like Sez A-A). Optional: its centre line, '
                        'the part to bore and the round edge of the bore mouth (Ctrl+click).')
    QtGui, QtCore = _qt()
    mb = QtGui.QMessageBox(LC.mw())
    mb.setWindowTitle('Bore from Section')
    mb.setText('What should I make from the section?')
    b1 = mb.addButton('Cut bore into the part' if target else 'Bore shape', QtGui.QMessageBox.AcceptRole)
    b2 = mb.addButton('Turned part', QtGui.QMessageBox.AcceptRole)
    mb.addButton(QtGui.QMessageBox.Cancel)
    ex = getattr(mb, 'exec', None) or mb.exec_
    ex()
    if mb.clickedButton() not in (b1, b2):
        return
    mode = 'bore' if mb.clickedButton() == b1 else 'turned'
    f = bore_from_section(doc, sec, axis, target if mode == 'bore' else None, circle, mode)
    try:
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(f)
        Gui.SendMsgToActiveView('ViewFit')
    except Exception:
        pass


def run_fit():
    QtGui, QtCore = _qt()
    dim = None
    for s in _sel():
        if s.Object.TypeId == 'TechDraw::DrawViewDimension':
            dim = s.Object
    d = QtGui.QDialog(LC.mw())
    d.setWindowTitle('Fit Limits (ISO 286)')
    lay = QtGui.QVBoxLayout(d)
    lay.addWidget(QtGui.QLabel('Type size and fit, like 80 F7, 37 N7, 25 h6' +
                               ('\n(dimension picked: type only the fit, like F7)' if dim else '')))
    ed = QtGui.QLineEdit()
    if dim is not None:
        try:
            ed.setText('%g ' % round(abs(float(dim.getRawValue())), 3))
        except Exception:
            pass
    lay.addWidget(ed)
    out = QtGui.QLabel('')
    f = out.font()
    f.setPointSize(f.pointSize() + 3)
    out.setFont(f)
    lay.addWidget(out)

    def upd(*a):
        try:
            out.setText(fit_text(ed.text())['text'])
        except Exception as e:
            out.setText(str(e) if isinstance(e, UserError) else '')
    ed.textChanged.connect(upd)
    row = QtGui.QHBoxLayout()
    if dim is not None:
        bput = QtGui.QPushButton('Put on dimension')

        def put():
            try:
                fit_on_dimension(dim, ed.text())
                App.ActiveDocument.recompute()
                d.accept()
            except Exception as e:
                out.setText(str(e))
        bput.clicked.connect(put)
        row.addWidget(bput)
    bc = QtGui.QPushButton('Close')
    bc.clicked.connect(d.reject)
    row.addWidget(bc)
    lay.addLayout(row)
    upd()
    ex = getattr(d, 'exec', None) or d.exec_
    ex()


def _page():
    doc = _doc()
    for s in _sel():
        o = s.Object
        if o.TypeId == 'TechDraw::DrawPage':
            return o
        try:
            p = o.findParentPage()
            if p:
                return p
        except Exception:
            pass
    pages = [o for o in doc.Objects if o.TypeId == 'TechDraw::DrawPage']
    if len(pages) == 1:
        return pages[0]
    raise UserError('Click the drawing page (or anything on it) first.')


def run_balloon():
    pg = _page()
    rows = auto_balloon(pg)
    if not rows:
        raise UserError('This page has no dimensions yet.')
    pn = part_number(pg)
    p = _save_path('Save inspection sheet', _safe(pn) + '_inspection.xlsx', 'Excel (*.xlsx)')
    if not p:
        return
    base = os.path.splitext(p)[0]
    data = inspection_rows(rows)
    info = ('Part / drawing: %s' % pn, 'Date: ________   Inspector: ________   Qty checked: ____')
    write_xlsx(base + '.xlsx', 'Inspection Report', INSPECT_COLS, data, info)
    write_pdf(base + '.pdf', 'Inspection Report', INSPECT_COLS, data, info,
              widths=(0.5, 1.8, 1, 1, 1, 1, 1, 1, 1, 1, 1.1))
    LC.info('Auto Balloon', '%d dimensions numbered.\nSaved %s.xlsx and .pdf' % (len(rows), base))
    _open_file(base + '.pdf')


OP_COLS = ('Op', 'Setup / side', 'Operation', 'Size', 'Qty', 'Tool')


def _solid_obj():
    for s in _sel():
        o = s.Object
        if hasattr(o, 'Shape') and o.Shape.Solids:
            return o, s
    raise UserError('Click the machined part (the solid) first.')


def run_opsheet():
    o, s = _solid_obj()
    rows = operation_list(o.Shape, o.Document)
    p = _save_path('Save operation sheet', _safe(o.Label) + '_operations.pdf', 'PDF (*.pdf)')
    if not p:
        return
    base = os.path.splitext(p)[0]
    info = ('Part: %s' % o.Label, 'Material: ________   Qty: ____   Machine: ________')
    write_pdf(base + '.pdf', 'Operation Sheet', OP_COLS, rows, info, widths=(0.5, 1.2, 1.3, 1.8, 0.5, 1.8))
    write_xlsx(base + '.xlsx', 'Operation Sheet', OP_COLS, rows, info)
    LC.info('Operation Sheet', '%d steps. Saved %s.pdf and .xlsx\nCheck and edit the steps before use.' % (len(rows), base))
    _open_file(base + '.pdf')


def run_raw():
    o, s = _solid_obj()
    faces = [f for f in s.SubObjects if f.ShapeType == 'Face']
    if not faces:
        raise UserError('Ctrl+click the machined faces on the part (they get the allowance), then run again.')
    r = _ask_num('Raw Casting from Machined Part', [
        ('Machining allowance', 2.0, 0.1, 50.0, 0.5, ' mm'),
        ('Fill holes smaller than (0 = none)', 0.0, 0.0, 200.0, 1.0, ' mm'),
        ('Material', list(DENSITY))])
    if r is None:
        return
    obj, w = raw_casting(o.Document, o, faces, r[0], r[1], r[2])
    LC.info('Raw Casting', 'As-cast weight %.2f kg\nMachined weight %.2f kg\nMetal removed %.2f kg%s'
            % (w['kg'], w['finish_kg'], w['removed_kg'],
               '\n(%d faces skipped: only flat and round faces take allowance)' % w['skipped'] if w['skipped'] else ''))


def run_export():
    doc = _doc()
    QtGui, QtCore = _qt()
    folder = os.path.dirname(doc.FileName) if doc.FileName else os.path.expanduser('~')
    f = QtGui.QFileDialog.getExistingDirectory(LC.mw(), 'Export every page to', folder)
    if not f:
        return
    written, problems = batch_export(doc, f)
    LC.info('Batch Export', '%d files written to %s%s' % (len(written), f,
            ('\nProblems:\n' + '\n'.join(problems)) if problems else ''))


TOOLS = (
    ('Part_LiteCloseOutline', 'Close Outline', 'Close gaps in a PDF / DXF view so it can become 3D', 'Sketcher_CloseShape', run_close),
    ('Part_LiteBore', 'Bore from Section', 'Section view + centre line -> turned bore cut into the part', 'Part_Revolve', run_bore),
    ('TechDraw_LiteFit', 'Fit Limits', 'Type 80 F7: limits shown, put on a dimension', 'TechDraw_Dimension', run_fit),
    ('TechDraw_LiteBalloon', 'Auto Balloon', 'Number every dimension + inspection sheet (Excel, PDF)', 'TechDraw_Balloon', run_balloon),
    ('Part_LiteOpSheet', 'Operation Sheet', 'Machining steps from the part, as a PDF for the operator', 'Std_DlgMacroExecute', run_opsheet),
    ('Part_LiteRawCasting', 'Raw Casting', 'Add allowance on machined faces, as-cast weight', 'Part_Thickness', run_raw),
    ('TechDraw_LiteBatchExport', 'Batch Export', 'Every page to PDF and DXF, named by part number', 'TechDraw_ExportPageDXF', run_export),
)


def guard(title, fn):
    try:
        fn()
    except UserError as e:
        LC.info(title, str(e))
    except Exception as e:
        LC.fail(title, e)


def menu():
    """Shop Tools start window."""
    QtGui, QtCore = _qt()
    import ShapeMaker
    d = QtGui.QDialog(LC.mw())
    d.setWindowTitle('Shop Tools - what do you need?')
    lay = QtGui.QGridLayout(d)
    for i, (cmd, text, tip, icon, fn) in enumerate(TOOLS):
        b = QtGui.QToolButton()
        b.setIcon(ShapeMaker._icon(icon))
        b.setIconSize(QtCore.QSize(44, 44))
        b.setText(text)
        b.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
        b.setMinimumSize(150, 90)
        b.setToolTip(tip)
        b.clicked.connect(lambda checked=False, n=cmd: (d.accept(), Gui.runCommand(n)))
        lb = QtGui.QLabel(tip)
        lb.setWordWrap(True)
        lb.setMaximumWidth(170)
        r, c = divmod(i, 4)
        lay.addWidget(b, r * 2, c, QtCore.Qt.AlignHCenter)
        lay.addWidget(lb, r * 2 + 1, c, QtCore.Qt.AlignHCenter | QtCore.Qt.AlignTop)
    t = QtGui.QLabel('Tip: pick things first (click, Ctrl+click), then press the tool.')
    lay.addWidget(t, 4, 0, 1, 4)
    ex = getattr(d, 'exec', None) or d.exec_
    ex()
