# -*- coding: utf-8 -*-
# ASP Model - Edit History, Check & Fix, sizes, Feature Library, drawing numbers, command search.
# All plain logic (no Qt), so it is tested headless. Built by A.S.P.
import math
import FreeCAD as App
from FreeCAD import Vector
import Part
import ASPGeo as G

UserError = G.UserError


# ================================================================ 12. Edit History
def _q(x):
    try:
        return '%g' % x.Value
    except Exception:
        return '%g' % float(x)


def describe(o):
    """Plain-English line for a feature."""
    px = getattr(o, 'Proxy', None)
    if px is not None and hasattr(px, 'describe'):
        try:
            return px.describe(o)
        except Exception:
            pass
    t = o.TypeId
    try:
        if t == 'PartDesign::Pad':
            return 'Pad %s mm from %s' % (_q(o.Length), o.Profile[0].Label if o.Profile else 'sketch')
        if t == 'PartDesign::Pocket':
            return 'Pocket %s from %s' % ('through all' if o.Type in ('ThroughAll', 1) else _q(o.Length) + ' mm',
                                          o.Profile[0].Label if o.Profile else 'sketch')
        if t == 'PartDesign::Hole':
            return 'Hole \u00d8%s, %s deep' % (_q(o.Diameter), _q(o.Depth))
        if t == 'PartDesign::Fillet':
            return 'Round R%s on %d edge(s)' % (_q(o.Radius), len(o.Base[1]) if o.Base else 0)
        if t == 'PartDesign::Chamfer':
            return 'Chamfer %s on %d edge(s)' % (_q(o.Size), len(o.Base[1]) if o.Base else 0)
        if t == 'PartDesign::Draft':
            return 'Draft %s\u00b0 on %d face(s)' % (_q(o.Angle), len(o.Base[1]) if o.Base else 0)
        if t == 'PartDesign::Thickness':
            return 'Shell, walls %s mm' % _q(o.Value)
        if t == 'PartDesign::Revolution':
            return 'Revolve %s\u00b0' % _q(o.Angle)
        if t == 'PartDesign::Groove':
            return 'Turned groove %s\u00b0' % _q(o.Angle)
        if t in ('PartDesign::LinearPattern', 'PartDesign::PolarPattern'):
            return '%s x %d' % ('Linear pattern' if 'Linear' in t else 'Polar pattern', o.Occurrences)
        if t == 'PartDesign::Mirrored':
            return 'Mirror'
        if t == 'PartDesign::FeatureBase':
            return 'Base shape: %s' % (o.BaseFeature.Label if o.BaseFeature else '?')
        if t == 'Sketcher::SketchObject':
            return 'Sketch (%d lines/curves)' % len(o.Geometry)
        if t == 'Part::FeaturePython' and hasattr(o, 'Grooves'):
            return 'Ribbed block %s x %s x %s, %d grooves' % (_q(o.Length), _q(o.Width), _q(o.Height), o.Grooves)
    except Exception:
        pass
    return o.Label


def is_failed(o):
    try:
        st = list(o.State)
    except Exception:
        st = []
    if 'Invalid' in st or 'Error' in st:
        return True
    s = getattr(o, 'Shape', None)
    try:
        if s is not None and o.TypeId.startswith('PartDesign::') and o.TypeId != 'PartDesign::Body' \
                and not o.TypeId.startswith('PartDesign::Plane') and not o.TypeId.startswith('PartDesign::Line') \
                and not o.TypeId.startswith('PartDesign::Point') and not o.TypeId.startswith('PartDesign::CoordinateSystem') \
                and not o.TypeId.startswith('PartDesign::ShapeBinder') and not o.TypeId.startswith('PartDesign::SubShapeBinder'):
            return s.isNull() or not s.isValid()
    except Exception:
        return True
    return False


