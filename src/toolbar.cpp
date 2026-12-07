//-----------------------------------------------------------------------------
// The toolbar that appears at the top left of the graphics window, where the
// user can select icons with the mouse, to perform operations equivalent to
// selecting a menu item or using a keyboard shortcut.
//
// Copyright 2008-2013 Jonathan Westhues.
//-----------------------------------------------------------------------------
#include "solvespace.h"

namespace SolveSpace {

struct ToolIcon {
    std::string name;
    Command     command;
    const char *tooltip;
    std::shared_ptr<Pixmap> pixmap;
};
static ToolIcon Toolbar[] = {
    // FreeCAD style: one row of icons along the top (wraps when the window is narrow).
    { "file-new",        Command::NEW,            N_("New"),                                  {} },
    { "file-open",       Command::OPEN,           N_("Open"),                                 {} },
    { "file-save",       Command::SAVE,           N_("Save"),                                 {} },
    { "",                Command::NONE, "",                                                   {} },
    { "edit-undo",       Command::UNDO,           N_("Undo"),                                 {} },
    { "edit-redo",       Command::REDO,           N_("Redo"),                                 {} },
    { "",                Command::NONE, "",                                                   {} },
    { "view-fit",        Command::ZOOM_TO_FIT,    N_("Fit all"),                              {} },
    { "in3d",            Command::NEAREST_ISO,    N_("Isometric view"),                       {} },
    { "view-ortho",      Command::NEAREST_ORTHO,  N_("Nearest front / top / right view"),     {} },
    { "ontoworkplane",   Command::ONTO_WORKPLANE, N_("View sketch (look at the workplane)"),  {} },
    { "",                Command::NONE, "",                                                   {} },
    { "sketch-in-plane", Command::GROUP_WRKPL,    N_("New sketch (select a face or workplane first)"), {} },
    { "sketch-in-3d",    Command::GROUP_3D,       N_("New 3D sketch"),                        {} },
    { "extrude",         Command::GROUP_EXTRUDE,  N_("Pad / Pocket (extrude the sketch; Pocket = set Difference in the property view)"), {} },
    { "lathe",           Command::GROUP_LATHE,    N_("Revolution (full 360°)"),               {} },
    { "revolve",         Command::GROUP_REVOLVE,  N_("Revolve by angle / Groove"),            {} },
    { "helix",           Command::GROUP_HELIX,    N_("Helix"),                                {} },
    { "step-translate",  Command::GROUP_TRANS,    N_("Linear pattern"),                       {} },
    { "step-rotate",     Command::GROUP_ROT,      N_("Polar pattern"),                        {} },
    { "assemble",        Command::GROUP_LINK,     N_("Insert part (assembly)"),               {} },
    { "",                Command::NONE, "",                                                   {} },
    { "point",           Command::DATUM_POINT,    N_("Point"),                                {} },
    { "line",            Command::LINE_SEGMENT,   N_("Line"),                                 {} },
    { "rectangle",       Command::RECTANGLE,      N_("Rectangle"),                            {} },
    { "circle",          Command::CIRCLE,         N_("Circle"),                               {} },
    { "arc",             Command::ARC,            N_("Arc"),                                  {} },
    { "tangent-arc",     Command::TANGENT_ARC,    N_("Fillet (tangent arc at the selected corner)"), {} },
    { "bezier",          Command::CUBIC,          N_("B-spline (Bezier)"),                    {} },
    { "text",            Command::TTF_TEXT,       N_("Text"),                                 {} },
    { "image",           Command::IMAGE,          N_("Image"),                                {} },
    { "construction",    Command::CONSTRUCTION,   N_("Toggle construction geometry"),         {} },
    { "trim",            Command::SPLIT_CURVES,   N_("Trim / split at intersection"),         {} },
    { "",                Command::NONE, "",                                                   {} },
    { "length",          Command::DISTANCE_DIA,   N_("Constrain distance / diameter"),        {} },
    { "angle",           Command::ANGLE,          N_("Constrain angle"),                      {} },
    { "horiz",           Command::HORIZONTAL,     N_("Constrain horizontal"),                 {} },
    { "vert",            Command::VERTICAL,       N_("Constrain vertical"),                   {} },
    { "pointonx",        Command::ON_ENTITY,      N_("Constrain coincident / point on object"), {} },
    { "equal",           Command::EQUAL,          N_("Constrain equal"),                      {} },
    { "parallel",        Command::PARALLEL,       N_("Constrain parallel / tangent"),         {} },
    { "perpendicular",   Command::PERPENDICULAR,  N_("Constrain perpendicular"),              {} },
    { "symmetric",       Command::SYMMETRIC,      N_("Constrain symmetric"),                  {} },
    { "same-orientation",Command::ORIENTED_SAME,  N_("Constrain same orientation"),           {} },
    { "other-supp",      Command::OTHER_ANGLE,    N_("Other supplementary angle"),            {} },
    { "ref",             Command::REFERENCE,      N_("Toggle driving / reference dimension"), {} },
    { "relation",        Command::RELATION,       N_("Relation (equation)"),                  {} },
};

void GraphicsWindow::ToolbarDraw(UiCanvas *canvas) {
    ToolbarDrawOrHitTest(0, 0, canvas, NULL, NULL, NULL);
}

bool GraphicsWindow::ToolbarMouseMoved(int x, int y) {
    double width, height;
    window->GetContentSize(&width, &height);

    x += ((int)width/2);
    y += ((int)height/2);

    Command hitCommand;
    int hitX, hitY;
    bool withinToolbar = ToolbarDrawOrHitTest(x, y, NULL, &hitCommand, &hitX, &hitY);

    if(hitCommand != toolbarHovered) {
        toolbarHovered = hitCommand;
        Invalidate();
    }

    if(toolbarHovered != Command::NONE) {
        std::string tooltip;
        for(ToolIcon &icon : Toolbar) {
            if(toolbarHovered == icon.command) {
                tooltip = Translate(icon.tooltip);
            }
        }

        Platform::KeyboardEvent accel = SS.GW.AcceleratorForCommand(toolbarHovered);
        std::string accelDesc = Platform::AcceleratorDescription(accel);
        if(!accelDesc.empty()) {
            tooltip += ssprintf(" (%s)", accelDesc.c_str());
        }

        window->SetTooltip(tooltip, hitX, hitY, 32, 32);
    } else {
        window->SetTooltip("", 0, 0, 0, 0);
    }

    return withinToolbar;
}

bool GraphicsWindow::ToolbarMouseDown(int x, int y) {
    double width, height;
    window->GetContentSize(&width, &height);

    x += ((int)width/2);
    y += ((int)height/2);

    Command hitCommand;
    bool withinToolbar = ToolbarDrawOrHitTest(x, y, NULL, &hitCommand, NULL, NULL);
    if(hitCommand != Command::NONE) {
        SS.GW.ActivateCommand(hitCommand);
    }
    return withinToolbar;
}

bool GraphicsWindow::ToolbarDrawOrHitTest(int mx, int my, UiCanvas *canvas,
                                          Command *hitCommand, int *hitX, int *hitY)
{
    // FreeCAD style toolbar: rows of icons across the top of the 3D view.
    // Coordinates: origin bottom-left, y up.
    double width, height;
    window->GetContentSize(&width, &height);

    const int step = 30, rowh = 32, sep = 12, margin = 4;
    int W = (int)width;
    int top = (int)height;

    // First pass: how many rows are needed.
    int rows = 1;
    {
        int x = margin;
        for(ToolIcon &icon : Toolbar) {
            int adv = icon.name.empty() ? sep : step;
            if(!icon.name.empty() && x + step > W - margin) {
                rows++;
                x = margin;
            }
            x += adv;
        }
    }
    int abot = top - rows * rowh - 2;

    bool withinToolbar = (mx >= 0 && mx <= W && my <= top && my >= abot);

    if(hitCommand) *hitCommand = Command::NONE;

    if(!canvas && !withinToolbar) {
        // This gets called every MouseMove event, so return quickly.
        return false;
    }

    if(canvas) {
        canvas->DrawRect(0, W, top, abot,
                         /*fillColor=*/{ 38, 38, 42, 255 },
                         /*outlineColor=*/{});
        canvas->DrawRect(0, W, abot + 1, abot,
                         /*fillColor=*/{ 245, 166, 35, 255 },   // thin amber line under the bar
                         /*outlineColor=*/{});
    }

    int x = margin;
    int row = 0;
    for(ToolIcon &icon : Toolbar) {
        if(icon.name.empty()) { // separator
            if(canvas && x > margin) {
                int cx = x + sep / 2, cy = top - row * rowh - rowh / 2;
                canvas->DrawRect(cx, cx + 1, cy + 12, cy - 12,
                                 /*fillColor=*/{ 90, 90, 96, 255 },
                                 /*outlineColor=*/{});
            }
            x += sep;
            continue;
        }
        if(x + step > W - margin) {
            row++;
            x = margin;
        }
        int cx = x + step / 2;
        int cy = top - row * rowh - rowh / 2 - 1;

        if(icon.pixmap == nullptr) {
            icon.pixmap = LoadPng("icons/graphics-window/" + icon.name + ".png");
        }

        const int boxhw = 14;
        if(canvas) {
            bool active = (toolbarHovered == icon.command ||
                           (pending.operation == Pending::COMMAND &&
                            pending.command == icon.command));
            if(active) {
                canvas->DrawRect(cx - boxhw, cx + boxhw, cy + boxhw, cy - boxhw,
                                 /*fillColor=*/{ 245, 166, 35, 90 },
                                 /*outlineColor=*/{ 245, 166, 35, 255 });
            }
            canvas->DrawPixmap(icon.pixmap,
                               cx - (int)icon.pixmap->width  / 2,
                               cy - (int)icon.pixmap->height / 2);
        } else {
            if(mx < (cx + boxhw) && mx > (cx - boxhw) &&
               my < (cy + boxhw) && my > (cy - boxhw))
            {
                if(hitCommand) *hitCommand = icon.command;
                if(hitX) *hitX = cx - boxhw;
                if(hitY) *hitY = (int)height - (cy + boxhw);
            }
        }
        x += step;
    }

    return withinToolbar;
}

} // namespace SolveSpace
