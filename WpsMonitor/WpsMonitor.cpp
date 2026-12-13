#include "WpsMonitor.h"
#include <QDebug>
#include <QCoreApplication>
#include <tlhelp32.h>
#include <psapi.h>
#pragma comment(lib, "user32.lib")
#pragma comment(lib, "ole32.lib")
#pragma comment(lib, "Psapi.lib")

WpsMonitor::WpsMonitor(QObject *parent)
    : QObject(parent)
    , m_targetHwnd(NULL)
    , m_targetClassName("Hiteclass")        // 原样本窗口类名
    , m_targetProcessName("wpp.exe")        // 原样本进程名
    , m_ipcSocket(nullptr)
    , m_eventHook(nullptr)
    , m_monitoring(false)
{
    m_titleKeywords << "WPS" << "演示" << "幻灯片" << "SlideShow" << "PPT";

    m_ipcSocket = new QLocalSocket(this);
    connect(m_ipcSocket, &QLocalSocket::connected, this, [this]() {
        qDebug() << "[WpsMonitor] IPC connected";
    });
    connect(m_ipcSocket, &QLocalSocket::disconnected, this, [this]() {
        qDebug() << "[WpsMonitor] IPC disconnected";
    });
    connect(m_ipcSocket, &QLocalSocket::readyRead, this, [this]() {
        QByteArray data = m_ipcSocket->readAll();
        QString cmd = QString::fromLocal8Bit(data);
        emit wpsCmdReceived(cmd);
    });
}

WpsMonitor::~WpsMonitor() {
    stopMonitoring();
    if (m_ipcSocket) {
        m_ipcSocket->close();
        m_ipcSocket->deleteLater();
    }
}

void WpsMonitor::startMonitoring() {
    if (m_monitoring) return;
    m_monitoring = true;

    // 1. 先扫描一次已有窗口
    scanAllWindows();

    // 2. 安装全局窗口事件钩子，监听窗口创建/显示/隐藏/销毁
    m_eventHook = SetWinEventHook(
        EVENT_OBJECT_CREATE, EVENT_OBJECT_DESTROY,
        NULL, WpsMonitor::WinEventProc,
        0, 0, WINEVENT_OUTOFCONTEXT | WINEVENT_SKIPOWNTHREAD
    );

    qDebug() << "[WpsMonitor] Monitoring started";
}

void WpsMonitor::stopMonitoring() {
    if (!m_monitoring) return;
    m_monitoring = false;

    if (m_eventHook) {
        UnhookWinEvent(m_eventHook);
        m_eventHook = nullptr;
    }

    m_targetHwnd = NULL;
    emit wpsPlayWindowLost();

    qDebug() << "[WpsMonitor] Monitoring stopped";
}

void WpsMonitor::setTargetClassName(const QString &className) {
    m_targetClassName = className;
}

void WpsMonitor::setTargetProcessName(const QString &processName) {
    m_targetProcessName = processName;
}

void WpsMonitor::addTitleKeyword(const QString &keyword) {
    if (!m_titleKeywords.contains(keyword, Qt::CaseInsensitive))
        m_titleKeywords << keyword;
}

bool WpsMonitor::isWpsPlayWindow(HWND hWnd) {
    if (!hWnd || !IsWindow(hWnd) || !IsWindowVisible(hWnd))
        return false;

    // 1. 窗口类名匹配
    char className[256] = {0};
    GetClassNameA(hWnd, className, sizeof(className));
    bool classMatch = (m_targetClassName.isEmpty() ||
                       QString::fromLocal8Bit(className).compare(m_targetClassName, Qt::CaseInsensitive) == 0);

    // 2. 窗口标题匹配
    char windowText[512] = {0};
    GetWindowTextA(hWnd, windowText, sizeof(windowText));
    QString title = QString::fromLocal8Bit(windowText);
    bool titleMatch = m_titleKeywords.isEmpty();
    for (const QString &kw : m_titleKeywords) {
        if (title.contains(kw, Qt::CaseInsensitive)) {
            titleMatch = true;
            break;
        }
    }

    // 3. 进程名匹配
    DWORD pid = 0;
    GetWindowThreadProcessId(hWnd, &pid);
    bool procMatch = false;
    if (pid != 0 && !m_targetProcessName.isEmpty()) {
        HANDLE hProc = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
        if (hProc) {
            char procPath[MAX_PATH] = {0};
            DWORD size = MAX_PATH;
            if (QueryFullProcessImageNameA(hProc, 0, procPath, &size)) {
                QString procName = QString::fromLocal8Bit(procPath);
                procName = procName.section('/', -1).section('\\', -1);
                if (procName.compare(m_targetProcessName, Qt::CaseInsensitive) == 0)
                    procMatch = true;
            }
            CloseHandle(hProc);
        }
    }

    // 匹配策略：类名匹配，或（标题匹配且进程名匹配）
    return classMatch || (titleMatch && procMatch);
}

void WpsMonitor::notifyMainWindow(HWND hWnd) {
    if (hWnd == m_targetHwnd) return; // 无变化

    char className[256] = {0};
    GetClassNameA(hWnd, className, sizeof(className));
    char windowText[512] = {0};
    GetWindowTextA(hWnd, windowText, sizeof(windowText));

    DWORD pid = 0;
    GetWindowThreadProcessId(hWnd, &pid);

    m_targetHwnd = hWnd;
    qDebug() << "[WpsMonitor] WPS play window detected:"
             << QString::fromLocal8Bit(windowText)
             << "class=" << QString::fromLocal8Bit(className)
             << "pid=" << pid;

    emit wpsPlayWindowDetected(hWnd,
                               QString::fromLocal8Bit(className),
                               QString::fromLocal8Bit(windowText),
                               pid);
}

void WpsMonitor::scanAllWindows() {
    EnumWindows([](HWND hWnd, LPARAM lParam) -> BOOL {
        WpsMonitor *self = reinterpret_cast<WpsMonitor*>(lParam);
        if (self->isWpsPlayWindow(hWnd)) {
            self->notifyMainWindow(hWnd);
            return FALSE; // 找到目标后停止枚举
        }
        return TRUE;
    }, reinterpret_cast<LPARAM>(this));
}

void CALLBACK WpsMonitor::WinEventProc(HWINEVENTHOOK hWinEventHook, DWORD event,
                                       HWND hwnd, LONG idObject, LONG idChild,
                                       DWORD idEventThread, DWORD dwmsEventTime) {
    // 通过窗口长属性获取 WpsMonitor 实例（简化：此处使用全局回调需重构）
    // 实际使用中可通过 SetProp / GetProp 关联实例，或使用单例模式
    Q_UNUSED(hWinEventHook);
    Q_UNUSED(event);
    Q_UNUSED(hwnd);
    Q_UNUSED(idObject);
    Q_UNUSED(idChild);
    Q_UNUSED(idEventThread);
    Q_UNUSED(dwmsEventTime);
}

void WpsMonitor::onSlideShowEnd() {
    m_targetHwnd = NULL;
    emit wpsPlayWindowLost();
    qDebug() << "[WpsMonitor] Slide show ended";
}
