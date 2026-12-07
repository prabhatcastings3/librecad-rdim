# -*- coding: utf-8 -*-
# Section Face (Lite) - Built by A.S.P.
# The cut surface of a 3D Section as a flat frame with hatch lines (only where there is material).
# Shown in the 3D model (toggle on / off), linked to the part, and put on a drawing page
# (stepped cut lines are unfolded into one flat view, ISO 128) for print, PDF, DXF or SVG.
import math
import os
import FreeCAD as App
import Part
import LiteCommon as LC

# pattern: list of line families (offset as part of the spacing, extra angle, dashed)
PATTERNS = {
    'Cast iron (ANSI31)': [(0.0, 0.0, False)],
    'Steel (ANSI32)': [(0.0, 0.0, False), (0.25, 0.0, False)],
    'Bronze / Brass (ANSI33)': [(0.0, 0.0, False), (0.5, 0.0, True)],
    'Aluminium (cross hatch)': [(0.0, 0.0, False), (0.0, 90.0, False)],
}
MATERIALS = list(PATTERNS.keys())
FACE_COLOR = (1.0, 0.78, 0.45)
HATCH_COLOR = (0.15, 0.15, 0.15)


def auto_spacing(size):
    """Hatch spacing from the part size: about 30 lines across, 0.5 mm steps, 1 to 10 mm."""
    s = max(1.0, min(10.0, size / 30.0))
    return round(s * 2.0) / 2.0


# ---------------------------------------------------------------- geometry (no GUI)
def _clean(pts, d):
    d = App.Vector(d)
    d.normalize()
    p = [App.Vector(x) for x in pts]
    c = p[0]
    p = [q - d * ((q - c).dot(d)) for q in p]
    out = [p[0]]
    for q in p[1:]:
        if (q - out[-1]).Length > 1e-6:
            out.append(q)
    return out, d


def unfold_frames(pts, d, up=None):
    """One frame per segment of the cut line: (A, B, matrix to the flat drawing, skip).
    Parallel segments are projected, angled ones turned into the plane (aligned section),
    steps square to the main segment have no width in the view and are skipped."""
    p, d = _clean(pts, d)
    if len(p) < 2:
        raise RuntimeError('a cut needs at least one line.')
    segs = [(p[i], p[i + 1]) for i in range(len(p) - 1)]
    k = max(range(len(segs)), key=lambda i: (segs[i][1] - segs[i][0]).Length)
    m = segs[k][1] - segs[k][0]
    m.normalize()
    # the path runs left to right in the drawing
    if (segs[-1][1] - segs[0][0]).dot(m) < 0:
        m = m * -1
    # page axes: the main line keeps its screen direction, depth goes square to it
    if up is not None:
        up = App.Vector(up)
        right = up.cross(d * -1) if up.Length > 1e-9 else None
    else:
        right = None
    horizontal = True
    if right is not None and right.Length > 1e-9:
        right.normalize()
        horizontal = abs(m.dot(right)) >= abs(m.dot(up))
    A0 = segs[0][0]
    frames = []
    S = 0.0
    cos_par = math.cos(math.radians(1.0))
    for A, B in segs:
        u = B - A
        L = u.Length
        u.normalize()
        c = u.dot(m)
        sgn = 1.0 if c >= 0 else -1.0
        skip = abs(c) < 0.02  # square step: no width in the view
        r1 = u * sgn
        if abs(c) >= cos_par:
            r1 = m * 1.0
        r2 = d * 1.0
        r3 = r1.cross(r2)
        # local flat coordinates: x = along the path, y = depth
        M = App.Matrix(r1.x, r1.y, r1.z, S - r1.dot(A),
                       r2.x, r2.y, r2.z, -r2.dot(A0),
                       r3.x, r3.y, r3.z, -r3.dot(A),
                       0, 0, 0, 1)
        if horizontal:   # page x = along the line, page y = depth (away from you = up)
            P = App.Matrix(1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)
        else:            # vertical line: page y = along the line, page x = depth
            P = App.Matrix(0, 1, 0, 0, 1, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0, 1)
        frames.append((A, B, P.multiply(M), skip))
        if not skip:
            S += sgn * L if abs(c) < cos_par else (B - A).dot(m)
    return frames


