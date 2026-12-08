# DXF workbench commands and toolbars (LibreCAD names, Draft engine underneath). Built by A.S.P.
import os
import FreeCAD as App
import FreeCADGui as Gui

HERE = os.path.dirname(os.path.abspath(__file__))

# LibreCAD-style toolbars -> Draft commands (missing names are skipped, so this works across FreeCAD versions)
TOOLBARS = [
    ('DXF File', ['DXF_New', 'DXF_Open', 'DXF_Insert', 'DXF_Save', 'DXF_SaveAs', 'DXF_ToSketch']),
    ('DXF Draw', ['Draft_Line', 'Draft_Wire', 'Draft_Rectangle', 'Draft_Circle', 'Draft_Arc', 'Draft_Arc_3Points',
                  'Draft_Ellipse', 'Draft_Polygon', 'Draft_BSpline', 'Draft_Point']),
    ('DXF Modify', ['Draft_Move', 'DXF_Copy', 'Draft_Rotate', 'Draft_Scale', 'Draft_Mirror', 'Draft_Offset',
                    'Draft_Trimex', 'Draft_Fillet', 'Draft_Split', 'Draft_Join', 'Draft_Downgrade', 'Draft_Stretch',
                    'Draft_Edit']),
    ('DXF Annotate', ['Draft_Dimension', 'Draft_Text', 'Draft_Label', 'Draft_Hatch']),
    ('DXF Layers', ['Draft_Layer', 'Draft_LayerManager', 'Draft_AddToLayer', 'Draft_SetStyle']),
    ('DXF Snap', ['Draft_Snap_Lock', 'Draft_Snap_Endpoint', 'Draft_Snap_Midpoint', 'Draft_Snap_Center',
                  'Draft_Snap_Intersection', 'Draft_Snap_Perpendicular', 'Draft_Snap_Near', 'Draft_Snap_Grid',
                  'Draft_Snap_Ortho', 'Draft_ToggleGrid']),
]
MENU_EXTRA = ['Draft_SelectPlane', 'Draft_Upgrade', 'Draft_Clone', 'Draft_ShowSnapBar']


def _icon(name):
    return os.path.join(HERE, name)


def _doc():
    d = App.ActiveDocument
    if d is None:
        raise RuntimeError('open or start a drawing first (DXF New).')
    return d


def _info(title, msg):
    try:
        import LiteCommon as LC
        LC.info(title, msg)
    except Exception:
        App.Console.PrintMessage('%s: %s\n' % (title, msg))


def _file_dialog(save, title, start=''):
    from PySide import QtGui
    mw = Gui.getMainWindow()
    if save:
        p = QtGui.QFileDialog.getSaveFileName(mw, title, start, 'DXF drawing (*.dxf)')
    else:
        p = QtGui.QFileDialog.getOpenFileName(mw, title, start, 'DXF drawing (*.dxf)')
    return p[0] if isinstance(p, tuple) else p


class _Cmd:
    def __init__(self, name, text, tip, fn, icon=None, needs_doc=False):
        self.name, self.text, self.tip, self.fn, self.icon, self.needs_doc = name, text, tip, fn, icon, needs_doc

    def GetResources(self):
        r = {'MenuText': self.text, 'ToolTip': self.tip}
        if self.icon:
            r['Pixmap'] = self.icon
        return r

    def IsActive(self):
        return (not self.needs_doc) or App.ActiveDocument is not None

    def Activated(self):
        try:
            self.fn()
        except Exception as e:
            _info(self.text, str(e))


def _new():
    import DxfIO
    DxfIO.new_drawing()


def _open():
    import DxfIO
    p = _file_dialog(False, 'Open DXF')
    if p:
        DxfIO.open_dxf(p)
        try:
            Gui.SendMsgToActiveView('ViewFit')
        except Exception:
            pass


def _insert():
    import DxfIO
    p = _file_dialog(False, 'Insert DXF into this drawing')
    if p:
        DxfIO.insert_dxf(p, _doc())


def _save(as_new=False):
    import DxfIO
    d = _doc()
    p = getattr(d, 'DxfFile', '') if not as_new else ''
    if not p:
        p = _file_dialog(True, 'Save DXF', d.Label + '.dxf')
    if p:
        p = DxfIO.save_dxf(d, p)
        try:
            Gui.getMainWindow().statusBar().showMessage('Saved %s' % p, 5000)
        except Exception:
            pass


