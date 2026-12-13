// StandaloneWhiteboard/ToolbarManager.cs
// 工具栏管理器 — 替代原 ControlCenter.dll
// 静态分析确认原工具栏条目：TEACH_LASTPAGE/NEXTPAGE, PENCOLOR_STYLE, BRUSH, SMOOTH,
// FLUORESCENT, GEOMETRY_FREEHAND, STAMP, LASER, GESTURE, TEXTURE, CHALK, PAI, BLACKSCREEN,
// TIMER, SPOTLIGHT, MAGNIFIERS, DELETE_PIXEL/ALL, COPY, LNPAGE, COMBINE, BOARD

using System;
using System.Drawing;
using System.Windows.Forms;

namespace HiteWhiteBoard
{
    /// <summary>
    /// 笔刷类型枚举（对应原 ControlCenter.dll 中的各种笔型）
    /// </summary>
    public enum PenToolType
    {
        Brush,
        Smooth,
        Fluorescent,
        GeometryFreehand,
        Stamp,
        Laser,
        Gesture,
        Texture,
        Chalk,
        Pai,
        Eraser,
        Select,
    }

    /// <summary>
    /// 工具栏管理器
    /// 替代原 ControlCenter.dll 中的工具栏/功能面板
    /// </summary>
    public class ToolbarManager
    {
        private ToolStrip _toolbar;
        private StrokeEngine _strokeEngine;
        private PenToolType _currentTool = PenToolType.Brush;
        private ToolStripButton _activeButton;

        public event Action<PenToolType> ToolChanged;
        public event Action<Color> ColorChanged;
        public event Action<float> WidthChanged;
        public event Action UndoRequested;
        public event Action RedoRequested;
        public event Action ClearAllRequested;
        public event Action BlackScreenRequested;
        public event Action SpotlightRequested;
        public event Action MagnifierRequested;

        public ToolbarManager(ToolStrip toolbar, StrokeEngine strokeEngine)
        {
            _toolbar = toolbar;
            _strokeEngine = strokeEngine;
            InitializeToolbar();
        }

        public ToolStrip Toolbar
        {
            get { return _toolbar; }
        }

        private void InitializeToolbar()
        {
            _toolbar.Items.Clear();

            AddButton("上一页", "LASTPAGE", delegate { }, Keys.None);
            AddButton("下一页", "NEXTPAGE", delegate { }, Keys.None);
            _toolbar.Items.Add(new ToolStripSeparator());

            AddToolButton("画笔", PenToolType.Brush, "BRUSH", Keys.B, null);
            AddToolButton("平滑", PenToolType.Smooth, "SMOOTH", Keys.None, null);
            AddToolButton("荧光笔", PenToolType.Fluorescent, "FLUORESCENT", Keys.None, null);
            AddToolButton("粉笔", PenToolType.Chalk, "CHALK", Keys.None, null);
            AddToolButton("激光笔", PenToolType.Laser, "LASER", Keys.None, null);
            AddToolButton("图章", PenToolType.Stamp, "STAMP", Keys.None, null);
            AddToolButton("纹理", PenToolType.Texture, "TEXTURE", Keys.None, null);
            _toolbar.Items.Add(new ToolStripSeparator());

            ToolStripSplitButton colorBtn = new ToolStripSplitButton("颜色");
            colorBtn.ToolTipText = "笔刷颜色 (ID_PENCOLOR_STYLE)";
            foreach (Color c in new Color[] { Color.Black, Color.Red, Color.Blue, Color.Green, Color.Yellow, Color.White })
            {
                ToolStripMenuItem mi = new ToolStripMenuItem(c.Name, null, delegate(object s, EventArgs e) { SetColor(c); });
                mi.BackColor = c;
                mi.ForeColor = GetContrastColor(c);
                colorBtn.DropDownItems.Add(mi);
            }
            _toolbar.Items.Add(colorBtn);
            _toolbar.Items.Add(new ToolStripSeparator());

            ToolStripLabel widthLabel = new ToolStripLabel("宽度:");
            _toolbar.Items.Add(widthLabel);

            ToolStripComboBox widthCombo = new ToolStripComboBox();
            widthCombo.Width = 80;
            widthCombo.ToolTipText = "笔刷宽度";
            widthCombo.Items.AddRange(new object[] { 1, 2, 3, 4, 5, 8, 10, 15, 20 });
            widthCombo.SelectedItem = 2;
            widthCombo.SelectedIndexChanged += delegate(object s, EventArgs e)
            {
                if (widthCombo.SelectedItem != null)
                {
                    float w;
                    if (float.TryParse(widthCombo.SelectedItem.ToString(), out w))
                    {
                        SetWidth(w);
                    }
                }
            };
            _toolbar.Items.Add(widthCombo);
            _toolbar.Items.Add(new ToolStripSeparator());

            AddButton("撤销", "UNDO", delegate { if (UndoRequested != null) UndoRequested(); }, Keys.None, Keys.Control | Keys.Z);
            AddButton("重做", "REDO", delegate { if (RedoRequested != null) RedoRequested(); }, Keys.None, Keys.Control | Keys.Y);
            AddButton("清除全部", "CLEAR_ALL", delegate { if (ClearAllRequested != null) ClearAllRequested(); }, Keys.None);
            _toolbar.Items.Add(new ToolStripSeparator());

            AddToolButton("全黑屏", PenToolType.Brush, "BLACKSCREEN", Keys.None, delegate { if (BlackScreenRequested != null) BlackScreenRequested(); });
            AddToolButton("聚光灯", PenToolType.Brush, "SPOTLIGHT", Keys.None, delegate { if (SpotlightRequested != null) SpotlightRequested(); });
            AddToolButton("放大镜", PenToolType.Brush, "MAGNIFIERS", Keys.None, delegate { if (MagnifierRequested != null) MagnifierRequested(); });
            _toolbar.Items.Add(new ToolStripSeparator());

            AddButton("附加", "ATTACH", delegate { }, Keys.None);
            AddButton("脱离", "DETACH", delegate { }, Keys.None);
        }

