// StandaloneWhiteboard/WhiteboardForm.cs
// 独立白板笔主窗口 — 替代原 HiteAddIn.exe 主 UI
// 基于静态分析：HiteAddIn.exe 使用 Qt5 桌面 UI，透明覆盖窗口，输入捕获通过 eventFilter
// 本实现使用 .NET WinForms + Win32 API 等效实现

using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace HiteWhiteBoard
{
    /// <summary>
    /// 白板笔主窗口
    /// 提供透明画布、笔迹渲染、鼠标输入捕获
    /// </summary>
    public class WhiteboardForm : Form
    {
        private StrokeEngine _strokeEngine;
        private OverlayManager _overlayManager;
        private ToolbarManager _toolbarManager;
        private Timer _renderTimer;
        private bool _isMouseDown = false;
        private PointF _lastPoint = PointF.Empty;
        private bool _isOverlayMode = false;

        public WhiteboardForm(StrokeEngine strokeEngine, OverlayManager overlayManager, ToolbarManager toolbarManager)
        {
            _strokeEngine = strokeEngine;
            _overlayManager = overlayManager;
            _toolbarManager = toolbarManager;

            InitializeComponent();
            WireEvents();
        }

        private void InitializeComponent()
        {
            this.FormBorderStyle = FormBorderStyle.Sizable;
            this.WindowState = FormWindowState.Normal;
            this.TopMost = true;
            this.BackColor = Color.LightBlue;
            this.TransparencyKey = Color.Empty;
            this.ShowInTaskbar = true;
            this.DoubleBuffered = true;
            this.StartPosition = FormStartPosition.CenterScreen;
            this.Location = Point.Empty;
            this.Size = new Size(800, 600);
            this.Text = "独立白板笔 - HiteWhiteBoard (调试版)";

            Panel canvasPanel = new Panel();
            canvasPanel.Dock = DockStyle.Fill;
            canvasPanel.BackColor = Color.White;
            canvasPanel.Location = Point.Empty;
            canvasPanel.Size = this.ClientSize;
            canvasPanel.Paint += new PaintEventHandler(CanvasPanel_Paint);
            canvasPanel.MouseDown += new MouseEventHandler(CanvasPanel_MouseDown);
            canvasPanel.MouseMove += new MouseEventHandler(CanvasPanel_MouseMove);
            canvasPanel.MouseUp += new MouseEventHandler(CanvasPanel_MouseUp);
            this.Controls.Add(canvasPanel);

            // 左侧工具栏面板（直接弹出显示，替代原 ControlCenter.dll 工具栏）
            Panel toolbarPanel = new Panel();
            toolbarPanel.Dock = DockStyle.Left;
            toolbarPanel.Width = 120;
            toolbarPanel.BackColor = Color.FromArgb(240, 240, 240);
            toolbarPanel.BorderStyle = BorderStyle.FixedSingle;

            // 将 ToolbarManager 创建的 ToolStrip 添加到侧边栏
            ToolStrip toolbarStrip = _toolbarManager.Toolbar;
            toolbarStrip.Dock = DockStyle.Fill;
            toolbarStrip.GripStyle = ToolStripGripStyle.Hidden;
            toolbarStrip.RenderMode = ToolStripRenderMode.System;
            toolbarPanel.Controls.Add(toolbarStrip);

            this.Controls.Add(toolbarPanel);
            toolbarPanel.BringToFront();

            // 状态标签（调试用，显示程序运行状态）
            Label statusLabel = new Label();
            statusLabel.Text = "独立白板笔已启动 - 左键绘制，Esc 退出附加模式，Ctrl+Z 撤销，Ctrl+Y 重做";
            statusLabel.AutoSize = true;
            statusLabel.Location = new Point(130, 10);
            statusLabel.BackColor = Color.Transparent;
            statusLabel.ForeColor = Color.Black;
            statusLabel.Font = new Font("微软雅黑", 9F, FontStyle.Bold);
            this.Controls.Add(statusLabel);
            statusLabel.BringToFront();

            _renderTimer = new Timer();
            _renderTimer.Interval = 16;
            _renderTimer.Tick += new EventHandler(delegate(object s, EventArgs e) { Invalidate(); });
            _renderTimer.Start();
        }

        private void WireEvents()
        {
            _strokeEngine.StrokesChanged += delegate(List<HhStroke> s) { Invalidate(); };

            _toolbarManager.UndoRequested += delegate { _strokeEngine.Undo(); Invalidate(); };
            _toolbarManager.RedoRequested += delegate { _strokeEngine.Redo(); Invalidate(); };
            _toolbarManager.ClearAllRequested += delegate { _strokeEngine.ClearAll(); Invalidate(); };
            _toolbarManager.ColorChanged += delegate(Color c) { };
            _toolbarManager.WidthChanged += delegate(float w) { };

            this.SizeChanged += new EventHandler(delegate(object s, EventArgs e)
            {
                if (_overlayManager.IsAttached)
                {
                    _overlayManager.UpdateGeometry(_overlayManager.TargetHwnd);
                }
            });
        }

        public ToolbarManager ToolbarManager
        {
            get { return _toolbarManager; }
        }

        public void SetOverlayMode(bool enabled, IntPtr targetHwnd)
        {
            _isOverlayMode = enabled;

            if (enabled && targetHwnd != IntPtr.Zero)
            {
                _overlayManager.AttachToWindow(targetHwnd);
                this.Hide();
            }
            else
            {
                _overlayManager.Detach();
                this.Show();
            }
        }

        private void CanvasPanel_Paint(object sender, PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            Rectangle clipRect = e.ClipRectangle;
            _strokeEngine.RenderStrokes(g, clipRect);
        }

        private void CanvasPanel_MouseDown(object sender, MouseEventArgs e)
        {
            if (e.Button == MouseButtons.Left)
            {
                _isMouseDown = true;
                _lastPoint = e.Location;
                _strokeEngine.BeginStroke(_lastPoint, 1.0f);
            }
        }

        private void CanvasPanel_MouseMove(object sender, MouseEventArgs e)
        {
            if (!_isMouseDown) return;

            Point currentPoint = e.Location;
            float pressure = CalculatePressure(e.Location);

            _strokeEngine.ContinueStroke(currentPoint, pressure);
            _lastPoint = currentPoint;
        }

        private void CanvasPanel_MouseUp(object sender, MouseEventArgs e)
        {
            if (e.Button == MouseButtons.Left && _isMouseDown)
            {
                _isMouseDown = false;
                _strokeEngine.EndStroke();
            }
        }

        private float CalculatePressure(Point point)
        {
            return 1.0f;
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            base.OnPaint(e);
            if (!_isOverlayMode)
            {
                _strokeEngine.RenderStrokes(e.Graphics, e.ClipRectangle);
            }
        }

        protected override void OnKeyDown(KeyEventArgs e)
        {
            base.OnKeyDown(e);

            if (e.KeyCode == Keys.Escape && _isOverlayMode)
            {
                SetOverlayMode(false, IntPtr.Zero);
            }

            if (e.Control && e.KeyCode == Keys.Z)
            {
                _strokeEngine.Undo();
            }
            if (e.Control && e.KeyCode == Keys.Y)
            {
                _strokeEngine.Redo();
            }

            if (e.KeyCode == Keys.Delete)
            {
                if (e.Control)
                {
                    _strokeEngine.ClearAll();
                }
            }
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            base.OnFormClosing(e);
            if (_strokeEngine != null)
            {
                _strokeEngine.ClearAll();
            }
            if (_overlayManager != null)
            {
                _overlayManager.Dispose();
            }
            if (_renderTimer != null)
            {
                _renderTimer.Stop();
                _renderTimer.Dispose();
            }
        }
    }
}
