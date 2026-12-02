// R Dim plugin v2 for LibreCAD 2.2.1.5 - Prabhat Castings (Dec 2026)
// 2 clicks: 1) click on the arc/circle  2) click where the text goes.
// Draws: line from centre through the arc out to click 2, arrow (or tick) on the arc,
// flat shoulder, "R<value>" flat on top.
// Sizes and number format follow Current Drawing Preferences > Dimensions:
// DIMTXT, DIMASZ, DIMTSZ, DIMGAP, DIMSCALE, DIMLFAC, DIMLUNIT, DIMDEC, DIMZIN, DIMDSEP.
#include <QtMath>
#include <QMessageBox>
#include <vector>
#include <limits>
#include "document_interface.h"
#include "rdim.h"

QString LC_RDim::name() const { return tr("R Dim"); }

PluginCapabilities LC_RDim::getCapabilities() const
{
    PluginCapabilities caps;
    caps.menuEntryPoints << PluginMenuLocation("plugins_menu", tr("R Dim"));
    return caps;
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

        // line from centre to bend
        QPointF ls = c, le = bend;
        doc->addLine(&ls, &le);

        // arrow or tick at the arc, pointing outward to the arc (as LibreCAD radius dim)
        if (tick > 0) {
            QPointF tv(tick * qCos(la + M_PI / 4.0), tick * qSin(la + M_PI / 4.0));
            QPointF t1 = tip - tv, t2 = tip + tv;
            doc->addLine(&t1, &t2);
        } else {
            double side = arrow / qCos(0.165);
            QPointF b1(tip.x() - qCos(la + 0.165) * side, tip.y() - qSin(la + 0.165) * side);
            QPointF b2(tip.x() - qCos(la - 0.165) * side, tip.y() - qSin(la - 0.165) * side);
            std::vector<QPointF> tri { tip, b1, b2 };
            doc->addLines(tri, true);
            const int n = 10;   // fill with lines so it looks solid
            for (int i = 1; i < n; ++i) {
                QPointF q = b1 + (b2 - b1) * (double(i) / n);
                QPointF s = tip;
                doc->addLine(&s, &q);
            }
        }

        // label as per preferences
        QString num;
        double val = r * lfac;
        if (dec == 0) num = QString::number(qRound64(val));
        else num = doc->realToStr(val, lunit, dec);
        if (lunit == 2 || lunit == 0) num = stripZeros(num, zin);
        if (dsep == 44) num.replace(QChar('.'), QChar(','));
        QString txt = "R" + num;

        // flat shoulder toward the side the line is going
        double dir = (bend.x() >= c.x()) ? 1.0 : -1.0;
        double textW = txtH * 0.9 * txt.length();
        double shoulder = textW + 2.0 * gap;
        QPointF ss = bend;
        QPointF se(bend.x() + dir * shoulder, bend.y());
        doc->addLine(&ss, &se);

        QPointF tp(bend.x() + dir * shoulder / 2.0, bend.y() + gap);
        doc->addText(txt, "standard", &tp, txtH, 0.0, DPI::HAlignCenter, DPI::VAlignBottom);
        doc->updateView();
    }
}