def history(doc):
    """[(object, text, failed, body_label)] in model order: every Body's features in order, then
    loose parts."""
    out = []
    seen = set()
    for b in [o for o in doc.Objects if o.TypeId == 'PartDesign::Body']:
        if b.BaseFeature is not None:
            out.append((b.BaseFeature, 'Base shape: %s' % describe(b.BaseFeature), is_failed(b.BaseFeature), b.Label))
            seen.add(b.BaseFeature.Name)
        for o in b.Group:
            seen.add(o.Name)
            if o.TypeId.startswith('App::Origin') or o.TypeId in ('App::Line', 'App::Plane', 'PartDesign::FeatureBase'):
                continue
            out.append((o, describe(o), is_failed(o), b.Label))
        seen.add(b.Name)
    for o in doc.Objects:
        if o.Name in seen or not hasattr(o, 'Shape') or o.TypeId.startswith('App::') or o.InList:
            continue
        if o.TypeId.startswith('TechDraw::') or o.TypeId.startswith('Spreadsheet'):
            continue
        out.append((o, describe(o), is_failed(o), ''))
    return out


# ================================================================ 9. Key sizes (edit on 3D)
_SIZE_TYPES = ('App::PropertyLength', 'App::PropertyDistance', 'App::PropertyAngle', 'App::PropertyFloat',
               'App::PropertyInteger', 'App::PropertyIntegerConstraint', 'App::PropertyFloatConstraint',
               'App::PropertyQuantity', 'App::PropertyQuantityConstraint')
_KEY = {'PartDesign::Pad': ('Length', 'Length2', 'Offset'), 'PartDesign::Pocket': ('Length', 'Length2', 'Offset'),
        'PartDesign::Hole': ('Diameter', 'Depth', 'CounterboreDiameter', 'CounterboreDepth'),
        'PartDesign::Fillet': ('Radius',), 'PartDesign::Chamfer': ('Size', 'Size2', 'Angle'),
        'PartDesign::Draft': ('Angle',), 'PartDesign::Thickness': ('Value',),
        'PartDesign::Revolution': ('Angle',), 'PartDesign::Groove': ('Angle',),
        'PartDesign::LinearPattern': ('Length', 'Occurrences'), 'PartDesign::PolarPattern': ('Angle', 'Occurrences'),
        'Part::Box': ('Length', 'Width', 'Height'), 'Part::Cylinder': ('Radius', 'Height', 'Angle'),
        'Part::Revolution': ('Angle',)}
_SKIP = ('Placement', 'Visibility', 'Label', 'Label2', 'ExpressionEngine', 'Refine', 'AttachmentOffset',
         'MapPathParameter', 'MapReversed', 'AllowCompound', 'SuppressedShape', 'Suppressed')


def key_sizes(o):
    """[(property, label, value, unit)] - the sizes of a feature you would want to change.
    Sketches: their named or driving dimensions."""
    out = []
    if o is None:
        return out
    if o.TypeId == 'Sketcher::SketchObject':
        for i, c in enumerate(o.Constraints):
            if c.Type in ('Distance', 'DistanceX', 'DistanceY', 'Radius', 'Diameter', 'Angle') and getattr(c, 'Driving', True):
                v = c.Value
                unit = '\u00b0' if c.Type == 'Angle' else 'mm'
                if c.Type == 'Angle':
                    v = math.degrees(v)
                out.append(('Constraint%d' % i, c.Name or '%s %d' % (c.Type, i + 1), v, unit))
        return out
    names = _KEY.get(o.TypeId)
    px = getattr(o, 'Proxy', None)
    if px is not None and hasattr(px, 'PROPS'):
        names = [n for t, n, tip, d in px.PROPS if t in _SIZE_TYPES]
    if names is None:
        names = [n for n in o.PropertiesList if o.getTypeIdOfProperty(n) in _SIZE_TYPES and n not in _SKIP
                 and o.getGroupOfProperty(n) not in ('Base', 'Attachment')]
    for n in names:
        if n not in o.PropertiesList:
            continue
        v = getattr(o, n)
        t = o.getTypeIdOfProperty(n)
        unit = '\u00b0' if 'Angle' in t else ('' if 'Integer' in t or 'Float' in t else 'mm')
        try:
            v = v.Value
        except Exception:
            pass
        out.append((n, n, float(v), unit))
    return out


