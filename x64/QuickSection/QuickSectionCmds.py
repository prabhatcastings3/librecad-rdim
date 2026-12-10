# Quick Section, Cut Line and Complex Section commands - Built by A.S.P.
import os
import FreeCAD as App
import FreeCADGui as Gui
_HERE = os.path.dirname(os.path.abspath(__file__))


class QuickSectionCmd:
    def GetResources(self):
        return {'Pixmap': os.path.join(_HERE, 'quicksection.svg'),
                'MenuText': 'Quick Section',
                'ToolTip': 'Quick Section: select a view, pick the looking direction, done'}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        import LiteCommon
        def _go():
            import QuickSectionTool
            QuickSectionTool.run()
        LiteCommon.guard('Quick Section', _go)


Gui.addCommand('TechDraw_QuickSection', QuickSectionCmd())


class CutLineCmd:
    def GetResources(self):
        return {'Pixmap': os.path.join(_HERE, 'cutline.svg'),
                'MenuText': 'Cut Line',
                'ToolTip': 'Cut Line: select any view, draw your own polyline section line (for Complex Section)'}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        import LiteCommon
        def _go():
            import CutLineTool
            CutLineTool.run()
        LiteCommon.guard('Cut Line', _go)


Gui.addCommand('TechDraw_CutLine', CutLineCmd())


class LiteComplexSectionCmd:
    def GetResources(self):
        return {'Pixmap': os.path.join(_HERE, 'cutline.svg').replace('cutline', 'complexsection'),
                'MenuText': 'Complex Section',
                'ToolTip': 'Complex Section: select the view (or its Cut Line), pick direction, done'}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        import LiteCommon
        def _go():
            import ComplexSectionTool
            ComplexSectionTool.run()
        LiteCommon.guard('Complex Section', _go)


Gui.addCommand('TechDraw_LiteComplexSection', LiteComplexSectionCmd())


class LiteSectionCmd:
    def GetResources(self):
        return {'Pixmap': os.path.join(_HERE, 'quicksection.svg'),
                'MenuText': '2D Section',
                'ToolTip': 'Section: click a view, pick the type (full, half, offset, aligned, detail), click on the drawing'}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        import LiteCommon
        def _go():
            import SectionWizard
            SectionWizard.run()
        LiteCommon.guard('Section', _go)


Gui.addCommand('TechDraw_LiteSection', LiteSectionCmd())


class TwoViewCmd:
    def GetResources(self):
        return {'Pixmap': os.path.join(_HERE, 'twoview.svg'),
                'MenuText': '2 or 3 Views to 3D',
                'ToolTip': '2 Views to 3D: pick front + top (+ side) as PDF, DXF or sketch, get a 3D solid'}

    def IsActive(self):
        return True

    def Activated(self):
        import LiteCommon
        def _go():
            import TwoViewTo3D
            TwoViewTo3D.run()
        LiteCommon.guard('2 Views to 3D', _go)


Gui.addCommand('Part_LiteTwoView', TwoViewCmd())


class Section3DCmd:
    def GetResources(self):
        return {'Pixmap': 'Part_Cut',
                'MenuText': '3D Section',
                'ToolTip': '3D Section: draw lines on the 3D view (with snaps) or pick a plane. Pieces can be moved. Undo Section brings the part back.'}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        import LiteCommon
        def _go():
            import Section3D
            Section3D.run()
        LiteCommon.guard('3D Section', _go)


Gui.addCommand('Part_Lite3DSection', Section3DCmd())


class LiteViewCmd:
    def GetResources(self):
        return {'Pixmap': os.path.join(_HERE, 'newview.svg'),
                'MenuText': 'New View',
                'ToolTip': 'New View: makes the drawing view the same way you are looking at the 3D model now (turn the 3D model first).'}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        import LiteCommon
        def _go():
            import LiteView
            LiteView.run()
        LiteCommon.guard('New View', _go)


Gui.addCommand('TechDraw_LiteView', LiteViewCmd())


