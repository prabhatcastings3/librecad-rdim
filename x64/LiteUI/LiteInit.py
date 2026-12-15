# LiteUI for FreeCAD Lite x64 (1.1.4) - Built by A.S.P.
# Only acts when started with FreeCAD-Lite.bat, so a normal FreeCAD install is never changed.
import os
import FreeCAD as App

LITE_THEME_VERSION = 1


def _hexcol(h):
    """'#rrggbb' -> FreeCAD packed RGBA unsigned"""
    h = h.lstrip("#")
    return (int(h, 16) << 8) | 0xFF


def _apply_cfg(path):
    """Copy every value of a FreeCAD preference-pack .cfg into the user parameters."""
    import xml.etree.ElementTree as ET
    root = ET.parse(path).getroot().find("FCParamGroup")  # Root

    def walk(el, grp_path):
        for ch in el:
            if ch.tag == "FCParamGroup":
                walk(ch, grp_path + "/" + ch.get("Name"))
                continue
            g = App.ParamGet("User parameter:" + grp_path.lstrip("/"))
            n = ch.get("Name")
            if ch.tag == "FCUInt":
                g.SetUnsigned(n, int(ch.get("Value")))
            elif ch.tag == "FCInt":
                g.SetInt(n, int(ch.get("Value")))
            elif ch.tag == "FCBool":
                g.SetBool(n, ch.get("Value") == "1")
            elif ch.tag == "FCFloat":
                g.SetFloat(n, float(ch.get("Value")))
            elif ch.tag == "FCText":
                g.SetString(n, ch.text or "")

    walk(root, "")


def _apply_theme(home, brand):
    dark = os.path.join(home, "data", "Gui", "PreferencePacks", "FreeCAD Dark", "FreeCAD Dark.cfg")
    if os.path.exists(dark):
        try:
            _apply_cfg(dark)
        except Exception as e:
            App.Console.PrintWarning("LiteUI theme: %s\n" % e)
    mw = App.ParamGet("User parameter:BaseApp/Preferences/MainWindow")
    mw.SetString("StyleSheet", "FreeCAD.qss")
    mw.SetString("Theme", "ASP Graphite")
    mw.SetString("ThemeStyleParametersFile", os.path.join(brand, "ASP Graphite.yaml").replace("\\", "/"))
    th = App.ParamGet("User parameter:BaseApp/Preferences/Themes")
    th.SetUnsigned("ThemeAccentColor1", _hexcol("#f5a623"))  # amber
    th.SetUnsigned("ThemeAccentColor2", _hexcol("#ffc861"))
    th.SetUnsigned("ThemeAccentColor3", _hexcol("#c77f0a"))
    v = App.ParamGet("User parameter:BaseApp/Preferences/View")
    v.SetBool("Simple", False)
    v.SetBool("Gradient", True)
    v.SetBool("RadialGradient", False)
    v.SetUnsigned("BackgroundColor", _hexcol("#1e2228"))
    v.SetUnsigned("BackgroundColor2", _hexcol("#3a414c"))  # top
    v.SetUnsigned("BackgroundColor3", _hexcol("#121519"))  # bottom
    v.SetUnsigned("SelectionColor", _hexcol("#f5a623"))
    v.SetUnsigned("HighlightColor", _hexcol("#ffd27a"))
    v.SetUnsigned("DefaultShapeColor", _hexcol("#9aaec4"))  # steel blue parts
    v.SetBool("ShowFPS", False)
    t = App.ParamGet("User parameter:BaseApp/Preferences/TreeView")
    t.SetUnsigned("TreeActiveColor", _hexcol("#6b4a12"))
    t.SetUnsigned("TreeEditColor", _hexcol("#c77f0a"))
    App.ParamGet("User parameter:BaseApp/Preferences/NaviCube").SetUnsigned("Color", _hexcol("#cfd5dc"))


LITE_PREF = "User parameter:BaseApp/Preferences/Mod/Lite"


