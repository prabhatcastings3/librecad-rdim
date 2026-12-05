# QuickSection (Lite) - Built by A.S.P.
# The old separate "Quick Section" toolbar is no longer used: the tools are on the Lite toolbars.
import FreeCAD as App
try:
    App.ParamGet("User parameter:BaseApp/Workbench/TechDrawWorkbench/Toolbar").RemGroup("Custom_QuickSection")
except Exception:
    pass
