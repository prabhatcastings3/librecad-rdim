# DXF workbench core: DXF open / save, drawing <-> sketch, TechDraw and Section links. Built by A.S.P.
# Everything here works without the GUI, so the CI smoke test checks it.
import math
import os
import FreeCAD as App
import Part

V = App.Vector
SKIP_TYPES = ('Layer', 'LayerContainer', 'WorkingPlaneProxy', 'DxfSketchLink')
NOTE_TYPES = ('Dimension', 'LinearDimension', 'AngularDimension', 'Text', 'Label', 'DraftText')


def _ptype(o):
    return getattr(getattr(o, 'Proxy', None), 'Type', '') or ''


def drawing_objects(doc):
    """2D objects worth saving: Draft geometry, dimensions, texts, hatches (not layers / groups / solids / sketches)."""
    out = []
    for o in doc.Objects:
        tp = _ptype(o)
        if o.TypeId.startswith('App::DocumentObjectGroup') or tp in SKIP_TYPES:
            continue
        if o.TypeId.startswith('TechDraw') or o.TypeId.startswith('Sketcher') or o.TypeId.startswith('PartDesign'):
            continue
        if tp in NOTE_TYPES:
            out.append(o)
            continue
        sh = getattr(o, 'Shape', None)
        if sh is not None and not sh.isNull() and not sh.Solids and sh.Edges:
            if [x for x in o.InList if x.TypeId in ('Part::Extrusion', 'Part::Revolution')]:
                continue
            out.append(o)
    return out


def shapes_only(objs):
    return [o for o in objs if getattr(o, 'Shape', None) is not None and not o.Shape.isNull() and o.Shape.Edges]


# ---------------------------------------------------------------- typed input (LibreCAD rules)
def parse_point(text, last, origin=V(0, 0, 0), u=V(1, 0, 0), v=V(0, 1, 0), toward=None):
    """LibreCAD typed point on the drawing plane:
    '20,10' absolute, '@20,10' relative to the last point, '40<30' polar from the origin,
    '@40<30' polar from the last point, '40' = 40 long toward the mouse."""
    t = (text or '').strip().replace(' ', '')
    if not t:
        raise ValueError('type a point like 20,10  @20,10  @40<30')
    rel = t.startswith('@')
    t = t.lstrip('@')
    base = V(last) if (rel and last is not None) else V(origin)
    if rel and last is None:
        raise ValueError('pick the first point, then use @ for the next ones.')
    u, v = V(u), V(v)
    if '<' in t:
        a, b = t.split('<', 1)
        L, ang = float(a), math.radians(float(b))
        return base + u * (L * math.cos(ang)) + v * (L * math.sin(ang))
    if ',' in t:
        a, b = t.split(',', 1)
        return base + u * float(a) + v * float(b)
    L = float(t)
    if last is None:
        raise ValueError('pick the first point first.')
    d = (V(toward) - V(last)) if toward is not None else u
    if d.Length < 1e-9:
        d = u
    d.normalize()
    return V(last) + d * L


# ---------------------------------------------------------------- files
def new_drawing(name='Drawing'):
    doc = App.newDocument(name)
    return doc


def open_dxf(path):
    import importDXF
    with _quiet_import():
        importDXF.open(path)
    return App.ActiveDocument


class _quiet_import:
    """FreeCAD 1.1 asks how to import every DXF (a dialog). Lite always wants editable Draft lines,
    so skip the dialog and use Draft mode for our own imports; the user's settings come back after."""
    KEYS = ('dxfShowDialog', 'dxfImportAsDraft', 'dxfImportAsPrimitives', 'dxfImportAsShapes', 'dxfImportAsFused')

    def __init__(self, draft=True):
        self.draft = draft

    def __enter__(self):
        g = App.ParamGet("User parameter:BaseApp/Preferences/Mod/Draft")
        self.old = dict((k, g.GetBool(k, k == 'dxfShowDialog')) for k in self.KEYS)
        self.mode = g.GetInt("DxfImportMode", 2)
        g.SetBool('dxfShowDialog', False)
        if self.draft:
            for k in self.KEYS[1:]:
                g.SetBool(k, k == 'dxfImportAsDraft')
            g.SetInt("DxfImportMode", 0)
        return self

    def __exit__(self, *a):
        g = App.ParamGet("User parameter:BaseApp/Preferences/Mod/Draft")
        for k, v in self.old.items():
            g.SetBool(k, v)
        g.SetInt("DxfImportMode", self.mode)
        return False