def _apply_freecad_theme(home):
    """r28: FreeCAD's stock look (its Light preference pack, its own 3D background colours)."""
    for pack in ("FreeCAD Light", "FreeCAD Classic"):
        cfg = os.path.join(home, "data", "Gui", "PreferencePacks", pack, pack + ".cfg")
        if os.path.exists(cfg):
            try:
                _apply_cfg(cfg)
            except Exception as e:
                App.Console.PrintWarning("LiteUI theme: %s\n" % e)
            break
    mw = App.ParamGet("User parameter:BaseApp/Preferences/MainWindow")
    if "ASP" in mw.GetString("ThemeStyleParametersFile", "") or mw.GetString("Theme", "") == "ASP Graphite":
        mw.SetString("ThemeStyleParametersFile", "")
        mw.SetString("Theme", "FreeCAD Light")


def set_theme(name, home=None, brand=None):
    """'Graphite' (Lite dark) or 'FreeCAD' (stock). Saved in Mod/Lite Theme; FreeCAD reads it at the next start."""
    home = home or App.getHomePath()
    brand = brand or os.path.join(os.path.dirname(os.path.abspath(__file__)), "brand")
    if name == "FreeCAD":
        _apply_freecad_theme(home)
    else:
        name = "Graphite"
        _apply_theme(home, brand)
    App.ParamGet(LITE_PREF).SetString("Theme", name)
    App.ParamGet(LITE_PREF).SetString("ThemeApplied", name)
    return name


