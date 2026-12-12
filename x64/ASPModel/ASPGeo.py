# -*- coding: utf-8 -*-
# ASP Model - geometry and parametric features (no GUI needed). Built by A.S.P.
# Every tool here makes a feature that stays editable in the tree:
#   PartDesign::FeaturePython inside the Body (End Cut, Slot/Pocket, Groove, Holes, Push/Pull,
#   Radius All, Rib, Mirror Half, Pad on Face, Combine, Pattern) or a Part object put in a Body
#   as its base feature (Basic Shape, Thread, Pipe, Surface; Sweep/Loft/Revolve use FreeCAD's own).
import math
import FreeCAD as App
from FreeCAD import Vector
import Part

try:
    import FreeCADGui as Gui
    if not App.GuiUp:
        Gui = None
except Exception:
    Gui = None

try:
    import ShapeMaker as SM
    UserError = SM.UserError
except Exception:  # pragma: no cover - QuickSection always ships with ASP Model
    SM = None

    class UserError(Exception):
        pass

TOL = 1e-4
Z = Vector(0, 0, 1)


# ================================================================ bodies (Auto Body)
def body_of(o):
    if o is None:
        return None
    if o.TypeId == 'PartDesign::Body':
        return o
    try:
        b = o.getParentGeoFeatureGroup()
        if b is not None and b.TypeId == 'PartDesign::Body':
            return b
    except Exception:
        pass
    try:
        for b in o.InList:
            if b.TypeId == 'PartDesign::Body' and b.BaseFeature == o:
                return b
    except Exception:
        pass
    return None


def active_body(doc):
    if SM is not None:
        return SM.active_body(doc)
    return None


def auto_body(doc, o, made=None, body=None):
    """Part solid -> base feature of a Body (active empty Body or a new one)."""
    if SM is not None:
        return SM.put_in_body(doc, o, made, body)
    b = doc.addObject('PartDesign::Body', 'Body')
    b.BaseFeature = o
    doc.recompute()
    return b


def target(doc, obj, subs=None, made=None):
    """(body, tip, subs on tip) for a picked object. A solid outside any Body is wrapped
    into a Body as its base feature, so nothing asks 'make independent copy'."""
    subs = list(subs or [])
    if obj is None:
        raise UserError('Pick a face on the part first.')
    b = body_of(obj)
    if b is None:
        s = getattr(obj, 'Shape', None)
        if s is None or s.isNull() or not s.Solids:
            raise UserError('%s is not a solid part.' % obj.Label)
        b = auto_body(doc, obj, made)
        doc.recompute()
    tip = b.Tip
    if tip is None:
        raise UserError('The Body %s is empty. Make a base shape first.' % b.Label)
    src = obj.Shape if obj is not b else b.Shape
    if obj is tip or not subs:
        return b, tip, subs
    out = []
    for n in subs:
        out.append(match_element(src, n, tip.Shape))
    return b, tip, out


def match_element(src, name, dst):
    """Same face / edge found again in dst (by area or length + centre)."""
    el = src.getElement(name)
    kind = 'Face' if name.startswith('Face') else 'Edge'
    best = None
    items = dst.Faces if kind == 'Face' else dst.Edges
    for i, g in enumerate(items):
        size_a = el.Area if kind == 'Face' else el.Length
        size_b = g.Area if kind == 'Face' else g.Length
        if abs(size_a - size_b) > 1e-3 * max(1.0, size_a):
            continue
        d = (g.CenterOfMass - el.CenterOfMass).Length
        if best is None or d < best[0]:
            best = (d, '%s%d' % (kind, i + 1))
    if best is None or best[0] > 1e-2:
        raise UserError('%s was not found on the last feature of the Body. Pick it again on the part.' % name)
    return best[1]


# ================================================================ faces, edges, frames
def face_normal(f):
    u0, u1, v0, v1 = f.ParameterRange
    n = f.normalAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
    n.normalize()
    return n


def is_planar(f):
    try:
        return 'Plane' in type(f.Surface).__name__ or f.Surface.isPlanar()
    except Exception:
        try:
            return f.findPlane() is not None
        except Exception:
            return False


def face_points(f, n=24):
    pts = []
    for e in f.Edges:
        try:
            pts += e.discretize(n)
        except Exception:
            pts += [v.Point for v in e.Vertexes]
    return pts or [f.CenterOfMass]


def face_frame(f):
    """(origin_corner, origin_centre, u, v, n) for a flat face. u follows X (else Y), v points
    up / along Y, n out of the material. Positions are typed in u, v from the corner or centre."""
    n = face_normal(f)
    u = Vector(1, 0, 0) - n * n.x
    if u.Length < 1e-6:
        u = Vector(0, 1, 0) - n * n.y
    u.normalize()
    v = n.cross(u)
    if v.z < -1e-6 or (abs(v.z) < 1e-6 and v.y < -1e-6):
        u, v = u * -1, v * -1
    c = f.CenterOfMass
    pts = face_points(f)
    us = [(p - c).dot(u) for p in pts]
    vs = [(p - c).dot(v) for p in pts]
    corner = c + u * min(us) + v * min(vs)
    centre = c + u * ((min(us) + max(us)) / 2.0) + v * ((min(vs) + max(vs)) / 2.0)
    return corner, centre, u, v, n


def face_hint(shape, name):
    f = shape.getElement(name)
    return f.CenterOfMass, face_normal(f)


def _face_dist(f, pt, nrm):
    """How far pt is from the face: plane distance for flat faces (the point may sit in a hole)."""
    if is_planar(f) and nrm is not None:
        return abs((pt - f.CenterOfMass).dot(nrm))
    return f.distToShape(Part.Vertex(pt))[0]


def find_face(shape, name, pt, nrm):
    """Face by name; if the base changed, the face with the same normal on the same plane."""
    try:
        f = shape.getElement(name)
        n = face_normal(f)
        if pt is None or nrm is None or (n.dot(nrm) > 0.999 and _face_dist(f, pt, nrm) < 1e-3):
            return f
    except Exception:
        pass
    if pt is None:
        raise UserError('The face %s is gone. Edit the feature and pick the face again.' % name)
    best = None
    for f in shape.Faces:
        try:
            if nrm is not None and face_normal(f).dot(nrm) < 0.999:
                continue
            d = _face_dist(f, pt, nrm)
            d2 = f.distToShape(Part.Vertex(pt))[0]
        except Exception:
            continue
        key = (round(d, 3), d2, -f.Area)
        if best is None or key < best[0]:
            best = (key, f)
    if best is None or best[0][0] > 1.0:
        raise UserError('The face %s is gone. Edit the feature and pick the face again.' % name)
    return best[1]


def find_edge(shape, name, pt):
    try:
        e = shape.getElement(name)
        if pt is None or e.distToShape(Part.Vertex(pt))[0] < 1e-3:
            return e
    except Exception:
        pass
    if pt is None:
        raise UserError('The edge %s is gone. Edit the feature and pick it again.' % name)
    best = None
    for e in shape.Edges:
        d = e.distToShape(Part.Vertex(pt))[0]
        if best is None or d < best[0]:
            best = (d, e)
    if best is None or best[0] > 1.0:
        raise UserError('The edge %s is gone. Edit the feature and pick it again.' % name)
    return best[1]


def edge_mid(e):
    p0, p1 = e.ParameterRange
    return e.valueAt((p0 + p1) / 2.0)


def diag(shape):
    try:
        return max(10.0, shape.BoundBox.DiagonalLength)
    except Exception:
        return 1000.0


def solid_of(shape, what):
    try:
        shape = shape.removeSplitter()
    except Exception:
        pass
    if shape.isNull() or not shape.Solids:
        raise UserError('%s left no solid. Check the sizes.' % what)
    if not shape.isValid():
        try:
            s2 = shape.copy()
            s2.fix(1e-6, 1e-6, 1e-4)
            if s2.isValid():
                shape = s2
        except Exception:
            pass
    if len(shape.Solids) == 1:
        return shape.Solids[0]
    return shape


def poly_face(pts):
    return Part.Face(Part.makePolygon(list(pts) + [pts[0]]))


# ================================================================ threads & holes
METRIC = {  # nominal: (pitch, tap drill)
    3: (0.5, 2.5), 4: (0.7, 3.3), 5: (0.8, 4.2), 6: (1.0, 5.0), 8: (1.25, 6.8), 10: (1.5, 8.5),
    12: (1.75, 10.2), 14: (2.0, 12.0), 16: (2.0, 14.0), 18: (2.5, 15.5), 20: (2.5, 17.5), 22: (2.5, 19.5),
    24: (3.0, 21.0), 27: (3.0, 24.0), 30: (3.5, 26.5), 33: (3.5, 29.5), 36: (4.0, 32.0), 42: (4.5, 37.5),
    48: (5.0, 43.0)}
UNC = {  # nominal inch: (tpi, tap drill inch)
    0.19: (24, 0.1495), 0.25: (20, 0.201), 0.3125: (18, 0.257), 0.375: (16, 0.3125), 0.4375: (14, 0.368),
    0.5: (13, 0.4219), 0.5625: (12, 0.4844), 0.625: (11, 0.5312), 0.75: (10, 0.6562), 0.875: (9, 0.7656),
    1.0: (8, 0.875), 1.125: (7, 0.9844), 1.25: (7, 1.1094), 1.375: (6, 1.2188), 1.5: (6, 1.3438),
    1.75: (5, 1.5469), 2.0: (4.5, 1.7812)}
THREAD_CHOICES = ['M6', 'M8', 'M10', 'M12', 'M16', 'M20', 'M24', '1/4-20 UNC', '3/8-16 UNC', '1/2-13 UNC',
                  '5/8-11 UNC', '3/4-10 UNC', '1-8 UNC', '1.25-7 UNC']


def _inch(txt):
    """'1-1/4' / '1 1/4' / '1.25' / '3/8' -> 1.25"""
    import re
    txt = txt.strip()
    m = re.match(r'^(\d+)[- ](\d+)/(\d+)$', txt)
    if m:
        return int(m.group(1)) + float(m.group(2)) / float(m.group(3))
    m = re.match(r'^(\d+)/(\d+)$', txt)
    if m:
        return float(m.group(1)) / float(m.group(2))
    return float(txt)


def parse_thread(text):
    """'M12', 'M12x1.25', '1.25-7 UNC', '1-1/4-7', '1/2-13 UNC', '#10-24' ->
    dict(name, major mm, pitch mm, tap drill mm, helicoil drill mm)."""
    import re
    t = (text or '').strip().upper().replace(' UNC', '').replace('UNC', '').replace(' UNF', '').replace('UNF', '').strip()
    m = re.match(r'^M\s*(\d+(?:\.\d+)?)\s*(?:[X×]\s*(\d+(?:\.\d+)?))?$', t)
    if m:
        d = float(m.group(1))
        row = METRIC.get(int(d) if d == int(d) else d, (None, None))
        p = float(m.group(2)) if m.group(2) else row[0]
        if p is None:
            raise UserError('Unknown metric thread %s. Type it with the pitch, e.g. M14x1.5' % text)
        tap = row[1] if (not m.group(2) or abs(p - (row[0] or 0)) < 1e-9) and row[1] else d - p
        name = 'M%g' % d + ('x%g' % p if m.group(2) else '')
        return {'name': name, 'major': d, 'pitch': p, 'tap': round(tap, 2),
                'helicoil': round(d + 0.32 * p, 1), 'inch': False}
    if t.startswith('#10'):
        t = '0.19' + t[3:]
    m = re.match(r'^(\d+(?:\.\d+)?(?:[- ]\d+/\d+)?|\d+/\d+)\s*-\s*(\d+(?:\.\d+)?)$', t)
    if m:
        d_in = _inch(m.group(1))
        tpi = float(m.group(2))
        p = 25.4 / tpi
        key = min(UNC, key=lambda k: abs(k - d_in))
        if abs(key - d_in) < 1e-3 and abs(UNC[key][0] - tpi) < 1e-6:
            tap = UNC[key][1] * 25.4
        else:
            tap = d_in * 25.4 - 0.974 * p
        name = '%s-%g UNC' % (m.group(1), tpi)
        return {'name': name, 'major': d_in * 25.4, 'pitch': p, 'tap': round(tap, 2),
                'helicoil': round(d_in * 25.4 + 0.32 * p, 1), 'inch': True}
    raise UserError('Thread "%s" not understood. Type like M12, M12x1.25, 1/2-13 UNC or 1.25-7 UNC.' % text)


