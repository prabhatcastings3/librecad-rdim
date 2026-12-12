# -*- coding: utf-8 -*-
# r27 ASP Simple Mode: help strip (bottom dock), Simple Mode bar, Draw on Face, plain names.
# Built by A.S.P.
import FreeCAD as App
import FreeCADGui as Gui
import LiteCommon as LC
import ASPGeo as G

LPREF = 'User parameter:BaseApp/Preferences/Mod/Lite'
SIMPLE_BAR = 'ASP Simple'
SIMPLE_CMDS = ('Std_New', 'ASP_DrawOnFace', 'Part_LiteShapeMaker', 'ASP_Holes', 'ASP_RadiusAll', 'Std_Measure',
               'Std_Undo', 'Std_Save', 'Std_Export', 'Std_ViewFront', 'Std_ViewTop', 'Std_ViewRight',
               'Std_ViewIsometric', 'Std_ViewFitAll', 'ASP_HelpStrip', 'ASP_SimpleMode')

# short steps for tools whose tooltip is not enough (max 3)
STEPS = {
    'ASP_DrawOnFace': ('Click a flat face on the part, then press Draw on Face',
                       'Draw a closed shape with Line / Arc / Circle / Rectangle, then Close',
                       'Pick Pull Out or Push In, type the depth, OK'),
    'ASP_SketchOnFace': ('Click a flat face', 'Press Sketch', 'Draw, then Close'),
    'ASP_Holes': ('Click the face', 'Pick the type (Heli-Coil size fills the core)', 'Type X,Y or a grid, OK'),
    'ASP_PushPull': ('Click a face', 'Type + to add, - to remove', 'OK'),
    'ASP_Slot': ('Click a face', 'Type width, length, depth', 'OK'),
    'ASP_EndCut': ('Click the end face', 'Type the angle or mm in at the top', 'OK'),
    'ASP_RadiusAll': ('Click the part', 'Type the radius', 'Pick edges to keep sharp, OK'),
    'Part_LiteShapeMaker': ('Press Shapes', 'Pick a shape (e.g. Ribbed Block)', 'Type the sizes, OK'),
    'Std_Measure': ('Click two things on the part', 'Read the size', 'Esc to finish'),
    'ASP_SimpleMode': ('Press to switch between Simple and all ASP tabs',),
    'ASP_HelpStrip': ('Press to show or hide this help strip',),
}
_H = {'dock': None, 'pinned': False, 'sticky': False, 'filter': None}
_DOF = {'sk': None, 'dlg': None}


def lprefs():
    return App.ParamGet(LPREF)


# ================================================================ 1. help strip
def _style(size):
    return ('QLabel{color:#e8e8e8;background:#262a2e;padding:4px 8px;font-size:%dpt}' % size)


def help_dock():
    from PySide import QtGui, QtCore
    mw = LC.mw()
    if mw is None:
        return None
    dw = _H.get('dock')
    if dw is not None:
        return dw
    dw = QtGui.QDockWidget('Help', mw)
    dw.setObjectName('ASPHelpStrip')
    dw.setFeatures(QtGui.QDockWidget.DockWidgetClosable)   # no floating over the model / bars
    dw.setAllowedAreas(QtCore.Qt.BottomDockWidgetArea)
    w = QtGui.QWidget()
    w.setStyleSheet('background:#262a2e')
    lay = QtGui.QHBoxLayout(w)
    lay.setContentsMargins(4, 2, 4, 2)
    lab = QtGui.QLabel('Point at a tool to see what it does.')
    lab.setWordWrap(True)
    lab.setTextFormat(QtCore.Qt.RichText)
    lab.setStyleSheet(_style(lprefs().GetInt('HelpFont', 14)))
    lab.setSizePolicy(QtGui.QSizePolicy.Expanding, QtGui.QSizePolicy.Preferred)
    lay.addWidget(lab, 1)
    bs = 'QPushButton{color:#f5a623;background:#33383d;border:1px solid #555;padding:3px 8px;font-weight:bold}' \
         'QPushButton:checked{background:#f5a623;color:#202020}'
    pin = QtGui.QPushButton('Pin')
    pin.setCheckable(True)
    pin.setToolTip('Keep this text until you press Pin again')
    pin.toggled.connect(lambda on: _H.__setitem__('pinned', on))
    bigger = QtGui.QPushButton('A+')
    smaller = QtGui.QPushButton('A-')
    hide = QtGui.QPushButton('Hide')
    hide.setToolTip('Hide the help strip (bring it back with the Help button)')
    for b in (pin, bigger, smaller, hide):
        b.setStyleSheet(bs)
        lay.addWidget(b, 0, QtCore.Qt.AlignTop)
    bigger.clicked.connect(lambda: font_step(1))
    smaller.clicked.connect(lambda: font_step(-1))
    hide.clicked.connect(lambda: set_help_visible(False))
    dw.setWidget(w)
    mw.addDockWidget(QtCore.Qt.BottomDockWidgetArea, dw)
    _H.update(dock=dw, label=lab, pin=pin)
    install_hover()
    return dw