def _to_sketch():
    import DxfIO
    d = _doc()
    sel = [o for o in Gui.Selection.getSelection() if getattr(o, 'Shape', None) is not None]
    sk = DxfIO.to_sketch(d, sel or None)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(sk)
    _info('To Sketch', 'Made %s. Switch to Part Design and Pad or Pocket it, or double-click it to edit in Sketcher.' % sk.Label)


def _copy():
    """LibreCAD Copy = Move with the copy option on."""
    App.ParamGet('User parameter:BaseApp/Preferences/Mod/Draft').SetBool('CopyMode', True)
    Gui.runCommand('Draft_Move')


OWN = [
    _Cmd('DXF_New', 'New Drawing', 'New 2D drawing, top view', _new, _icon('dxf.svg')),
    _Cmd('DXF_Open', 'Open DXF', 'Open a DXF file as a new drawing', _open, None),
    _Cmd('DXF_Insert', 'Insert DXF', 'Insert a DXF file into this drawing', _insert, None, True),
    _Cmd('DXF_Save', 'Save DXF', 'Save the drawing as DXF (same file again after the first time)', _save, None, True),
    _Cmd('DXF_SaveAs', 'Save DXF As', 'Save the drawing as a new DXF file', lambda: _save(True), None, True),
    _Cmd('DXF_ToSketch', 'To Sketch', 'Turn the chosen objects (or the whole drawing) into a Sketcher sketch', _to_sketch, None, True),
    _Cmd('DXF_Copy', 'Copy', 'Copy objects (Move with copy on)', _copy, None, True),
]
_registered = []


def register():
    if _registered:
        return
    have = set(Gui.listCommands())
    for c in OWN:
        if c.name not in have:
            Gui.addCommand(c.name, c)
    _registered.append(True)


def _draft_init():
    """Load Draft's GUI engine (tools, snapper, task bar) without the Draft workbench itself."""
    try:
        import Draft_rc  # icons
    except Exception:
        pass
    for m in ('DraftTools', 'DraftGui'):
        try:
            __import__(m)
        except Exception as e:
            App.Console.PrintWarning('DXF: %s: %s\n' % (m, e))
    try:
        from draftutils import init_tools  # registers every Draft command in 1.x
        for fn in ('get_draft_drawing_commands', 'get_draft_annotation_commands', 'get_draft_modification_commands',
                   'get_draft_utility_commands_menu', 'get_draft_snap_commands'):
            try:
                getattr(init_tools, fn)()
            except Exception:
                pass
    except Exception:
        pass


def setup(wb):
    _draft_init()
    register()
    have = set(Gui.listCommands())
    for title, cmds in TOOLBARS:
        cmds = [c for c in cmds if c in have]
        if cmds:
            wb.appendToolbar(title, cmds)
    wb.appendMenu('&DXF', [c for t, cs in TOOLBARS for c in cs if c in have])
    wb.appendMenu(['&DXF', 'More'], [c for c in MENU_EXTRA if c in have])
    try:
        App.ParamGet('User parameter:BaseApp/Preferences/Mod/Draft').SetBool('CopyMode', False)
    except Exception:
        pass


def activated():
    try:
        import WorkingPlane
        WorkingPlane._view_observer_start()
    except Exception:
        pass
    for attr, meth in (('draftToolBar', 'Activated'), ('Snapper', 'show')):
        try:
            getattr(getattr(Gui, attr), meth)()
        except Exception:
            pass
    try:
        import LiteCommon as LC
        LC.fit_toolbar  # Lite toolbar fit is applied by LiteUI to every toolbar
    except Exception:
        pass
    try:
        if App.ActiveDocument is not None:
            Gui.activeDocument().activeView().viewTop()
    except Exception:
        pass


def deactivated():
    for attr, meth in (('draftToolBar', 'Deactivated'), ('Snapper', 'hide')):
        try:
            getattr(getattr(Gui, attr), meth)()
        except Exception:
            pass
    try:
        import WorkingPlane
        WorkingPlane._view_observer_stop()
    except Exception:
        pass
    try:
        App.ParamGet('User parameter:BaseApp/Preferences/Mod/Draft').SetBool('CopyMode', False)
    except Exception:
        pass


def context_menu(wb, recipient):
    if recipient == 'View':
        have = set(Gui.listCommands())
        wb.appendContextMenu('DXF', [c for c in ('Draft_Move', 'DXF_Copy', 'Draft_Rotate', 'Draft_Offset',
                                                 'Draft_Trimex', 'Draft_Downgrade', 'Draft_AddToLayer') if c in have])