def segment_faces(shape, pts, d):
    """Faces of the material on each segment of the cut. List (one per segment) of face lists."""
    p, d = _clean(pts, d)
    L = shape.BoundBox.DiagonalLength * 2 + 10
    if len(p) < 2:
        return []
    a = p[0] - p[1]
    a.normalize()
    b = p[-1] - p[-2]
    b.normalize()
    q = list(p)
    q[0] = q[0] + a * L
    q[-1] = q[-1] + b * L
    out = []
    solids = shape.Solids or [shape]
    for i in range(len(q) - 1):
        A, B = q[i], q[i + 1]
        quad = Part.Face(Part.makePolygon([A - d * L, B - d * L, B + d * L, A + d * L, A - d * L]))
        fs = []
        for so in solids:
            try:
                cm = so.common(quad)
                fs += [f for f in cm.Faces if f.Area > 1e-9]
            except Exception as e:
                LC.log('section face segment %d: %s' % (i, e))
        out.append(fs)
    return out


def _dashes(e, s):
    """Cut an edge into dashes (on 0.6 s, off 0.4 s)."""
    out = []
    a, b = e.Vertexes[0].Point, e.Vertexes[-1].Point
    L = (b - a).Length
    if L < 1e-9:
        return out
    u = (b - a) * (1.0 / L)
    t = 0.0
    while t < L:
        t2 = min(L, t + 0.6 * s)
        out.append(Part.LineSegment(a + u * t, a + u * t2).toShape())
        t += s
    return out


def hatch_face(face, angle=45.0, spacing=3.0, material=MATERIALS[0]):
    """Hatch lines inside a flat face lying in the XY plane."""
    fams = PATTERNS.get(material, PATTERNS[MATERIALS[0]])
    bb = face.BoundBox
    c = App.Vector(bb.Center.x, bb.Center.y, bb.Center.z)
    R = bb.DiagonalLength
    out = []
    s = max(0.05, float(spacing))
    for off, extra, dashed in fams:
        a = math.radians(angle + extra)
        h = App.Vector(math.cos(a), math.sin(a), 0)
        n = App.Vector(-math.sin(a), math.cos(a), 0)
        t0 = math.floor((-R / 2 - off * s) / s) * s + off * s
        t = t0
        while t <= R / 2 + 1e-9:
            mid = c + n * t
            seg = Part.LineSegment(mid - h * R, mid + h * R).toShape()
            try:
                cm = seg.common(face)
                for e in cm.Edges:
                    if e.Length > 1e-6:
                        out += _dashes(e, s) if dashed else [e]
            except Exception:
                pass
            t += s
        if len(out) > 20000:
            break
    return out


def build(shape, pts, d, up=None, material=MATERIALS[0], spacing=0.0, angle=45.0):
    """Returns (faces3d, hatch3d, faces2d, hatch2d, spacing used)."""
    frames = unfold_frames(pts, d, up)
    segf = segment_faces(shape, pts, d)
    if spacing is None or spacing <= 0:
        spacing = auto_spacing(shape.BoundBox.DiagonalLength)
    f3, h3, f2, h2 = [], [], [], []
    for (A, B, M, skip), fs in zip(frames, segf):
        if not fs:
            continue
        f3 += fs
        if skip:
            continue
        Mi = M.inverse()
        for f in fs:
            ff = f.copy()
            ff.transformShape(M)
            f2.append(ff)
            hl = hatch_face(ff, angle, spacing, material)
            h2 += hl
            for e in hl:
                e3 = e.copy()
                e3.transformShape(Mi)
                h3.append(e3)
    if not f3:
        raise RuntimeError('the cut line does not cross the material.')
    return f3, h3, f2, h2, spacing


# ---------------------------------------------------------------- linked features
def _sec_of(fp):
    return getattr(fp, 'Section', None)