        private ToolStripButton AddButton(string text, string tag, Action action, Keys key, Keys shortcut)
        {
            ToolStripButton btn = new ToolStripButton(text);
            btn.Tag = tag;
            btn.ToolTipText = text;
            btn.Click += delegate(object s, EventArgs e) { if (action != null) action(); };
            _toolbar.Items.Add(btn);
            return btn;
        }

        private ToolStripButton AddToolButton(string text, PenToolType toolType, string tag, Keys key, Action customAction)
        {
            ToolStripButton btn = new ToolStripButton(text);
            btn.Tag = tag;
            btn.ToolTipText = text;
            btn.CheckOnClick = true;
            btn.Click += delegate(object s, EventArgs e)
            {
                foreach (ToolStripItem item in _toolbar.Items)
                {
                    ToolStripButton tb = item as ToolStripButton;
                    if (tb != null && tb != btn && tb.Tag != null && tb.Tag.GetType() == typeof(string) && ((string)tb.Tag).EndsWith(toolType.ToString()))
                    {
                        tb.Checked = false;
                    }
                }
                _currentTool = toolType;
                _activeButton = btn;
                if (ToolChanged != null)
                {
                    ToolChanged(toolType);
                }
                if (customAction != null)
                {
                    customAction();
                }
            };
            _toolbar.Items.Add(btn);
            return btn;
        }

        private ToolStripButton AddButton(string text, string tag, Action action, Keys key)
        {
            return AddButton(text, tag, action, key, Keys.None);
        }

        private void SetColor(Color color)
        {
            if (_strokeEngine.CurrentBrush != null)
            {
                _strokeEngine.CurrentBrush.LineColor = color;
            }
            if (ColorChanged != null)
            {
                ColorChanged(color);
            }
        }

        private void SetWidth(float width)
        {
            if (_strokeEngine.CurrentBrush != null)
            {
                _strokeEngine.CurrentBrush.LineWidth = width;
            }
            if (WidthChanged != null)
            {
                WidthChanged(width);
            }
        }

        private Color GetContrastColor(Color c)
        {
            int luminance = (int)(c.R * 0.299 + c.G * 0.587 + c.B * 0.114);
            return luminance > 128 ? Color.Black : Color.White;
        }

        public PenToolType CurrentTool
        {
            get { return _currentTool; }
        }

        public void SetStrokeBrush(HhStrokeBrush brush)
        {
            _strokeEngine.CurrentBrush = brush;
        }

        public HhStrokeBrush GetStrokeBrush()
        {
            if (_strokeEngine.CurrentBrush != null)
            {
                return _strokeEngine.CurrentBrush.Clone();
            }
            return new HhStrokeBrush();
        }

        public void Undo()
        {
            if (UndoRequested != null)
            {
                UndoRequested();
            }
        }

        public void Redo()
        {
            if (RedoRequested != null)
            {
                RedoRequested();
            }
        }

        public void ClearAll()
        {
            if (ClearAllRequested != null)
            {
                ClearAllRequested();
            }
        }

        public ToolStripItem GetToolbarItem(string tag)
        {
            foreach (ToolStripItem item in _toolbar.Items)
            {
                if (item.Tag is string && (string)item.Tag == tag)
                {
                    return item;
                }
            }
            return null;
        }
    }
}
