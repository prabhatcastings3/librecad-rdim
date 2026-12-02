#ifndef DDIM_H
#define DDIM_H
#include "qc_plugininterface.h"

class LC_DDim : public QObject, QC_PluginInterface
{
    Q_OBJECT
    Q_INTERFACES(QC_PluginInterface)
    Q_PLUGIN_METADATA(IID LC_DocumentInterface_iid FILE "ddim.json")
public:
    PluginCapabilities getCapabilities() const Q_DECL_OVERRIDE;
    QString name() const Q_DECL_OVERRIDE;
    void execComm(Document_Interface *doc, QWidget *parent, QString cmd) Q_DECL_OVERRIDE;
private:
    void setupUi(int tries);
    mutable bool uiQueued = false;
};
#endif
