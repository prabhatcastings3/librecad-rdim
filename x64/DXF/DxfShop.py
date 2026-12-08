# DXF workbench shop tools: layers, hatch, blocks, pattern maker, casting weight, holes. Built by A.S.P.
# Works without the GUI (checked by the CI smoke test).
import math
import FreeCAD as App
import Part
import DxfIO

V = App.Vector

# name, line colour, line width (px), line style
SHOP_LAYERS = [
    ('Outline', (0.0, 0.0, 0.0), 3.0, 'Solid'),
    ('Centre', (0.85, 0.0, 0.0), 1.0, 'Dashdot'),
    ('Hidden', (0.0, 0.3, 0.8), 1.0, 'Dashed'),
    ('Dimension', (0.0, 0.5, 0.0), 1.0, 'Solid'),
    ('Text', (0.0, 0.0, 0.0), 1.0, 'Solid'),
    ('Hatch', (0.35, 0.35, 0.35), 1.0, 'Solid'),
    ('Pattern', (0.95, 0.5, 0.0), 2.0, 'Solid'),
]

# g/cc and usual pattern shrinkage %
MATERIALS = {
    'Cast iron': {'density': 7.2, 'shrink': 1.0, 'hatch': 'Cast iron (ANSI31)'},
    'Steel': {'density': 7.85, 'shrink': 2.0, 'hatch': 'Steel (ANSI32)'},
    'Bronze / Brass': {'density': 8.7, 'shrink': 1.5, 'hatch': 'Bronze / Brass (ANSI33)'},
    'Aluminium': {'density': 2.7, 'shrink': 1.3, 'hatch': 'Aluminium (cross hatch)'},
}
MATERIAL_NAMES = list(MATERIALS.keys())


def layer_by_name(doc, name):
    for o in doc.Objects:
        if DxfIO._ptype(o) == 'Layer' and o.Label == name:
            return o
    return None


def shop_layers(doc):
    """Make the shop layers once (Outline, Centre, Hidden, Dimension, Text, Hatch, Pattern). Returns {name: layer}."""
    import Draft
    DxfIO.use_doc(doc)
    out = {}
    for name, col, w, style in SHOP_LAYERS:
        ly = layer_by_name(doc, name)
        if ly is None:
            try:
                ly = Draft.make_layer(name, line_color=col, line_width=w, draw_style=style)
            except TypeError:
                ly = Draft.make_layer(name)
            ly.Label = name
        out[name] = ly
    doc.recompute()
    return out


def put_on_layer(objs, doc, name):
    ly = shop_layers(doc)[name] if layer_by_name(doc, name) is None else layer_by_name(doc, name)
    g = list(ly.Group)
    for o in objs:
        if o not in g:
            g.append(o)
    ly.Group = g
    return ly


def apply_styles():
    """Same dimension look in DXF and TechDraw (ISO, 3.5 mm text, 2.5 mm arrows). Done once."""
    p = App.ParamGet('User parameter:BaseApp/Preferences/Mod/Lite')
    if p.GetInt('DxfStyleVersion', 0) >= 1:
        return False
    d = App.ParamGet('User parameter:BaseApp/Preferences/Mod/Draft')
    d.SetFloat('textheight', 3.5)
    d.SetFloat('arrowsize', 2.5)
    d.SetInt('dimPrecision', 1)
    t = App.ParamGet('User parameter:BaseApp/Preferences/Mod/TechDraw/Dimensions')
    t.SetFloat('FontSize', 3.5)
    t.SetFloat('ArrowSize', 2.5)
    p.SetInt('DxfStyleVersion', 1)
    return True


# ---------------------------------------------------------------- faces from a drawing
def make_face(objs):
    """Closed profiles -> one flat face (inner loops become holes)."""
    edges = []
    for o in DxfIO.shapes_only(objs):
        edges += [e.copy() for e in o.Shape.Edges]
    if not edges:
        raise RuntimeError('pick a closed profile (lines, arcs, circles or a polyline).')
    wires = []
    for grp in Part.sortEdges(edges):
        w = Part.Wire(grp)
        if w.isClosed():
            wires.append(w)
    if not wires:
        op, _ = DxfIO.profile_check(objs)
        raise RuntimeError('the profile is not closed (%d open ends). Use Profile Check to see them.' % len(op))
    try:
        f = Part.makeFace(wires, 'Part::FaceMakerBullseye')
    except Exception:
        f = Part.Face(wires[0])
    if f.isNull() or f.Area < 1e-9:
        raise RuntimeError('could not make a face from this profile.')
    return f


