// D Dim + Add Dia plugin (based on R Dim) v2 for LibreCAD 2.2.1.5 - Prabhat Castings (Dec 2026)
// 2 clicks: 1) click on the arc/circle  2) click where the text goes.
// Draws (as one block insert): line from centre through the arc out to click 2,
// arrow outside the arc pointing in (or tick),
// flat shoulder, "R<value>" flat on top.
// Sizes and number format follow Current Drawing Preferences > Dimensions:
// DIMTXT, DIMASZ, DIMTSZ, DIMGAP, DIMSCALE, DIMLFAC, DIMLUNIT, DIMDEC, DIMZIN, DIMDSEP.
#include <QtMath>
#include <QMessageBox>
#include <QApplication>
#include <QMainWindow>
#include <QToolBar>
#include <QToolButton>
#include <QMenu>
#include <QAction>
#include <QDockWidget>
#include <QGridLayout>
#include <QPainter>
#include <QPixmap>
#include <QIcon>
#include <QTimer>
#include <QDir>
#include <QFile>
#include <QTextStream>
#include <vector>
#include <limits>
#include "document_interface.h"
#include "ddim.h"
#include "rs_dimension.h"

QString LC_DDim::name() const { return tr("D Dim"); }

PluginCapabilities LC_DDim::getCapabilities() const
{
    PluginCapabilities caps;
    caps.menuEntryPoints << PluginMenuLocation("plugins_menu", tr("D Dim"));
    caps.menuEntryPoints << PluginMenuLocation("plugins_menu", tr("Add Dia Symbol"));
    if (!uiQueued) {
        uiQueued = true;
        LC_DDim *self = const_cast<LC_DDim *>(this);
        QTimer::singleShot(300, self, [self]() { self->setupUi(0); });
    }
    return caps;
}

// icon: arc with arrow, leader, shoulder and "R"
static QIcon makeIcon(bool addSym)
{
    QPixmap pm(64, 64);
    pm.fill(Qt::transparent);
    QPainter p(&pm);
    p.setRenderHint(QPainter::Antialiasing);
    QColor col = qApp->palette().color(QPalette::WindowText);
    QPen pen(col, 3);
    p.setPen(pen);
    if (addSym) {
        QFont f = p.font(); f.setBold(true); f.setPixelSize(40); p.setFont(f);
        p.drawText(QRectF(0, 4, 46, 56), Qt::AlignCenter, QString(QChar(0x2205)));
        f.setPixelSize(30); p.setFont(f);
        p.drawText(QRectF(36, 0, 28, 30), Qt::AlignCenter, "+");
    } else {
        p.drawEllipse(QRectF(2, 22, 40, 40));                 // circle, centre (22,42) r=20
        QPointF tip(36.1, 27.9);                              // point on circle at 45 deg
        p.drawLine(QPointF(22, 42), QPointF(48, 14));
        p.drawLine(QPointF(48, 14), QPointF(63, 14));
        p.setBrush(col);
        QPolygonF arr; arr << tip << QPointF(46.4, 23.6) << QPointF(40.4, 17.6);
        p.drawPolygon(arr);
        QFont f = p.font(); f.setBold(true); f.setPixelSize(20); p.setFont(f);
        p.drawText(QRectF(38, -4, 26, 20), Qt::AlignCenter, QString(QChar(0x2205)));
    }
    return QIcon(pm);
}