def insert_dxf(path, doc, group=None):
    """Insert a DXF into doc. With group, the new objects go into it. Returns the new objects."""
    import importDXF
    use_doc(doc)
    before = set(o.Name for o in doc.Objects)
    with _quiet_import():
        importDXF.insert(path, doc.Name)
    doc.recompute()
    new = [o for o in doc.Objects if o.Name not in before]
    if group is not None:
        for o in new:
            if o is not group and not o.getParentGroup() and _ptype(o) not in SKIP_TYPES \
                    and not o.TypeId.startswith('App::DocumentObjectGroup'):
                try:
                    group.addObject(o)
                except Exception:
                    pass
    return new


def save_dxf(doc, path, objs=None):
    import importDXF
    if not path.lower().endswith('.dxf'):
        path += '.dxf'
    objs = list(objs) if objs else drawing_objects(doc)
    if not objs:
        raise RuntimeError('nothing to save: draw something first.')
    importDXF.export(objs, path)
    if not hasattr(doc, 'DxfFile'):
        doc.addProperty('App::PropertyFile', 'DxfFile', 'DXF', 'DXF file this drawing saves to')
    doc.DxfFile = path
    try:
        refresh_dxf_on_pages(path)
    except Exception as e:
        App.Console.PrintWarning('DXF refresh pages: %s\n' % e)
    return path


# ---------------------------------------------------------------- profile check
def _key(p, tol):
    return (round(p.x / tol), round(p.y / tol), round(p.z / tol))


def profile_check(objs, tol=1e-3):
    """Open ends and doubled edges in the drawing. Returns (open_points, double_points)."""
    edges = []
    for o in shapes_only(objs):
        edges += o.Shape.Edges
    ends, mids = {}, {}
    for e in edges:
        if e.isClosed():
            continue
        for p in (e.Vertexes[0].Point, e.Vertexes[-1].Point):
            k = _key(p, tol)
            ends.setdefault(k, [p, 0])[1] += 1
        m = e.valueAt(e.FirstParameter + 0.5 * (e.LastParameter - e.FirstParameter))
        k = _key(m, tol) + (round(e.Length / tol),)
        mids.setdefault(k, [m, 0])[1] += 1
    open_pts = [p for p, n in ends.values() if n == 1]
    doubles = [p for p, n in mids.values() if n > 1]
    return open_pts, doubles


# ---------------------------------------------------------------- drawing -> sketch
def use_doc(doc):
    """Draft makes new objects in the active document: make doc active first."""
    if doc is not None and App.ActiveDocument is not doc:
        App.setActiveDocument(doc.Name)
    return doc


def _temp_sketch(objs):
    import Draft
    use_doc(objs[0].Document if objs else None)
    tmp = Draft.make_sketch(shapes_only(objs), autoconstraints=True, name='DxfTmp')
    return tmp


def fill_sketch(sk, objs):
    """Replace the sketch's lines with the drawing objects' lines (same place in 3D), with constraints."""
    doc = sk.Document
    tmp = _temp_sketch(objs)
    doc.recompute()
    glob = sk.getGlobalPlacement() if hasattr(sk, 'getGlobalPlacement') else sk.Placement
    m = glob.inverse().multiply(tmp.Placement).toMatrix()
    geos = []
    for g in tmp.Geometry:
        g = g.copy()
        try:
            g.transform(m)
        except Exception:
            pass
        geos.append(g)
    cons = list(tmp.Constraints)
    doc.removeObject(tmp.Name)
    sk.deleteAllGeometry()
    if geos:
        sk.addGeometry(geos, False)
    if cons:
        try:
            sk.addConstraint(cons)
        except Exception:
            pass
    return sk


class _SketchLink:
    """Keeps a sketch equal to drawing objects: edit the DXF lines, the sketch (and the Pad) follows."""
    def __init__(self, obj, sketch, sources):
        obj.Proxy = self
        obj.addProperty('App::PropertyLinkList', 'Sources', 'DXF', 'drawing objects the sketch follows')
        obj.addProperty('App::PropertyString', 'SketchName', 'DXF', 'sketch kept up to date')
        obj.addProperty('App::PropertyBool', 'Live', 'DXF', 'follow the drawing (off = keep the sketch as it is)')
        obj.Sources = list(sources)
        obj.SketchName = sketch.Name
        obj.Live = True
        self.Type = 'DxfSketchLink'

    def execute(self, obj):
        if not obj.Live:
            return
        sk = obj.Document.getObject(obj.SketchName)
        src = shapes_only(obj.Sources)
        if sk is None or not src:
            return
        fill_sketch(sk, src)

    def dumps(self):
        return None

    def loads(self, state):
        self.Type = 'DxfSketchLink'