def parse_points(text):
    """'38.1, 50; -38.1 50' -> [(38.1, 50), (-38.1, 50)]"""
    import re
    out = []
    for part in re.split(r'[;\n]+', text or ''):
        nums = re.findall(r'[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?', part)
        if len(nums) >= 2:
            out.append((float(nums[0]), float(nums[1])))
        elif nums:
            raise UserError('Position "%s" needs X and Y, e.g. 38.1, 50' % part.strip())
    return out


def grid_points(nx, ny, px, py, cx=0.0, cy=0.0):
    nx, ny = max(1, int(nx)), max(1, int(ny))
    return [(cx + (i - (nx - 1) / 2.0) * px, cy + (j - (ny - 1) / 2.0) * py) for j in range(ny) for i in range(nx)]


HOLE_TYPES = ('Drilled', 'Tapped', 'Helicoil core', 'Counterbore', 'Spotface')


def hole_tool(p, d_in, dia, depth, through, point=True, cb_dia=0.0, cb_depth=0.0, lift=0.0):
    """Cutter for one hole at p going along d_in (unit, into the material)."""
    r = dia / 2.0
    tools = []
    start = p - d_in * lift
    tools.append(Part.makeCylinder(r, depth + lift, start, d_in))
    if point and not through and r > 0:
        h = r / math.tan(math.radians(59))
        tools.append(Part.makeCone(r, 0, h, p + d_in * depth, d_in))
    if cb_dia > dia and cb_depth > 0:
        tools.append(Part.makeCylinder(cb_dia / 2.0, cb_depth + lift + 1.0, p - d_in * (lift + 1.0), d_in))
    s = tools[0]
    for t in tools[1:]:
        s = s.fuse(t)
    return s


# ================================================================ feature base
class Feature(object):
    """PartDesign::FeaturePython inside a Body. Subclasses give PROPS and make(fp, base)."""
    GROUP = 'ASP'
    PROPS = ()   # (type, name, tip, default) - enum default = (choices, value)
    KIND = 'Feature'

    def __init__(self, fp, **vals):
        self.add_props(fp)
        for k, x in vals.items():
            set_prop(fp, k, x)
        fp.Proxy = self

    @classmethod
    def add_props(cls, fp):
        for t, n, tip, d in cls.PROPS:
            if n in fp.PropertiesList:
                continue
            fp.addProperty(t, n, cls.GROUP, tip)
            if t == 'App::PropertyEnumeration':
                setattr(fp, n, list(d[0]))
                setattr(fp, n, d[1])
            elif d is not None:
                setattr(fp, n, d)

    def onDocumentRestored(self, fp):
        self.add_props(fp)

    def base(self, fp):
        b = getattr(fp, 'BaseFeature', None)
        if b is None or b.Shape.isNull():
            raise UserError('Nothing to work on: this feature needs a shape before it in the Body.')
        return b.Shape

    def execute(self, fp):
        base = self.base(fp)
        res = self.make(fp, base)
        res = solid_of(res, fp.Label)
        fp.Shape = res

    def describe(self, fp):
        return fp.Label

    def make(self, fp, base):
        return base

    def dumps(self):
        return None

    def loads(self, state):
        return None

    __getstate__ = dumps

    def __setstate__(self, state):
        return None


class PartFeature(Feature):
    """Part::FeaturePython (a stand-alone shape that Auto Body puts in a Body)."""

    def execute(self, fp):
        s = self.make(fp, None)
        s.Placement = fp.Placement
        fp.Shape = s

    def base(self, fp):
        return None


def set_prop(fp, k, x):
    t = fp.getTypeIdOfProperty(k) if k in fp.PropertiesList else ''
    if t in ('App::PropertyInteger', 'App::PropertyIntegerConstraint'):
        x = int(round(float(x)))
    elif t in ('App::PropertyLength', 'App::PropertyDistance', 'App::PropertyAngle', 'App::PropertyFloat'):
        x = float(x)
    elif t == 'App::PropertyBool':
        x = bool(x)
    elif t == 'App::PropertyVector' and not isinstance(x, Vector):
        x = Vector(*x)
    setattr(fp, k, x)


class ViewProvider(object):
    """Double-click a feature in the tree to edit its sizes (ASP Model form)."""

    def __init__(self, vobj):
        vobj.Proxy = self

    def attach(self, vobj):
        self.Object = vobj.Object

    def getIcon(self):
        import os
        kind = getattr(getattr(self, 'Object', None), 'Proxy', None)
        name = getattr(kind, 'ICON', 'aspmodel')
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'icons', name + '.svg')

    def doubleClicked(self, vobj):
        try:
            import ASPGui
            ASPGui.edit_feature(vobj.Object)
        except Exception as e:
            App.Console.PrintError('ASP edit: %s\n' % e)
        return True

    def setEdit(self, vobj, mode=0):
        if mode == 0:
            self.doubleClicked(vobj)
            return False    # r28: own window, not an edit mode left open (it blocked the next tool)
        return None

    def unsetEdit(self, vobj, mode=0):
        return None

    def claimChildren(self):
        return []

    def dumps(self):
        return None

    def loads(self, state):
        return None

    __getstate__ = dumps

    def __setstate__(self, state):
        return None


def _vp(fp):
    if Gui is None:
        return
    try:
        ViewProvider(fp.ViewObject)
    except Exception:
        pass


def add_feature(body, cls, name, made=None, **vals):
    """New feature at the end of the Body; returns it (recomputed)."""
    doc = body.Document
    fp = body.newObject('PartDesign::FeaturePython', name)
    if made is not None:
        made.append(fp)
    cls(fp, **vals)
    _vp(fp)
    doc.recompute()
    check_feature(fp)
    try:
        auto_label(fp)
    except Exception:
        pass
    return fp


def add_part(doc, cls, name, made=None, body=True, **vals):
    fp = doc.addObject('Part::FeaturePython', name)
    if made is not None:
        made.append(fp)
    cls(fp, **vals)
    _vp(fp)
    doc.recompute()
    check_feature(fp)
    if body:
        auto_body(doc, fp, made)
    return fp


def check_feature(fp):
    st = list(getattr(fp, 'State', []) or [])
    if 'Invalid' in st or 'Error' in st:
        msg = ''
        try:
            msg = fp.getStatusString()
        except Exception:
            pass
        raise UserError('%s could not be made: %s' % (fp.Label, msg or 'check the sizes'))
    s = getattr(fp, 'Shape', None)
    if s is None or s.isNull():
        raise UserError('%s has no shape. Check the sizes.' % fp.Label)


def remove_feature(fp):
    """Take a feature out again (preview / cancel); the Body tip goes back."""
    doc = fp.Document
    b = body_of(fp)
    try:
        if b is not None and fp in b.Group:
            b.removeObject(fp)
    except Exception:
        pass
    try:
        doc.removeObject(fp.Name)
    except Exception:
        pass


# ---- face / edge reference props shared by many features
FACE_PROPS = (('App::PropertyString', 'FaceName', 'Face on the part (FaceN)', ''),
              ('App::PropertyVector', 'FacePoint', 'Point on the face (to find it again)', None),
              ('App::PropertyVector', 'FaceNormal', 'Face direction (to find it again)', None))
EDGE_PROPS = (('App::PropertyString', 'EdgeName', 'Edge on the part (EdgeN)', ''),
              ('App::PropertyVector', 'EdgePoint', 'Point on the edge (to find it again)', None))
POS_FROM = ('Face centre', 'Face corner')


def face_vals(shape, name):
    p, n = face_hint(shape, name)
    return dict(FaceName=name, FacePoint=p, FaceNormal=n)


def edge_vals(shape, name):
    return dict(EdgeName=name, EdgePoint=edge_mid(shape.getElement(name)))


def _face(fp, base):
    return find_face(base, fp.FaceName, fp.FacePoint, fp.FaceNormal)


def _uv_origin(fp, f):
    corner, centre, u, v, n = face_frame(f)
    o = corner if getattr(fp, 'PosFrom', 'Face centre') == 'Face corner' else centre
    return o, u, v, n


# ================================================================ 1. Basic shapes (base)
class BasicShape(PartFeature):
    KIND = 'Basic shape'
    ICON = 'block'
    PROPS = (('App::PropertyEnumeration', 'Kind', 'Shape', (('Block', 'Cylinder', 'Tube', 'Cone', 'Plate with corner radius'), 'Block')),
             ('App::PropertyLength', 'Length', 'Length (X) / diameter for round shapes', 100.0),
             ('App::PropertyLength', 'Width', 'Width (Y) / inner diameter of a tube / top diameter of a cone', 60.0),
             ('App::PropertyLength', 'Height', 'Height (Z)', 40.0),
             ('App::PropertyLength', 'CornerRadius', 'Corner radius of the plate', 5.0))

    def make(self, fp, base):
        L, W, H = fp.Length.Value, fp.Width.Value, fp.Height.Value
        k = fp.Kind
        if min(L, H) <= 0:
            raise UserError('Sizes must be more than 0.')
        if k == 'Block':
            return Part.makeBox(L, W, H)
        if k == 'Cylinder':
            return Part.makeCylinder(L / 2.0, H)
        if k == 'Tube':
            if W >= L:
                raise UserError('Tube inner diameter must be smaller than the outer.')
            return Part.makeCylinder(L / 2.0, H).cut(Part.makeCylinder(W / 2.0, H))
        if k == 'Cone':
            return Part.makeCone(L / 2.0, W / 2.0, H)
        r = min(fp.CornerRadius.Value, L / 2.0 - 0.01, W / 2.0 - 0.01)
        b = Part.makeBox(L, W, H)
        if r > 0:
            es = [e for e in b.Edges if abs((e.Vertexes[0].Point - e.Vertexes[1].Point).normalize().z) > 0.99]
            b = b.makeFillet(r, es)
        return b

    def describe(self, fp):
        return '%s %g x %g x %g' % (fp.Kind, fp.Length.Value, fp.Width.Value, fp.Height.Value)


def basic_shape(doc, kind='Block', made=None, **vals):
    vals['Kind'] = kind
    return add_part(doc, BasicShape, kind.split()[0], made, **vals)


# ================================================================ 3a. End Cut
class EndCut(Feature):
    KIND = 'End cut'
    ICON = 'endcut'
    PROPS = FACE_PROPS + (
        ('App::PropertyEnumeration', 'Mode', 'Type the angle or the inset at the top', (('Angle', 'Inset at top'), 'Angle')),
        ('App::PropertyAngle', 'Angle', 'Angle from vertical', 17.0),
        ('App::PropertyLength', 'Inset', 'How far the cut goes in at the top (Inset mode)', 26.416),
        ('App::PropertyEnumeration', 'Hinge', 'The cut starts at this edge of the end face', (('Bottom edge', 'Top edge'), 'Bottom edge')))

    def geometry(self, fp, base):
        f = _face(fp, base)
        n = face_normal(f)
        up = Z - n * Z.dot(n)
        if up.Length < 1e-6:
            up = Vector(0, 1, 0) - n * n.y
        up.normalize()
        side = up.cross(n)
        c = f.CenterOfMass
        pts = face_points(f)
        zs = [(p - c).dot(up) for p in pts]
        ss = [(p - c).dot(side) for p in pts]
        z0, z1 = min(zs), max(zs)
        H = z1 - z0
        if H < 1e-6:
            raise UserError('The end face has no height.')
        if fp.Mode == 'Inset at top':
            t = fp.Inset.Value
            a = math.atan2(t, H)
        else:
            a = math.radians(fp.Angle.Value)
            t = H * math.tan(a)
        if a <= 0 or a >= math.radians(89):
            raise UserError('Angle must be between 0 and 89 degrees.')
        return f, n, up, side, c, z0, z1, H, a, t, min(ss), max(ss)

    def make(self, fp, base):
        f, n, up, side, c, z0, z1, H, a, t, s0, s1 = self.geometry(fp, base)
        D = diag(base)
        m = max(1.0, H * 0.05)
        tz = math.tan(a)

        def P(d, z, s):
            return c + n * d + up * z + side * s
        if fp.Hinge == 'Top edge':
            ring = [(0, z1), (-(z1 - (z0 - m)) * tz, z0 - m), (D, z0 - m), (D, z1 + m), (0, z1 + m)]
        else:
            ring = [(0, z0), (-((z1 + m) - z0) * tz, z1 + m), (D, z1 + m), (D, z0 - m), (0, z0 - m)]
        face = poly_face([P(d, z, s0 - m) for d, z in ring])
        cutter = face.extrude(side * (s1 - s0 + 2 * m))
        return base.cut(cutter)

    def describe(self, fp):
        if fp.Mode == 'Inset at top':
            return 'Cut end %g mm in at the top' % fp.Inset.Value
        return 'Cut end %g\u00b0' % fp.Angle.Value