def _to_xy(face):
    """Placement that maps the face's plane to XY (and its inverse)."""
    pl = face.findPlane() if hasattr(face, 'findPlane') else None
    if pl is None:
        try:
            pl = face.Surface
        except Exception:
            pl = None
    n = V(pl.Axis) if pl is not None else V(0, 0, 1)
    rot = App.Rotation(n, V(0, 0, 1))
    m = App.Placement(V(), rot)
    return m


# ---------------------------------------------------------------- hatch
def hatch(objs, doc, material='Cast iron', spacing=0.0, angle=45.0):
    """Hatch inside a closed profile with the Lite material patterns (same as Section Face)."""
    import SectionFace
    face = make_face(objs)
    m = _to_xy(face)
    f2 = face.copy()
    f2.Placement = m.multiply(f2.Placement)
    if not spacing:
        bb = f2.BoundBox
        spacing = SectionFace.auto_spacing(max(bb.XLength, bb.YLength))
    pat = MATERIALS.get(material, MATERIALS['Cast iron'])['hatch']
    lines = SectionFace.hatch_face(f2, angle, spacing, pat)
    if not lines:
        raise RuntimeError('no hatch lines fit: make the spacing smaller.')
    c = Part.Compound(lines)
    c.Placement = m.inverse().multiply(c.Placement)
    h = doc.addObject('Part::Feature', 'Hatch')
    h.Shape = c
    h.addProperty('App::PropertyString', 'Material', 'DXF', 'hatch material')
    h.Material = material
    try:
        put_on_layer([h], doc, 'Hatch')
    except Exception:
        pass
    doc.recompute()
    return h


def make_block(objs, doc):
    import Draft
    DxfIO.use_doc(doc)
    b = Draft.make_block(list(objs))
    doc.recompute()
    return b


# ---------------------------------------------------------------- pattern maker
def pattern(objs, doc, material='Cast iron', shrink=None, allowance=0.0, draft=0.0, depth=0.0):
    """Pattern from a finished part: machining allowance added, then scaled up by the shrinkage.
    objs = closed 2D profile (with depth > 0 a 3D pattern with draft angle is made too) or a solid.
    Returns (pattern_object, solid_object_or_None)."""
    if shrink is None:
        shrink = MATERIALS.get(material, MATERIALS['Cast iron'])['shrink']
    k = 1.0 + float(shrink) / 100.0
    solids = [o for o in objs if getattr(o, 'Shape', None) is not None and o.Shape.Solids]
    if solids:
        sh = solids[0].Shape.copy()
        if allowance > 0:
            sh = sh.makeOffsetShape(float(allowance), 1e-3, join=0, fill=False)
        sh = _scaled(sh, k)
        p = doc.addObject('Part::Feature', 'Pattern3D')
        p.Shape = sh
        _pattern_props(p, material, shrink, allowance, draft)
        doc.recompute()
        return p, p
    face = make_face(objs)
    if allowance > 0:
        face = _offset_face(face, float(allowance))
    face = _scaled(face, k)
    if face.Faces:
        face = face.Faces[0]
    prof = doc.addObject('Part::Feature', 'Pattern')
    prof.Shape = face
    _pattern_props(prof, material, shrink, allowance, draft)
    try:
        put_on_layer([prof], doc, 'Pattern')
    except Exception:
        pass
    solid = None
    if depth and depth > 0:
        n = face.normalAt(0, 0)
        shape = None
        if draft:
            try:
                shape = _draft_block(face, n, float(depth), float(draft))
            except Exception as e:
                App.Console.PrintWarning('Pattern block with draft: %s - made straight instead\n' % e)
        if shape is None:
            shape = face.extrude(n * float(depth))
        solid = doc.addObject('Part::Feature', 'PatternBlock')
        solid.Shape = shape
        _pattern_props(solid, material, shrink, allowance, draft)
        try:
            put_on_layer([solid], doc, 'Pattern')
        except Exception:
            pass
        if App.GuiUp:
            try:
                prof.ViewObject.Visibility = False
            except Exception:
                pass
    doc.recompute()
    return prof, solid


