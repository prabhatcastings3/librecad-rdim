# LiteUI for FreeCAD Lite x64 (1.1.3). Only acts when started with FreeCAD-Lite.bat,
# so it never changes the settings of a normal FreeCAD install.
import os
import FreeCAD as App

if os.environ.get("FREECAD_LITE") == "1":
    App.ParamGet("User parameter:BaseApp/Preferences/General").SetString("AutoloadModule", "PartDesignWorkbench")
    App.ParamGet("User parameter:BaseApp/Preferences/Workbenches").SetString(
        "Disabled",
        "MeshWorkbench,SpreadsheetWorkbench,DraftWorkbench,StartWorkbench,WebWorkbench,"
        "MaterialWorkbench,TestWorkbench,InspectionWorkbench,OpenSCADWorkbench")
    App.ParamGet("User parameter:BaseApp/Preferences/Workbenches").SetString(
        "Ordered", "PartDesignWorkbench,SketcherWorkbench,TechDrawWorkbench,PartWorkbench")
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
                   ("Std_Measure", "Std"),
                   ("TechDraw_PageDefault", "TechDraw"),
                   ("TechDraw_View", "TechDraw"),
                   ("TechDraw_Dimension", "TechDraw"),
                   ("TechDraw_QuickSection", "QuickSection")]:
        _t.SetString(_c, _m)
    # Company templates: A3 landscape default, A3 portrait process drawing
    _tdir = os.path.join(App.getHomePath(), "Mod", "LiteUI", "Templates")
    _f = App.ParamGet("User parameter:BaseApp/Preferences/Mod/TechDraw/Files")
    _f.SetString("TemplateDir", _tdir)
    _f.SetString("TemplateFile", os.path.join(_tdir, "A3_Landscape_PrabhatCastings.svg"))
