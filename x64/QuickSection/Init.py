# QuickSection: one-click section button (also in the TechDraw toolbar)
import FreeCAD as App
_p = App.ParamGet("User parameter:BaseApp/Workbench/TechDrawWorkbench/Toolbar/Custom_QuickSection")
_p.SetString("Name", "Quick Section")
_p.SetBool("Active", True)
_p.SetString("TechDraw_QuickSection", "QuickSection")
_p.SetString("TechDraw_CutLine", "QuickSection")
_p.SetString("TechDraw_LiteComplexSection", "QuickSection")