def run():
    if os.environ.get("FREECAD_LITE") != "1":
        return
    _home = App.getHomePath()
    _brand = os.path.join(os.path.dirname(os.path.abspath(__file__)), "brand")

    # r26: ASP Model (every 3D tool in one place) is the start workbench when it is installed
    _start_wb = "ASPModelWorkbench" if os.path.isdir(os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "ASPModel")) else "PartDesignWorkbench"
    App.ParamGet("User parameter:BaseApp/Preferences/General").SetString("AutoloadModule", _start_wb)
    _wb = App.ParamGet("User parameter:BaseApp/Preferences/Workbenches")
    _wb.SetString("Disabled",
                  "MeshWorkbench,SpreadsheetWorkbench,DraftWorkbench,StartWorkbench,WebWorkbench,"
                  "MaterialWorkbench,TestWorkbench,InspectionWorkbench,OpenSCADWorkbench,PartWorkbench")
    _wb.SetString("Ordered", "ASPModelWorkbench,PartDesignWorkbench,SketcherWorkbench,TechDrawWorkbench,DXFWorkbench")

    # Theme: applied once (the user can still change it later in Preferences)
    _lite = App.ParamGet("User parameter:BaseApp/Preferences/Lite")
    _th = App.ParamGet(LITE_PREF).GetString("Theme", "Graphite")
    if _lite.GetInt("ThemeVersion", 0) < LITE_THEME_VERSION and _th != "FreeCAD":
        _apply_theme(_home, _brand)
        _lite.SetInt("ThemeVersion", LITE_THEME_VERSION)
    if App.ParamGet(LITE_PREF).GetString("ThemeApplied", "Graphite") != _th:   # r28: Edit > Theme choice
        set_theme(_th, _home, _brand)

    # r28: FreeCAD's own NaviCube in the 3D view corner (the navigation toolbar is hidden in ASP Model)
    App.ParamGet("User parameter:BaseApp/Preferences/View").SetBool("ShowNaviCube", True)

    # Hide rarely used toolbars and panels by preference (no Qt needed, works on every start)
    _tbv = App.ParamGet("User parameter:BaseApp/MainWindow/Toolbars")
    for _n in ("Macro", "Help", "Structure", "Macro recording", "B-Spline Tools", "Visual Helpers"):
        _tbv.SetBool(_n, False)
    _tbv.SetBool("Lite", True)
    _tbv.SetBool("Quick Section", False)
    for _d in ("PythonConsole", "SelectionView"):
        App.ParamGet("User parameter:BaseApp/Preferences/DockWindows/" + _d).SetBool("Enabled", False)
    # r30: the Report view is never switched off (errors show there; View > Panels > Report view)
    App.ParamGet("User parameter:BaseApp/Preferences/DockWindows/ReportView").SetBool("Enabled", True)

    # Lite toolbar: only the everyday tools
    _tbs = App.ParamGet("User parameter:BaseApp/Workbench/Global/Toolbar")
    def _wipe(_g):
        # RemGroup alone can leave old buttons behind: delete every key one by one
        try:
            for _typ, _nm, _v in list(_g.GetContents() or []):
                for _fn in ("RemString", "RemBool", "RemInt", "RemFloat", "RemUnsigned"):
                    try:
                        getattr(_g, _fn)(_nm)
                    except Exception:
                        pass
        except Exception:
            pass
    for _old in list(_tbs.GetGroups()):
        _og = _tbs.GetGroup(_old)
        if _old in ("Custom_Lite", "Custom_LiteDrawing") or \
                _og.GetString("Name", "") in ("Lite", "Lite Drawing"):
            _wipe(_og)
            _tbs.RemGroup(_old)
    _QS = ("TechDraw_LiteSection", "TechDraw_LiteView", "Part_LiteTwoView", "Part_Lite3DSection", "Part_LiteShapeMaker",
           "Part_LiteShopTools", "TechDraw_LiteFit", "TechDraw_LiteBalloon", "TechDraw_LiteBatchExport")
    for _key, _name, _groups in (
            ("Custom_Lite", "Lite", (
                ("PartDesign_Body", "PartDesign_NewSketch", "Part_LiteTwoView"),
                ("PartDesign_Pad", "PartDesign_Pocket", "PartDesign_Hole",
                 "PartDesign_Revolution", "PartDesign_Groove"),
                ("PartDesign_Fillet", "PartDesign_Chamfer", "Part_LiteShapeMaker"),
                ("PartDesign_Mirrored", "PartDesign_LinearPattern", "PartDesign_PolarPattern",
                 "PartDesign_Plane"),
                ("Std_Measure", "Part_Lite3DSection", "TechDraw_LiteSection", "Part_LiteShopTools"))),
            ("Custom_LiteDrawing", "Lite Drawing", (
                ("TechDraw_PageDefault", "TechDraw_PageTemplate", "TechDraw_LiteView",
                 "TechDraw_Dimension", "TechDraw_LiteSection", "TechDraw_Hatch",
                 "TechDraw_LiteFit", "TechDraw_LiteBalloon", "TechDraw_LiteBatchExport"),))):
        _t = App.ParamGet("User parameter:BaseApp/Workbench/Global/Toolbar/" + _key)
        _wipe(_t)
        _t.SetString("Name", _name)
        _t.SetBool("Active", True)
        _tbv.SetBool(_name, True)
        _sep = 0
        for _i, _grp in enumerate(_groups):
            if _i:
                _sep += 1
                _t.SetString("Separator%d" % _sep, "Separator")
            for _c in _grp:
                _m = "QuickSection" if _c in _QS else _c.split("_")[0]
                _t.SetString(_c, _m)

    # Company templates: A3 landscape default, A3 portrait process drawing
    templates(os.path.join(os.path.dirname(os.path.abspath(__file__)), "Templates"))


def templates(tdir):
    """Company A3 template as the default - r30: only when no template file is set (a template the user
    picked in Preferences stays after a restart)."""
    f = App.ParamGet("User parameter:BaseApp/Preferences/Mod/TechDraw/Files")
    if os.path.isfile(f.GetString("TemplateFile", "")):
        return False
    f.SetString("TemplateDir", tdir)
    f.SetString("TemplateFile", os.path.join(tdir, "A3_Landscape_PrabhatCastings.svg"))
    return True
