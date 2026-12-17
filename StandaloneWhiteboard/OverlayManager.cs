// StandaloneWhiteboard/OverlayManager.cs
// 覆盖窗口管理器 — 替代原 HHDocPlayer.dll
// 静态分析已确认原 HHDocPlayer 使用：setToolBarParent, updateUIGeometry, askPptAndBridge,
// showCanvas, setCanvasGmy, eventFilter, hideToolBar, showToolBar, SetParent, SetWindowPos,
// DwmRegisterThumbnail, DwmUpdateThumbnailProperties

using System;
using System.Drawing;
using System.Windows.Forms;

namespace HiteWhiteBoard
{
    /// <summary>
    /// 覆盖窗口管理器
    /// 负责在检测到 WPS 放映窗口后，创建透明覆盖窗口并贴合到放映窗口上方
    /// 替代原 HHDocPlayer::setToolBarParent / updateUIGeometry / showCanvas 等核心功能
    /// </summary>
    public class OverlayManager
    {
        private Form _overlayForm;
        private ToolStrip _toolbar;
        private Panel _canvasPanel;
        private Timer _geometryTimer;
        private IntPtr _targetHwnd = IntPtr.Zero;
        private bool _isAttached = false;

        public OverlayManager()
        {
            InitializeOverlay();
            InitializeGeometryTimer();
        }

        private void InitializeOverlay()
        {
            _overlayForm = new Form
            {
                FormBorderStyle = FormBorderStyle.None,
                WindowState = FormWindowState.Normal,
                TopMost = true,
                BackColor = Color.Magenta,
                TransparencyKey = Color.Magenta,
                ShowInTaskbar = false,
                StartPosition = FormStartPosition.Manual
            };

            _canvasPanel = new Panel
            {
                Dock = DockStyle.Fill,
                BackColor = Color.Magenta,
            };
            _overlayForm.Controls.Add(_canvasPanel);

            _toolbar = new ToolStrip
            {
                Dock = DockStyle.None,
                Visible = false,
                BackColor = Color.FromArgb(200, 240, 240, 240),
                RenderMode = ToolStripRenderMode.System
            };
            _overlayForm.Controls.Add(_toolbar);
        }

        private void InitializeGeometryTimer()
        {
            _geometryTimer = new Timer { Interval = 100 };
            _geometryTimer.Tick += delegate(object s, EventArgs e)
            {
                if (_isAttached && _targetHwnd != IntPtr.Zero)
                {
                    UpdateGeometry(_targetHwnd);
                }
            };
            _geometryTimer.Start();
        }

        public void AttachToWindow(IntPtr targetHwnd, string className = null)
        {
            if (_isAttached && _targetHwnd == targetHwnd) return;

            Detach();

            _targetHwnd = targetHwnd;

            NativeMethods.SetParent(_toolbar.Handle, targetHwnd);

            RECT rect;
            if (!NativeMethods.GetWindowRect(targetHwnd, out rect)) return;

            _overlayForm.Location = new Point(rect.Left, rect.Top);
            _overlayForm.Size = new Size(rect.Width, rect.Height);
            _overlayForm.Show();
            _overlayForm.BringToFront();

            _toolbar.Visible = true;
            _isAttached = true;

            ShowCanvas(true);
        }

        public void Detach()
        {
            if (!_isAttached) return;

            _toolbar.Visible = false;
            NativeMethods.SetParent(_toolbar.Handle, IntPtr.Zero);
            _overlayForm.Hide();
            _targetHwnd = IntPtr.Zero;
            _isAttached = false;

            ShowCanvas(false);
        }

        public void UpdateGeometry(IntPtr targetHwnd)
        {
            if (!_isAttached || targetHwnd == IntPtr.Zero) return;

            RECT rect;
            if (!NativeMethods.GetWindowRect(targetHwnd, out rect)) return;

            if (_overlayForm.Location.X != rect.Left ||
                _overlayForm.Location.Y != rect.Top ||
                _overlayForm.Size.Width != rect.Width ||
                _overlayForm.Size.Height != rect.Height)
            {
                _overlayForm.Location = new Point(rect.Left, rect.Top);
                _overlayForm.Size = new Size(rect.Width, rect.Height);
            }

            _toolbar.Location = Point.Empty;
            _toolbar.Size = new Size(rect.Width, rect.Height);
        }

        public void ShowCanvas(bool visible)
        {
            _canvasPanel.Visible = visible;
            if (visible && _isAttached)
            {
                _overlayForm.Show();
            }
            else if (!visible && !_isAttached)
            {
                _overlayForm.Hide();
            }
        }

        public void SetCanvasGeometry(Rectangle rect)
        {
            _canvasPanel.Location = rect.Location;
            _canvasPanel.Size = rect.Size;
        }

        public void HideToolbar()
        {
            if (_toolbar != null)
            {
                _toolbar.Visible = false;
            }
        }

        public void ShowToolbar(bool visible)
        {
            if (_toolbar != null)
            {
                _toolbar.Visible = visible;
            }
        }

        public void AddToolbarItem(ToolStripItem item)
        {
            if (_toolbar != null)
            {
                _toolbar.Items.Add(item);
            }
        }

        public void ClearToolbar()
        {
            if (_toolbar != null)
            {
                _toolbar.Items.Clear();
            }
        }

        public bool IsAttached
        {
            get { return _isAttached; }
        }

        public IntPtr TargetHwnd
        {
            get { return _targetHwnd; }
        }

        public Form OverlayForm
        {
            get { return _overlayForm; }
        }

        public ToolStrip Toolbar
        {
            get { return _toolbar; }
        }

        public Panel CanvasPanel
        {
            get { return _canvasPanel; }
        }

        public void Dispose()
        {
            if (_geometryTimer != null)
            {
                _geometryTimer.Stop();
                _geometryTimer.Dispose();
            }
            Detach();
            if (_overlayForm != null)
            {
                _overlayForm.Dispose();
            }
        }
    }
}
