// StandaloneWhiteboard/StrokeEngine.cs
// 笔迹渲染引擎 — 替代原 Strokes.dll
// 静态分析已确认原 Strokes.dll 使用：HHStrokesBrush, HHInkPoint, Quad_paintWidthStepPixmap,
// Quad_creating, Quad_processEndCreate, RenderWidget, RenderMatrix, HHRecognitionStroke,
// HHBrushStrokeVelocity, signalStrokePropertyChangeToIpc

using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

namespace HiteWhiteBoard
{
    /// <summary>
    /// 墨点数据结构（替代原 HHInkPoint）
    /// 静态分析确认：包含坐标、压力、时间戳、倾斜
    /// </summary>
    public struct HhInkPoint
    {
        public float X;
        public float Y;
        public float Pressure;
        public float TiltX;
        public float TiltY;
        public long Timestamp;

        public HhInkPoint(float x, float y, float pressure, float tiltX, float tiltY, long timestamp)
        {
            X = x;
            Y = y;
            Pressure = pressure;
            TiltX = tiltX;
            TiltY = tiltY;
            Timestamp = timestamp;
        }

        public HhInkPoint(float x, float y) : this(x, y, 1.0f, 0, 0, 0)
        {
        }

        public PointF ToPointF()
        {
            return new PointF(X, Y);
        }
    }

    /// <summary>
    /// 画笔属性（替代原 HHStrokesBrush）
    /// 静态分析确认：LineColor, FillColor, LineWidth, ArtObj_Width, pressure
    /// </summary>
    public class HhStrokeBrush
    {
        public Color LineColor { get; set; }
        public Color FillColor { get; set; }
        public float LineWidth { get; set; }
        public float ArtObjWidth { get; set; }
        public bool PressureSensitive { get; set; }
        public DashStyle DashStyle { get; set; }
        public float Opacity { get; set; }

        public HhStrokeBrush()
        {
            LineColor = Color.Black;
            FillColor = Color.Transparent;
            LineWidth = 2.0f;
            ArtObjWidth = 2.0f;
            PressureSensitive = true;
            DashStyle = DashStyle.Solid;
            Opacity = 1.0f;
        }

        public HhStrokeBrush Clone()
        {
            HhStrokeBrush clone = new HhStrokeBrush();
            clone.LineColor = this.LineColor;
            clone.FillColor = this.FillColor;
            clone.LineWidth = this.LineWidth;
            clone.ArtObjWidth = this.ArtObjWidth;
            clone.PressureSensitive = this.PressureSensitive;
            clone.DashStyle = this.DashStyle;
            clone.Opacity = this.Opacity;
            return clone;
        }
    }

    /// <summary>
    /// 笔迹（Stroke）数据结构
    /// </summary>
    public class HhStroke
    {
        public List<HhInkPoint> Points { get; private set; }
        public HhStrokeBrush Brush { get; set; }
        public DateTime StartTime { get; set; }
        public DateTime EndTime { get; set; }
        public bool IsCompleted { get; set; }
        public string StrokeType { get; set; }

        public HhStroke()
        {
            Points = new List<HhInkPoint>();
            Brush = new HhStrokeBrush();
            StartTime = DateTime.Now;
            IsCompleted = false;
            StrokeType = "brush";
        }

        public void AddPoint(HhInkPoint point)
        {
            Points.Add(point);
        }

        public void Complete()
        {
            IsCompleted = true;
            EndTime = DateTime.Now;
        }
    }

    /// <summary>
    /// 笔迹渲染引擎（替代原 Strokes.dll 核心渲染逻辑）
    /// 包含 Quad_paintWidthStepPixmap, Quad_creating, Quad_processEndCreate 等效功能
    /// </summary>
    public class StrokeEngine
    {
        private List<HhStroke> _strokes = new List<HhStroke>();
        private Stack<HhStroke> _undoStack = new Stack<HhStroke>();
        private Stack<HhStroke> _redoStack = new Stack<HhStroke>();
        private HhStroke _currentStroke = null;
        private HhStrokeBrush _currentBrush = new HhStrokeBrush();

        public event Action<List<HhStroke>> StrokesChanged;
        public event Action<HhStroke> StrokeCompleted;
        public event Action<string> PropertyChanged;

        public List<HhStroke> Strokes
        {
            get { return _strokes; }
        }

        public HhStrokeBrush CurrentBrush
        {
            get { return _currentBrush; }
            set
            {
                if (value != null)
                {
                    _currentBrush = value.Clone();
                }
                else
                {
                    _currentBrush = new HhStrokeBrush();
                }
                if (PropertyChanged != null)
                {
                    PropertyChanged("brush");
                }
            }
        }

        public bool IsCreating
        {
            get { return _currentStroke != null; }
        }

