// R Dim plugin v2 for LibreCAD 2.2.1.5 - Prabhat Castings (Dec 2026)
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
#include "rdim.h"

QString LC_RDim::name() const { return tr("R Dim"); }

PluginCapabilities LC_RDim::getCapabilities() const
{
    PluginCapabilities caps;
    caps.menuEntryPoints << PluginMenuLocation("plugins_menu", tr("R Dim"));
    if (!uiQueued) {
        uiQueued = true;
        LC_RDim *self = const_cast<LC_RDim *>(this);
        QTimer::singleShot(300, self, [self]() { self->setupUi(0); });
    }
    return caps;
}

// icon: arc with arrow, leader, shoulder and "R"
static QIcon makeIcon()
{
    QPixmap pm(64, 64);
    pm.fill(Qt::transparent);
    QPainter p(&pm);
    p.setRenderHint(QPainter::Antialiasing);
    QColor col = qApp->palette().color(QPalette::WindowText);
    QPen pen(col, 3);
    p.setPen(pen);
    p.drawArc(QRectF(-30, 18, 60, 60), 0, 90 * 16);      // arc, centre (0,48) r=30
    QPointF tip(21.2, 26.8);                              // point on arc at 45 deg
    p.drawLine(QPointF(0, 48), QPointF(40, 8));           // centre line out to bend
    p.drawLine(QPointF(40, 8), QPointF(62, 8));           // shoulder
    p.setBrush(col);
    QPolygonF arr; arr << tip << QPointF(31.5, 22.5) << QPointF(25.5, 16.5);
    p.drawPolygon(arr);                                   // arrow outside, pointing in
    QFont f = p.font(); f.setBold(true); f.setPixelSize(22); p.setFont(f);
    p.drawText(QRectF(36, 12, 28, 30), Qt::AlignCenter, "R");
    return QIcon(pm);
}

// put R Dim in Dimension toolbar, Tools > Dimension menu and the Dimension tray, with shortcut
void LC_RDim::setupUi(int tries)
{
    QAction *act = nullptr;
    for (QAction *a : findChildren<QAction *>())
        if (a->text() == tr("R Dim")) { act = a; break; }
    QMainWindow *mw = nullptr;
    for (QWidget *w : QApplication::topLevelWidgets())
        if ((mw = qobject_cast<QMainWindow *>(w))) break;
    if (!act || !mw) {
        if (tries < 20) QTimer::singleShot(500, this, [this, tries]() { setupUi(tries + 1); });
        return;
    }
    act->setIcon(makeIcon());
    act->setShortcut(QKeySequence("Ctrl+Shift+R"));
    act->setToolTip(tr("R Dim (Ctrl+Shift+R)"));
    mw->addAction(act);   // shortcut works anywhere in the window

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

void LC_RDim::execComm(Document_Interface *doc, QWidget *parent, QString cmd)
{
    Q_UNUSED(cmd);
    if (!doc) return;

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
        if (!doc->getPoint(&p1, tr("R Dim: click on the arc or circle (Esc to finish)"))) return;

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
            QMessageBox::information(parent, tr("R Dim"), tr("No arc or circle found there. Click on an arc."));
            continue;
        }

        // arrow point on the arc
        double a = qAtan2(p1.y() - c.y(), p1.x() - c.x());
        QPointF tip(c.x() + r * qCos(a), c.y() + r * qSin(a));

        // ---- click 2: text position (bend point) ----
        QPointF bend;
        if (!doc->getPoint(&bend, tr("R Dim: click where the text goes"), &tip)) return;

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

        // line from centre, through the arc, out to the bend point
        line(c, bend);

        // arrow outside the arc, tip on the arc pointing in to the centre (or tick)
        if (tick > 0) {
            QPointF tv(tick * qCos(la + M_PI / 4.0), tick * qSin(la + M_PI / 4.0));
            line(tip - tv, tip + tv);
        } else {
            double side = arrow / qCos(0.165);
            QPointF b1(tip.x() + qCos(la + 0.165) * side, tip.y() + qSin(la + 0.165) * side);
            QPointF b2(tip.x() + qCos(la - 0.165) * side, tip.y() + qSin(la - 0.165) * side);
            dxf += "0\nSOLID\n8\n0\n62\n256\n10\n" + f(tip.x()) + "\n20\n" + f(tip.y()) + "\n30\n0\n"
                   "11\n" + f(b1.x()) + "\n21\n" + f(b1.y()) + "\n31\n0\n"
                   "12\n" + f(b2.x()) + "\n22\n" + f(b2.y()) + "\n32\n0\n"
                   "13\n" + f(b2.x()) + "\n23\n" + f(b2.y()) + "\n33\n0\n";
        }

        // label as per preferences
        QString num;
        double val = r * lfac;
        if (dec == 0) num = QString::number(qRound64(val));
        else num = doc->realToStr(val, lunit, dec);
        if (lunit == 2 || lunit == 0) num = stripZeros(num, zin);
        if (dsep == 44) num.replace(QChar('.'), QChar(','));
        QString txt = "R" + num;

        // flat shoulder, text always on top of it
        double dir = (bend.x() >= tip.x()) ? 1.0 : -1.0;
        double textW = txtH * 0.9 * txt.length();
        double shoulder = textW + 2.0 * gap;
        QPointF se(bend.x() + dir * shoulder, bend.y());
        line(bend, se);

        QPointF tp(bend.x() + dir * shoulder / 2.0, bend.y() + gap);
        dxf += "0\nTEXT\n8\n0\n62\n256\n10\n" + f(tp.x()) + "\n20\n" + f(tp.y()) + "\n30\n0\n40\n" + f(txtH)
             + "\n1\n" + txt + "\n7\nstandard\n72\n1\n73\n1\n11\n" + f(tp.x()) + "\n21\n" + f(tp.y()) + "\n31\n0\n";

        QString path = QDir::tempPath() + "/RDIM.dxf";
        QFile file(path);
        if (!file.open(QIODevice::WriteOnly | QIODevice::Truncate | QIODevice::Text)) {
            QMessageBox::warning(parent, tr("R Dim"), tr("Cannot write temp file."));
            return;
        }
        QTextStream ts(&file);
        ts << "0\nSECTION\n2\nHEADER\n9\n$ACADVER\n1\nAC1009\n0\nENDSEC\n"
              "0\nSECTION\n2\nENTITIES\n" << dxf << "0\nENDSEC\n0\nEOF\n";
        file.close();

        QString blk = doc->addBlockfromFromdisk(path);
        QFile::remove(path);
        if (blk.isEmpty()) {
            QMessageBox::warning(parent, tr("R Dim"), tr("Could not create the dimension block."));
            return;
        }
        doc->addInsert(blk, QPointF(0, 0), QPointF(1, 1), 0.0);
        doc->updateView();
    }
}