def link_of(sk):
    return getattr(sk, 'DxfLink', None)


def to_sketch(doc, objs=None, body=None, live=True, name='DxfSketch'):
    """Drawing (or chosen objects) -> one Sketcher sketch with constraints, in body when given.
    live=True: the sketch follows later edits of the drawing objects."""
    objs = shapes_only(objs) if objs else shapes_only(drawing_objects(doc))
    if not objs:
        raise RuntimeError('nothing to turn into a sketch: draw something first.')
    tmp = _temp_sketch(objs)
    doc.recompute()
    pl = tmp.Placement
    doc.removeObject(tmp.Name)
    sk = doc.addObject('Sketcher::SketchObject', name)
    if body is not None:
        body.addObject(sk)
        try:
            sk.AttachmentSupport = []
        except Exception:
            pass
        try:
            sk.MapMode = 'Deactivated'
        except Exception:
            pass
        sk.Placement = body.Placement.inverse().multiply(pl)
    else:
        sk.Placement = pl
    fill_sketch(sk, objs)
    if live:
        lk = doc.addObject('App::FeaturePython', 'DxfSketchLink')
        _SketchLink(lk, sk, objs)
        sk.addProperty('App::PropertyLink', 'DxfLink', 'DXF', 'drawing link that keeps this sketch up to date')
        sk.DxfLink = lk
    doc.recompute()
    return sk


def import_as_sketch(path, doc, body=None):
    """Customer DXF -> constrained sketch in one go (the imported lines are removed again)."""
    grp = doc.addObject('App::DocumentObjectGroup', 'DxfImport')
    new = insert_dxf(path, doc, grp)
    sk = to_sketch(doc, [o for o in new if o in grp.Group], body=body, live=False, name='DxfImportSketch')
    names = [o.Name for o in new if doc.getObject(o.Name) is not None]
    for n in names:
        if doc.getObject(n) is not None and n != sk.Name:
            try:
                doc.removeObject(n)
            except Exception:
                pass
    if doc.getObject(grp.Name) is not None:
        doc.removeObject(grp.Name)
    doc.recompute()
    return sk


def sketch_to_drawing(sk):
    """Sketch lines -> Draft objects (for Edit in DXF). Returns the new objects."""
    import Draft
    use_doc(sk.Document)
    res = Draft.draftify(sk, makeblock=False, delete=False)
    if res is None:
        return []
    res = res if isinstance(res, list) else [res]
    sk.Document.recompute()
    return res


def write_back(sk, objs, remove=True):
    """Put edited drawing objects back into the sketch (same sketch, same Pad)."""
    doc = sk.Document
    fill_sketch(sk, objs)
    if remove:
        for o in objs:
            if doc.getObject(o.Name) is not None:
                doc.removeObject(o.Name)
    doc.recompute()
    return sk


def sketch_to_dxf(sk, path):
    import importDXF
    if not path.lower().endswith('.dxf'):
        path += '.dxf'
    importDXF.export([sk], path)
    return path


# ---------------------------------------------------------------- TechDraw links
def _lite_page(doc, page=None):
    try:
        import SectionFace
        return SectionFace.get_page(doc, page)
    except Exception:
        if page is not None:
            return page
        p = doc.addObject('TechDraw::DrawPage', 'Page')
        t = doc.addObject('TechDraw::DrawSVGTemplate', 'Template')
        p.Template = t
        return p


def page_to_dxf(page, path=None):
    """TechDraw page -> new editable DXF drawing (opens as a new document)."""
    import TechDraw
    page.Document.recompute()
    if not path:
        path = os.path.join(App.getUserAppDataDir(), 'Lite-page-%s.dxf' % page.Name)
    TechDraw.writeDXFPage(page, path)
    doc = App.newDocument(page.Label.replace(' ', '_') + '_DXF')
    insert_dxf(path, doc)
    return doc, path


def _bbox(objs):
    bb = App.BoundBox()
    for o in shapes_only(objs):
        bb.add(o.Shape.BoundBox)
    return bb