// put R Dim in Dimension toolbar, Tools > Dimension menu and the Dimension tray, with shortcut
void LC_DDim::setupUi(int tries)
{
    QList<QAction *> acts;
    for (QAction *a : findChildren<QAction *>())
        if (a->text() == tr("D Dim") || a->text() == tr("Add Dia Symbol")) acts << a;
    QMainWindow *mw = nullptr;
    for (QWidget *w : QApplication::topLevelWidgets())
        if ((mw = qobject_cast<QMainWindow *>(w))) break;
    if (acts.size() < 2 || !mw) {
        if (tries < 20) QTimer::singleShot(500, this, [this, tries]() { setupUi(tries + 1); });
        return;
    }
    for (QAction *act : acts) {
    bool addSym = act->text() == tr("Add Dia Symbol");
    act->setIcon(makeIcon(addSym));
    act->setShortcut(QKeySequence(addSym ? "Ctrl+Shift+O" : "Ctrl+Shift+D"));
    act->setToolTip(addSym ? tr("Add Dia symbol to selected dimensions (Ctrl+Shift+O)") : tr("D Dim (Ctrl+Shift+D)"));
    mw->addAction(act);
    if (QToolBar *tb = mw->findChild<QToolBar *>("dimension_toolbar"))
        tb->addAction(act);
    if (QMenu *m = mw->findChild<QMenu *>("dimension_menu"))
        m->addAction(act);
    if (QDockWidget *dock = mw->findChild<QDockWidget *>("dock_dimension")) {
        if (QGridLayout *grid = dock->findChild<QGridLayout *>()) {
            int cols = 1, iconSize = 24;
            for (int i = 0; i < grid->count(); ++i) {
                int r, c, rs, cs;
                grid->getItemPosition(i, &r, &c, &rs, &cs);
                cols = qMax(cols, c + 1);
                if (QToolButton *b = qobject_cast<QToolButton *>(grid->itemAt(i)->widget()))
                    iconSize = b->iconSize().width();
            }
            int n = grid->count();
            QToolButton *btn = new QToolButton(dock);
            btn->setDefaultAction(act);
            btn->setIconSize(QSize(iconSize, iconSize));
            grid->addWidget(btn, n / cols, n % cols);
        }
    }
    }
}

// plugin API returns false (and 0) when a variable is missing or zero
static double varD(Document_Interface *doc, const char *key, double def)
{
    double v = 0.0;
    if (doc->getVariableDouble(key, &v)) return v;
    return def;
}
static int varI(Document_Interface *doc, const char *key, int def)
{
    int v = 0;
    if (doc->getVariableInt(key, &v)) return v;
    return def;
}

// same rule LibreCAD uses for DIMZIN (8 = strip trailing zeros, 4 = strip leading)
static QString stripZeros(QString s, int zin)
{
    if (zin == 1 || s.size() <= 1) return s;
    if ((zin & 8) && (s.contains('.') || s.contains(','))) {
        int i = s.size() - 1;
        while (i > 0 && s[i] == QChar('0')) i--;
        if ((s[i] == QChar('.') || s[i] == QChar(',')) && i > 0) i--;
        s.remove(i + 1, s.size() - i);
    }
    if (zin & 4) {
        int i = 0;
        while (i < s.size() - 1 && s[i] == QChar('0')) i++;
        s.remove(0, i);
    }
    return s;
}

static double normAng(double a)
{
    while (a < 0) a += 2.0 * M_PI;
    while (a >= 2.0 * M_PI) a -= 2.0 * M_PI;
    return a;
}

// is angle a on the arc going ccw from a1 to a2
static bool onArc(double a, double a1, double a2)
{
    a = normAng(a); a1 = normAng(a1); a2 = normAng(a2);
    if (a1 <= a2) return a >= a1 - 1e-9 && a <= a2 + 1e-9;
    return a >= a1 - 1e-9 || a <= a2 + 1e-9;
}

// ---- Add Dia symbol to selected dimensions (keeps text position) ----
// Plugin interface cannot edit dimension text, so this uses LibreCAD 2.2.1.5 internals.
struct DimAccess : public RS_Dimension {
    static RS_DimensionData &d(RS_Dimension *x) { return x->*(&DimAccess::data); }
};

static RS_Entity *rsEntity(Plug_Entity *pe)
{
    // Plugin_Entity layout: vptr, RS_Entity* entity, ...
    return *reinterpret_cast<RS_Entity **>(reinterpret_cast<char *>(pe) + sizeof(void *));
}

static bool isDim(RS_Entity *e)
{
    switch (e->rtti()) {
    case RS2::EntityDimAligned: case RS2::EntityDimLinear: case RS2::EntityDimRadial:
    case RS2::EntityDimDiametric: case RS2::EntityDimAngular:
        return true;
    default:
        return false;
    }
}

