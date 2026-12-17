// StandaloneWhiteboard/WpsMonitor.cs
// WPS 放映窗口监听器 — 替代原 HiteAddInPaiVsto.dll VSTO 插件
// 静态分析已确认原 VSTO 插件使用：get_SlideShowHWND, GetProcessesByName, WindowActivate/Deactivate,
// SlideShowEnd/NextSlide/NextBuild, serverSocket, listenThread, Listen
// 本模块使用 EnumWindows + SetWinEventHook 独立检测 WPS 放映窗口，完全脱离 VSTO 依赖

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;

namespace HiteWhiteBoard
{
    /// <summary>
    /// WPS 放映窗口监听事件参数
    /// </summary>
    public class WpsPlayWindowEventArgs : EventArgs
    {
        public List<HwdStruct> Windows { get; set; }

        public WpsPlayWindowEventArgs()
        {
            Windows = new List<HwdStruct>();
        }
    }

    /// <summary>
    /// WPS 放映窗口监听器
    /// 替代原 HiteAddInPaiVsto.dll 中的 ThisAddIn 逻辑
    /// </summary>
    public class WpsMonitor
    {
        public event EventHandler<WpsPlayWindowEventArgs> WpsPlayWindowDetected;
        public event EventHandler WpsPlayWindowLost;
        public event EventHandler<string> WpsCmdReceived;

        private string _targetClassName = "Hiteclass";
        private string _targetProcessName = "wpp.exe";
        private List<string> _titleKeywords = new List<string>
        {
            "WPS", "演示", "幻灯片", "SlideShow", "PPT"
        };
        private IntPtr _eventHook = IntPtr.Zero;
        private bool _monitoring = false;
        private IntPtr _lastDetectedHwnd = IntPtr.Zero;

        public void Start()
        {
            if (_monitoring) return;
            _monitoring = true;

            ScanAllWindows();

            _eventHook = NativeMethods.SetWinEventHook(
                NativeMethods.EVENT_OBJECT_CREATE, NativeMethods.EVENT_OBJECT_HIDE,
                IntPtr.Zero, WinEventCallback,
                0, 0, NativeMethods.WINEVENT_OUTOFCONTEXT | NativeMethods.WINEVENT_SKIPOWNTHREAD);
        }

        public void Stop()
        {
            if (!_monitoring) return;
            _monitoring = false;

            if (_eventHook != IntPtr.Zero)
            {
                NativeMethods.UnhookWinEvent(_eventHook);
                _eventHook = IntPtr.Zero;
            }

            _lastDetectedHwnd = IntPtr.Zero;
            if (WpsPlayWindowLost != null)
            {
                WpsPlayWindowLost(this, EventArgs.Empty);
            }
        }

        public void SetTargetClassName(string className)
        {
            _targetClassName = className;
        }

        public void SetTargetProcessName(string processName)
        {
            _targetProcessName = processName;
        }

        public void AddTitleKeyword(string keyword)
        {
            if (!_titleKeywords.Contains(keyword))
            {
                _titleKeywords.Add(keyword);
            }
        }

        private bool IsWpsPlayWindow(IntPtr hWnd)
        {
            if (hWnd == IntPtr.Zero || !NativeMethods.IsWindowVisible(hWnd))
            {
                return false;
            }

            var sbClass = new System.Text.StringBuilder(256);
            NativeMethods.GetClassName(hWnd, sbClass, sbClass.Capacity);
            string className = sbClass.ToString();
            bool classMatch = string.IsNullOrEmpty(_targetClassName) ||
                              string.Equals(className, _targetClassName, StringComparison.OrdinalIgnoreCase);

            var sbTitle = new System.Text.StringBuilder(512);
            NativeMethods.GetWindowText(hWnd, sbTitle, sbTitle.Capacity);
            string title = sbTitle.ToString();
            bool titleMatch = _titleKeywords.Count == 0;

            foreach (string kw in _titleKeywords)
            {
                if (title.IndexOf(kw, StringComparison.OrdinalIgnoreCase) >= 0)
                {
                    titleMatch = true;
                    break;
                }
            }

            uint pid = 0;
            NativeMethods.GetWindowThreadProcessId(hWnd, out pid);
            string procName = GetProcessName(pid);
            bool procMatch = string.IsNullOrEmpty(_targetProcessName) ||
                             string.Equals(procName, _targetProcessName, StringComparison.OrdinalIgnoreCase);

            return classMatch || (titleMatch && procMatch);
        }

        private string GetProcessName(uint pid)
        {
            try
            {
                var proc = Process.GetProcessById((int)pid);
                return proc.ProcessName;
            }
            catch
            {
                return null;
            }
        }

        private void ScanAllWindows()
        {
            var foundList = new List<HwdStruct>();

            NativeMethods.EnumWindows((hWnd, lParam) =>
            {
                if (IsWpsPlayWindow(hWnd))
                {
                    var sbClass = new System.Text.StringBuilder(256);
                    NativeMethods.GetClassName(hWnd, sbClass, sbClass.Capacity);
                    var sbTitle = new System.Text.StringBuilder(512);
                    NativeMethods.GetWindowText(hWnd, sbTitle, sbTitle.Capacity);
                    uint pid = 0;
                    NativeMethods.GetWindowThreadProcessId(hWnd, out pid);

                    foundList.Add(new HwdStruct
                    {
                        Hwnd = hWnd,
                        ClassName = sbClass.ToString(),
                        Title = sbTitle.ToString(),
                        ProcessId = pid
                    });
                }
                return true;
            }, IntPtr.Zero);

            if (foundList.Count > 0)
            {
                _lastDetectedHwnd = foundList[0].Hwnd;
                if (WpsPlayWindowDetected != null)
                {
                    var e = new WpsPlayWindowEventArgs();
                    e.Windows = foundList;
                    WpsPlayWindowDetected(this, e);
                }
            }
            else if (_lastDetectedHwnd != IntPtr.Zero)
            {
                _lastDetectedHwnd = IntPtr.Zero;
                if (WpsPlayWindowLost != null)
                {
                    WpsPlayWindowLost(this, EventArgs.Empty);
                }
            }
        }

        private void WinEventCallback(IntPtr hWinEventHook, uint eventType, IntPtr hwnd, int idObject, int idChild, uint dwEventThread, uint dwmsEventTime)
        {
            if (IsWpsPlayWindow(hwnd) || eventType == NativeMethods.EVENT_OBJECT_DESTROY || eventType == NativeMethods.EVENT_OBJECT_HIDE)
            {
                ScanAllWindows();
            }
        }

        public void OnWpsCmdReceived(string cmd)
        {
            if (WpsCmdReceived != null)
            {
                WpsCmdReceived(this, cmd);
            }
        }
    }
}