class _FaceSrc:
    """Cut surface + hatch (in the 3D model, or flat for the drawing). Updates with the part."""
    def __init__(self, fp, grp, flat=False):
        fp.addProperty('App::PropertyLink', 'Section', 'Lite', '3D Section this face belongs to')
        fp.addProperty('App::PropertyLink', 'Base', 'Lite', 'part that was cut')
        fp.addProperty('App::PropertyBool', 'Flat', 'Lite', 'flat (unfolded) copy for the drawing')
        fp.addProperty('App::PropertyEnumeration', 'Material', 'Hatch', 'hatch pattern')
        fp.addProperty('App::PropertyFloat', 'Spacing', 'Hatch', 'hatch spacing in mm (0 = automatic)')
        fp.addProperty('App::PropertyAngle', 'HatchAngle', 'Hatch', 'hatch angle')
        fp.addProperty('App::PropertyFloat', 'UsedSpacing', 'Hatch', 'spacing used last time')
        fp.Material = MATERIALS
        fp.Material = MATERIALS[0]
        fp.Section = grp
        fp.Base = grp.LiteBase
        fp.Flat = flat
        fp.Spacing = 0.0
        fp.HatchAngle = 45.0
        fp.setEditorMode('UsedSpacing', 1)
        fp.Proxy = self

    def execute(self, fp):
        g = _sec_of(fp)
        if g is None or fp.Base is None:
            return
        up = getattr(g, 'LiteUp', None)
        f3, h3, f2, h2, s = build(fp.Base.Shape, list(g.LitePts), g.LiteDir, up,
                                  fp.Material, fp.Spacing, float(fp.HatchAngle))
        fp.UsedSpacing = s
        if fp.Flat:
            edges = []
            for f in f2:
                edges += f.Edges
            fp.Shape = Part.Compound(edges + h2)
        else:
            fp.Shape = Part.Compound(f3 + h3)
            pc = getattr(fp, 'FollowPiece', None)
            if pc is not None:   # the face turns and moves with this piece
                fp.Placement = App.Placement(pc.Placement)

    def dumps(self):
        return None

    def loads(self, state):
        return None


def follow(f, piece):
    """Make the 3D section face move and turn with a piece (Cut Face to Me)."""
    if not hasattr(f, 'FollowPiece'):
        f.addProperty('App::PropertyLink', 'FollowPiece', 'Lite', 'the face moves and turns with this piece')
    f.FollowPiece = piece
    f.touch()


def face_of(grp, flat=False):
    for o in grp.Document.Objects:
        if getattr(o, 'Section', None) is grp and hasattr(o, 'Flat') and bool(o.Flat) == flat:
            return o
    return None


def make_face(grp, material=None, spacing=None, angle=None, flat=False):
    doc = grp.Document
    f = face_of(grp, flat)
    if f is None:
        f = doc.addObject('Part::FeaturePython', grp.Name + ('_FlatFace' if flat else '_Face'))
        _FaceSrc(f, grp, flat)
        f.Label = ('Section face flat ' if flat else 'Section face ') + grp.Name[-3:]
        if App.GuiUp:
            try:
                f.ViewObject.Proxy = 0
            except Exception:
                pass
        if not flat:
            grp.addObject(f)
    src = face_of(grp, not flat)
    if material is None and src is not None:
        material, spacing, angle = src.Material, src.Spacing, float(src.HatchAngle)
    if material:
        f.Material = material
    if spacing is not None:
        f.Spacing = float(spacing)
    if angle is not None:
        f.HatchAngle = float(angle)
    doc.recompute()
    if App.GuiUp and not flat:
        style_face(f)
    return f


def style_face(f):
    try:
        vo = f.ViewObject
        vo.ShapeColor = FACE_COLOR
        vo.LineColor = HATCH_COLOR
        vo.LineWidth = 1.0
        vo.Transparency = 20
        vo.PointSize = 1
    except Exception:
        pass


def set_hatch(grp, material=None, spacing=None, angle=None):
    """Change the hatch on the face in the model and on the drawing."""
    out = []
    for flat in (False, True):
        f = face_of(grp, flat)
        if f is None:
            continue
        if material:
            f.Material = material
        if spacing is not None:
            f.Spacing = float(spacing)
        if angle is not None:
            f.HatchAngle = float(angle)
        f.touch()
        out.append(f)
    grp.Document.recompute()
    return out


def toggle(grp, show=None):
    """Show / hide the section face in the 3D model. Pieces go see-through while it shows."""
    from LineSection3D import pieces
    f = face_of(grp)
    if f is None:
        f = make_face(grp)
        show = True if show is None else show
    if not App.GuiUp:
        return f, True
    vo = f.ViewObject
    vis = (not vo.Visibility) if show is None else bool(show)
    vo.Visibility = vis
    for p in pieces(grp):
        try:
            p.ViewObject.Transparency = 65 if vis else 0
        except Exception:
            pass
    return f, vis


# ---------------------------------------------------------------- drawing page
def _template_file():
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (os.path.join(here, '..', 'LiteUI', 'Templates', 'A3_Landscape_PrabhatCastings.svg'),
              os.path.join(App.getHomePath(), 'Mod', 'LiteUI', 'Templates', 'A3_Landscape_PrabhatCastings.svg'),
              os.path.join(App.getUserAppDataDir(), 'Mod', 'LiteUI', 'Templates', 'A3_Landscape_PrabhatCastings.svg')):
        if os.path.isfile(p):
            return os.path.abspath(p)
    import glob
    for root in (App.getResourceDir(), App.getHomePath()):
        for pat in ('Mod/TechDraw/Templates/**/A3_Landscape*.svg', 'Mod/TechDraw/Templates/**/*A3*.svg',
                    'Mod/TechDraw/Templates/**/A4_Landscape*.svg'):
            hits = sorted(glob.glob(os.path.join(root, pat), recursive=True))
            if hits:
                return hits[0]
    return ''