def _offset_wire(w, dist):
    """Closed flat wire grown (dist > 0) or shrunk (dist < 0), sharp corners kept."""
    area0 = Part.Face(w).Area
    best = None
    for dd in (dist, -dist):
        try:
            r = w.makeOffset2D(dd, join=2, fill=False, openResult=False, intersection=False)
            r = r.Wires[0] if r.Wires else None
            if r is None or not r.isClosed():
                continue
            a = Part.Face(r).Area
            if (a > area0) == (dist > 0):
                best = r
                break
        except Exception:
            continue
    if best is None:
        raise RuntimeError('could not offset the profile by %.2f mm' % dist)
    return best


def _offset_face(face, dist):
    """Face with holes: outline grows by dist, holes shrink by dist (one loop at a time;
    the whole-face offset fails on some DXF profiles with 'Wire is not closed')."""
    if abs(dist) < 1e-9:
        return face
    try:
        r = face.makeOffset2D(dist, join=2, fill=False, openResult=False, intersection=False)
        if r.Faces and len(r.Faces[0].Wires) == len(face.Wires):
            return r.Faces[0]
    except Exception:
        pass
    wires = [_offset_wire(face.OuterWire, dist)]
    for w in face.Wires:
        if not w.isSame(face.OuterWire):
            wires.append(_offset_wire(w, -dist))
    f = Part.makeFace(wires, 'Part::FaceMakerBullseye')
    return f.Faces[0] if f.Faces else f


def _aligned(w, ref_pt):
    """Same wire, starting at the vertex nearest ref_pt (keeps ruled lofts from twisting)."""
    es = w.OrderedEdges
    if len(es) < 2:
        return w
    vs = [e.Vertexes[0].Point for e in es]
    i = min(range(len(vs)), key=lambda k: (vs[k] - ref_pt).Length)
    try:
        return Part.Wire(es[i:] + es[:i])
    except Exception:
        return w


def _loft(a, b, shift):
    p0 = a.OrderedVertexes[0].Point + shift
    b = _aligned(b, p0)
    s = Part.makeLoft([a, b], True, True)
    return s.Solids[0] if s.Solids else s


def _draft_block(face, n, depth, draft):
    """Pattern block with draft: the top is smaller by depth x tan(draft) all round, holes grow.
    Built by lofting each loop (Part Extrude with taper fails on profiles with holes)."""
    d = depth * math.tan(math.radians(abs(draft)))
    top = face.copy()
    top.translate(n * depth)
    if d > 1e-6:
        top = _offset_face(top, -d)
    if top is None or top.isNull() or len(top.Wires) != len(face.Wires):
        raise RuntimeError('draft too big for this profile')
    shift = n * depth
    sol = _loft(face.OuterWire, top.OuterWire, shift)
    tin = [w for w in top.Wires if not w.isSame(top.OuterWire)]
    for w in face.Wires:
        if w.isSame(face.OuterWire):
            continue
        c = w.BoundBox.Center + shift
        m = min(tin, key=lambda t: (t.BoundBox.Center - c).Length)
        sol = sol.cut(_loft(w, m, shift))
    if not sol.Solids:
        raise RuntimeError('no solid')
    sol = sol.Solids[0]
    # sanity: frustum-like volume between bottom and top areas
    a1, a2 = face.Area, top.Area
    expect = depth * (a1 + a2 + math.sqrt(a1 * a2)) / 3.0
    if abs(abs(sol.Volume) - expect) > 0.03 * expect:
        raise RuntimeError('tapered block check failed (%.0f vs %.0f mm3)' % (sol.Volume, expect))
    return sol


def _scaled(sh, k):
    """Uniform scale about the shape's centre. Shape.scale keeps lines, arcs and circles as they are
    (transformGeometry turns them into B-splines, which broke the tapered pattern block)."""
    c = sh.BoundBox.Center
    out = sh.copy()
    try:
        out.scale(k, c)
        return out
    except Exception:
        return sh.transformGeometry(_scale_about(c, k))


