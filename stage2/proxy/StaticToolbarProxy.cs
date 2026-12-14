using System;
using System.Drawing;
using System.Runtime.InteropServices;
using System.Text;
using System.Windows.Forms;

namespace StaticToolbarProxy
{
    internal static class Program
    {
        [STAThread]
        private static void Main(string[] args)
        {
            int pid = 0;
            string side = "right";
            for (int i = 0; i < args.Length; i++)
            {
                if (args[i] == "--pid" && i + 1 < args.Length) int.TryParse(args[++i], out pid);
                if (args[i] == "--side" && i + 1 < args.Length) side = args[++i];
            }
            if (pid == 0)
            {
                var ps = System.Diagnostics.Process.GetProcessesByName("HiteAddIn");
                if (ps.Length > 0) pid = ps[0].Id;
            }
            IntPtr source = FindToolbar(pid, side);
            if (source == IntPtr.Zero)
            {
                MessageBox.Show("Original toolbar not found");
                return;
            }

            Native.RECT sr;
            Native.GetWindowRect(source, out sr);
            int w = sr.Right - sr.Left;
            int h = sr.Bottom - sr.Top;
            Rectangle screen = Screen.PrimaryScreen.Bounds;
            int x = side == "right" ? screen.Right - w - 160 : screen.Left + 20;
            int y = screen.Top + (screen.Height - h) / 2;

            using (Bitmap bmp = new Bitmap(w, h))
            {
                using (Graphics g = Graphics.FromImage(bmp))
                {
                    IntPtr hdc = g.GetHdc();
                    Native.PrintWindow(source, hdc, 2);
                    g.ReleaseHdc(hdc);
                }
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                ProxyForm form = new ProxyForm(source, bmp, new Rectangle(x, y, w, h));
                Application.Run(form);
            }
        }

        private static IntPtr FindToolbar(int pid, string side)
        {
            IntPtr best = IntPtr.Zero;
            long bestX = side == "right" ? long.MinValue : long.MaxValue;
            Native.EnumWindows((h, l) =>
            {
                uint owner = 0;
                Native.GetWindowThreadProcessId(h, out owner);
                if (owner != pid) return true;
                StringBuilder cls = new StringBuilder(256);
                StringBuilder title = new StringBuilder(256);
                Native.GetClassName(h, cls, cls.Capacity);
                Native.GetWindowText(h, title, title.Capacity);
                if (cls.ToString() != "Qt5QWindowToolSaveBits" || title.ToString() != "HiteAddIn") return true;
                Native.RECT r;
                if (!Native.GetWindowRect(h, out r)) return true;
                int w = r.Right - r.Left, hgt = r.Bottom - r.Top;
                if (w < 40 || w > 90 || hgt < 200 || hgt > 500) return true;
                if (side == "right" && r.Left > bestX) { bestX = r.Left; best = h; }
                if (side == "left" && r.Left < bestX) { bestX = r.Left; best = h; }
                return true;
            }, IntPtr.Zero);
            return best;
        }
    }

    internal sealed class ProxyForm : Form
    {
        private readonly IntPtr _source;
        private readonly PictureBox _picture;

        public ProxyForm(IntPtr source, Bitmap image, Rectangle bounds)
        {
            _source = source;
            FormBorderStyle = FormBorderStyle.None;
            TopMost = true;
            ShowInTaskbar = false;
            BackColor = Color.White;
            Bounds = bounds;
            _picture = new PictureBox { Dock = DockStyle.Fill, Image = image, BackColor = Color.White };
            Controls.Add(_picture);
        }

        protected override void OnMouseDown(MouseEventArgs e) { base.OnMouseDown(e); Forward(e, 0x201); }
        protected override void OnMouseMove(MouseEventArgs e) { base.OnMouseMove(e); Forward(e, 0x200); }
        protected override void OnMouseUp(MouseEventArgs e) { base.OnMouseUp(e); Forward(e, 0x202); }
        protected override void OnMouseDoubleClick(MouseEventArgs e) { base.OnMouseDoubleClick(e); Forward(e, 0x203); }

        private void Forward(MouseEventArgs e, uint msg)
        {
            int flags = 0;
            if ((e.Button & MouseButtons.Left) != 0) flags |= 1;
            if ((e.Button & MouseButtons.Right) != 0) flags |= 2;
            if ((e.Button & MouseButtons.Middle) != 0) flags |= 4;
            int lp = ((e.Y & 0xFFFF) << 16) | (e.X & 0xFFFF);
            Native.SendMessage(_source, msg, (IntPtr)flags, (IntPtr)lp);
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            if (_picture.Image != null) _picture.Image.Dispose();
            base.OnFormClosing(e);
        }
    }

    internal static class Native
    {
        public delegate bool EnumWindowsProc(IntPtr h, IntPtr l);
        [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc cb, IntPtr l);
        [DllImport("user32.dll", CharSet = CharSet.Auto)] public static extern int GetClassName(IntPtr h, StringBuilder s, int n);
        [DllImport("user32.dll", CharSet = CharSet.Auto)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
        [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint id);
        [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
        [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
        [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h, uint msg, IntPtr wp, IntPtr lp);
        [StructLayout(LayoutKind.Sequential)] public struct RECT { public int Left, Top, Right, Bottom; }
    }
}