def font_step(d):
    s = max(9, min(28, lprefs().GetInt('HelpFont', 14) + d))
    lprefs().SetInt('HelpFont', s)
    if _H.get('label') is not None:
        _H['label'].setStyleSheet(_style(s))
    return s


def set_help_visible(on):
    lprefs().SetBool('HelpStrip', bool(on))
    dw = help_dock() if on else _H.get('dock')
    if dw is not None:
        dw.setVisible(bool(on))


def toggle_help():
    dw = _H.get('dock')
    set_help_visible(not (dw is not None and dw.isVisible()))


def _esc(t):
    return (t or '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def show_help(title, text, steps=(), sticky=None, force=False):
    """Put text in the strip. sticky=True: hover does not replace it (a Draw on Face step)."""
    if sticky is not None:
        _H['sticky'] = sticky
    if (_H.get('pinned') or (_H.get('sticky') and sticky is None)) and not force:
        return False
    lab = _H.get('label')
    if lab is None:
        return False
    h = '<b style="color:#f5a623">%s</b>&nbsp;&nbsp;%s' % (_esc(title), _esc(text))
    if steps:
        h += '<br>' + '&nbsp;&nbsp;&nbsp;'.join('<b style="color:#f5a623">%d.</b> %s' % (i + 1, _esc(s))
                                               for i, s in enumerate(steps[:3]))
    lab.setText(h)
    return True


def help_for_command(name, act=None):
    title = text = ''
    try:
        c = Gui.Command.get(name)
        info = c.getInfo() if c is not None else {}
        title = info.get('menuText', '') or ''
        text = info.get('toolTip', '') or info.get('statusTip', '') or ''
    except Exception:
        pass
    if act is not None:
        title = title or act.text()
        text = text or act.toolTip() or act.statusTip()
    import re
    title = title.replace('&', '')
    text = re.sub('<[^>]+>', ' ', text).strip()
    return title, text, STEPS.get(name, ())


def install_hover():
    from PySide import QtGui, QtCore
    if _H.get('filter') is not None:
        return
    app = QtGui.QApplication.instance()

    class F(QtCore.QObject):
        def eventFilter(self, obj, ev):
            try:
                if ev.type() == QtCore.QEvent.Enter and isinstance(obj, QtGui.QToolButton) \
                        and isinstance(obj.parentWidget(), QtGui.QToolBar):
                    act = obj.defaultAction()
                    if act is not None:
                        name = act.objectName() or act.data() or ''
                        title, text, steps = help_for_command(str(name), act)
                        if title or text:
                            show_help(title, text, steps)
            except Exception:
                pass
            return False
    _H['filter'] = F(app)
    app.installEventFilter(_H['filter'])


# ================================================================ 2. Simple Mode
def simple_on():
    return lprefs().GetBool('SimpleMode', False)


def apply_simple(mw=None):
    """Simple Mode on: only the big Simple bar. Off: the ASP tabs come back."""
    from PySide import QtGui, QtCore
    import ASPGui
    mw = mw or LC.mw()
    if mw is None:
        return
    on = simple_on()
    bars = ASPGui._bars(mw)
    sb = bars.get(SIMPLE_BAR)
    for n in ('ASPTabs', 'ASPSmart'):
        if bars.get(n) is not None:
            bars[n].setVisible(not on)
    if on:
        for t, c in ASPGui.TABS:
            if t == 'Sketch' and ASPGui._editing_sketch() is not None:
                continue
            tb = bars.get(ASPGui.tab_bar_name(t))
            if tb is not None:
                tb.hide()
                for x in LC._extra_bars(tb):
                    x.hide()
        if sb is not None:
            sb.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
            sb.setIconSize(QtCore.QSize(40, 40))
            sb.setStyleSheet('QToolButton{font-size:11pt;font-weight:bold;min-width:64px}')
            sb.show()
            try:
                if not mw.toolBarBreak(sb):
                    mw.insertToolBarBreak(sb)
            except Exception:
                pass
    else:
        if sb is not None:
            sb.hide()
            for x in LC._extra_bars(sb):
                x.hide()
        ASPGui.show_tab(ASPGui._RIB.get('tab') or 'Shape')
    if _H.get('dock') is not None or lprefs().GetBool('HelpStrip', True):
        set_help_visible(lprefs().GetBool('HelpStrip', True))


def toggle_simple():
    lprefs().SetBool('SimpleMode', not simple_on())
    apply_simple()
    show_help('Simple Mode', 'on: the big everyday buttons only.' if simple_on()
              else 'off: all ASP Model tabs are back.', force=True)


# ================================================================ 3. Draw on Face
def draw_on_face():
    import ASPGui
    show_help('Draw on Face', '', ('Step 1 of 3: draw a closed shape with Line / Arc / Circle / Rectangle',
                                   'Step 2 of 3: press Close (Done) when the shape is closed',
                                   'Step 3 of 3: Pull Out or Push In, type the depth'), sticky=True, force=True)
    if not ASPGui._first('face'):
        _H['sticky'] = False
        raise G.UserError('Click a flat face on the part first, then press Draw on Face.')
    doc = App.ActiveDocument
    n0 = len(doc.Objects) if doc else 0
    ASPGui.run_sketch_on_face()
    sk = ASPGui._editing_sketch()
    if sk is None and App.ActiveDocument is not None:
        new = [o for o in App.ActiveDocument.Objects[n0:] if o.TypeId == 'Sketcher::SketchObject']
        sk = new[-1] if new else None
    _DOF.update(sk=sk, seen=False)
    return sk


def tick():
    """Called by the ASP edit watcher: sketch closed after Draw on Face -> ask Pull / Push."""
    import ASPGui
    sk = _DOF.get('sk')
    if sk is None or _DOF.get('dlg') is not None:
        return
    if ASPGui._editing_sketch() is not None:
        _DOF['seen'] = True
        return
    if not _DOF.get('seen'):
        return
    _DOF['sk'] = None
    try:
        if sk.Document is None:
            return
    except Exception:
        return
    ASPGui.guard('Draw on Face', cut_dialog, sk)


def cut_dialog(sk):
    from PySide import QtGui
    show_help('Draw on Face', 'Step 3 of 3: pick Pull Out (add) or Push In (remove), type the depth, OK. '
              'The part shows the result as you type.', sticky=True, force=True)
    if not sk.Shape.Wires or not any(w.isClosed() for w in sk.Shape.Wires):
        _H['sticky'] = False
        raise G.UserError('The shape is not closed. Open the sketch again (double-click it), join the ends, close it.')
    d = QtGui.QDialog(LC.mw())
    d.setWindowTitle('Draw on Face - Pull out or Push in')
    lay = QtGui.QFormLayout(d)
    mode = QtGui.QComboBox()
    mode.addItems(['Pull Out (add)', 'Push In (remove)', 'Through All (remove)'])
    dep = QtGui.QDoubleSpinBox()
    dep.setRange(0.01, 100000)
    dep.setDecimals(3)
    dep.setSuffix(' mm')
    dep.setValue(App.ParamGet(LPREF).GetFloat('DrawDepth', 10.0))
    dep.setKeyboardTracking(True)
    lay.addRow('What', mode)
    lay.addRow('Depth', dep)
    st = QtGui.QLabel('')
    st.setWordWrap(True)
    lay.addRow(st)
    bb = QtGui.QDialogButtonBox(QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel)
    lay.addRow(bb)
    state = {'f': None}

    def upd(*a):
        m = G.CUT_MODES[mode.currentIndex()]
        dep.setEnabled(m != 'Through all')
        try:
            state['f'] = G.sketch_cut(sk, m, dep.value(), state['f'])
            bad = state['f'].isValid() is False if hasattr(state['f'], 'isValid') else False
            st.setText('Shown on the part: %s%s' % (state['f'].Label, ' - FAILED, change the depth' if bad else ''))
        except Exception as e:
            st.setText(str(e))
    mode.currentIndexChanged.connect(upd)
    dep.valueChanged.connect(upd)
    bb.accepted.connect(d.accept)
    bb.rejected.connect(d.reject)
    upd()
    _DOF['dlg'] = d
    ex = getattr(d, 'exec', None) or d.exec_
    r = ex()
    _DOF['dlg'] = None
    _H['sticky'] = False
    f = state['f']
    if r and f is not None:
        App.ParamGet(LPREF).SetFloat('DrawDepth', dep.value())
        show_help('Done', '%s made. Click another face and press Draw on Face for the next one.' % f.Label, force=True)
        return f
    if f is not None:
        G.remove_feature(f)
        try:
            sk.Visibility = True
        except Exception:
            pass
        sk.Document.recompute()
    show_help('Draw on Face', 'Cancelled. The sketch is kept: double-click it to change it.', force=True)
    return None


# ================================================================ 4. plain names after every recompute
class _LabelObs(object):
    def slotRecomputedDocument(self, doc):
        try:
            G.label_all(doc)
        except Exception:
            pass


def install_labels():
    if _H.get('obs') is None:
        _H['obs'] = _LabelObs()
        App.addDocumentObserver(_H['obs'])


def on():
    """Called when ASP Model is shown."""
    install_labels()
    if lprefs().GetBool('HelpStrip', True):
        help_dock()
    apply_simple()


def off():
    from PySide import QtGui
    if _H.get('dock') is not None:
        _H['dock'].hide()
