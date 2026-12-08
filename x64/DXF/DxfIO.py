# DXF workbench: open / save DXF, shared by the DXF workbench and TechDraw links. Built by A.S.P.
import os
import FreeCAD as App

DRAW_TYPES = ('Part::Feature', 'Part::Part2DObjectPython', 'Part::FeaturePython', 'App::FeaturePython')


def drawing_objects(doc):
    """2D objects worth saving: Draft geometry, dimensions, texts, hatches (not layers / groups / solids)."""
    out = []
    for o in doc.Objects:
        tp = getattr(getattr(o, 'Proxy', None), 'Type', '') or ''
        if o.TypeId.startswith('App::DocumentObjectGroup') or tp in ('Layer', 'LayerContainer', 'WorkingPlaneProxy'):
            continue
        if tp in ('Dimension', 'LinearDimension', 'AngularDimension', 'Text', 'Label', 'DraftText'):
            out.append(o)
            continue
        sh = getattr(o, 'Shape', None)
        if sh is not None and not sh.isNull() and not sh.Solids:
            out.append(o)
    return out


def new_drawing(name='Drawing'):
    doc = App.newDocument(name)
    try:
        import FreeCADGui as Gui
        if App.GuiUp:
            Gui.activeDocument().activeView().viewTop()
    except Exception:
        pass
    return doc


def open_dxf(path):
    """Open a DXF as a new document."""
    import importDXF
    importDXF.open(path)
    return App.ActiveDocument


def insert_dxf(path, doc):
    import importDXF
    importDXF.insert(path, doc.Name)
    return doc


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
    return path


def to_sketch(doc, objs=None, name='DxfSketch'):
    """Turn the 2D drawing (or the chosen objects) into one Sketcher sketch with constraints, ready for Pad/Pocket."""
    import Draft
    objs = list(objs) if objs else [o for o in drawing_objects(doc) if getattr(o, 'Shape', None) is not None
                                     and o.Shape.Edges]
    if not objs:
        raise RuntimeError('nothing to turn into a sketch: draw something first.')
    sk = Draft.make_sketch(objs, autoconstraints=True, name=name)
    doc.recompute()
    return sk
