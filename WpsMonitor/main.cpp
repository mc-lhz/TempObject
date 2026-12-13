#include <QCoreApplication>
#include <QDebug>
#include "WpsMonitor.h"

int main(int argc, char *argv[])
{
    QCoreApplication a(argc, argv);

    WpsMonitor monitor;

    // 可选：从命令行参数或配置文件读取匹配规则
    // 例如：--classname "Hiteclass" --processname "wpp.exe" --title "WPS"
    QString className = "Hiteclass";
    QString processName = "wpp.exe";
    QStringList titleKeywords;
    titleKeywords << "WPS" << "演示" << "幻灯片" << "SlideShow" << "PPT";

    monitor.setTargetClassName(className);
    monitor.setTargetProcessName(processName);
    for (const QString &kw : titleKeywords) {
        monitor.addTitleKeyword(kw);
    }

    // 连接信号
    QObject::connect(&monitor, &WpsMonitor::wpsPlayWindowDetected,
                     [](HWND hWnd, const QString &className, const QString &title, DWORD pid) {
        qDebug() << ">>> WPS 放映窗口检测到:"
                 << "HWND=" << QString("0x%1").arg((quintptr)hWnd, 0, 16)
                 << "类名=" << className
                 << "标题=" << title
                 << "PID=" << pid;
    });

    QObject::connect(&monitor, &WpsMonitor::wpsPlayWindowLost,
                     []() {
        qDebug() << ">>> WPS 放映窗口丢失";
    });

    QObject::connect(&monitor, &WpsMonitor::wpsCmdReceived,
                     [](const QString &cmd) {
        qDebug() << ">>> 收到 WPS 命令:" << cmd;
    });

    monitor.startMonitoring();

    qDebug() << "WpsMonitor 已启动，正在监听 WPS 放映窗口...";

    return a.exec();
}