def get_page(doc, page=None):
    if page is not None:
        return page
    pages = [o for o in doc.Objects if o.TypeId == 'TechDraw::DrawPage']
    if App.GuiUp:
        try:
            import FreeCADGui as Gui
            for o in Gui.Selection.getSelection():
                if o.TypeId == 'TechDraw::DrawPage':
                    return o
        except Exception:
            pass
    if pages:
        return pages[-1]
    p = doc.addObject('TechDraw::DrawPage', 'Page')
    t = doc.addObject('TechDraw::DrawSVGTemplate', 'Template')
    f = _template_file()
    if f:
        try:
            t.Template = f
        except Exception as e:
            LC.log('template: %s' % e)
    p.Template = t
    return p


SCALES = (10, 5, 2, 1, 0.5, 0.25, 0.2, 0.1, 0.05, 0.02, 0.01)


def fit_scale(w, h, room_w, room_h):
    for s in SCALES:
        if w * s <= room_w and h * s <= room_h:
            return s
    return SCALES[-1]


def to_drawing(grp, page=None):
    """Put the (unfolded) section face with its hatch on a drawing page. Returns (view, label, page)."""
    doc = grp.Document
    flat = make_face(grp, flat=True)
    if App.GuiUp:
        try:
            flat.ViewObject.Visibility = False
        except Exception:
            pass
    page = get_page(doc, page)
    try:
        W, H = LC.page_size(page)
    except Exception:
        W, H = 420.0, 297.0
    bb = flat.Shape.BoundBox
    letter = LC.next_letter(doc)
    used = set(str(getattr(o, 'LiteLetter', '')) for o in doc.Objects)
    for c in LC.LETTERS:
        if letter not in used:
            break
        if c not in used:
            letter = c
    v = doc.addObject('TechDraw::DrawViewPart', 'SectionFaceView')
    page.addView(v)
    v.Source = [flat]
    v.Direction = App.Vector(0, 0, 1)
    try:
        v.XDirection = App.Vector(1, 0, 0)
    except Exception:
        pass
    v.addProperty('App::PropertyString', 'LiteLetter', 'Lite', 'section letter')
    v.LiteLetter = letter
    try:
        v.ScaleType = 'Custom'
    except Exception:
        pass
    v.Scale = fit_scale(bb.XLength, bb.YLength, W * 0.4, H * 0.45)
    others = [o for o in page.Views if o.isDerivedFrom('TechDraw::DrawViewPart') and o is not v]
    x, y = W * 0.7, H * 0.55
    if others:
        try:
            x, y = LC.free_spot(page, others[0], 'Right', (bb.XLength * v.Scale / 2 + 5, bb.YLength * v.Scale / 2 + 12),
                                skip=v.Name)
        except Exception as e:
            LC.log('free spot: %s' % e)
    v.X, v.Y = x, y
    lab = doc.addObject('TechDraw::DrawViewAnnotation', 'SectionFaceLabel')
    page.addView(lab)
    lab.Text = ['SECTION %s-%s' % (letter, letter)]
    try:
        lab.TextSize = 5.0
    except Exception:
        pass
    lab.X = x
    lab.Y = y - bb.YLength * v.Scale / 2.0 - 9.0
    if not hasattr(grp, 'LiteLetter'):
        grp.addProperty('App::PropertyString', 'LiteLetter', 'Lite', 'section letter')
    grp.LiteLetter = letter
    doc.recompute()
    return v, lab, page


def export_page(page, path):
    """Page to PDF, SVG or DXF (by the file ending)."""
    ext = os.path.splitext(path)[1].lower()
    page.Document.recompute()
    if ext == '.dxf':
        import TechDraw
        TechDraw.writeDXFPage(page, path)
    elif ext == '.pdf':
        import TechDrawGui
        TechDrawGui.exportPageAsPdf(page, path)
    elif ext == '.svg':
        import TechDrawGui
        TechDrawGui.exportPageAsSvg(page, path)
    else:
        raise RuntimeError('choose .pdf, .svg or .dxf')
    return path
