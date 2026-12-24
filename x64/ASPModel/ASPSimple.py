# -*- coding: utf-8 -*-
# r27 ASP Simple Mode: help strip (bottom dock), Simple Mode bar, Draw on Face, plain names.
# Built by A.S.P.
import FreeCAD as App
import FreeCADGui as Gui
import LiteCommon as LC
import ASPGeo as G

LPREF = 'User parameter:BaseApp/Preferences/Mod/Lite'
SIMPLE_BAR = 'ASP Simple'
SIMPLE_CMDS = ('Std_New', 'ASP_DrawOnFace', 'Part_LiteShapeMaker', 'ASP_Slot', 'ASP_Groove', 'ASP_Holes', 'ASP_RadiusAll',
               'ASP_ChamferAll', 'Std_Measure',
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
    'ASP_Slot': ('Click a face', 'Pocket: type length, width, depth, slant (0 = straight), corner radius', 'OK'),
    'ASP_Groove': ('Click a face, Draw on Face: a line / arc / curve, Close', 'Pick Square, Round or V, type the sizes', 'OK'),
    'ASP_ChamferAll': ('Click the part', 'Type the size or press 0.5 / 1 / 2', 'Pick edges to keep sharp, OK'),
    'ASP_RepeatLast': ('Click a new face', 'Press Repeat Last', 'Same cut, same sizes'),
    'ASP_EndCut': ('Click the end face', 'Type the angle or mm in at the top', 'OK'),
    'ASP_RadiusAll': ('Click the part', 'Type the radius or press R1 / R2 / R5', 'Pick edges to keep sharp, OK'),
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
HINT = 'Point at a tool to see what it does.&nbsp;&nbsp;&nbsp;<b style="color:#f5a623">Space</b> = find a tool&nbsp;&nbsp;|&nbsp;&nbsp;' \
       '<b style="color:#f5a623">right-click</b> = pie menu&nbsp;&nbsp;|&nbsp;&nbsp;<b style="color:#f5a623">Guide</b> = the 4 steps'


def _tone(h):
    return h.replace('#f5a623', '#9a5a00') if light() else h


def light():
    return lprefs().GetString('Theme', 'Graphite') == 'FreeCAD'


def _style(size):
    if light():   # r28: FreeCAD Default theme - dark text on light grey
        return ('QLabel{color:#202020;background:#eef0f2;padding:0px 6px;font-size:%dpt}' % size)
    return ('QLabel{color:#e8e8e8;background:#262a2e;padding:0px 6px;font-size:%dpt}' % size)


def _fit_height():
    """r28: the strip is never taller than 2 text lines (+ a few px); it does not squeeze the 3D view."""
    from PySide import QtGui
    dw, lab = _H.get('dock'), _H.get('label')
    if dw is None or lab is None:
        return 0
    f = QtGui.QFont(lab.font())
    f.setPointSize(lprefs().GetInt('HelpFont', 11))
    h = 2 * QtGui.QFontMetrics(f).lineSpacing() + 8
    h = max(h, 32)
    lab.setFixedHeight(h)
    dw.widget().setFixedHeight(h + 4)
    dw.setFixedHeight(h + 4)
    return h + 4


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
    dw.setFeatures(QtGui.QDockWidget.NoDockWidgetFeatures)   # r28: no title bar, not floating, not resizable
    dw.setTitleBarWidget(QtGui.QWidget())
    dw.setAllowedAreas(QtCore.Qt.BottomDockWidgetArea)
    w = QtGui.QWidget()
    w.setStyleSheet('background:%s' % ('#eef0f2' if light() else '#262a2e'))
    lay = QtGui.QHBoxLayout(w)
    lay.setContentsMargins(2, 1, 2, 1)
    lay.setSpacing(3)
    lab = QtGui.QLabel(_tone(HINT))
    lab.setWordWrap(True)
    lab.setTextFormat(QtCore.Qt.RichText)
    lab.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
    lab.setStyleSheet(_style(lprefs().GetInt('HelpFont', 11)))
    lab.setSizePolicy(QtGui.QSizePolicy.Expanding, QtGui.QSizePolicy.Fixed)
    lay.addWidget(lab, 1)
    bs = ('QPushButton{color:#8a5a00;background:#ffffff;border:1px solid #aaa;padding:1px 5px;font-size:8pt;font-weight:bold}'
          if light() else
          'QPushButton{color:#f5a623;background:#33383d;border:1px solid #555;padding:1px 5px;font-size:8pt;font-weight:bold}') + \
         'QPushButton:checked{background:#f5a623;color:#202020}'
    guide = QtGui.QPushButton('Guide')
    guide.setToolTip('The 4 modelling steps with their tools (was the Model Guide panel)')
    pin = QtGui.QPushButton('Pin')
    pin.setCheckable(True)
    pin.setToolTip('Keep this text until you press Pin again')
    pin.toggled.connect(lambda on: _H.__setitem__('pinned', on))
    bigger = QtGui.QPushButton('A+')
    smaller = QtGui.QPushButton('A-')
    hide = QtGui.QPushButton('Hide')
    hide.setToolTip('Hide the help strip (bring it back with the Help Strip button)')
    # r29: big Undo / Redo / Simple Mode / Theme on the strip (FreeCAD menu rebuilds can not remove them)
    big = bs.replace('font-size:8pt', 'font-size:10pt').replace('padding:1px 5px', 'padding:1px 10px')
    undo = QtGui.QPushButton('Undo')
    redo = QtGui.QPushButton('Redo')
    fit = QtGui.QPushButton('Fit All')      # r30: like Undo / Redo
    fit.setObjectName('ASPFitAll')
    fit.setToolTip('Show the whole part (V, F)')
    simple = QtGui.QPushButton('Simple Mode: OFF')
    simple.setObjectName('ASPSimpleButton')
    simple.setCheckable(True)
    simple.setToolTip('Big everyday buttons only, or all ASP Model tabs')
    theme = QtGui.QPushButton('Theme')
    theme.setToolTip('Lite Graphite or FreeCAD Default colours')
    for b in (undo, redo, fit, simple, theme):
        b.setStyleSheet(big)
        b.setFixedHeight(26)
        lay.addWidget(b, 0, QtCore.Qt.AlignVCenter)
    undo.clicked.connect(lambda: Gui.runCommand('Std_Undo'))
    redo.clicked.connect(lambda: Gui.runCommand('Std_Redo'))
    fit.clicked.connect(lambda: Gui.runCommand('Std_ViewFitAll') if Gui.ActiveDocument is not None else None)
    simple.clicked.connect(lambda: toggle_simple())
    theme.clicked.connect(lambda: Gui.runCommand('ASP_Theme'))
    for b in (guide, pin, bigger, smaller, hide):
        b.setStyleSheet(bs)
        b.setFixedHeight(20)
        lay.addWidget(b, 0, QtCore.Qt.AlignVCenter)
    guide.clicked.connect(lambda: guide_popup(guide))
    bigger.clicked.connect(lambda: font_step(1))
    smaller.clicked.connect(lambda: font_step(-1))
    hide.clicked.connect(lambda: set_help_visible(False))
    dw.setWidget(w)
    mw.addDockWidget(QtCore.Qt.BottomDockWidgetArea, dw)
    _H.update(dock=dw, label=lab, pin=pin, guide=guide, simple=simple, theme=theme)
    _fit_height()
    _simple_button()
    install_hover()
    return dw


def guide_popup(anchor=None):
    """r28: Model Guide folded into the help strip: a small menu of the 4 steps, step text goes in the strip."""
    from PySide import QtGui, QtCore
    import ASPGui
    m = QtGui.QMenu(LC.mw())
    known = Gui.listCommands()
    for title, pic, text, cmds in ASPGui.GUIDE:
        m.addSection(title)
        for c in cmds:
            if c not in known:
                continue
            t, tip, st = help_for_command(c)
            a = m.addAction(ASPGui.qicon((Gui.Command.get(c).getInfo() or {}).get('pixmap') or ''), '   ' + (t or c))
            a.setToolTip(tip)
            a.hovered.connect(lambda title=title, text=text: show_help(title, text))
            a.triggered.connect(lambda checked=False, c=c: (ASPGui.finish_task(c), Gui.runCommand(c)))
    _H['menu'] = m
    show_help('Model Guide', 'Base shape - Cut - Holes - Finish. Pick a tool from the list.', force=True)
    pos = anchor.mapToGlobal(anchor.rect().topLeft()) if anchor is not None else QtGui.QCursor.pos()
    m.popup(pos - QtCore.QPoint(0, m.sizeHint().height()) if anchor is not None else pos)
    return m


def font_step(d):
    s = max(8, min(20, lprefs().GetInt('HelpFont', 11) + d))
    lprefs().SetInt('HelpFont', s)
    if _H.get('label') is not None:
        _H['label'].setStyleSheet(_style(s))
        _H['dock'].widget().setStyleSheet('background:%s' % ('#eef0f2' if light() else '#262a2e'))
        _fit_height()
    return s


def _simple_button():
    b = _H.get('simple')
    if b is not None:
        on = simple_on()
        b.setChecked(on)
        b.setText('Simple Mode: ON' if on else 'Simple Mode: OFF')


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
    lab.setText(_tone(h))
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


def _asp_bar(tb):
    n = tb.objectName() or ''
    base = tb.property('liteMoreOf') or ''
    return n.startswith('ASP') or str(base).startswith('ASP')


def install_hover():
    from PySide import QtGui, QtCore
    if _H.get('filter') is not None:
        return
    app = QtGui.QApplication.instance()

    class F(QtCore.QObject):
        def eventFilter(self, obj, ev):
            try:
                if ev.type() == QtCore.QEvent.MouseButtonPress and isinstance(obj, QtGui.QToolButton) \
                        and isinstance(obj.parentWidget(), QtGui.QToolBar) and _asp_bar(obj.parentWidget()):
                    act = obj.defaultAction()
                    name = str(act.objectName() or '') if act is not None else ''
                    if name and not name.startswith('ASP_'):     # ASP tools do it in their own command
                        import ASPGui
                        if ASPGui.finish_task(name) and not act.isEnabled():
                            QtCore.QTimer.singleShot(200, lambda n=name: Gui.runCommand(n))
                            return True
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
            LC.wrap_toolbar(sb, mw.width() - 16)      # r30: narrow screen (1366 px): a second row, no cut-off buttons
    else:
        if sb is not None:
            sb.hide()
            for x in LC._extra_bars(sb):
                x.hide()
        ASPGui.show_tab(ASPGui._RIB.get('tab') or 'Shape')
    if _H.get('dock') is not None or lprefs().GetBool('HelpStrip', True):
        set_help_visible(lprefs().GetBool('HelpStrip', True))
    _simple_button()


def enforce_bars(mw=None):
    """r28 (every 0.7 s): Simple bar only in Simple Mode, one tab bar otherwise - FreeCAD's remembered
    toolbar state or a workbench refresh can not bring a second set of buttons back."""
    import ASPGui
    mw = mw or LC.mw()
    if mw is None:
        return False
    on = simple_on()
    bars = ASPGui._bars(mw)
    sb = bars.get(SIMPLE_BAR)
    bad = sb is not None and (sb.isVisible() != on)
    editing = ASPGui._editing_sketch() is not None
    cur = ASPGui._RIB.get('tab')
    for t, c in ASPGui.TABS:
        tb = bars.get(ASPGui.tab_bar_name(t))
        if tb is None or not tb.isVisible():
            continue
        if (on and not (t == 'Sketch' and editing)) or (not on and t != cur):
            bad = True
    if on and bars.get('ASPTabs') is not None and bars['ASPTabs'].isVisible():
        bad = True
    if bad:
        apply_simple(mw)
    try:
        tidy(mw)
    except Exception as e:
        LC.log('tidy: %s' % e)
    return bad


# ================================================================ r28: clean window (2 rows, tree only, start screen)
_T = {'hid_tb': set(), 'orig': {}, 'start': None, 'tree': None}
KEEP_TB = ('LiteSectionBar',)      # r30: 3D Section's own bar (snaps, Finish, pieces) stays while it is used
WB_TB = ('Workbench', 'Std_Workbench')      # r31: the workbench picker always stays on the top bar
STATUS_KEEP = ('LiteVersion', 'LiteUpdate')


def tidy(mw):
    """Every 0.7 s in ASP Model: only the tab row + one tool row (or the Simple bar), greyed tools hidden,
    no Gesture / units in the status bar, start buttons when no part is open."""
    from PySide import QtGui
    import ASPGui
    for tb in mw.findChildren(QtGui.QToolBar):
        n = tb.objectName() or ''
        base = str(tb.property('liteMoreOf') or '')
        if n in WB_TB or tb.windowTitle() in WB_TB:
            if not tb.isVisible():
                tb.show()                   # r31: picker back (r28-r30 hid it and FreeCAD remembered that)
            continue
        if n in KEEP_TB or base in KEEP_TB or (base == SIMPLE_BAR and simple_on()):
            continue                        # r30: 3D Section bar, Simple bar's second row
        if tb.isVisible() and (not n.startswith('ASP') or base):
            tb.hide()                       # File, View/Navigation, old wrap rows
            _T['hid_tb'].add(n)
    # hide greyed tools instead of showing them grey (all back while a panel is open, so a press can finish it).
    # r30: only the toolbar's button goes; the shared QAction stays visible, so View > Standard views and
    # the shortcuts (V,F; 0-3) keep working with no part open and with Simple Mode off.
    panel = bool(Gui.Control.activeDialog())
    bars = ASPGui._bars(mw)

    def keep(a):
        return isinstance(a, QtGui.QWidgetAction) or a.isSeparator() or panel or a.isEnabled()
    for name in [ASPGui.tab_bar_name(t) for t, c in ASPGui.TABS] + [SIMPLE_BAR, 'ASPSmart']:
        tb = bars.get(name)
        if tb is None or not tb.isVisible():
            continue
        try:
            if name == SIMPLE_BAR:      # wrapped bar: LiteCommon lays out its rows without the greyed ones
                skip = [a for a in LC.orig_actions(tb) if not keep(a)]
                if skip != LC._SKIP.get(name, []):
                    LC._SKIP[name] = skip
                    LC.wrap_toolbar(tb, mw.width() - 16)
            else:
                bar_buttons(tb, keep)
        except RuntimeError:            # a bar / action FreeCAD is rebuilding: next tick
            _T['orig'].pop(name, None)
    sb = mw.statusBar()
    for w in sb.children():
        if isinstance(w, (QtGui.QAbstractButton, QtGui.QLabel, QtGui.QComboBox)) and w.isVisible() \
                and w.objectName() not in STATUS_KEEP:
            cn = w.metaObject().className()
            txt = (w.text() if hasattr(w, 'text') else '').strip()
            if cn in ('IndicatorButton', 'QPushButton') or 'Navigation' in cn or 'Unit' in cn or 'Dimension' in cn or 'Gesture' in txt or 'mm' in txt \
                    or txt in ('Blender', 'Gesture', 'OpenInventor', 'Touchpad', 'Revit', 'TinkerCAD', 'Maya-Gesture',
                               'OpenCascade', 'OpenSCAD', 'CAD', 'Siemens NX', 'SolidWorks'):
                w.hide()
    start_screen(mw)
    try:
        import LiteUIGui
        LiteUIGui._theme_menu(mw)      # FreeCAD rebuilds its menus on a workbench switch
    except Exception as e:
        _T['theme_err'] = str(e)
    try:
        view_menu_entry(mw)
    except Exception as e:
        _T['view_err'] = str(e)


def bar_buttons(tb, keep):
    """r30: the bar shows only the actions keep(a) says, in their own order. Takes the button off this
    toolbar (removeAction), never hides the shared QAction (menus and shortcuts use the same one)."""
    key = tb.objectName()
    cur = tb.actions()
    orig = _T['orig'].get(key)
    if orig is None or [a for a in cur if a not in orig]:
        orig = _T['orig'][key] = list(cur)      # first look, or FreeCAD rebuilt the bar
    want = [a for a in orig if keep(a)]
    if want == cur:
        return False
    for a in cur:
        if a not in want:
            tb.removeAction(a)
    for i, a in enumerate(want):
        if a not in tb.actions():
            now = tb.actions()
            nxt = [b for b in want[i + 1:] if b in now]
            tb.insertAction(nxt[0], a) if nxt else tb.addAction(a)
    return True


def view_menu_entry(mw):
    """r29: View > Simple Mode, put back after FreeCAD rebuilds its menus."""
    import LiteUIGui
    try:
        view = LiteUIGui.top_menu(mw, 'View')
        if view is not None:
            view.actions()
    except RuntimeError:        # a menu FreeCAD is deleting right now: next tick
        return None
    if view is None:
        return None
    for a in view.actions():
        if a.objectName() == 'ASPViewSimple':
            return a
    a = view.addAction('Simple Mode')
    a.setObjectName('ASPViewSimple')
    a.setToolTip('Big everyday buttons only, or all ASP Model tabs')
    a.triggered.connect(lambda checked=False: toggle_simple())
    return a


def _prop_views(mw):
    from PySide import QtGui
    return [w for w in mw.findChildren(QtGui.QWidget) if w.metaObject().className().endswith('PropertyView')]


def show_props(on=True):
    """Left panel = model tree only; the View/Data properties come up on a double-click of a feature."""
    mw = LC.mw()
    for w in _prop_views(mw) if mw else ():
        w.setVisible(bool(on))


def _install_tree():
    from PySide import QtGui, QtCore
    if _T.get('tree') is not None:
        return
    mw = LC.mw()
    trees = [w for w in mw.findChildren(QtGui.QWidget) if w.metaObject().className().endswith('TreeWidget')]
    if not trees:
        return

    class F(QtCore.QObject):
        def eventFilter(self, obj, ev):
            if ev.type() == QtCore.QEvent.MouseButtonDblClick:
                try:    # r29: a round / chamfer asks only for its size
                    s = Gui.Selection.getSelection()
                    if len(s) == 1 and G.finish_size(s[0]) is not None:
                        import ASPGui
                        o = s[0]
                        QtCore.QTimer.singleShot(50, lambda: ASPGui.guard('Size', ASPGui.edit_any, o))
                        return True
                except Exception as e:
                    LC.log('size box: %s' % e)
                QtCore.QTimer.singleShot(50, lambda: show_props(True))
            return False
    f = F(mw)
    for t in trees:
        t.viewport().installEventFilter(f)
    _T['tree'] = f


def start_screen(mw):
    """Three big buttons (New Part, Open, Recent Files) in the empty window."""
    from PySide import QtGui, QtCore
    mdi = mw.findChild(QtGui.QMdiArea)
    if mdi is None:
        return None
    w = _T.get('start')
    empty = not mdi.subWindowList() and App.ActiveDocument is None
    if w is None:
        if not empty:
            return None
        w = QtGui.QWidget(mdi)
        w.setObjectName('ASPStart')
        lay = QtGui.QHBoxLayout(w)
        lay.setSpacing(24)
        st = 'QPushButton{font-size:15pt;font-weight:bold;color:#202020;background:#f5a623;border-radius:8px;' \
             'padding:18px 28px;min-width:170px}QPushButton:hover{background:#ffd27a}'
        for text, fn in (('New Part', lambda: Gui.runCommand('Std_New')), ('Open', lambda: Gui.runCommand('Std_Open')),
                         ('Recent Files', None)):
            b = QtGui.QPushButton(text)
            b.setStyleSheet(st)
            if fn is None:
                b.setObjectName('ASPRecent')
                b.clicked.connect(lambda b=b: recent_menu(b))
            else:
                b.clicked.connect(fn)
            lay.addWidget(b)
        _T['start'] = w
    if empty:
        w.adjustSize()
        w.move(max(0, (mdi.width() - w.width()) // 2), max(0, (mdi.height() - w.height()) // 2))
        if not w.isVisible():
            w.show()
            w.raise_()
    elif w.isVisible():
        w.hide()
    return w


def recent_files():
    g = App.ParamGet('User parameter:BaseApp/Preferences/RecentFiles')
    out = []
    for i in range(max(g.GetInt('RecentFiles', 4), 10)):
        f = g.GetString('MRU%d' % i, '')
        if f:
            out.append(f)
    return out


def recent_menu(b=None):
    from PySide import QtGui, QtCore
    import os
    m = QtGui.QMenu(b or LC.mw())
    files = recent_files()
    for f in files:
        a = m.addAction(os.path.basename(f))
        a.setToolTip(f)
        a.triggered.connect(lambda checked=False, f=f: Gui.open(f) if os.path.isfile(f) else LC.info('Recent Files', 'Not found: ' + f))
    if not files:
        m.addAction('(no recent files yet)').setEnabled(False)
    _T['menu'] = m
    m.popup(b.mapToGlobal(QtCore.QPoint(0, b.height())) if b is not None else QtGui.QCursor.pos())
    return m


def untidy(mw=None):
    """Leaving ASP Model: give the other workbenches their bars, buttons and property panel back."""
    from PySide import QtGui
    mw = mw or LC.mw()
    if mw is None:
        return
    bars = {tb.objectName(): tb for tb in mw.findChildren(QtGui.QToolBar)}
    for n in _T['hid_tb']:
        if n in ('File', 'Workbench', 'View', 'Edit', 'Navigation', 'Clipboard', 'Std_File', 'Std_View', 'Std_Workbench'):
            if bars.get(n) is not None:
                bars[n].show()
    _T['hid_tb'] = set()
    for n in list(_T['orig']):        # r30: every button back on its bar (the QActions were never hidden)
        try:
            if bars.get(n) is not None:
                bar_buttons(bars[n], lambda a: True)
        except Exception:
            pass
    _T['orig'] = {}
    LC._SKIP.pop(SIMPLE_BAR, None)
    show_props(True)
    if _T.get('start') is not None:
        _T['start'].hide()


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
        wait_for_face('Draw on Face', draw_on_face)     # r29: opens as soon as a face is clicked
        return None
    doc = App.ActiveDocument
    n0 = len(doc.Objects) if doc else 0
    ASPGui.run_sketch_on_face()
    sk = ASPGui._editing_sketch()
    if sk is None and App.ActiveDocument is not None:
        new = [o for o in App.ActiveDocument.Objects[n0:] if o.TypeId == 'Sketcher::SketchObject']
        sk = new[-1] if new else None
    _DOF.update(sk=sk, seen=False)
    return sk


_W = {'fn': None, 'title': '', 't': 0.0}
WAIT_S = 120      # r30: a 'click a face' wait ends by itself after 2 minutes


def wait_for_face(title, fn):
    """r29: no face picked yet: say so, and run fn once a face is clicked."""
    import time
    _W.update(fn=fn, title=title, t=time.time())
    show_help(title, 'Click a face on the part. (Press another tool to stop.)', sticky=True, force=True)


def check_wait():
    """Selection changed: a tool waiting for a face runs now."""
    import ASPGui
    import time
    fn = _W.get('fn')
    if fn is not None and time.time() - _W.get('t', 0.0) > WAIT_S:
        _W['fn'] = None             # r30: forgotten wait - a face clicked much later does not open a tool
        _H['sticky'] = False
        return False
    if fn is None or not ASPGui._first('face'):
        return False
    _W['fn'] = None
    _H['sticky'] = False
    ASPGui.guard(_W.get('title') or 'ASP', fn)
    return True


def cancel_pending_draw(sk=None):
    """Another tool was pressed while drawing on a face: keep the sketch, no Pull/Push popup."""
    _W['fn'] = None
    if _DOF.get('sk') is not None and _DOF.get('dlg') is None:
        _DOF['sk'] = None
        _H['sticky'] = False
        show_help('Draw on Face', 'Sketch kept. To pull or push it later: click it and use Pad / Pocket, '
                  'or click a face and press Draw on Face again.', force=True)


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
    if sk.Shape.Edges and not any(w.isClosed() for w in sk.Shape.Wires):
        # r29: an open line / arc / curve is a groove path: the Groove box opens on it
        _H['sticky'] = False
        show_help('Groove', 'The drawing is open, so it becomes a groove: pick Square, Round or V, type the sizes, OK.', force=True)
        import ASPGui
        return ASPGui.run_groove(sk)
    if not sk.Shape.Wires:
        _H['sticky'] = False
        raise G.UserError('Nothing drawn. Open the sketch again (double-click it) and draw a closed shape or a line.')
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
        m = G.CUT_MODES[mode.currentIndex()]      # r30: the preview was made outside Undo -
        G.remove_feature(f)                         # make the result again as one Undo step
        f = LC.undo_step(sk.Document, 'Draw on Face', lambda: (G.sketch_cut(sk, m, dep.value(), None), sk.Document.recompute())[0])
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


def reshow_actions():
    """r30 (once): r29 hid greyed tools' shared QActions; show them again in case one was left hidden."""
    import ASPGui
    n = 0
    names = set(SIMPLE_CMDS) | set(c for t, cc in ASPGui.TABS for c in cc) | {'Std_Redo'}
    known = Gui.listCommands()
    for c in names:
        if c not in known:
            continue
        try:
            for a in Gui.Command.get(c).getAction() or []:
                if not a.isVisible():
                    a.setVisible(True)
                    n += 1
        except Exception:
            pass
    return n


def on():
    """Called when ASP Model is shown."""
    install_labels()
    if not _T.get('reshown'):
        _T['reshown'] = True
        reshow_actions()
    try:
        G.force_mm()     # r29: mm only
    except Exception as e:
        LC.log('mm: %s' % e)
    try:
        show_props(False)
        _install_tree()
        tidy(LC.mw())
    except Exception as e:
        LC.log('tidy on: %s' % e)
    if lprefs().GetBool('HelpStrip', True):
        help_dock()
    apply_simple()


def off():
    from PySide import QtGui
    try:
        untidy()
    except Exception as e:
        LC.log('untidy: %s' % e)
    if _H.get('dock') is not None:
        _H['dock'].hide()