def end_cut(body, face, angle=None, inset=None, hinge='Bottom edge', made=None):
    tip = body.Tip
    vals = face_vals(tip.Shape, face)
    if inset is not None and not angle:
        vals.update(Mode='Inset at top', Inset=inset)
    else:
        vals.update(Mode='Angle', Angle=angle if angle is not None else 17.0)
    vals['Hinge'] = hinge
    return add_feature(body, EndCut, 'EndCut', made, **vals)


# ================================================================ 3b. Step / Slot / Pocket by size
SLOT_KINDS = ('Pocket', 'Slot (round ends)', 'Step at edge', 'Through slot across')
STEP_SIDES = ('Left', 'Right', 'Bottom', 'Top')


class SlotPocket(Feature):
    KIND = 'Slot / pocket'
    ICON = 'slot'
    PROPS = FACE_PROPS + (
        ('App::PropertyEnumeration', 'Kind', 'Pocket, slot, step or through slot', (SLOT_KINDS, 'Pocket')),
        ('App::PropertyLength', 'Length', 'Length along the face X (0 = right across for a step)', 60.0),
        ('App::PropertyLength', 'Width', 'Width across', 20.0),
        ('App::PropertyLength', 'Depth', 'Depth into the part', 10.0),
        ('App::PropertyBool', 'Through', 'Cut right through', False),
        ('App::PropertyDistance', 'X', 'Centre X on the face', 0.0),
        ('App::PropertyDistance', 'Y', 'Centre Y on the face', 0.0),
        ('App::PropertyEnumeration', 'PosFrom', 'X / Y measured from', (POS_FROM, 'Face centre')),
        ('App::PropertyAngle', 'Rotation', 'Turn the slot on the face', 0.0),
        ('App::PropertyLength', 'CornerRadius', 'Inside corner radius of a pocket', 0.0),
        ('App::PropertyEnumeration', 'StepSide', 'Which edge of the face the step is on', (STEP_SIDES, 'Right')),
        ('App::PropertyAngle', 'Slant', 'Pocket wall slant (0 = straight walls)', 0.0))

    def profile(self, fp, base):
        f = _face(fp, base)
        o, u, v, n = _uv_origin(fp, f)
        corner, centre, _u, _v, _n = face_frame(f)
        pts = face_points(f)
        us = [(p - centre).dot(u) for p in pts]
        vs = [(p - centre).dot(v) for p in pts]
        fw, fh = max(us) - min(us), max(vs) - min(vs)
        L, W = fp.Length.Value, fp.Width.Value
        a = math.radians(fp.Rotation.Value)
        ua = u * math.cos(a) + v * math.sin(a)
        va = n.cross(ua)
        k = fp.Kind
        if W <= 0:
            raise UserError('Width must be more than 0.')
        m = 2.0
        if k == 'Step at edge':
            side = fp.StepSide
            if side in ('Left', 'Right'):
                ln = L if L > 0 else fh + 2 * m
                sgn = 1 if side == 'Right' else -1
                cx = sgn * (fw / 2.0 - W / 2.0 + m / 2.0)
                c = centre + u * cx + v * (fp.Y.Value if L > 0 else 0)
                return self._rect(c, u, v, W + m, ln), f, n
            ln = L if L > 0 else fw + 2 * m
            sgn = 1 if side == 'Top' else -1
            cy = sgn * (fh / 2.0 - W / 2.0 + m / 2.0)
            c = centre + v * cy + u * (fp.X.Value if L > 0 else 0)
            return self._rect(c, u, v, ln, W + m), f, n
        if k == 'Through slot across':
            c = centre + v * ((o - centre).dot(v) + fp.Y.Value)
            return self._rect(c, u, v, fw + 2 * m, W), f, n
        c = o + u * fp.X.Value + v * fp.Y.Value
        if L <= 0:
            raise UserError('Length must be more than 0.')
        if k == 'Slot (round ends)':
            if L < W:
                L = W
            r = W / 2.0
            p1, p2 = c - ua * (L / 2.0 - r), c + ua * (L / 2.0 - r)
            disk1 = Part.Face(Part.Wire(Part.makeCircle(r, p1, n)))
            disk2 = Part.Face(Part.Wire(Part.makeCircle(r, p2, n)))
            rect = self._rect(c, ua, va, (L - W) if L > W else 0.01, W)
            return rect.fuse([disk1, disk2]).removeSplitter(), f, n
        rect = self._rect(c, ua, va, L, W)
        return rect, f, n

    @staticmethod
    def _rect(c, u, v, a, b):
        return poly_face([c - u * (a / 2) - v * (b / 2), c + u * (a / 2) - v * (b / 2),
                          c + u * (a / 2) + v * (b / 2), c - u * (a / 2) + v * (b / 2)])

    def make(self, fp, base):
        prof, f, n = self.profile(fp, base)
        depth = diag(base) * 2 if fp.Through else fp.Depth.Value
        if depth <= 0:
            raise UserError('Depth must be more than 0.')
        sl = getattr(fp, 'Slant', None)
        sl = sl.Value if sl is not None else 0.0
        if fp.Kind == 'Pocket' and sl > 0 and not fp.Through:
            tool = self._slanted(prof, n, depth, sl)       # r29: slanted walls
        else:
            tool = prof.extrude(n * -depth)
        r = fp.CornerRadius.Value
        if r > 0 and fp.Kind == 'Pocket':
            es = [e for e in tool.Edges if abs((e.Vertexes[0].Point - e.Vertexes[-1].Point).normalize().dot(n)) > 0.3]
            try:
                tool = tool.makeFillet(min(r, fp.Width.Value / 2.0 - 0.01), es)
            except Exception:
                raise UserError('Corner radius %g does not fit this pocket.' % r)
        return base.cut(tool)

    @staticmethod
    def _slanted(prof, n, depth, slant):
        """r29: pocket tool with walls slanted by `slant` deg: the floor is smaller than the opening."""
        if slant >= 80:
            raise UserError('Slant must be less than 80 degrees.')
        ta = math.tan(math.radians(slant))
        t, e = depth * ta, 1.0
        try:
            bot = prof.makeOffset2D(-t, 2)
            top = prof.makeOffset2D(e * ta, 2)
            if bot.isNull() or not bot.Faces or bot.Faces[0].Area < 1e-6:
                raise ValueError
        except Exception:
            raise UserError('The slanted walls meet before the floor. Use less depth or less slant.')
        bot.translate(n * -depth)
        top.translate(n * e)
        return Part.makeLoft([bot.Faces[0].OuterWire, top.Faces[0].OuterWire], True, True)

    def describe(self, fp):
        k = fp.Kind.split(' (')[0]
        d = 'through' if fp.Through else '%g deep' % fp.Depth.Value
        if fp.Kind == 'Step at edge':
            return 'Step %g wide, %s' % (fp.Width.Value, d)
        sl = getattr(fp, 'Slant', None)
        if fp.Kind == 'Pocket' and sl is not None and sl.Value > 0:
            d += ', %g\u00b0 walls' % sl.Value
        return '%s %g x %g, %s' % (k, fp.Length.Value, fp.Width.Value, d)


def slot(body, face, kind='Pocket', made=None, **vals):
    v = face_vals(body.Tip.Shape, face)
    v['Kind'] = kind
    v.update(vals)
    return add_feature(body, SlotPocket, 'Slot' if 'lot' in kind else ('Step' if 'Step' in kind else 'SizePocket'), made, **v)


# ================================================================ 3c. Groove by section
GROOVE_PROFILES = ('V', 'U (round bottom)', 'Square', 'Dovetail', 'Round (arc bottom)')