def set_size(o, prop, value):
    """Change one size and recompute. Returns True when the feature is still fine. r30: one Undo step."""
    import LiteCommon as LC
    return LC.undo_step(o.Document, 'Size %s' % o.Label, _set_size, o, prop, value)


def _set_size(o, prop, value):
    if prop.startswith('Constraint') and o.TypeId == 'Sketcher::SketchObject':
        i = int(prop[10:])
        c = o.Constraints[i]
        q = App.Units.Quantity('%s deg' % value) if c.Type == 'Angle' else App.Units.Quantity('%s mm' % value)
        o.setDatum(i, q)
    else:
        G.set_prop(o, prop, value)
    o.Document.recompute()
    return not is_failed(o)


def size_labels(o):
    """[(text, 3D point)] for showing the sizes beside the feature."""
    out = []
    try:
        bb = o.Shape.BoundBox
        c = Vector(bb.XMax, bb.YMax, bb.ZMax)
    except Exception:
        c = Vector(0, 0, 0)
    for i, (p, lab, v, u) in enumerate(key_sizes(o)):
        out.append(('%s %g%s' % (lab, v, u if u != 'mm' else ''), c + Vector(0, 0, 6 * (i + 1))))
    return out


# ================================================================ 13. Check & Fix
class Issue(object):
    def __init__(self, kind, obj, text, fix=None, fix_text=''):
        self.kind, self.obj, self.text, self.fix, self.fix_text = kind, obj, text, fix, fix_text

    def __repr__(self):
        return '<%s %s: %s>' % (self.kind, getattr(self.obj, 'Label', '-'), self.text)


def _sketch_open(sk):
    try:
        if hasattr(sk, 'getOpenVertices'):
            ov = sk.getOpenVertices()
            return len(ov)
    except Exception:
        pass
    return len(G.open_ends(sk))


def _used_as_profile(sk):
    for o in sk.InList:
        if o.TypeId in ('PartDesign::Pad', 'PartDesign::Pocket', 'PartDesign::Revolution', 'PartDesign::Groove',
                        'PartDesign::AdditiveLoft', 'PartDesign::SubtractiveLoft', 'PartDesign::AdditivePipe',
                        'PartDesign::SubtractivePipe', 'PartDesign::Hole'):
            return True
    return False


def thin_walls(shape, limit):
    """[(thickness, point)] where two opposite flat faces (or a hole and the outside) are closer
    than limit with material between them."""
    out = []
    fs = shape.Faces
    for i in range(len(fs)):
        a = fs[i]
        if not G.is_planar(a):
            continue
        na = G.face_normal(a)
        for j in range(i + 1, len(fs)):
            b = fs[j]
            if not G.is_planar(b):
                continue
            nb = G.face_normal(b)
            if na.dot(nb) > -0.999:
                continue
            t = (a.CenterOfMass - b.CenterOfMass).dot(na)  # > 0: the faces point away, material between
            if t <= 1e-6 or t >= limit:
                continue
            try:
                d, pts, info = a.distToShape(b)
            except Exception:
                continue
            if abs(d - t) > 1e-3:
                continue
            p, q = pts[0]
            mid = (p + q) * 0.5
            if shape.isInside(mid, 1e-6, True):   # faces point away from each other: wall between
                out.append((t, mid))
    # round holes close to an outside flat face
    for f in fs:
        if 'Cylinder' not in type(f.Surface).__name__:
            continue
        for g in fs:
            if g is f or not G.is_planar(g):
                continue
            try:
                d, pts, info = f.distToShape(g)
            except Exception:
                continue
            if 1e-6 < d < limit:
                mid = (pts[0][0] + pts[0][1]) * 0.5
                if shape.isInside(mid, 1e-6, False):
                    out.append((d, mid))
    out.sort(key=lambda x: x[0])
    uniq = []
    for t, p in out:
        if not any((p - q).Length < 1e-3 for s, q in uniq):
            uniq.append((t, p))
    return uniq


