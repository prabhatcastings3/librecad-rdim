// R Dim plugin for LibreCAD 2.2.1 - Prabhat Castings (Dec 2026)
// Pick arc/circle, click arrow point on arc, click bend point.
// Draws: filled arrow on arc, slanted leader, flat shoulder, "R<value>" flat on top.
#include <QtMath>
#include <QMessageBox>
#include <vector>
#include "document_interface.h"
#include "rdim.h"

QString LC_RDim::name() const { return tr("R Dim"); }

PluginCapabilities LC_RDim::getCapabilities() const
{
    PluginCapabilities caps;
    caps.menuEntryPoints << PluginMenuLocation("plugins_menu", tr("R Dim"));
    return caps;
}

static QString fmtNum(double v, int dec)
{
    QString s = QString::number(v, 'f', dec);
    if (s.contains('.')) {
        while (s.endsWith('0')) s.chop(1);
        if (s.endsWith('.')) s.chop(1);
    }
    return s;
}

void LC_RDim::execComm(Document_Interface *doc, QWidget *parent, QString cmd)
{
    Q_UNUSED(cmd);
    if (!doc) return;

    // settings from the drawing (fall back to sensible values)
    double txtH = 2.5, arrow = 2.5, gap = 0.625, scale = 1.0;
    int dec = 3;
    doc->getVariableDouble("$DIMTXT", &txtH);
    doc->getVariableDouble("$DIMASZ", &arrow);
    doc->getVariableDouble("$DIMGAP", &gap);
    doc->getVariableInt("$DIMDEC", &dec);
    if (doc->getVariableDouble("$DIMSCALE", &scale) && scale > 0) {
        txtH *= scale; arrow *= scale; gap *= scale;
    }
    gap = qAbs(gap);
    if (dec < 0 || dec > 8) dec = 3;

    while (true) {
        Plug_Entity *ent = doc->getEnt(tr("R Dim: select arc or circle (Esc to finish)"));
        if (!ent) return;
        QHash<int, QVariant> d;
        ent->getData(&d);
        int t = d.value(DPI::ETYPE).toInt();
        delete ent;
        if (t != DPI::ARC && t != DPI::CIRCLE) {
            QMessageBox::information(parent, tr("R Dim"), tr("Please pick an arc or a circle."));
            continue;
        }
        QPointF c(d.value(DPI::STARTX).toDouble(), d.value(DPI::STARTY).toDouble());
        double r = d.value(DPI::RADIUS).toDouble();

        QPointF pick;
        if (!doc->getPoint(&pick, tr("R Dim: click arrow point on the arc"), &c)) return;
        double a = qAtan2(pick.y() - c.y(), pick.x() - c.x());
        QPointF tip(c.x() + r * qCos(a), c.y() + r * qSin(a));

        QPointF bend;
        if (!doc->getPoint(&bend, tr("R Dim: click bend point (text side)"), &tip)) return;

        // arrow: tip on the arc, pointing from bend to tip
        double la = qAtan2(tip.y() - bend.y(), tip.x() - bend.x());
        double half = arrow / 6.0;   // arrow width ratio about 1:3
        QPointF base(tip.x() - arrow * qCos(la), tip.y() - arrow * qSin(la));
        QPointF nrm(-qSin(la) * half, qCos(la) * half);
        QPointF b1 = base + nrm, b2 = base - nrm;
        std::vector<QPointF> tri { tip, b1, b2 };
        doc->addLines(tri, true);
        // fill the arrow with lines so it looks solid
        const int n = 12;
        for (int i = 1; i < n; ++i) {
            QPointF q = b1 + (b2 - b1) * (double(i) / n);
            QPointF s = tip;
            doc->addLine(&s, &q);
        }

        // leader from arrow base to bend
        QPointF ls = base;
        doc->addLine(&ls, &bend);

        // text and shoulder
        QString txt = "R" + fmtNum(r, dec);
        double dir = (bend.x() >= tip.x()) ? 1.0 : -1.0;
        double textW = txtH * 0.9 * txt.length();   // estimate of text width
        double shoulderLen = textW + 2.0 * gap;
        QPointF se(bend.x() + dir * shoulderLen, bend.y());
        QPointF ss = bend;
        doc->addLine(&ss, &se);

        QPointF tp(bend.x() + dir * shoulderLen / 2.0, bend.y() + gap);
        doc->addText(txt, "standard", &tp, txtH, 0.0, DPI::HAlignCenter, DPI::VAlignBottom);
    }
}