class Groove(Feature):
    KIND = 'Groove'
    ICON = 'groove'
    PROPS = EDGE_PROPS + (
        ('App::PropertyLinkSubGlobal', 'Path', 'A line / curve / sketch to follow (else the edge on the part)', None),
        ('App::PropertyEnumeration', 'Profile', 'Groove section', (GROOVE_PROFILES, 'V')),
        ('App::PropertyLength', 'Width', 'Width at the top', 10.0),
        ('App::PropertyLength', 'Depth', 'Depth', 5.0),
        ('App::PropertyAngle', 'Angle', 'Dovetail side angle', 15.0),
        ('App::PropertyBool', 'ExtendEnds', 'Run a straight groove out past both ends', True),
        ('App::PropertyBool', 'OtherFace', 'Cut into the other face next to the edge', False),
        ('App::PropertyAngle', 'VAngle', 'V groove included angle (0 = use the width)', 0.0),
        ('App::PropertyLength', 'Radius', 'Round groove: arc radius', 5.0))

    def path(self, fp, base):
        if fp.Path is not None and fp.Path[0] is not None:
            o, subs = fp.Path
            s = o.Shape
            es = [s.getElement(x) for x in subs if x.startswith('Edge')] if subs else list(s.Edges)
            if not es:
                raise UserError('The path has no edges.')
            return es
        return [find_edge(base, fp.EdgeName, fp.EdgePoint)]

    def make(self, fp, base):
        es = self.path(fp, base)
        try:
            w = Part.Wire(Part.__sortEdges__(es))
        except Exception:
            w = Part.Wire(es)
        e0 = w.OrderedEdges[0] if hasattr(w, 'OrderedEdges') else w.Edges[0]
        p0 = e0.valueAt(e0.FirstParameter)
        t = e0.tangentAt(e0.FirstParameter)
        t.normalize()
        # which face are we cutting into: faces touching the edge middle, top-most first
        mid = edge_mid(e0)
        faces = [f for f in base.Faces if f.distToShape(Part.Vertex(mid))[0] < 1e-3]
        faces.sort(key=lambda f: -face_normal(f).dot(Z))
        if faces:
            f = faces[1] if fp.OtherFace and len(faces) > 1 else faces[0]
            try:
                uv = f.Surface.parameter(p0)
                n = f.normalAt(uv[0], uv[1])
            except Exception:
                n = face_normal(f)
        else:
            n = Z
        n = n - t * n.dot(t)
        if n.Length < 1e-6:
            raise UserError('The groove path runs straight into the face. Pick an edge lying on the face.')
        n.normalize()
        lat = t.cross(n)
        W, D = fp.Width.Value, fp.Depth.Value
        if D <= 0 or (W <= 0 and fp.Profile not in ('V', 'Round (arc bottom)')):
            raise UserError('Width and depth must be more than 0.')
        e = max(0.5, W * 0.05)
        ext = 0.0
        if fp.ExtendEnds and len(w.Edges) == 1 and 'Line' in type(e0.Curve).__name__:
            ext = W + D + 2.0
            a = e0.valueAt(e0.FirstParameter) - t * ext
            b = e0.valueAt(e0.LastParameter) + t * ext
            w = Part.Wire(Part.LineSegment(a, b).toShape())
            p0 = a

        def P(x, y):  # x across, y up (out of the part)
            return p0 + lat * x + n * y
        k = fp.Profile
        va = getattr(fp, 'VAngle', None)
        va = va.Value if va is not None else 0.0
        if k == 'V' and va > 0:     # r29: V by angle and depth
            if va >= 180:
                raise UserError('V angle must be less than 180 degrees.')
            h = (D + e) * math.tan(math.radians(va / 2.0))
            prof = Part.makePolygon([P(-h, e), P(h, e), P(0, -D), P(-h, e)])
        elif k == 'Round (arc bottom)':     # r29: arc of the typed radius, depth up to the radius
            R = fp.Radius.Value
            if R <= 0 or D > R + 1e-9:
                raise UserError('Round groove: radius more than 0, depth at most the radius (%g).' % R)
            hw = math.sqrt(max(R * R - (R - D) ** 2, 0.0))
            prof = Part.Wire([Part.LineSegment(P(-hw, e), P(-hw, 0)).toShape(), Part.Arc(P(-hw, 0), P(0, -D), P(hw, 0)).toShape(),
                              Part.LineSegment(P(hw, 0), P(hw, e)).toShape(), Part.LineSegment(P(hw, e), P(-hw, e)).toShape()])
        elif k == 'V':
            prof = Part.makePolygon([P(-W / 2 - e * W / (2 * D), e), P(W / 2 + e * W / (2 * D), e), P(0, -D), P(-W / 2 - e * W / (2 * D), e)])
        elif k == 'Square':
            prof = Part.makePolygon([P(-W / 2, e), P(W / 2, e), P(W / 2, -D), P(-W / 2, -D), P(-W / 2, e)])
        elif k == 'Dovetail':
            b = W / 2 + D * math.tan(math.radians(fp.Angle.Value))
            prof = Part.makePolygon([P(-W / 2, e), P(W / 2, e), P(W / 2, 0), P(b, -D), P(-b, -D), P(-W / 2, 0), P(-W / 2, e)])
        else:
            r = W / 2.0
            if D < r:
                raise UserError('A U groove needs depth at least half the width (%g).' % r)
            arc = Part.Arc(P(-r, -(D - r)), P(0, -D), P(r, -(D - r))).toShape()
            prof = Part.Wire([Part.LineSegment(P(-r, e), P(-r, -(D - r))).toShape(), arc,
                              Part.LineSegment(P(r, -(D - r)), P(r, e)).toShape(),
                              Part.LineSegment(P(r, e), P(-r, e)).toShape()])
        tool = None
        if len(w.Edges) > 1:    # r29: the section stays upright along the whole drawing (lines + arcs + curves)
            for mode in (2, 1):
                try:
                    ps = Part.BRepOffsetAPI.MakePipeShell(w)
                    ps.setBiNormalMode(n)
                    ps.setTransitionMode(mode)
                    ps.add(prof, False, False)
                    ps.build()
                    ps.makeSolid()
                    s = ps.shape()
                    if s.Solids and s.isValid():
                        tool = s
                        break
                except Exception:
                    pass
        if tool is None:
            try:
                tool = w.makePipeShell([prof], True, False)
            except Exception:
                tool = w.makePipeShell([prof], True, True)
        if not tool.Solids:
            raise UserError('The groove section could not follow this path.')
        return base.cut(tool)

    def describe(self, fp):
        k = fp.Profile.split(' ')[0]
        if k == 'Round':
            return 'Round groove R%g x %g deep' % (fp.Radius.Value, fp.Depth.Value)
        va = getattr(fp, 'VAngle', None)
        if k == 'V' and va is not None and va.Value > 0:
            return 'V groove %g\u00b0 x %g deep' % (va.Value, fp.Depth.Value)
        return '%s groove %g wide x %g deep' % (k, fp.Width.Value, fp.Depth.Value)


def groove(body, edge=None, path=None, made=None, **vals):
    v = {}
    if edge:
        v.update(edge_vals(body.Tip.Shape, edge))
    if path is not None:
        v['Path'] = path
        v.setdefault('ExtendEnds', False)
    v.update(vals)
    return add_feature(body, Groove, 'Groove', made, **v)


# ================================================================ 4. Holes & bolt patterns
class Holes(Feature):
    KIND = 'Holes'
    ICON = 'holes'
    PROPS = FACE_PROPS + (
        ('App::PropertyEnumeration', 'HoleType', 'Drilled, tapped, helicoil core, counterbore or spotface', (HOLE_TYPES, 'Drilled')),
        ('App::PropertyLength', 'Diameter', 'Drill diameter (drilled / counterbore / spotface)', 10.0),
        ('App::PropertyString', 'Thread', 'Thread for tapped / helicoil: M12, 1/2-13 UNC, 1.25-7 UNC', 'M12'),
        ('App::PropertyLength', 'Depth', 'Hole depth (drill depth without the point)', 20.0),
        ('App::PropertyBool', 'Through', 'Right through the part', False),
        ('App::PropertyLength', 'ThreadDepth', 'Thread length (for the note)', 0.0),
        ('App::PropertyLength', 'CBoreDia', 'Counterbore / spotface diameter', 18.0),
        ('App::PropertyLength', 'CBoreDepth', 'Counterbore depth (spotface: clean-up depth)', 10.0),
        ('App::PropertyBool', 'DrillPoint', '118 degree drill point at the bottom', True),
        ('App::PropertyString', 'Positions', 'Typed X,Y list: 38.1,50; -38.1,50 (empty = use the grid)', ''),
        ('App::PropertyInteger', 'CountX', 'Grid: holes along X', 1),
        ('App::PropertyInteger', 'CountY', 'Grid: holes along Y', 1),
        ('App::PropertyLength', 'PitchX', 'Grid: spacing along X', 38.1),
        ('App::PropertyLength', 'PitchY', 'Grid: spacing along Y', 101.6),
        ('App::PropertyDistance', 'X', 'Single hole / grid centre X', 0.0),
        ('App::PropertyDistance', 'Y', 'Single hole / grid centre Y', 0.0),
        ('App::PropertyEnumeration', 'PosFrom', 'X / Y measured from', (POS_FROM, 'Face centre')))

    def drill(self, fp):
        t = fp.HoleType
        if t == 'Tapped':
            return parse_thread(fp.Thread)['tap']
        if t == 'Helicoil core':
            return parse_thread(fp.Thread)['helicoil']
        return fp.Diameter.Value

    def points(self, fp):
        txt = (fp.Positions or '').strip()
        if txt:
            return parse_points(txt)
        return grid_points(fp.CountX, fp.CountY, fp.PitchX.Value, fp.PitchY.Value, fp.X.Value, fp.Y.Value)

    def make(self, fp, base):
        f = _face(fp, base)
        o, u, v, n = _uv_origin(fp, f)
        d = self.drill(fp)
        if d <= 0:
            raise UserError('Hole diameter must be more than 0.')
        through = fp.Through
        depth = diag(base) * 2 if through else fp.Depth.Value
        if depth <= 0:
            raise UserError('Depth must be more than 0.')
        cb_d = cb_h = 0.0
        lift = 0.0
        if fp.HoleType in ('Counterbore', 'Spotface'):
            cb_d, cb_h = fp.CBoreDia.Value, fp.CBoreDepth.Value
            if cb_d <= d:
                raise UserError('Counterbore diameter must be bigger than the hole (%g).' % d)
            lift = 1.0 if fp.HoleType == 'Spotface' else 0.0
        tools = []
        for x, y in self.points(fp):
            p = o + u * x + v * y
            tools.append(hole_tool(p, n * -1, d, depth, through, fp.DrillPoint, cb_d, cb_h, lift))
        if not tools:
            raise UserError('No hole positions.')
        cut = tools[0] if len(tools) == 1 else tools[0].fuse(tools[1:])
        return base.cut(cut)

    def describe(self, fp):
        try:
            nh = len(self.points(fp))
        except Exception:
            nh = 0
        t = fp.HoleType
        dep = 'thru' if fp.Through else '%g deep' % fp.Depth.Value
        if t in ('Tapped', 'Helicoil core'):
            try:
                th = parse_thread(fp.Thread)
                what = ('tapped %s (drill \u00d8%g)' if t == 'Tapped' else 'helicoil %s core \u00d8%g') % (th['name'], self.drill(fp))
            except Exception:
                what = '%s %s' % (t.lower(), fp.Thread)
        elif t == 'Counterbore':
            what = '\u00d8%g c\'bore \u00d8%g x %g' % (fp.Diameter.Value, fp.CBoreDia.Value, fp.CBoreDepth.Value)
        elif t == 'Spotface':
            what = '\u00d8%g spotface \u00d8%g' % (fp.Diameter.Value, fp.CBoreDia.Value)
        else:
            what = '\u00d8%g' % fp.Diameter.Value
        return '%d hole%s %s, %s' % (nh, '' if nh == 1 else 's', what, dep)


def holes(body, face, made=None, **vals):
    v = face_vals(body.Tip.Shape, face)
    v.update(vals)
    return add_feature(body, Holes, 'Holes', made, **v)


# ================================================================ 6. Finish tools
class RadiusAll(Feature):
    KIND = 'Radius all edges'
    ICON = 'radiusall'
    PROPS = (('App::PropertyLength', 'Radius', 'One radius for every edge', 3.0),
             ('App::PropertyStringList', 'Skip', 'Edges to leave sharp (EdgeN)', []),
             ('App::PropertyVectorList', 'SkipPoints', 'Where the skipped edges are (to find them again)', []),
             ('App::PropertyEnumeration', 'Finish', 'Round or 45 deg chamfer', (('Round', 'Chamfer'), 'Round')))

    def make(self, fp, base):
        r = fp.Radius.Value
        cham = getattr(fp, 'Finish', 'Round') == 'Chamfer'
        if r <= 0:
            raise UserError('Radius must be more than 0.')
        skip = set()
        pts = list(fp.SkipPoints or [])
        for i, nm in enumerate(fp.Skip or []):
            try:
                e = find_edge(base, nm, pts[i] if i < len(pts) else None)
                skip.add(e.hashCode())
            except Exception:
                pass
        es = [e for e in base.Edges if e.hashCode() not in skip and e.Length > 1e-9]
        if not es:
            raise UserError('No edges left to round.')
        try:
            s = base.makeChamfer(r, es) if cham else base.makeFillet(r, es)
            if s.isValid() and s.Solids:
                return s
        except Exception:
            pass
        if cham:
            raise UserError('Chamfer %g does not fit every edge. Pick small edges to skip, or use a smaller size.' % r)
        hi = None
        if SM is not None:
            try:
                hi = SM.max_radius(base, es, r)
            except Exception:
                hi = None
        raise UserError('Radius %g does not fit every edge.%s Pick small edges to skip, or use a smaller radius.'
                        % (r, (' Largest that fits is about %.2f.' % hi) if hi else ''))

    def describe(self, fp):
        n = len(fp.Skip or [])
        if getattr(fp, 'Finish', 'Round') == 'Chamfer':
            return 'Chamfer all edges %g x 45\u00b0%s' % (fp.Radius.Value, (' (%d skipped)' % n) if n else '')
        return 'Radius all edges R%g%s' % (fp.Radius.Value, (' (%d skipped)' % n) if n else '')


def radius_all(body, radius=3.0, skip=(), made=None, finish='Round'):
    sh = body.Tip.Shape
    pts = [edge_mid(sh.getElement(x)) for x in skip]
    return add_feature(body, RadiusAll, 'RadiusAll', made, Radius=radius, Skip=list(skip), SkipPoints=pts, Finish=finish)


# r29: change only the size of a round / chamfer (double-click), ready sizes
READY_SIZES = (('Chamfer', 0.5), ('Chamfer', 1.0), ('Chamfer', 2.0), ('Round', 1.0), ('Round', 2.0), ('Round', 5.0))


def finish_size(o):
    """('Round' | 'Chamfer', size, property) of a fillet / chamfer / Radius All, else None."""
    t = getattr(o, 'TypeId', '')
    if t == 'PartDesign::Chamfer':
        return 'Chamfer', o.Size.Value, 'Size'
    if t == 'PartDesign::Fillet':
        return 'Round', o.Radius.Value, 'Radius'
    if type(getattr(o, 'Proxy', None)).__name__ == 'RadiusAll':
        return getattr(o, 'Finish', 'Round'), o.Radius.Value, 'Radius'
    return None