class _SMCmd:
    def __init__(self, fn, text, tip, icon='Part_Revolve'):
        self.fn, self.text, self.tip, self.icon = fn, text, tip, icon

    def GetResources(self):
        return {'Pixmap': self.icon, 'MenuText': self.text, 'ToolTip': self.tip}

    def IsActive(self):
        return True

    def Activated(self):
        import ShapeMaker
        ShapeMaker.guard(self.text, getattr(ShapeMaker, self.fn))


Gui.addCommand('Part_LiteShapeMaker', _SMCmd('menu', 'Shape Maker',
               'Shape Maker: Ribbed Block, Turned Profile, Taper Face, Curve Blend, Profile Loft, 2 or 3 Views to 3D',
               os.path.join(_HERE, 'shapemaker.svg')))
Gui.addCommand('Part_LiteRibbed', _SMCmd('run_ribbed', 'Ribbed Block',
               'Ribbed Block: type sizes only (no sketch): round top, grooves, tapered ends, blend, chamfer',
               os.path.join(_HERE, 'shapemaker.svg')))
Gui.addCommand('Part_LiteTurned', _SMCmd('run_turned', 'Turned Profile',
               'Turned Profile: select a half profile (+ axis line, + block or part), get the turned shape', 'Part_Revolve'))
Gui.addCommand('Part_LiteTaper', _SMCmd('run_taper', 'Taper Face',
               'Taper Face: click faces on the part, type an angle', 'PartDesign_Draft'))
Gui.addCommand('Part_LiteBlend', _SMCmd('run_blend', 'Curve Blend',
               'Curve Blend: click two faces (or the edge between them), join them with a round', 'PartDesign_Fillet'))
Gui.addCommand('Part_LiteLoft', _SMCmd('run_loft', 'Profile Loft',
               'Profile Loft: click a start shape and an end shape, get the solid between them', 'Part_Loft'))


# r24 Shop Tools
class _ShopCmd:
    def __init__(self, fn, text, tip, icon):
        self.fn, self.text, self.tip, self.icon = fn, text, tip, icon

    def GetResources(self):
        return {'Pixmap': self.icon, 'MenuText': self.text, 'ToolTip': self.tip}

    def IsActive(self):
        return True

    def Activated(self):
        import ShopTools
        ShopTools.guard(self.text, getattr(ShopTools, self.fn))


Gui.addCommand('Part_LiteShopTools', _ShopCmd('menu', 'Shop Tools',
               'Shop Tools: Close Outline, Bore from Section, Fit Limits, Auto Balloon, Operation Sheet, Raw Casting, Batch Export',
               os.path.join(_HERE, 'shoptools.svg')))
for _c, _t, _tip, _ic, _fn in (
        ('Part_LiteCloseOutline', 'Close Outline', 'Close gaps in a PDF / DXF view so it can become 3D', os.path.join(_HERE, 'closeoutline.svg'), 'run_close'),
        ('Part_LiteBore', 'Bore from Section', 'Section view + centre line -> turned bore cut into the part', os.path.join(_HERE, 'bore.svg'), 'run_bore'),
        ('TechDraw_LiteFit', 'Fit Limits', 'Type 80 F7: limits shown, put on a dimension', os.path.join(_HERE, 'fit.svg'), 'run_fit'),
        ('TechDraw_LiteBalloon', 'Auto Balloon', 'Number every dimension + inspection sheet (Excel, PDF)', os.path.join(_HERE, 'balloon.svg'), 'run_balloon'),
        ('Part_LiteOpSheet', 'Operation Sheet', 'Machining steps from the part, as a PDF for the operator', os.path.join(_HERE, 'opsheet.svg'), 'run_opsheet'),
        ('Part_LiteRawCasting', 'Raw Casting', 'Add allowance on machined faces, as-cast weight', os.path.join(_HERE, 'rawcasting.svg'), 'run_raw'),
        ('TechDraw_LiteBatchExport', 'Batch Export', 'Every page to PDF and DXF, named by part number', os.path.join(_HERE, 'batchexport.svg'), 'run_export')):
    Gui.addCommand(_c, _ShopCmd(_fn, _t, _tip, _ic))
