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
                'MenuText': '2 Views to 3D',
                'ToolTip': '2 Views to 3D: pick front + top (or side) as PDF, DXF or sketch, get a 3D solid'}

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