def set_finish_size(o, size):
    """New size in mm. A size that does not fit is taken back (UserError)."""
    info = finish_size(o)
    if info is None:
        raise UserError('Pick a round or a chamfer.')
    kind, old, prop = info
    if size <= 0:
        raise UserError('Size must be more than 0.')
    setattr(o, prop, float(size))
    o.Document.recompute()
    st = list(getattr(o, 'State', []) or [])
    if 'Invalid' in st or 'Error' in st or o.Shape.isNull() or not o.Shape.isValid():
        setattr(o, prop, float(old))
        o.Document.recompute()
        raise UserError('%s %g mm does not fit. It stays %g mm.' % (kind, size, old))
    try:
        auto_label(o)
    except Exception:
        pass
    return o


def casting_draft(body, angle=2.0, pull=None, neutral=None, made=None):
    """FreeCAD's own Draft on every side face (faces along the pull direction). Neutral plane = the
    parting face: the bottom face unless you give one."""
    doc = body.Document
    tip = body.Tip
    s = tip.Shape
    pull = Vector(pull) if pull is not None else Z
    pull.normalize()
    faces, bottom = [], None
    for i, f in enumerate(s.Faces):
        nm = 'Face%d' % (i + 1)
        if is_planar(f):
            n = face_normal(f)
            if abs(n.dot(pull)) < 1e-3:
                faces.append(nm)
            elif n.dot(pull) < -0.999 and (bottom is None or f.CenterOfMass.dot(pull) < s.getElement(bottom).CenterOfMass.dot(pull) - 1e-6
                                          or (abs(f.CenterOfMass.dot(pull) - s.getElement(bottom).CenterOfMass.dot(pull)) < 1e-6 and f.Area > s.getElement(bottom).Area)):
                bottom = nm
        else:
            try:
                ax = f.Surface.Axis
                if 'Cylinder' in type(f.Surface).__name__ and abs(ax.dot(pull)) > 0.999:
                    faces.append(nm)
            except Exception:
                pass
    neutral = neutral or bottom
    if not faces or neutral is None:
        raise UserError('No side faces along the pull direction (or no flat parting face) found.')
    d = body.newObject('PartDesign::Draft', 'CastingDraft')
    if made is not None:
        made.append(d)
    d.NeutralPlane = (tip, [neutral])
    d.Angle = angle
    flat = [f for f in faces if is_planar(s.getElement(f))]
    tries = [(faces, False), (faces, True)] + ([(flat, False), (flat, True)] if len(flat) < len(faces) else [])
    for fs, rev in tries:
        d.Base = (tip, fs)
        d.Reversed = rev
        doc.recompute()
        st = list(d.State)
        if 'Invalid' not in st and 'Error' not in st and not d.Shape.isNull() and d.Shape.isValid():
            break
    try:
        check_feature(d)
    except UserError:
        raise UserError('Draft could not be made on these faces. Do the draft before rounding edges '
                        '(Radius All / fillets) - drag it above them in the tree, or delete the rounds first.')
    return d


def shell(body, thickness=5.0, open_faces=(), made=None):
    """FreeCAD's own Thickness: hollow the part, walls inside, open faces removed."""
    doc = body.Document
    tip = body.Tip
    th = body.newObject('PartDesign::Thickness', 'Shell')
    if made is not None:
        made.append(th)
    th.Base = (tip, list(open_faces))
    th.Value = thickness
    try:
        th.Reversed = True   # walls go inside: outside sizes stay
    except Exception:
        pass
    try:
        th.Join = 'Intersection'
    except Exception:
        pass
    doc.recompute()
    bb0, bb1 = tip.Shape.BoundBox, th.Shape.BoundBox if not th.Shape.isNull() else None
    if bb1 is None or 'Invalid' in th.State or bb1.DiagonalLength > bb0.DiagonalLength + 1e-3:
        th.Reversed = not th.Reversed
        doc.recompute()
    check_feature(th)
    return th


class Rib(Feature):
    KIND = 'Rib'
    ICON = 'rib'
    PROPS = (('App::PropertyLinkSubGlobal', 'Path', 'The rib line (sketch line or edge)', None),
             ('App::PropertyLength', 'Thickness', 'Rib thickness', 8.0),
             ('App::PropertyEnumeration', 'Plane', 'Plane the rib stands in (Auto = from the sketch / main axes)',
              (('Auto', 'YZ', 'XZ', 'XY'), 'Auto')),
             ('App::PropertyBool', 'Flip', 'Grow to the other side of the line', False))

    def make(self, fp, base):
        if fp.Path is None or fp.Path[0] is None:
            raise UserError('Pick the rib line.')
        o, subs = fp.Path
        es = [o.Shape.getElement(x) for x in subs if x.startswith('Edge')] if subs else list(o.Shape.Edges)
        if not es:
            raise UserError('The rib line has no edges.')
        e = es[0]
        a, b = e.Vertexes[0].Point, e.Vertexes[-1].Point
        t = b - a
        if t.Length < 1e-6:
            raise UserError('The rib line has no length.')
        t.normalize()
        pn = None
        if fp.Plane == 'Auto':
            if o.TypeId.startswith('Sketcher::'):
                pn = o.Placement.Rotation.multVec(Z)
            else:
                cands = [Vector(1, 0, 0), Vector(0, 1, 0), Vector(0, 0, 1)]
                cands = [c for c in cands if abs(c.dot(t)) < 1e-6]
                pn = cands[0] if cands else t.cross(Z)
        else:
            pn = {'YZ': Vector(1, 0, 0), 'XZ': Vector(0, 1, 0), 'XY': Vector(0, 0, 1)}[fp.Plane]
        if abs(pn.dot(t)) > 1e-3:
            raise UserError('The rib line does not lie in the chosen plane.')
        D = diag(base) * 2
        T = fp.Thickness.Value
        best = None
        for sgn in ((-1,) if fp.Flip else ()) + (1, -1):
            g = pn.cross(t) * sgn
            slab = poly_face([a, b, b + g * D, a + g * D]).extrude(pn * T)
            slab.translate(pn * (-T / 2.0))
            pieces = slab.cut(base).Solids
            keep = [p for p in pieces if p.distToShape(e)[0] < 1e-3 and p.Volume < slab.Volume * 0.98]
            if keep:
                best = keep
                break
        if not best:
            raise UserError('The rib line must be over the part with material behind it (try Flip).')
        return base.fuse(best)

    def describe(self, fp):
        return 'Rib %g thick' % fp.Thickness.Value


def rib(body, path, thickness=8.0, made=None, **vals):
    vals.update(Path=path, Thickness=thickness)
    return add_feature(body, Rib, 'Rib', made, **vals)


MIRROR_PLANES = ('YZ plane (X=0)', 'XZ plane (Y=0)', 'XY plane (Z=0)', 'Picked face')


class MirrorHalf(Feature):
    KIND = 'Mirror half'
    ICON = 'mirrorhalf'
    PROPS = FACE_PROPS + (
        ('App::PropertyEnumeration', 'Plane', 'Mirror about', (MIRROR_PLANES, 'YZ plane (X=0)')),
        ('App::PropertyDistance', 'Offset', 'Move the mirror plane along its normal', 0.0))

    def make(self, fp, base):
        if fp.Plane == 'Picked face':
            f = _face(fp, base)
            p, n = f.CenterOfMass, face_normal(f)
        else:
            n = {'YZ': Vector(1, 0, 0), 'XZ': Vector(0, 1, 0), 'XY': Vector(0, 0, 1)}[fp.Plane[:2]]
            p = Vector(0, 0, 0)
        p = p + n * fp.Offset.Value
        m = base.mirror(p, n)
        return base.fuse(m)

    def describe(self, fp):
        return 'Mirror half about %s' % (fp.Plane.split(' (')[0] if fp.Plane != 'Picked face' else fp.FaceName)


def mirror_half(body, plane='YZ plane (X=0)', face=None, made=None, **vals):
    v = face_vals(body.Tip.Shape, face) if face else {}
    v['Plane'] = plane
    v.update(vals)
    return add_feature(body, MirrorHalf, 'MirrorHalf', made, **v)


# ================================================================ 8. Push / Pull
class PushPull(Feature):
    KIND = 'Push / pull'
    ICON = 'pushpull'
    PROPS = FACE_PROPS + (('App::PropertyDistance', 'Distance', '+ adds material (pull out), - removes it (push in)', 5.0),)

    def make(self, fp, base):
        f = _face(fp, base)
        d = fp.Distance.Value
        if abs(d) < 1e-6:
            return base
        n = face_normal(f)
        tool = f.extrude(n * d)
        if d > 0:
            return base.fuse(tool)
        return base.cut(tool)

    def describe(self, fp):
        d = fp.Distance.Value
        return '%s face %s by %g' % ('Pull' if d >= 0 else 'Push', fp.FaceName, abs(d))


def push_pull(body, face, distance, made=None):
    v = face_vals(body.Tip.Shape, face)
    v['Distance'] = distance
    return add_feature(body, PushPull, 'PushPull', made, **v)


# ================================================================ 11. Pads on a face (library items)
PAD_KINDS = ('Round boss', 'Rect pad', 'Lifting lug')


class FacePad(Feature):
    KIND = 'Pad on face'
    ICON = 'boss'
    PROPS = FACE_PROPS + (
        ('App::PropertyEnumeration', 'Kind', 'Round boss, rectangular pad or lifting lug', (PAD_KINDS, 'Round boss')),
        ('App::PropertyLength', 'Diameter', 'Boss diameter / lug width', 40.0),
        ('App::PropertyLength', 'Length', 'Pad length (X) / lug thickness', 60.0),
        ('App::PropertyLength', 'Width', 'Pad width (Y)', 40.0),
        ('App::PropertyLength', 'Height', 'Height above the face', 10.0),
        ('App::PropertyLength', 'HoleDia', 'Hole through it (0 = none)', 0.0),
        ('App::PropertyDistance', 'X', 'Centre X on the face', 0.0),
        ('App::PropertyDistance', 'Y', 'Centre Y on the face', 0.0),
        ('App::PropertyEnumeration', 'PosFrom', 'X / Y measured from', (POS_FROM, 'Face centre')))

    def make(self, fp, base):
        f = _face(fp, base)
        o, u, v, n = _uv_origin(fp, f)
        c = o + u * fp.X.Value + v * fp.Y.Value
        H = fp.Height.Value
        if H <= 0:
            raise UserError('Height must be more than 0.')
        k = fp.Kind
        hd = fp.HoleDia.Value
        if k == 'Round boss':
            r = fp.Diameter.Value / 2.0
            add = Part.makeCylinder(r, H, c, n)
            res = base.fuse(add)
            if hd > 0:
                res = res.cut(Part.makeCylinder(hd / 2.0, H + diag(base), c + n * H, n * -1))
            return res
        if k == 'Rect pad':
            L, W = fp.Length.Value, fp.Width.Value
            prof = SlotPocket._rect(c, u, v, L, W)
            res = base.fuse(prof.extrude(n * H))
            if hd > 0:
                res = res.cut(Part.makeCylinder(hd / 2.0, H + 1, c + n * H, n * -1))
            return res
        # lifting lug: plate standing on the face, round top, hole
        W, T = fp.Diameter.Value, fp.Length.Value
        r = W / 2.0
        hs = max(H - r, 0.01)
        pts = [c - u * r, c + u * r, c + u * r + n * hs]
        arc = Part.Arc(c + u * r + n * hs, c + n * (hs + r), c - u * r + n * hs).toShape()
        wire = Part.Wire([Part.LineSegment(pts[0], pts[1]).toShape(), Part.LineSegment(pts[1], pts[2]).toShape(),
                          arc, Part.LineSegment(c - u * r + n * hs, pts[0]).toShape()])
        plate = Part.Face(wire).extrude(v * T)
        plate.translate(v * (-T / 2.0))
        if hd > 0:
            plate = plate.cut(Part.makeCylinder(hd / 2.0, T + 2, c + n * hs - v * (T / 2.0 + 1), v))
        return base.fuse(plate)

    def describe(self, fp):
        if fp.Kind == 'Round boss':
            return 'Boss \u00d8%g x %g high' % (fp.Diameter.Value, fp.Height.Value)
        if fp.Kind == 'Rect pad':
            return 'Pad %g x %g x %g high' % (fp.Length.Value, fp.Width.Value, fp.Height.Value)
        return 'Lifting lug %g wide, %g thick' % (fp.Diameter.Value, fp.Length.Value)


