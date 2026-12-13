#pragma once

#include <QObject>
#include <QLocalSocket>
#include <QString>
#include <windows.h>

class WpsMonitor : public QObject {
    Q_OBJECT
public:
    explicit WpsMonitor(QObject *parent = nullptr);
    ~WpsMonitor();

    void startMonitoring();
    void stopMonitoring();

    // 窗口匹配配置（可外部注入，适应 WPS 版本变更）
    void setTargetClassName(const QString &className);
    void setTargetProcessName(const QString &processName);
    void addTitleKeyword(const QString &keyword);

signals:
    // WPS 放映窗口被检测到
    void wpsPlayWindowDetected(HWND hWnd, const QString &className, const QString &title, DWORD pid);
    // WPS 放映窗口消失
    void wpsPlayWindowLost();
    // 收到来自 WPS 端的命令
    void wpsCmdReceived(const QString &cmd);

public slots:
    // 由主程序调用，通知放映结束
    void onSlideShowEnd();

private:
    HWND m_targetHwnd;
    QString m_targetClassName;
    QString m_targetProcessName;
    QStringList m_titleKeywords;
    QLocalSocket *m_ipcSocket;
    HWINEVENTHOOK m_eventHook;
    bool m_monitoring;

    bool isWpsPlayWindow(HWND hWnd);
    void notifyMainWindow(HWND hWnd);
    void scanAllWindows();

    // Win32 事件回调（静态）
    static void CALLBACK WinEventProc(HWINEVENTHOOK hWinEventHook, DWORD event,
                                      HWND hwnd, LONG idObject, LONG idChild,
                                      DWORD idEventThread, DWORD dwmsEventTime);
};