static void addDiaSymbol(Document_Interface *doc, QWidget *parent)
{
    QList<Plug_Entity *> all;
    doc->getAllEntities(&all, true);
    QList<RS_Dimension *> dims;
    for (Plug_Entity *pe : all) {
        RS_Entity *e = rsEntity(pe);
        if (e && isDim(e) && e->isSelected()) dims << static_cast<RS_Dimension *>(e);
    }
    if (dims.isEmpty()) {
        qDeleteAll(all);
        all.clear();
        QList<Plug_Entity *> sel;
        if (!doc->getSelect(&sel, QObject::tr("Add Dia: select dimensions, then press Enter"))) return;
        for (Plug_Entity *pe : sel) {
            RS_Entity *e = rsEntity(pe);
            if (e && isDim(e)) dims << static_cast<RS_Dimension *>(e);
        }
        qDeleteAll(sel);
    }
    const QChar dia(0x2205);   // same symbol LibreCAD's own label editor uses
    int changed = 0;
    for (RS_Dimension *dim : dims) {
        RS_DimensionData &dd = DimAccess::d(dim);
        QString t = dd.text;
        if (t.contains(dia) || t.contains(QChar(0x2300)) || t.contains(QChar(0x00D8)) ||
            t.contains("%%c", Qt::CaseInsensitive))
            continue;   // already has it
        if (t.isEmpty()) t = "<>";
        else if (!t.contains("<>") && t != " ") { /* custom text: put symbol in front */ }
        dd.text = QString(dia) + t;
        dim->updateDim(false);   // false = keep the text where it is
        ++changed;
    }
    qDeleteAll(all);
    doc->updateView();
    if (changed == 0)
        QMessageBox::information(parent, QObject::tr("Add Dia"), QObject::tr("No dimension changed."));
}