def face_pad(body, face, kind='Round boss', made=None, **vals):
    v = face_vals(body.Tip.Shape, face)
    v['Kind'] = kind
    v.update(vals)
    return add_feature(body, FacePad, kind.split()[-1].capitalize(), made, **v)


# ================================================================ 16. Combine bodies, patterns
COMBINE = ('Add', 'Subtract', 'Keep common')


class Combine(Feature):
    KIND = 'Combine'
    ICON = 'combine'
    PROPS = (('App::PropertyLinkGlobal', 'Tool', 'The other body / part', None),
             ('App::PropertyEnumeration', 'Mode', 'Add it, subtract it or keep only the common part', (COMBINE, 'Add')))

    def make(self, fp, base):
        t = fp.Tool
        if t is None:
            raise UserError('Pick the other body or part.')
        s = t.Shape.copy()
        b = body_of(fp)
        if b is not None:
            s.transformShape(b.Placement.inverse().toMatrix(), True)
        if fp.Mode == 'Add':
            return base.fuse(s)
        if fp.Mode == 'Subtract':
            return base.cut(s)
        return base.common(s)

    def describe(self, fp):
        return '%s %s' % (fp.Mode, fp.Tool.Label if fp.Tool else '?')


def combine(body, tool, mode='Add', made=None):
    if tool == body:
        raise UserError('Pick another body, not the same one.')
    fp = add_feature(body, Combine, mode.split()[0], made, Tool=tool, Mode=mode)
    try:
        tool.ViewObject.Visibility = False
    except Exception:
        pass
    return fp


PATTERN_MODES = ('Linear', 'Polar', 'Along curve', 'Grid')
AXES = ('X', 'Y', 'Z')


class Pattern(Feature):
    KIND = 'Pattern'
    ICON = 'pattern'
    PROPS = (('App::PropertyLink', 'Feature', 'Feature to repeat', None),
             ('App::PropertyEnumeration', 'Mode', 'Linear, polar, along a curve or a grid', (PATTERN_MODES, 'Linear')),
             ('App::PropertyInteger', 'Count', 'How many in total (with the first one)', 3),
             ('App::PropertyLength', 'Spacing', 'Distance between copies (linear / along curve)', 30.0),
             ('App::PropertyEnumeration', 'Direction', 'Linear direction / polar axis', (AXES, 'X')),
             ('App::PropertyInteger', 'Count2', 'Grid: rows', 2),
             ('App::PropertyLength', 'Spacing2', 'Grid: row spacing', 30.0),
             ('App::PropertyEnumeration', 'Direction2', 'Grid: row direction', (AXES, 'Y')),
             ('App::PropertyVector', 'Centre', 'Polar centre', Vector(0, 0, 0)),
             ('App::PropertyAngle', 'TotalAngle', 'Polar: total angle (360 = all round)', 360.0),
             ('App::PropertyLinkSubGlobal', 'Curve', 'Along curve: the path', None),
             ('App::PropertyBool', 'Reverse', 'Go the other way', False))

    @staticmethod
    def _axis(name):
        return {'X': Vector(1, 0, 0), 'Y': Vector(0, 1, 0), 'Z': Vector(0, 0, 1)}[name]

    def placements(self, fp):
        n = max(1, int(fp.Count))
        sgn = -1 if fp.Reverse else 1
        out = []
        if fp.Mode == 'Linear':
            d = self._axis(fp.Direction) * (fp.Spacing.Value * sgn)
            out = [App.Placement(d * i, App.Rotation()) for i in range(1, n)]
        elif fp.Mode == 'Grid':
            d1 = self._axis(fp.Direction) * (fp.Spacing.Value * sgn)
            d2 = self._axis(fp.Direction2) * fp.Spacing2.Value
            for j in range(max(1, int(fp.Count2))):
                for i in range(n):
                    if i or j:
                        out.append(App.Placement(d1 * i + d2 * j, App.Rotation()))
        elif fp.Mode == 'Polar':
            tot = fp.TotalAngle.Value
            step = tot / n if abs(tot - 360) < 1e-6 else (tot / (n - 1) if n > 1 else 0)
            ax = self._axis(fp.Direction)
            c = fp.Centre
            for i in range(1, n):
                r = App.Rotation(ax, step * i * sgn)
                out.append(App.Placement(c - r.multVec(c), r))
        else:
            if fp.Curve is None or fp.Curve[0] is None:
                raise UserError('Pick the curve to follow.')
            o, subs = fp.Curve
            es = [o.Shape.getElement(x) for x in subs if x.startswith('Edge')] if subs else list(o.Shape.Edges)
            w = Part.Wire(Part.__sortEdges__(es))
            L = w.Length
            p0 = w.Vertexes[0].Point if not fp.Reverse else w.Vertexes[-1].Point
            d = w.discretize(Distance=max(fp.Spacing.Value, 1e-3)) if fp.Spacing.Value > 0 else []
            if fp.Reverse:
                d = list(reversed(w.discretize(Distance=max(fp.Spacing.Value, 1e-3))))
            for p in d[1:n]:
                out.append(App.Placement(p - d[0], App.Rotation()))
            if len(d) < n:
                raise UserError('Only %d copies fit on the curve (%.1f long) at this spacing.' % (len(d), L))
        return out

    def make(self, fp, base):
        f = fp.Feature
        if f is None or getattr(f, 'BaseFeature', None) is None:
            raise UserError('Pick a feature in the Body to repeat (not the first shape).')
        fs, bs = f.Shape, f.BaseFeature.Shape
        added = fs.cut(bs)
        removed = bs.cut(fs)
        res = base
        adds, cuts = [], []
        for pl in self.placements(fp):
            m = pl.toMatrix()
            if added.Volume > 1e-6:
                adds.append(added.transformed(m))
            if removed.Volume > 1e-6:
                cuts.append(removed.transformed(m))
        if adds:
            res = res.fuse(adds)
        if cuts:
            res = res.cut(cuts)
        return res

    def describe(self, fp):
        return '%s pattern of %s x %d' % (fp.Mode, fp.Feature.Label if fp.Feature else '?', fp.Count)


def pattern(body, feature, mode='Linear', made=None, **vals):
    vals.update(Feature=feature, Mode=mode)
    return add_feature(body, Pattern, 'Pattern', made, **vals)


# ================================================================ 16. complex shapes (Part objects)
def _hide(o):
    try:
        o.ViewObject.Visibility = False
    except Exception:
        pass


def place_result(doc, obj, mode='New body', body=None, made=None):
    """Sweep / loft / revolve result: a new Body (Auto Body) or added to / cut from a Body."""
    if mode == 'New body' or body is None:
        return auto_body(doc, obj, made)
    m = {'Add to body': 'Add', 'Cut from body': 'Subtract', 'Keep common': 'Keep common'}.get(mode, 'Add')
    combine(body, obj, m, made)
    _hide(obj)
    return body


def sweep(doc, profiles, path, path_subs=(), solid=True, frenet=True, made=None, mode='New body', body=None):
    sw = doc.addObject('Part::Sweep', 'Sweep')
    if made is not None:
        made.append(sw)
    sw.Sections = list(profiles)
    sw.Spine = (path, list(path_subs))
    sw.Solid = solid
    sw.Frenet = frenet
    doc.recompute()
    check_feature(sw)
    for p in profiles:
        _hide(p)
    _hide(path)
    place_result(doc, sw, mode, body, made)
    return sw


def loft(doc, profiles, solid=True, ruled=False, closed=False, made=None, mode='New body', body=None):
    lf = doc.addObject('Part::Loft', 'Loft')
    if made is not None:
        made.append(lf)
    lf.Sections = list(profiles)
    lf.Solid = solid
    lf.Ruled = ruled
    lf.Closed = closed
    doc.recompute()
    check_feature(lf)
    for p in profiles:
        _hide(p)
    place_result(doc, lf, mode, body, made)
    return lf


def revolve(doc, profile, axis_base=Vector(0, 0, 0), axis=Vector(0, 0, 1), angle=360.0, made=None, mode='New body', body=None):
    rv = doc.addObject('Part::Revolution', 'Revolve')
    if made is not None:
        made.append(rv)
    rv.Source = profile
    rv.Base = axis_base
    rv.Axis = axis
    rv.Angle = angle
    rv.Solid = True
    doc.recompute()
    check_feature(rv)
    _hide(profile)
    place_result(doc, rv, mode, body, made)
    return rv


class Thread(PartFeature):
    KIND = 'Thread'
    ICON = 'thread'
    PROPS = (('App::PropertyString', 'Thread', 'M12, 1/2-13 UNC, 1.25-7 UNC ...', 'M12'),
             ('App::PropertyLength', 'Length', 'Thread length', 20.0),
             ('App::PropertyEnumeration', 'Kind', 'Outside (bolt) adds a rod with thread; Inside makes the cutter', (('Outside', 'Inside'), 'Outside')),
             ('App::PropertyBool', 'LeftHand', 'Left hand thread', False))

    def make(self, fp, base):
        th = parse_thread(fp.Thread)
        D, P, L = th['major'], th['pitch'], fp.Length.Value
        if L <= 0:
            raise UserError('Length must be more than 0.')
        h = 0.5413 * P          # thread depth (ISO basic)
        r_min = D / 2.0 - h
        helix = Part.makeHelix(P, L + 2 * P, r_min, 0, bool(fp.LeftHand))
        helix.translate(Vector(0, 0, -P))
        x0, x1 = r_min - 0.25 * h, D / 2.0
        half = P * 0.42
        prof = Part.makePolygon([Vector(x0, 0, -half), Vector(x1, 0, -P * 0.06), Vector(x1, 0, P * 0.06),
                                 Vector(x0, 0, half), Vector(x0, 0, -half)])
        prof.translate(Vector(0, 0, -P))
        core = Part.makeCylinder(r_min, L)
        for frenet in (False, True):
            try:
                ridge = Part.Wire(helix).makePipeShell([prof], True, frenet)
                ridge = ridge.common(Part.makeCylinder(D / 2.0 + 1, L))
                s = core.fuse(ridge)
                if len(s.Solids) == 1 and s.isValid() and s.Volume > core.Volume + 0.3 * ridge.Volume:
                    return s.Solids[0]
            except Exception:
                pass
        raise UserError('The thread could not be made with these sizes.')

    def describe(self, fp):
        return '%s thread %s x %g long' % (fp.Kind, fp.Thread, fp.Length.Value)


def thread(doc, spec='M12', length=20.0, kind='Outside', made=None, body=True):
    return add_part(doc, Thread, 'Thread', made, body, Thread=spec, Length=length, Kind=kind)


class Pipe(PartFeature):
    KIND = 'Pipe'
    ICON = 'pipe'
    PROPS = (('App::PropertyLinkSub', 'Path', 'Centre line (sketch, line, curve)', None),
             ('App::PropertyLength', 'Outside', 'Outside diameter', 20.0),
             ('App::PropertyLength', 'Inside', 'Inside diameter (0 = solid bar)', 14.0))

    def make(self, fp, base):
        if fp.Path is None or fp.Path[0] is None:
            raise UserError('Pick the centre line.')
        o, subs = fp.Path
        es = [o.Shape.getElement(x) for x in subs if x.startswith('Edge')] if subs else list(o.Shape.Edges)
        w = Part.Wire(Part.__sortEdges__(es))
        e0 = w.OrderedEdges[0]
        p0 = e0.valueAt(e0.FirstParameter)
        t = e0.tangentAt(e0.FirstParameter)
        Do, Di = fp.Outside.Value, fp.Inside.Value
        if Di >= Do:
            raise UserError('Inside diameter must be smaller than the outside.')
        outer = w.makePipeShell([Part.Wire(Part.makeCircle(Do / 2.0, p0, t))], True, True)
        if Di > 0:
            inner = w.makePipeShell([Part.Wire(Part.makeCircle(Di / 2.0, p0, t))], True, True)
            outer = outer.cut(inner)
        return outer

    def describe(self, fp):
        return 'Pipe \u00d8%g / \u00d8%g' % (fp.Outside.Value, fp.Inside.Value)