def check(doc, thin=3.0):
    """Everything that is wrong, each with one plain line and, when possible, a fix."""
    issues = []
    for o in doc.Objects:
        t = o.TypeId
        if t == 'Sketcher::SketchObject':
            n = _sketch_open(o)
            if n:
                why = ('Pad / pocket needs a closed outline.' if _used_as_profile(o) or not o.InList
                       else 'Fine if it is a path or rib line.')
                issues.append(Issue('open sketch', o, '%s is not closed (%d open end%s). %s'
                                    % (o.Label, n, '' if n == 1 else 's', why),
                                    lambda o=o: G.auto_close(o, 1.0) and None or 'gaps up to 1 mm joined',
                                    'Join gaps up to 1 mm'))
        if is_failed(o) and t != 'PartDesign::Body':
            msg = ''
            try:
                msg = o.getStatusString()
            except Exception:
                pass
            issues.append(Issue('failed', o, '%s failed%s. Edit it (double-click) and change the size, or delete it.'
                                % (o.Label, (': ' + msg) if msg and msg != 'Valid' else ''),
                                lambda o=o: (o.touch(), o.Document.recompute()) and None or 'recomputed', 'Recompute'))
    # solids outside any Body
    loose = []
    for o in doc.Objects:
        if not hasattr(o, 'Shape') or o.TypeId.startswith('PartDesign::') or o.TypeId.startswith('App::') \
                or o.TypeId.startswith('Sketcher::') or o.TypeId.startswith('TechDraw::'):
            continue
        try:
            if o.Shape.isNull() or not o.Shape.Solids:
                continue
        except Exception:
            continue
        if G.body_of(o) is not None:
            continue
        users = [x for x in o.InList if not x.TypeId.startswith('App::')]
        if users:
            continue
        loose.append(o)
    for o in loose:
        def _fix(o=o):
            b = G.auto_body(o.Document, o)
            return 'now the base of %s' % b.Label
        issues.append(Issue('outside body', o, '%s is outside any Body: sketches / holes on it would ask to copy it.' % o.Label,
                            _fix, 'Put it in a Body'))
    # thin walls on each body result
    for b in [o for o in doc.Objects if o.TypeId == 'PartDesign::Body']:
        s = b.Shape
        if s.isNull() or not s.Solids:
            if b.Group or b.BaseFeature:
                issues.append(Issue('empty body', b, '%s has no solid. Check its first feature.' % b.Label))
            continue
        if not s.isValid():
            def _fx(b=b):
                if b.Tip is not None and hasattr(b.Tip, 'Refine'):
                    b.Tip.Refine = True
                    b.Document.recompute()
                    return 'refine switched on'
                return 'nothing to refine'
            issues.append(Issue('invalid', b, '%s has a broken shape (self-touching faces). Try Refine or a smaller size.' % b.Label,
                                _fx, 'Refine'))
        if len(s.Solids) > 1:
            issues.append(Issue('split', b, '%s is in %d separate pieces. A cut went right through - check the last cut.'
                                % (b.Label, len(s.Solids))))
        if thin and thin > 0:
            tw = thin_walls(s, thin)
            if tw:
                t, p = tw[0]
                issues.append(Issue('thin wall', b, '%s has a wall only %.2f mm thick (under %.1f mm) near X%.1f Y%.1f Z%.1f%s.'
                                    % (b.Label, t, thin, p.x, p.y, p.z, (' and %d more' % (len(tw) - 1)) if len(tw) > 1 else '')))
    return issues


def fix_all(issues):
    out = []
    for i in issues:
        if i.fix is None:
            continue
        try:
            r = i.fix()
            out.append('%s: %s' % (getattr(i.obj, 'Label', ''), r or i.fix_text))
        except Exception as e:
            out.append('%s: could not fix (%s)' % (getattr(i.obj, 'Label', ''), e))
    return out