def dxf_on_page(doc, objs=None, path=None, page=None):
    """Put a drawing on the TechDraw page, linked: objects in this file update by themselves,
    a DXF file updates when it is saved again (or Refresh DXF on Page)."""
    grp = doc.addObject('App::DocumentObjectGroup', 'DxfOnPage')
    if path:
        insert_dxf(path, doc, grp)
        grp.addProperty('App::PropertyFile', 'DxfFile', 'DXF', 'DXF file shown on the page')
        grp.addProperty('App::PropertyFloat', 'DxfTime', 'DXF', 'file time when read')
        grp.DxfFile = path
        grp.DxfTime = os.path.getmtime(path)
    else:
        objs = list(objs) if objs else drawing_objects(doc)
        if not objs:
            raise RuntimeError('nothing to place: draw something first.')
        for o in objs:
            try:
                grp.addObject(o)
            except Exception:
                pass
    doc.recompute()
    page = _lite_page(doc, page)
    v = None
    try:
        v = doc.addObject('TechDraw::DrawViewDraft', 'DxfView')
        v.Source = grp
    except Exception:
        v = doc.addObject('TechDraw::DrawViewPart', 'DxfView')
        v.Source = shapes_only(grp.Group)
        v.Direction = V(0, 0, 1)
    page.addView(v)
    try:
        import LiteCommon as LC
        import SectionFace
        W, H = LC.page_size(page)
        bb = _bbox(grp.Group)
        try:
            v.ScaleType = 'Custom'
        except Exception:
            pass
        v.Scale = SectionFace.fit_scale(max(bb.XLength, 1), max(bb.YLength, 1), W * 0.6, H * 0.6)
        v.X, v.Y = W * 0.45, H * 0.55
    except Exception:
        pass
    doc.recompute()
    return v, grp, page


def refresh_dxf_on_pages(path=None, force=False):
    """Re-read DXF files shown on pages when the file changed. Returns how many were refreshed."""
    n = 0
    for doc in list(App.listDocuments().values()):
        groups = [g for g in doc.Objects if g.TypeId.startswith('App::DocumentObjectGroup')
                  and getattr(g, 'DxfFile', '')]
        for g in groups:
            f = g.DxfFile
            if not os.path.isfile(f):
                continue
            if path and os.path.normcase(os.path.abspath(f)) != os.path.normcase(os.path.abspath(path)):
                continue
            t = os.path.getmtime(f)
            if not force and abs(t - getattr(g, 'DxfTime', 0.0)) < 1e-6:
                continue
            old = [o.Name for o in g.Group]
            g.Group = []
            for nm in old:
                if doc.getObject(nm) is not None:
                    doc.removeObject(nm)
            insert_dxf(f, doc, g)
            g.DxfTime = t
            doc.recompute()
            n += 1
    return n


# ---------------------------------------------------------------- Section links
def wire_points(obj):
    sh = obj.Shape
    w = sh.Wires[0] if sh.Wires else Part.Wire(Part.__sortEdges__(sh.Edges))
    pts = []
    for e in w.OrderedEdges:
        if isinstance(e.Curve, Part.Line):
            ps = [e.Vertexes[0].Point, e.Vertexes[-1].Point]
        else:
            ps = e.discretize(Deflection=0.05)
        for p in ps:
            if not pts or (p - pts[-1]).Length > 1e-6:
                pts.append(p)
    if len(pts) < 2:
        raise RuntimeError('draw the cut line as a line or polyline.')
    return pts


def plane_normal(obj):
    try:
        pl = obj.Shape.findPlane()
        if pl is not None:
            n = V(pl.Axis)
            return n
    except Exception:
        pass
    try:
        return obj.Placement.Rotation.multVec(V(0, 0, 1))
    except Exception:
        return V(0, 0, 1)


def cut_from_dxf(solid, line_obj):
    """3D Section of solid along a line / polyline drawn in DXF (the wall stands square to the drawing plane)."""
    import LineSection3D as LS
    pts = wire_points(line_obj)
    d = plane_normal(line_obj)
    if abs(d.Length) < 1e-9:
        d = V(0, 0, 1)
    d.normalize()
    return LS.make(solid, pts, d)


def section_to_dxf(grp, path):
    """Cut face of a 3D Section with its hatch, unfolded flat, as DXF (core box / pattern drawings)."""
    import SectionFace
    import importDXF
    flat = SectionFace.make_face(grp, flat=True)
    grp.Document.recompute()
    if not path.lower().endswith('.dxf'):
        path += '.dxf'
    importDXF.export([flat], path)
    return path