def pipe(doc, path, subs=(), outside=20.0, inside=14.0, made=None, body=True):
    return add_part(doc, Pipe, 'Pipe', made, body, Path=(path, list(subs)), Outside=outside, Inside=inside)


SURF_METHODS = ('Auto', 'Ruled (2 curves)', 'Through curves', 'Fill boundary')


class CurveSurface(PartFeature):
    KIND = 'Surface from curves'
    ICON = 'surface'
    PROPS = (('App::PropertyLinkList', 'Curves', 'Curves in order (2 or more), or one closed boundary', []),
             ('App::PropertyEnumeration', 'Method', 'How the surface is made', (SURF_METHODS, 'Auto')),
             ('App::PropertyLength', 'Thickness', 'Thicken to a solid (0 = surface only)', 3.0))

    def make(self, fp, base):
        ws = []
        for o in fp.Curves:
            es = o.Shape.Edges
            if not es:
                continue
            try:
                ws.append(Part.Wire(Part.__sortEdges__(es)))
            except Exception:
                ws.append(Part.Wire(es[0]))
        if not ws:
            raise UserError('Pick the curves.')
        m = fp.Method
        if m == 'Auto':
            m = 'Fill boundary' if len(ws) == 1 else ('Ruled (2 curves)' if len(ws) == 2 else 'Through curves')
        if m == 'Ruled (2 curves)':
            if len(ws) != 2:
                raise UserError('Ruled needs exactly 2 curves.')
            srf = Part.makeRuledSurface(ws[0], ws[1])
        elif m == 'Through curves':
            srf = Part.makeLoft(ws, False, False)
        else:
            edges = [e for w in ws for e in w.Edges]
            try:
                srf = Part.makeFilledFace(edges)
            except Exception:
                srf = Part.Face(Part.Wire(edges))
        t = fp.Thickness.Value
        if t > 0:
            faces = srf.Faces
            sh = Part.Shell(faces) if len(faces) > 1 else faces[0]
            try:
                sol = sh.makeOffsetShape(t, 1e-4, fill=True)
            except Exception:
                sol = sh.makeThickness([], t, 1e-4)
            if sol.Solids:
                return sol.Solids[0] if len(sol.Solids) == 1 else sol
            raise UserError('The surface could not be thickened (try a smaller thickness).')
        return srf

    def describe(self, fp):
        return 'Surface from %d curve(s)%s' % (len(fp.Curves), (', %g thick' % fp.Thickness.Value) if fp.Thickness.Value else '')


def curve_surface(doc, curves, method='Auto', thickness=3.0, made=None, body=True):
    return add_part(doc, CurveSurface, 'Surface', made, body and thickness > 0, Curves=list(curves), Method=method,
                    Thickness=thickness)


# ================================================================ 19. Import & fix
def repair(shape, tol=0.01, sew=True, refine=True):
    """Fix tolerance, sew faces, make a solid, refine. Returns (shape, notes)."""
    notes = []
    s = shape.copy()
    try:
        s.fix(tol, tol, tol)
        notes.append('tolerance fixed')
    except Exception:
        pass
    if sew and not s.Solids and s.Faces:
        try:
            s.sewShape(tol)
            notes.append('faces sewn')
        except Exception:
            pass
        try:
            shells = s.Shells or [Part.Shell(s.Faces)]
            sol = [Part.Solid(sh) for sh in shells if sh.isClosed()]
            if sol:
                s = sol[0] if len(sol) == 1 else Part.Compound(sol)
                notes.append('made solid')
            else:
                notes.append('surface is open - kept as faces')
        except Exception as e:
            notes.append('could not make solid (%s)' % e)
    if refine and s.Solids:
        try:
            s = s.removeSplitter()
            notes.append('refined')
        except Exception:
            pass
    try:
        if s.Solids and s.Volume < 0:
            s.reverse()
    except Exception:
        pass
    return s, notes


def read_stl(path):
    """Triangles from an STL file (ASCII or binary), pure Python."""
    import struct
    with open(path, 'rb') as fh:
        data = fh.read()
    tris = []
    if data[:5].lower() == b'solid' and b'facet' in data[:2000]:
        import re
        nums = re.findall(rb'vertex\s+(\S+)\s+(\S+)\s+(\S+)', data)
        pts = [Vector(float(a), float(b), float(c)) for a, b, c in nums]
        tris = [pts[i:i + 3] for i in range(0, len(pts) - 2, 3)]
    else:
        n = struct.unpack('<I', data[80:84])[0]
        off = 84
        for i in range(n):
            v = struct.unpack('<12f', data[off:off + 48])
            tris.append([Vector(*v[3:6]), Vector(*v[6:9]), Vector(*v[9:12])])
            off += 50
    return tris


def mesh_to_shape(path, tol=0.05):
    """STL -> shape. Uses Mesh when FreeCAD has it, else reads the triangles itself."""
    try:
        import Mesh
        m = Mesh.Mesh(path)
        s = Part.Shape()
        s.makeShapeFromMesh(m.Topology, tol)
        return s, 'Mesh'
    except Exception:
        pass
    faces = []
    for a, b, c in read_stl(path):
        if (b - a).cross(c - a).Length < 1e-12:
            continue
        faces.append(Part.Face(Part.makePolygon([a, b, c, a])))
    if not faces:
        raise UserError('The STL file has no triangles.')
    return Part.Shell(faces), 'own reader'


def import_file(doc, path, made=None, body=True, tol=0.05):
    """STEP / IGES / BREP / STL -> repaired solid in a Body. DXF -> 2D objects (no body)."""
    import os
    ext = os.path.splitext(path)[1].lower()
    name = os.path.splitext(os.path.basename(path))[0]
    if ext == '.dxf':
        import importDXF
        before = set(o.Name for o in doc.Objects)
        importDXF.insert(path, doc.Name)
        objs = [o for o in doc.Objects if o.Name not in before]
        if made is not None:
            made.extend(objs)
        return objs, ['DXF lines added (%d objects). Use them for sketches or 2 Views to 3D.' % len(objs)]
    if ext in ('.stl',):
        raw, how = mesh_to_shape(path, tol)
        notes = ['mesh read (%s), %d triangles' % (how, len(raw.Faces))]
        shape, n2 = repair(raw, tol)
        notes += n2
    elif ext in ('.step', '.stp', '.iges', '.igs', '.brep', '.brp'):
        raw = Part.read(path)
        shape, notes = repair(raw, 1e-3, sew=not raw.Solids)
    else:
        raise UserError('Open STEP, IGES, BREP, STL or DXF files.')
    o = doc.addObject('Part::Feature', name.replace(' ', '_') or 'Imported')
    o.Label = name
    o.Shape = shape
    if made is not None:
        made.append(o)
    doc.recompute()
    if body and shape.Solids and len(shape.Solids) == 1:
        auto_body(doc, o, made)
        notes.append('put in a Body')
    elif shape.Solids and len(shape.Solids) > 1:
        notes.append('%d separate solids - not put in one Body' % len(shape.Solids))
    return [o], notes


# ================================================================ 5. Easy Sketch helpers
def new_sketch_on_face(doc, obj, face, made=None):
    """Sketch on a face. A face of a solid outside the active Body: the solid is made the base
    feature of a Body first (no 'make independent copy' dialog). Returns (sketch, body)."""
    b, tip, subs = target(doc, obj, [face], made)
    sk = b.newObject('Sketcher::SketchObject', 'Sketch')
    if made is not None:
        made.append(sk)
    try:
        sk.AttachmentSupport = (tip, subs)
    except Exception:
        sk.Support = (tip, subs)
    sk.MapMode = 'FlatFace'
    doc.recompute()
    return sk, b


def project_face_edges(sk, obj, face):
    """'Snap to Edges': every edge of the face becomes external (yellow) geometry in the sketch."""
    f = obj.Shape.getElement(face)
    names = []
    for i, e in enumerate(obj.Shape.Edges):
        for fe in f.Edges:
            if e.isSame(fe):
                names.append('Edge%d' % (i + 1))
                break
    n0 = len(external_geos(sk))
    for nm in names:
        try:
            sk.addExternal(obj.Name, nm)
        except Exception:
            pass
    sk.Document.recompute()
    return len(external_geos(sk)) - n0


def external_geos(sk):
    try:
        g = list(sk.ExternalGeo)
        return g[2:] if len(g) >= 2 else g
    except Exception:
        return []


def parse_point(text, last=(0.0, 0.0)):
    """Typed point while drawing: 'x,y' absolute, '@dx,dy' relative, 'L<A' length at angle
    (from the last point), '@L<A' same. Returns (x, y)."""
    import re
    t = (text or '').strip().replace(' ', '')
    rel = t.startswith('@')
    if rel:
        t = t[1:]
    m = re.match(r'^([-+]?\d*\.?\d+)<([-+]?\d*\.?\d+)$', t)
    if m:
        L, a = float(m.group(1)), math.radians(float(m.group(2)))
        return (last[0] + L * math.cos(a), last[1] + L * math.sin(a))
    m = re.match(r'^([-+]?\d*\.?\d+)[,;]([-+]?\d*\.?\d+)$', t)
    if m:
        x, y = float(m.group(1)), float(m.group(2))
        return (last[0] + x, last[1] + y) if rel else (x, y)
    raise UserError('Type x,y  or  @dx,dy  or  length<angle  (for example 50<17)')


def parse_step(text, last=(0.0, 0.0), direction=(1.0, 0.0)):
    """r29 typed drawing step: '50' = 50 mm on in the same direction, 'R20<90' = arc radius 20 turning
    90 deg left (minus = right), else parse_point. Returns ('line', (x, y)) or ('arc', R, A)."""
    import re
    t = (text or '').strip().replace(' ', '').lower()
    m = re.match(r'^r([-+]?\d*\.?\d+)[<,]([-+]?\d*\.?\d+)$', t)
    if m:
        R, A = float(m.group(1)), float(m.group(2))
        if R <= 0 or abs(A) < 1e-6 or abs(A) >= 360:
            raise UserError('Arc: type R radius<angle, for example R20<90 (minus angle turns right).')
        return ('arc', R, A)
    m = re.match(r'^([-+]?\d*\.?\d+)$', t)
    if m:
        L, k = float(m.group(1)), math.hypot(direction[0], direction[1]) or 1.0
        return ('line', (last[0] + L * direction[0] / k, last[1] + L * direction[1] / k))
    return ('line', parse_point(text, last))


def add_arc(sk, p, d, R, A, prev=None):
    """Arc from p leaving along d, radius R, turning A deg (plus = left), joined to prev (geo, pos).
    Returns (geo id, end pos, end point, end direction)."""
    import Sketcher
    k = math.hypot(d[0], d[1]) or 1.0
    dx, dy = d[0] / k, d[1] / k
    s = 1.0 if A > 0 else -1.0
    cx, cy = p[0] - dy * R * s, p[1] + dx * R * s
    a0 = math.atan2(p[1] - cy, p[0] - cx)
    a1 = a0 + math.radians(A)
    circ = Part.Circle(Vector(cx, cy, 0), Vector(0, 0, 1), R)
    g, spos, epos = (Part.ArcOfCircle(circ, a0, a1), 1, 2) if A > 0 else (Part.ArcOfCircle(circ, a1, a0), 2, 1)
    gid = sk.addGeometry(g, False)
    if prev is not None:
        sk.addConstraint(Sketcher.Constraint('Coincident', prev[0], prev[1], gid, spos))
    r = math.radians(A)
    return gid, epos, (cx + R * math.cos(a1), cy + R * math.sin(a1)), \
        (dx * math.cos(r) - dy * math.sin(r), dx * math.sin(r) + dy * math.cos(r))