# ================================================================ 11. Feature Library
# Built-in reusable features: (title, maker, values)
LIBRARY = {
    'Helicoil core 1.25-7 UNC': ('holes', {'HoleType': 'Helicoil core', 'Thread': '1.25-7 UNC', 'Depth': 50.0}),
    'Tapped hole 1.25-7 UNC': ('holes', {'HoleType': 'Tapped', 'Thread': '1.25-7 UNC', 'Depth': 50.0}),
    'Lifting lug': ('pad', {'Kind': 'Lifting lug', 'Diameter': 60.0, 'Length': 20.0, 'Height': 70.0, 'HoleDia': 30.0}),
    'Riser pad': ('pad', {'Kind': 'Round boss', 'Diameter': 80.0, 'Height': 15.0}),
    'Mounting slot 14 x 40': ('slot', {'Kind': 'Slot (round ends)', 'Length': 40.0, 'Width': 14.0, 'Through': True}),
    'Bolt boss M12': ('pad', {'Kind': 'Round boss', 'Diameter': 30.0, 'Height': 12.0, 'HoleDia': 10.2}),
}
_LIB = 'User parameter:BaseApp/Preferences/Mod/ASPModel/Library'
_SAVE_KEYS = {'Holes': 'holes', 'SlotPocket': 'slot', 'FacePad': 'pad', 'EndCut': 'endcut', 'Groove': 'groove',
              'PushPull': 'pushpull'}


def library():
    """Built-in + your saved features: {name: (maker, values)}"""
    import json
    out = dict(LIBRARY)
    try:
        g = App.ParamGet(_LIB)
        for n in g.GetStrings():
            try:
                k, v = json.loads(g.GetString(n))
                out[n] = (k, v)
            except Exception:
                pass
    except Exception:
        pass
    return out


def save_to_library(name, fp):
    """Save the sizes of an ASP feature (holes, slot, pad ...) under a name."""
    import json
    px = getattr(fp, 'Proxy', None)
    k = _SAVE_KEYS.get(type(px).__name__)
    if k is None:
        raise UserError('Only ASP holes, slots, pads, end cuts, grooves and push/pull can be saved.')
    name = (name or '').strip()
    if not name:
        raise UserError('Give it a name.')
    vals = {}
    for t, n, tip, d in px.PROPS:
        if n in ('FaceName', 'FacePoint', 'FaceNormal', 'EdgeName', 'EdgePoint', 'Path', 'X', 'Y'):
            continue
        v = getattr(fp, n)
        try:
            v = v.Value
        except Exception:
            pass
        if isinstance(v, (int, float, str, bool)):
            vals[n] = v
    App.ParamGet(_LIB).SetString(name, json.dumps([k, vals]))
    return name


def delete_from_library(name):
    App.ParamGet(_LIB).RemString(name)


def place_from_library(name, body, face, made=None, x=0.0, y=0.0):
    lib = library()
    if name not in lib:
        raise UserError('No feature called %s in the library.' % name)
    k, vals = lib[name]
    vals = dict(vals)
    if k in ('holes', 'slot', 'pad'):
        vals.setdefault('X', x)
        vals.setdefault('Y', y)
    if k == 'holes':
        fp = G.holes(body, face, made, **vals)
    elif k == 'slot':
        fp = G.slot(body, face, vals.pop('Kind', 'Pocket'), made, **vals)
    elif k == 'pad':
        fp = G.face_pad(body, face, vals.pop('Kind', 'Round boss'), made, **vals)
    elif k == 'endcut':
        v = G.face_vals(body.Tip.Shape, face)
        v.update(vals)
        fp = G.add_feature(body, G.EndCut, 'EndCut', made, **v)
    elif k == 'pushpull':
        v = G.face_vals(body.Tip.Shape, face)
        v.update(vals)
        fp = G.add_feature(body, G.PushPull, 'PushPull', made, **v)
    else:
        raise UserError('%s needs an edge, place it with the Groove tool.' % name)
    fp.Label = name.replace(' ', '_')[:40]
    return fp


