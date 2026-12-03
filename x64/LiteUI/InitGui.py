# LiteUI for FreeCAD Lite x64 - Built by A.S.P.
# Hides rarely used toolbars, styles the Lite toolbar, and draws the workspace watermark.
import os
import FreeCAD as App
import FreeCADGui as Gui

if os.environ.get("FREECAD_LITE") == "1":
    for _mod in ("PartGui", "SketcherGui", "PartDesignGui", "TechDrawGui"):
        try:
            __import__(_mod)
        except Exception as e:
            App.Console.PrintWarning("LiteUI: %s not loaded (%s)\n" % (_mod, e))

    _BRAND = os.path.join(App.getHomePath(), "Mod", "LiteUI", "brand")

    # Rarely used toolbars (their tools stay in the menus)
    LITE_HIDE_TB = ("Macro", "Help", "Structure", "Macro recording",
                    "Part Design Helper Features", "Part Design Modeling Features",
                    "Part Design Dress-Up Features", "Part Design Transformation Features",
                    "B-Spline Tools", "Visual Helpers")
    LITE_HIDE_DOCK = ("Python console", "Report view", "Selection view")
    LITE_HIDE_MENU = ("&Macro",)

    class _Watermark(object):
        """Centred 'FreeCAD Lite - Built by A.S.P.' mark behind the documents."""

        def __init__(self):
            self.mdi = None
            self.pix = None
            self.filt = None

        def paint(self):
            from PySide import QtGui, QtCore
            if self.mdi is None:
                return
            vp = self.mdi.viewport()
            w, h = max(vp.width(), 10), max(vp.height(), 10)
            canvas = QtGui.QPixmap(w, h)
            canvas.fill(QtGui.QColor("#16191e"))
            if self.pix is None:
                self.pix = QtGui.QPixmap(os.path.join(_BRAND, "watermark.png"))
            if not self.pix.isNull():
                p = QtGui.QPainter(canvas)
                p.drawPixmap(int((w - self.pix.width()) / 2), int((h - self.pix.height()) / 2), self.pix)
                p.end()
            self.mdi.setBackground(QtGui.QBrush(canvas))

        def install(self):
            from PySide import QtGui, QtCore
            mw = Gui.getMainWindow()
            mdi = mw.findChild(QtGui.QMdiArea)
            if mdi is None:
                return
            if self.mdi is not mdi:
                self.mdi = mdi

                class F(QtCore.QObject):
                    def eventFilter(s, obj, ev):
                        if ev.type() == QtCore.QEvent.Resize:
                            QtCore.QTimer.singleShot(0, self.paint)
                        return False

                self.filt = F(mdi)
                mdi.viewport().installEventFilter(self.filt)
            self.paint()

    _wm = _Watermark()

    def _lite_cleanup(*args):
        try:
            from PySide import QtGui, QtCore
            mw = Gui.getMainWindow()
            for tb in mw.findChildren(QtGui.QToolBar):
                name = tb.objectName()
                if name in LITE_HIDE_TB or tb.windowTitle() in LITE_HIDE_TB:
                    tb.hide()
                elif name == "Custom_Lite" or tb.windowTitle() == "Lite":
                    tb.setToolButtonStyle(QtCore.Qt.ToolButtonTextUnderIcon)
                    tb.setIconSize(QtCore.QSize(26, 26))
            for dw in mw.findChildren(QtGui.QDockWidget):
                if dw.objectName() in LITE_HIDE_DOCK or dw.windowTitle() in LITE_HIDE_DOCK:
                    dw.hide()
            for act in mw.menuBar().actions():
                if act.text() in LITE_HIDE_MENU:
                    act.setVisible(False)
            _wm.install()
        except Exception as e:
            App.Console.PrintWarning("LiteUI: %s\n" % e)

    def _lite_later(*args):
        try:
            from PySide import QtCore
            QtCore.QTimer.singleShot(300, _lite_cleanup)
        except Exception:
            pass

    try:
        Gui.getMainWindow().workbenchActivated.connect(_lite_later)
    except Exception as e:
        App.Console.PrintWarning("LiteUI: %s\n" % e)
    _lite_later()
