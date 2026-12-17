// StandaloneWhiteboard/WhiteboardApp.cs
// 独立白板笔程序主入口 — 替代原 HiteAddIn.exe
// 整合所有模块：WpsMonitor (替代 VSTO) + OverlayManager (替代 HHDocPlayer) +
// StrokeEngine (替代 Strokes.dll) + ToolbarManager (替代 ControlCenter.dll)
// 完全脱离 WPS 安装和 VSTO 插件，独立运行即启动

using System;
using System.Windows.Forms;

namespace HiteWhiteBoard
{
    static class WhiteboardApp
    {
        private static WhiteboardForm _mainForm;
        private static StrokeEngine _strokeEngine;
        private static OverlayManager _overlayManager;
        private static ToolbarManager _toolbarManager;
        private static WpsMonitor _wpsMonitor;

        [STAThread]
        static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            _strokeEngine = new StrokeEngine();
            _overlayManager = new OverlayManager();
            _toolbarManager = new ToolbarManager(_overlayManager.Toolbar, _strokeEngine);
            _wpsMonitor = new WpsMonitor();

            _mainForm = new WhiteboardForm(_strokeEngine, _overlayManager, _toolbarManager);

            _wpsMonitor.WpsPlayWindowDetected += delegate(object sender, WpsPlayWindowEventArgs args)
            {
                foreach (HwdStruct hwd in args.Windows)
                {
                    Console.WriteLine("[WhiteboardApp] WPS 放映窗口检测到: HWND=0x" + hwd.Hwnd.ToInt64().ToString("X8") + " 类=" + hwd.ClassName + " 标题=" + hwd.Title + " PID=" + hwd.ProcessId);
                    _mainForm.SetOverlayMode(true, hwd.Hwnd);
                }
            };

            _wpsMonitor.WpsPlayWindowLost += delegate(object sender, EventArgs args)
            {
                Console.WriteLine("[WhiteboardApp] WPS 放映窗口丢失，脱离覆盖模式");
                _mainForm.SetOverlayMode(false, IntPtr.Zero);
            };

            _wpsMonitor.WpsCmdReceived += delegate(object sender, string cmd)
            {
                Console.WriteLine("[WhiteboardApp] 收到 WPS 命令: " + cmd);
                HandleWpsCmd(cmd);
            };

            _wpsMonitor.Start();

            Application.Run(_mainForm);
        }

        private static void HandleWpsCmd(string cmd)
        {
            if (string.IsNullOrEmpty(cmd)) return;

            string lower = cmd.ToLowerInvariant();

            if (lower.Contains("开始") || lower.Contains("start") || lower.Contains("play"))
            {
                Console.WriteLine("[WhiteboardApp] WPS 放映开始");
            }
            else if (lower.Contains("结束") || lower.Contains("end") || lower.Contains("stop"))
            {
                Console.WriteLine("[WhiteboardApp] WPS 放映结束");
                if (_mainForm != null)
                {
                    _mainForm.SetOverlayMode(false, IntPtr.Zero);
                }
            }
            else if (lower.Contains("暂停") || lower.Contains("pause"))
            {
                Console.WriteLine("[WhiteboardApp] WPS 放映暂停");
            }
            else
            {
                Console.WriteLine("[WhiteboardApp] 未知 WPS 命令: " + cmd);
            }
        }

        public static void Shutdown()
        {
            if (_wpsMonitor != null)
            {
                _wpsMonitor.Stop();
            }
            if (_overlayManager != null)
            {
                _overlayManager.Dispose();
            }
            Application.Exit();
        }
    }
}