# ================================================================ 10. numbers from a drawing
def parse_dim(text, inch=False):
    """Dimension text -> mm value (or None). 'Ø25.4' 25.4, 'R12' 12, '2X Ø10' 10, '45°' 45,
    '1-1/4' 1.25 (x 25.4 with inch), '26.416±0.1' 26.416, '80 F7' 80, '3/8-16 UNC' None."""
    import re
    if text is None:
        return None
    t = text.strip().replace(',', '.').replace('\u2300', '\u00d8')
    if re.search(r'\d+\s*-\s*\d+\s*(UNC|UNF)', t, re.I) or re.match(r'^M\d', t, re.I):
        return None
    t = re.sub(r'^\s*\d+\s*[xX\u00d7]\s*', '', t)     # 2X ...
    t = re.sub(r'^[\u00d8\u2205RrSsØ\s]+', '', t)
    deg = '\u00b0' in t
    m = re.match(r'^(\d+)[- ](\d+)/(\d+)', t)
    if m:
        v = int(m.group(1)) + float(m.group(2)) / float(m.group(3))
    else:
        m = re.match(r'^(\d+)/(\d+)', t)
        if m:
            v = float(m.group(1)) / float(m.group(2))
        else:
            m = re.match(r'^[-+]?(\d*\.?\d+)', t)
            if not m:
                return None
            v = float(m.group(0))
    if deg:
        return v
    return round(v * 25.4, 4) if inch else v


def dxf_texts(path):
    """[(text, x, y)] of TEXT / MTEXT / DIMENSION in a DXF (dimension = its measured value)."""
    out = []
    with open(path, 'rb') as fh:
        raw = fh.read().decode('utf-8', 'ignore').replace('\r\n', '\n').split('\n')
    pairs = []
    for i in range(0, len(raw) - 1, 2):
        try:
            pairs.append((int(raw[i].strip()), raw[i + 1].strip()))
        except ValueError:
            continue
    ent = None
    for code, val in pairs + [(0, 'EOF')]:
        if code == 0:
            if ent and ent.get('type') in ('TEXT', 'MTEXT', 'DIMENSION'):
                txt = ent.get(1, '')
                if ent['type'] == 'DIMENSION':
                    if txt in ('', '<>') and 42 in ent:
                        txt = '%g' % float(ent[42])
                    elif '<>' in txt and 42 in ent:
                        txt = txt.replace('<>', '%g' % float(ent[42]))
                    x, y = float(ent.get(11, ent.get(10, 0))), float(ent.get(21, ent.get(20, 0)))
                else:
                    x, y = float(ent.get(10, 0)), float(ent.get(20, 0))
                import re
                txt = re.sub(r'\\[A-Za-z][^;]*;', '', txt).replace('%%c', '\u00d8').replace('%%C', '\u00d8') \
                    .replace('%%d', '\u00b0').replace('%%p', '\u00b1').replace('{', '').replace('}', '')
                if txt.strip():
                    out.append((txt.strip(), x, y))
            ent = {'type': val}
        elif ent is not None and code not in ent:
            ent[code] = val
    return out


def dxf_lines(path):
    """[(kind, [(x, y), ...])] of LINE / LWPOLYLINE / CIRCLE / ARC in a DXF, for a quick picture."""
    with open(path, 'rb') as fh:
        raw = fh.read().decode('utf-8', 'ignore').replace('\r\n', '\n').split('\n')
    pairs = []
    for i in range(0, len(raw) - 1, 2):
        try:
            pairs.append((int(raw[i].strip()), raw[i + 1].strip()))
        except ValueError:
            continue
    out = []
    ent, pts = None, []

    def flush():
        if ent is None:
            return
        k = ent.get('type')
        try:
            if k == 'LINE':
                out.append((k, [(float(ent[10]), float(ent[20])), (float(ent[11]), float(ent[21]))]))
            elif k == 'LWPOLYLINE' and len(pts) > 1:
                q = list(pts)
                if int(ent.get(70, 0)) & 1:
                    q.append(q[0])
                out.append((k, q))
            elif k in ('CIRCLE', 'ARC'):
                cx, cy, r = float(ent[10]), float(ent[20]), float(ent[40])
                a0, a1 = (0.0, 360.0) if k == 'CIRCLE' else (float(ent[50]), float(ent[51]))
                if a1 < a0:
                    a1 += 360.0
                n = max(8, int((a1 - a0) / 10))
                out.append((k, [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                                 cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]))
        except (KeyError, ValueError):
            pass
    for code, val in pairs + [(0, 'EOF')]:
        if code == 0:
            flush()
            ent, pts = {'type': val}, []
        elif ent is not None:
            if ent['type'] == 'LWPOLYLINE' and code == 10:
                pts.append([float(val), 0.0])
            elif ent['type'] == 'LWPOLYLINE' and code == 20 and pts:
                pts[-1][1] = float(val)
            elif code not in ent:
                ent[code] = val
    return [(k, [tuple(p) for p in q]) for k, q in out]