void LC_DDim::execComm(Document_Interface *doc, QWidget *parent, QString cmd)
{
    if (!doc) return;
    if (cmd == tr("Add Dia Symbol")) { addDiaSymbol(doc, parent); return; }

    // ---- settings from Drawing Preferences > Dimensions ----
    double scale = varD(doc, "$DIMSCALE", 1.0);
    if (scale <= 0) scale = 1.0;
    double txtH  = varD(doc, "$DIMTXT", 2.5) * scale;
    double arrow = varD(doc, "$DIMASZ", 2.5) * scale;
    double tick  = varD(doc, "$DIMTSZ", 0.0) * scale;
    double gap   = qAbs(varD(doc, "$DIMGAP", 0.625)) * scale;
    double lfac  = varD(doc, "$DIMLFAC", 1.0);
    if (lfac == 0) lfac = 1.0;
    int lunit = varI(doc, "$DIMLUNIT", 2);
    int dec   = varI(doc, "$DIMDEC", 4);
    int zin   = varI(doc, "$DIMZIN", 1);
    int dsep  = varI(doc, "$DIMDSEP", 0);
    if (dec < 0 || dec > 8) dec = 4;

    while (true) {
        // ---- click 1: on the arc ----
        QPointF p1;
        if (!doc->getPoint(&p1, tr("D Dim: click on the arc or circle (Esc to finish)"))) return;

        QList<Plug_Entity *> all;
        doc->getAllEntities(&all, true);
        bool found = false;
        double best = std::numeric_limits<double>::max();
        QPointF c; double r = 0.0;
        for (Plug_Entity *e : all) {
            QHash<int, QVariant> d;
            e->getData(&d);
            int t = d.value(DPI::ETYPE).toInt();
            if (t == DPI::ARC || t == DPI::CIRCLE) {
                QPointF cc(d.value(DPI::STARTX).toDouble(), d.value(DPI::STARTY).toDouble());
                double rr = d.value(DPI::RADIUS).toDouble();
                double a = qAtan2(p1.y() - cc.y(), p1.x() - cc.x());
                if (t == DPI::ARC &&
                    !onArc(a, d.value(DPI::STARTANGLE).toDouble(), d.value(DPI::ENDANGLE).toDouble()))
                    continue;
                double dist = qAbs(qSqrt(qPow(p1.x() - cc.x(), 2) + qPow(p1.y() - cc.y(), 2)) - rr);
                if (dist < best) { best = dist; c = cc; r = rr; found = true; }
            }
        }
        qDeleteAll(all);
        if (!found || r <= 0) {
            QMessageBox::information(parent, tr("D Dim"), tr("No arc or circle found there. Click on an arc."));
            continue;
        }

        // arrow point on the arc
        double a = qAtan2(p1.y() - c.y(), p1.x() - c.x());
        QPointF tip(c.x() + r * qCos(a), c.y() + r * qSin(a));

        // ---- click 2: text position (bend point) ----
        QPointF bend;
        if (!doc->getPoint(&bend, tr("D Dim: click where the text goes"), &tip)) return;

        // the line runs along the radius direction, through the centre and the clicked text side
        double la = qAtan2(bend.y() - c.y(), bend.x() - c.x());
        tip = QPointF(c.x() + r * qCos(la), c.y() + r * qSin(la));

        // ---- build everything as one block (single entity) ----
        QString dxf;
        auto f = [](double v) { return QString::number(v, 'f', 8); };
        auto line = [&](QPointF a, QPointF b) {
            dxf += "0\nLINE\n8\n0\n62\n256\n10\n" + f(a.x()) + "\n20\n" + f(a.y()) + "\n30\n0\n11\n"
                 + f(b.x()) + "\n21\n" + f(b.y()) + "\n31\n0\n";
        };

        // diameter line: from the far side of the circle, through the centre, out to the bend
        QPointF farPt(c.x() - r * qCos(la), c.y() - r * qSin(la));
        line(farPt, bend);

        // arrows inside the circle at both ends, tips on the circle pointing out (or ticks)
        auto arrowAt = [&](QPointF t, double baseDir) {
            if (tick > 0) {
                QPointF tv(tick * qCos(la + M_PI / 4.0), tick * qSin(la + M_PI / 4.0));
                line(t - tv, t + tv);
                return;
            }
            double side = arrow / qCos(0.165);
            QPointF b1(t.x() + qCos(baseDir + 0.165) * side, t.y() + qSin(baseDir + 0.165) * side);
            QPointF b2(t.x() + qCos(baseDir - 0.165) * side, t.y() + qSin(baseDir - 0.165) * side);
            dxf += "0\nSOLID\n8\n0\n62\n256\n10\n" + f(t.x()) + "\n20\n" + f(t.y()) + "\n30\n0\n"
                   "11\n" + f(b1.x()) + "\n21\n" + f(b1.y()) + "\n31\n0\n"
                   "12\n" + f(b2.x()) + "\n22\n" + f(b2.y()) + "\n32\n0\n"
                   "13\n" + f(b2.x()) + "\n23\n" + f(b2.y()) + "\n33\n0\n";
        };
        arrowAt(tip, la + M_PI);   // near side, base towards centre
        arrowAt(farPt, la);          // far side, base towards centre

        // label as per preferences
        QString num;
        double val = 2.0 * r * lfac;
        if (dec == 0) num = QString::number(qRound64(val));
        else num = doc->realToStr(val, lunit, dec);
        if (lunit == 2 || lunit == 0) num = stripZeros(num, zin);
        if (dsep == 44) num.replace(QChar('.'), QChar(','));
        QString txt = "\\U+2205" + num;          // dia symbol, decoded by the DXF reader

        // flat shoulder, text always on top of it
        double dir = (bend.x() >= tip.x()) ? 1.0 : -1.0;
        double textW = txtH * 0.9 * (num.length() + 1);
        double shoulder = textW + 2.0 * gap;
        QPointF se(bend.x() + dir * shoulder, bend.y());
        line(bend, se);

        QPointF tp(bend.x() + dir * shoulder / 2.0, bend.y() + gap);
        dxf += "0\nTEXT\n8\n0\n62\n256\n10\n" + f(tp.x()) + "\n20\n" + f(tp.y()) + "\n30\n0\n40\n" + f(txtH)
             + "\n1\n" + txt + "\n7\nstandard\n72\n1\n73\n1\n11\n" + f(tp.x()) + "\n21\n" + f(tp.y()) + "\n31\n0\n";

        QString path = QDir::tempPath() + "/DDIM.dxf";
        QFile file(path);
        if (!file.open(QIODevice::WriteOnly | QIODevice::Truncate | QIODevice::Text)) {
            QMessageBox::warning(parent, tr("D Dim"), tr("Cannot write temp file."));
            return;
        }
        QTextStream ts(&file);
        ts << "0\nSECTION\n2\nHEADER\n9\n$ACADVER\n1\nAC1009\n0\nENDSEC\n"
              "0\nSECTION\n2\nENTITIES\n" << dxf << "0\nENDSEC\n0\nEOF\n";
        file.close();

        QString blk = doc->addBlockfromFromdisk(path);
        QFile::remove(path);
        if (blk.isEmpty()) {
            QMessageBox::warning(parent, tr("D Dim"), tr("Could not create the dimension block."));
            return;
        }
        doc->addInsert(blk, QPointF(0, 0), QPointF(1, 1), 0.0);
        doc->updateView();
    }
}