        public void BeginStroke(PointF startPoint, float pressure)
        {
            _currentStroke = new HhStroke();
            _currentStroke.Brush = _currentBrush.Clone();
            _currentStroke.StartTime = DateTime.Now;
            _currentStroke.AddPoint(new HhInkPoint(startPoint.X, startPoint.Y, pressure, 0, 0, 0));
            _redoStack.Clear();
        }

        public void ContinueStroke(PointF point, float pressure)
        {
            if (_currentStroke == null) return;
            _currentStroke.AddPoint(new HhInkPoint(point.X, point.Y, pressure, 0, 0, DateTime.Now.Ticks));
            if (StrokesChanged != null)
            {
                StrokesChanged(_strokes);
            }
        }

        public void EndStroke()
        {
            if (_currentStroke == null) return;
            _currentStroke.Complete();
            _strokes.Add(_currentStroke);
            _undoStack.Push(_currentStroke);
            _redoStack.Clear();
            if (StrokeCompleted != null)
            {
                StrokeCompleted(_currentStroke);
            }
            if (StrokesChanged != null)
            {
                StrokesChanged(_strokes);
            }
            _currentStroke = null;
        }

        public bool Undo()
        {
            if (_undoStack.Count == 0) return false;
            HhStroke stroke = _undoStack.Pop();
            _strokes.Remove(stroke);
            _redoStack.Push(stroke);
            if (StrokesChanged != null)
            {
                StrokesChanged(_strokes);
            }
            return true;
        }

        public bool Redo()
        {
            if (_redoStack.Count == 0) return false;
            HhStroke stroke = _redoStack.Pop();
            _strokes.Add(stroke);
            _undoStack.Push(stroke);
            if (StrokesChanged != null)
            {
                StrokesChanged(_strokes);
            }
            return true;
        }

        public void ClearAll()
        {
            _strokes.Clear();
            _undoStack.Clear();
            _redoStack.Clear();
            _currentStroke = null;
            if (StrokesChanged != null)
            {
                StrokesChanged(_strokes);
            }
        }

        public void DeleteStroke(HhStroke stroke)
        {
            if (_strokes.Remove(stroke))
            {
                if (StrokesChanged != null)
                {
                    StrokesChanged(_strokes);
                }
            }
        }

        public void RenderStrokes(Graphics g, Rectangle clipRect)
        {
            if (g == null) return;

            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.CompositingQuality = CompositingQuality.HighQuality;
            g.PixelOffsetMode = PixelOffsetMode.HighQuality;

            foreach (HhStroke stroke in _strokes)
            {
                if (stroke.Points.Count < 2) continue;
                if (!stroke.IsCompleted) continue;

                RenderStroke(g, stroke, clipRect);
            }

            if (_currentStroke != null && _currentStroke.Points.Count >= 2)
            {
                RenderStroke(g, _currentStroke, clipRect);
            }
        }

        private void RenderStroke(Graphics g, HhStroke stroke, Rectangle clipRect)
        {
            HhStrokeBrush brush = stroke.Brush;
            using (Pen pen = new Pen(brush.LineColor, brush.LineWidth))
            {
                pen.DashStyle = brush.DashStyle;
                pen.StartCap = LineCap.Round;
                pen.EndCap = LineCap.Round;
                pen.LineJoin = LineJoin.Round;

                for (int i = 1; i < stroke.Points.Count; i++)
                {
                    PointF p0 = stroke.Points[i - 1].ToPointF();
                    PointF p1 = stroke.Points[i].ToPointF();

                    if (!clipRect.Contains(Point.Round(p0)) && !clipRect.Contains(Point.Round(p1)))
                        continue;

                    float pressure = stroke.Points[i].Pressure;
                    float width = brush.LineWidth;
                    if (brush.PressureSensitive)
                    {
                        width = brush.LineWidth * (0.3f + 0.7f * pressure);
                    }
                    pen.Width = width;

                    Color color = brush.LineColor;
                    if (brush.Opacity < 1.0f)
                    {
                        color = Color.FromArgb((int)(255 * brush.Opacity), color);
                    }
                    pen.Color = color;

                    g.DrawLine(pen, p0, p1);
                }
            }
        }

        public RectangleF GetStrokeBounds()
        {
            if (_strokes.Count == 0) return RectangleF.Empty;

            float minX = float.MaxValue;
            float minY = float.MaxValue;
            float maxX = float.MinValue;
            float maxY = float.MinValue;

            foreach (HhStroke stroke in _strokes)
            {
                foreach (HhInkPoint pt in stroke.Points)
                {
                    minX = Math.Min(minX, pt.X);
                    minY = Math.Min(minY, pt.Y);
                    maxX = Math.Max(maxX, pt.X);
                    maxY = Math.Max(maxY, pt.Y);
                }
            }

            return new RectangleF(minX, minY, maxX - minX, maxY - minY);
        }

        public int StrokeCount
        {
            get { return _strokes.Count; }
        }

        public int UndoCount
        {
            get { return _undoStack.Count; }
        }

        public int RedoCount
        {
            get { return _redoStack.Count; }
        }
    }
}