def pdf_texts(path, page=1):
    """[(text, x, y)] of the text on a PDF page (pt)."""
    import PdfVector
    with open(path, 'rb') as fh:
        d = PdfVector.read_page_full(fh.read(), page)
    return [(t, p[0], p[1]) for t, p in (d.get('texts') or [])]


# ================================================================ 17. command search, 15. smart toolbar
def rank_commands(query, items, limit=12):
    """items: [(command, menu text, tooltip)] -> best matches for the typed words."""
    q = (query or '').lower().strip()
    if not q:
        return [c for c, t, tip in items[:limit]]
    words = q.split()
    scored = []
    for c, t, tip in items:
        tl, tipl = (t or '').lower(), (tip or '').lower()
        s = 0
        if tl == q:
            s += 100
        if tl.startswith(q):
            s += 50
        for w in words:
            if w in tl:
                s += 20 + (10 if any(x.startswith(w) for x in tl.split()) else 0)
            elif w in tipl:
                s += 5
            elif w in c.lower():
                s += 3
            else:
                s -= 30
        if s > 0:
            scored.append((-s, len(t or ''), c))
    scored.sort()
    return [c for s, n, c in scored[:limit]]


CONTEXT = {
    'face': ('ASP_SketchOnFace', 'ASP_PushPull', 'ASP_Holes', 'ASP_Slot', 'ASP_Shell', 'ASP_CastDraft', 'ASP_EndCut',
             'ASP_Library', 'ASP_RepeatLast', 'Std_Measure'),
    'edge': ('PartDesign_Fillet', 'PartDesign_Chamfer', 'ASP_Groove', 'ASP_RadiusAll', 'ASP_SnapEdges', 'ASP_EndCut',
             'Std_Measure'),
    'sketch': ('PartDesign_Pad', 'PartDesign_Pocket', 'ASP_Revolve', 'ASP_Sweep', 'ASP_Rib',
               'ASP_CloseSketch', 'ASP_Pipe'),
    'edit sketch': ('ASP_SnapEdges', 'ASP_TypedPoint', 'ASP_CloseSketch', 'Sketcher_CreatePolyline', 'Sketcher_CreateRectangle',
                    'Sketcher_CreateCircle', 'Sketcher_Dimension', 'Sketcher_LeaveSketch'),
    'body': ('ASP_Combine', 'ASP_MirrorHalf', 'ASP_RadiusAll', 'ASP_ChamferAll', 'ASP_Pattern', 'ASP_CheckFix', 'ASP_History'),
    'none': ('ASP_Block', 'Part_LiteShapeMaker', 'ASP_ImportFix'),   # r28: one entry each (Cylinder is in Block,
    # Ribbed Block in Shape Maker, Guide and Find a Tool are on the help strip)
}


def selection_kind(sel, editing_sketch=False):
    """sel: [(object, [sub names])] -> 'face' / 'edge' / 'sketch' / 'body' / 'none'."""
    if editing_sketch:
        return 'edit sketch'
    if not sel:
        return 'none'
    o, subs = sel[0]
    if any(s.startswith('Face') for s in subs):
        return 'face'
    if any(s.startswith('Edge') for s in subs):
        return 'edge'
    if o.TypeId == 'Sketcher::SketchObject' or (hasattr(o, 'Shape') and not o.Shape.isNull() and not o.Shape.Solids):
        return 'sketch'
    return 'body'


PIE_DEFAULT = ('ASP_SketchOnFace', 'ASP_PushPull', 'ASP_Holes', 'PartDesign_Fillet', 'ASP_Slot', 'ASP_EndCut',
               'Std_Measure', 'ASP_CommandSearch')
