# LiteUI - hides clutter, loads the tools used by the Lite toolbar
import FreeCAD as App
import FreeCADGui as Gui

for _mod in ("PartGui", "SketcherGui", "PartDesignGui", "TechDrawGui"):
    try:
        __import__(_mod)
    except Exception as e:
        App.Console.PrintWarning("LiteUI: %s not loaded (%s)\n" % (_mod, e))

HIDE_TOOLBARS = ("Macro", "Help", "Structure", "Macro recording", "Workbench tools")
HIDE_DOCKS = ("Python console", "Report view", "Selection view")
HIDE_MENUS = ("&Macro",)


def _lite_cleanup(*args):
    try:
        from PySide import QtGui
        mw = Gui.getMainWindow()
        for tb in mw.findChildren(QtGui.QToolBar):
            if tb.objectName() in HIDE_TOOLBARS or tb.windowTitle() in HIDE_TOOLBARS:
                tb.hide()
        for dw in mw.findChildren(QtGui.QDockWidget):
            if dw.objectName() in HIDE_DOCKS or dw.windowTitle() in HIDE_DOCKS:
                dw.hide()
        for act in mw.menuBar().actions():
            if act.text() in HIDE_MENUS:
                act.setVisible(False)
    except Exception as e:
        App.Console.PrintWarning("LiteUI: %s\n" % e)


def _lite_later(*args):
    try:
        from PySide import QtCore
        QtCore.QTimer.singleShot(200, _lite_cleanup)
    except Exception:
        pass


try:
    Gui.getMainWindow().workbenchActivated.connect(_lite_later)
except Exception as e:
    App.Console.PrintWarning("LiteUI: %s\n" % e)
_lite_later()