def force_mm():
    """r29: mm everywhere, no unit choice."""
    g = App.ParamGet('User parameter:BaseApp/Preferences/Units')
    if g.GetInt('UserSchema', 0) != 0:
        g.SetInt('UserSchema', 0)
    try:
        if App.Units.getSchema() != 0:
            App.Units.setSchema(0)
    except Exception:
        pass
    return App.ParamGet('User parameter:BaseApp/Preferences/Units').GetInt('UserSchema', -1) == 0


def add_polyline(sk, pts, close=False):
    """Lines through the points, joined end to end (coincident), optionally closed."""
    import Sketcher
    ids = []
    pp = [Vector(p[0], p[1], 0) for p in pts]
    if close and (pp[0] - pp[-1]).Length > 1e-9:
        pp.append(pp[0])
    for a, b in zip(pp[:-1], pp[1:]):
        if (a - b).Length < 1e-9:
            continue
        ids.append(sk.addGeometry(Part.LineSegment(a, b), False))
    for i in range(1, len(ids)):
        sk.addConstraint(Sketcher.Constraint('Coincident', ids[i - 1], 2, ids[i], 1))
    if close and len(ids) > 2:
        sk.addConstraint(Sketcher.Constraint('Coincident', ids[-1], 2, ids[0], 1))
    return ids


def _ends(sk):
    out = []
    for i, g in enumerate(sk.Geometry):
        if sk.getConstruction(i) if hasattr(sk, 'getConstruction') else False:
            continue
        if hasattr(g, 'StartPoint') and not isinstance(g, Part.Circle):
            out.append((i, 1, Vector(g.StartPoint)))
            out.append((i, 2, Vector(g.EndPoint)))
    return out


def _coincident_set(sk):
    s = set()
    for c in sk.Constraints:
        if c.Type == 'Coincident':
            s.add((c.First, c.FirstPos))
            s.add((c.Second, c.SecondPos))
    return s


def auto_close(sk, tol=0.5):
    """Close small gaps: end points closer than tol are joined. Returns number of joins."""
    import Sketcher
    ends = _ends(sk)
    used = _coincident_set(sk)
    n = 0
    for a in range(len(ends)):
        ia, pa, va = ends[a]
        if (ia, pa) in used:
            continue
        best = None
        for b in range(len(ends)):
            ib, pb, vb = ends[b]
            if ib == ia or (ib, pb) in used:
                continue
            d = (va - vb).Length
            if d <= tol and (best is None or d < best[0]):
                best = (d, ib, pb)
        if best:
            sk.addConstraint(Sketcher.Constraint('Coincident', ia, pa, best[1], best[2]))
            used.add((ia, pa))
            used.add((best[1], best[2]))
            n += 1
    sk.Document.recompute()
    return n


def constrain_to_edges(sk, tol=0.5):
    """End points lying on a projected (yellow) corner get a coincident to it."""
    import Sketcher
    ext = external_geos(sk)
    used = _coincident_set(sk)
    n = 0
    for ia, pa, va in _ends(sk):
        if (ia, pa) in used:
            continue
        for k, g in enumerate(ext):
            gid = -3 - k
            for pos, p in ((1, getattr(g, 'StartPoint', None)), (2, getattr(g, 'EndPoint', None))):
                if p is not None and (Vector(p) - va).Length <= tol:
                    sk.addConstraint(Sketcher.Constraint('Coincident', ia, pa, gid, pos))
                    used.add((ia, pa))
                    n += 1
                    break
            if (ia, pa) in used:
                break
    sk.Document.recompute()
    return n


def open_ends(sk):
    """End points of sketch lines that touch nothing (the sketch is not closed there)."""
    pts = _ends(sk)
    out = []
    for i, p, v in pts:
        if not any(j != i and (v - w).Length < 1e-6 for j, q, w in pts):
            # a projected edge corner counts as a partner
            if not any(Vector(getattr(g, 'StartPoint', Vector(1e9, 0, 0))).sub(v).Length < 1e-6 or
                       Vector(getattr(g, 'EndPoint', Vector(1e9, 0, 0))).sub(v).Length < 1e-6 for g in external_geos(sk)):
                out.append((i, p, v))
    return out


# ================================================================ r27: Heli-Coil table, plain names, Draw on Face cut
# Heli-Coil (STI) tap drill / core sizes. Always check the insert maker's chart for the class of fit.
# (label, thread text, core mm, note)
HELICOIL = (
    ('M5x0.8', 'M5', 5.2, 'STI drill 5.2'),
    ('M6x1', 'M6', 6.3, 'STI drill 6.3'),
    ('M8x1.25', 'M8', 8.4, 'STI drill 8.4'),
    ('M10x1.5', 'M10', 10.5, 'STI drill 10.5'),
    ('M12x1.75', 'M12', 12.5, 'STI drill 12.5'),
    ('M16x2', 'M16', 16.5, 'STI drill 16.5'),
    ('M20x2.5', 'M20', 20.75, 'STI drill 20.75'),
    ('M24x3', 'M24', 25.0, 'STI drill 25'),
    ('#10-24 UNC', '#10-24', 5.16, 'STI drill 13/64'),
    ('1/4-20 UNC', '1/4-20', 6.75, 'STI drill 17/64'),
    ('5/16-18 UNC', '5/16-18', 8.43, 'STI drill Q'),
    ('3/8-16 UNC', '3/8-16', 10.26, 'STI drill X'),
    ('1/2-13 UNC', '1/2-13', 13.10, 'STI drill 33/64'),
    ('5/8-11 UNC', '5/8-11', 16.67, 'STI drill 21/32'),
    ('3/4-10 UNC', '3/4-10', 19.84, 'STI drill 25/32'),
    ('1-8 UNC', '1-8', 26.99, 'STI drill 1-1/16'),
    ('1.25-7 UNC', '1.25-7', 32.9, 'STI minor 32.53-32.97 (ASME B18.29.1), core 32.9'),
)
HELICOIL_NONE = '(type the thread)'
HELICOIL_NAMES = (HELICOIL_NONE,) + tuple('%s  core %g' % (a, c) for a, t, c, n in HELICOIL)


def helicoil_row(text):
    """Row of HELICOIL for a typed thread or a dropdown name, else None."""
    if not text or text == HELICOIL_NONE:
        return None
    for row in HELICOIL:
        if text == row[0] or text.startswith(row[0] + '  core'):
            return row
    try:
        th = _parse_thread_raw(text)
    except Exception:
        return None
    for row in HELICOIL:
        r = _parse_thread_raw(row[1])
        if abs(r['major'] - th['major']) < 0.02 and abs(r['pitch'] - th['pitch']) < 0.002:
            return row
    return None


_parse_thread_raw = parse_thread


def parse_thread(text):  # noqa: F811 - same as before, helicoil core from the table when listed
    th = _parse_thread_raw(text)
    row = None
    for r in HELICOIL:
        try:
            rr = _parse_thread_raw(r[1])
        except Exception:
            continue
        if abs(rr['major'] - th['major']) < 0.02 and abs(rr['pitch'] - th['pitch']) < 0.002:
            row = r
            break
    if row is not None:
        th['helicoil'] = row[2]
        th['helicoil_note'] = row[3]
    return th


_DEFAULT_NAMES = ('Pad', 'Pocket', 'Hole', 'Holes', 'Fillet', 'Chamfer', 'Slot', 'Step', 'SizePocket', 'PushPull',
                  'Groove', 'EndCut', 'RadiusAll', 'Rib', 'Draft', 'Thickness')


def plain_name(o):
    """Short shop-floor name for a feature, or None."""
    t = o.TypeId
    px = getattr(o, 'Proxy', None)
    k = type(px).__name__ if px is not None else ''
    try:
        if t == 'PartDesign::Pad':
            return 'Pull out %g mm' % o.Length.Value if o.Type not in ('ThroughAll', 1) else 'Pull out through all'
        if t == 'PartDesign::Pocket':
            return 'Push in through all' if o.Type in ('ThroughAll', 1) else 'Push in %g mm' % o.Length.Value
        if t == 'PartDesign::Hole':
            return 'Hole dia %g mm' % o.Diameter.Value
        if t == 'PartDesign::Fillet':
            return 'Round R%g mm' % o.Radius.Value
        if t == 'PartDesign::Chamfer':
            return 'Chamfer %g mm' % o.Size.Value
        if k == 'PushPull':
            d = o.Distance.Value
            return '%s %g mm' % ('Pull out' if d >= 0 else 'Push in', abs(d))
        if k == 'Holes':
            n = len(px.points(o))
            ht = o.HoleType
            what = {'Helicoil core': 'helicoil', 'Tapped': 'tapped', 'Counterbore': 'counterbored',
                    'Spotface': 'spotfaced'}.get(ht, '')
            s = '%d %shole%s' % (n, what + ' ' if what else '', '' if n == 1 else 's')
            if ht in ('Helicoil core', 'Tapped'):
                s += ' ' + o.Thread
            elif ht == 'Drilled':
                s += ' dia %g mm' % o.Diameter.Value
            return s
        if k == 'SlotPocket':
            kind = o.Kind.split(' (')[0]
            if 'lot' in kind or 'Step' in o.Kind:
                return '%s %g wide' % ('Step' if 'Step' in o.Kind else 'Slot', o.Width.Value)
            return 'Pocket %g x %g mm' % (o.Length.Value, o.Width.Value)
        if k == 'RadiusAll':
            if getattr(o, 'Finish', 'Round') == 'Chamfer':
                return 'Chamfer all %g mm' % o.Radius.Value
            return 'Round all R%g mm' % o.Radius.Value
        if px is not None and t == 'PartDesign::FeaturePython' and getattr(type(px), 'describe', None) not in (None, Feature.describe):
            return px.describe(o).split(',')[0][:40]
    except Exception:
        return None
    return None


def auto_label(o):
    """Give a feature its plain name unless the user renamed it. Returns the new label or None."""
    import re
    nm = plain_name(o)
    if not nm:
        return None
    lab = o.Label
    prev = getattr(o, 'LiteAutoLabel', None)
    base = re.sub(r'\d+$', '', lab)
    default = lab == o.Name or base in _DEFAULT_NAMES or base == re.sub(r'\d+$', '', o.Name)
    if not (default or (prev and lab.startswith(prev))):
        return None
    if prev == nm and lab.startswith(nm):
        return None
    if 'LiteAutoLabel' not in o.PropertiesList:
        try:
            o.addProperty('App::PropertyString', 'LiteAutoLabel', 'Lite', 'Last automatic name', 4)
        except Exception:
            o.addProperty('App::PropertyString', 'LiteAutoLabel', 'Lite', 'Last automatic name')
    o.LiteAutoLabel = nm
    o.Label = nm   # FreeCAD adds 001 by itself if the name is taken
    return o.Label


def label_all(doc):
    n = 0
    for o in doc.Objects:
        if o.TypeId.startswith('PartDesign::') and o.TypeId != 'PartDesign::Body':
            if auto_label(o):
                n += 1
    return n


CUT_MODES = ('Pull out', 'Push in', 'Through all')


def sketch_cut(sk, mode='Pull out', depth=10.0, feat=None):
    """Draw on Face step 3: Pad (pull out) or Pocket (push in / through all) from the sketch,
    in the sketch's Body. Pass feat to change an existing one (live preview). Returns the feature."""
    body = body_of(sk)
    if body is None:
        raise UserError('The sketch is not in a Body.')
    want = 'PartDesign::Pad' if mode == 'Pull out' else 'PartDesign::Pocket'
    if feat is not None and feat.TypeId != want:
        remove_feature(feat)
        feat = None
    if feat is None:
        feat = body.newObject(want, 'Pad' if want.endswith('Pad') else 'Pocket')
        feat.Profile = sk
        try:
            sk.Visibility = False
        except Exception:
            pass
    if mode == 'Through all':
        feat.Type = 'ThroughAll'
    else:
        feat.Type = 'Length'
        if depth <= 0:
            raise UserError('Depth must be more than 0.')
        feat.Length = float(depth)
    feat.Document.recompute()
    auto_label(feat)
    return feat
