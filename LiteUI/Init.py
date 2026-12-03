# LiteUI - simple layout for FreeCAD Lite
import os
import FreeCAD as App

# Start in Part Design (Start page is removed)
App.ParamGet("User parameter:BaseApp/Preferences/General").SetString("AutoloadModule", "PartDesignWorkbench")

# One global "Lite" toolbar, shown in every workbench
_t = App.ParamGet("User parameter:BaseApp/Workbench/Global/Toolbar/Custom_Lite")
_t.SetString("Name", "Lite")
_t.SetBool("Active", True)
for _c, _m in [("PartDesign_Body", "PartDesign"),
               ("PartDesign_NewSketch", "PartDesign"),
               ("PartDesign_Pad", "PartDesign"),
               ("PartDesign_Pocket", "PartDesign"),
               ("PartDesign_Hole", "PartDesign"),
               ("PartDesign_Revolution", "PartDesign"),
               ("PartDesign_Fillet", "PartDesign"),
               ("PartDesign_Chamfer", "PartDesign"),
               ("PartDesign_Mirrored", "PartDesign"),
               ("TechDraw_NewPageDef", "TechDraw"),
               ("TechDraw_NewView", "TechDraw"),
               ("TechDraw_NewDimension", "TechDraw"),
               ("TechDraw_QuickSection", "QuickSection")]:
    _t.SetString(_c, _m)

# Company templates (A3 landscape default, A3 portrait process drawing)
_tdir = os.path.join(App.getHomePath(), "Mod", "LiteUI", "Templates")
_f = App.ParamGet("User parameter:BaseApp/Preferences/Mod/TechDraw/Files")
_f.SetString("TemplateDir", _tdir)
_f.SetString("TemplateFile", os.path.join(_tdir, "A3_Landscape_PrabhatCastings.svg"))