def _scale_about(c, k):
    m = App.Matrix()
    m.move(c * -1)
    s = App.Matrix()
    s.scale(k, k, k)
    m = s.multiply(m)
    b = App.Matrix()
    b.move(c)
    return b.multiply(m)


def _pattern_props(p, material, shrink, allowance, draft):
    for n, t, v in (('Material', 'App::PropertyString', material), ('ShrinkPercent', 'App::PropertyFloat', shrink),
                    ('Allowance', 'App::PropertyFloat', allowance), ('DraftAngle', 'App::PropertyFloat', draft)):
        p.addProperty(t, n, 'Pattern', n)
        setattr(p, n, v)


# ---------------------------------------------------------------- casting weight
def weight(objs, material='Cast iron', thickness=0.0, revolve=None, extra=0.0):
    """Weight in kg. Solid: its volume. Profile: area x thickness, or turned about revolve = 'X' / 'Y'
    (the drawing's X or Y axis). extra = % added for runners and risers. Returns a dict."""
    dens = MATERIALS.get(material, MATERIALS['Cast iron'])['density']
    solids = [o for o in objs if getattr(o, 'Shape', None) is not None and o.Shape.Solids]
    if solids:
        vol = sum(abs(o.Shape.Volume) for o in solids)
        how = 'solid volume'
    else:
        f = make_face(objs)
        a = f.Area
        if revolve:
            c = f.CenterOfMass
            r = abs(c.y) if revolve.upper().startswith('X') else abs(c.x)
            vol = a * 2.0 * math.pi * r
            how = 'profile %.1f mm2 turned about %s (centroid %.1f mm off)' % (a, revolve.upper()[0], r)
        else:
            if thickness <= 0:
                raise RuntimeError('give a thickness, or choose turn about X / Y.')
            vol = a * float(thickness)
            how = 'profile %.1f mm2 x %.1f mm' % (a, thickness)
    kg = vol * dens * 1e-6
    return {'volume_cc': vol / 1000.0, 'kg': kg, 'kg_total': kg * (1.0 + float(extra) / 100.0),
            'density': dens, 'how': how}


# ---------------------------------------------------------------- holes
def circles_of(objs):
    out = []
    for o in DxfIO.shapes_only(objs):
        for e in o.Shape.Edges:
            if isinstance(e.Curve, Part.Circle) and e.isClosed():
                out.append((o, e))
    return out


THREADS = (3, 4, 5, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 27, 30, 36, 42, 48)


def holes(objs, body, threaded=False):
    """Part Design holes at every circle (one Hole feature per size), through all."""
    doc = body.Document
    cs = circles_of(objs)
    if not cs:
        raise RuntimeError('pick the circles (drawn on the part face) for the holes.')
    groups = {}
    for o, e in cs:
        groups.setdefault(round(e.Curve.Radius * 2, 3), []).append(o)
    made = []
    for dia, os_ in sorted(groups.items()):
        sk = DxfIO.to_sketch(doc, list(dict.fromkeys(os_)), body=body, live=True, name='HoleSketch')
        h = body.newObject('PartDesign::Hole', 'Hole')
        h.Profile = sk
        try:
            h.DepthType = 'ThroughAll'
        except Exception:
            pass
        h.Diameter = dia
        if threaded:
            m = min(THREADS, key=lambda t: abs(t - dia))
            try:
                h.Threaded = True
                h.ThreadType = 'ISOMetricProfile'
                h.ThreadSize = 'M%d' % m
                h.ModelThread = False
            except Exception:
                pass
        if App.GuiUp:
            try:
                sk.ViewObject.Visibility = False
            except Exception:
                pass
        made.append(h)
    doc.recompute()
    for h in made:  # hole points the wrong way (no material removed): flip it
        try:
            if h.Shape.isValid() and h.BaseFeature is not None and \
                    abs(h.Shape.Volume - h.BaseFeature.Shape.Volume) < 1e-6:
                h.Reversed = True
        except Exception:
            pass
    doc.recompute()
    return made
