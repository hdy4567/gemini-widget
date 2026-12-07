// DevReviewOverlay.WinForms.cs - Figma-style click-to-review for WinForms apps. DEBUG ONLY.
// Skill: storyboard-to-screen-review v3.1.0. Needs ../dotnet/DevReviewCore.cs. Copy both verbatim.
// Install once in Program.Main, before Application.Run:
//     #if DEBUG
//     DevTools.Review.WinFormsReviewOverlay.Install();
//     #endif
// Use: Ctrl+Alt+Shift+R toggles review mode -> click a control -> comment (Ctrl+Enter saves) -> Esc leaves.
// Ctrl+Alt+Shift+T toggles the spec label view (ID · label from .review/spec-map.tsv on every control named with a spec ID).
// Pins: clipboard (Markdown) + <project>/.review/pins.md and pins.jsonl.
// Spec ID slot: the control's Name (designer field), e.g. SCR01_BTN_SUBMIT. ToolStrip items work too.
// .NET Framework 4.6.2+ or .NET Core 3.1+/.NET 5+ (UseWindowsForms). C# 7.3 compatible.
// Release-scan marker: VISUAL_REVIEW_OVERLAY_SENTINEL
#if DEBUG
#pragma warning disable // also silences nullable warnings; no #nullable here so C# 7.3 on .NET Core/5+ compiles

namespace DevTools.Review
{
    // usings inside the namespace win over global usings (e.g. WPF namespaces in mixed projects)
    using System;
    using System.Collections.Generic;
    using System.Diagnostics;
    using System.Drawing;
    using System.Drawing.Drawing2D;
    using System.Globalization;
    using System.Runtime.InteropServices;
    using System.Text;
    using System.Windows.Forms;

    public sealed class WinFormsReviewOverlay : IMessageFilter
    {
        private const int WM_KEYDOWN = 0x0100;
        private const int WM_SYSKEYDOWN = 0x0104;
        private const int WM_MOUSEMOVE = 0x0200;
        private const int WM_LBUTTONDOWN = 0x0201;
        private const int WM_MOUSEWHEEL = 0x020A;
        private const int WM_XBUTTONDBLCLK = 0x020D;

        private static WinFormsReviewOverlay _instance;
        private bool _active;
        private bool _suspended;
        private HighlightForm _highlight;
        private string _hoverKey;

        /// <summary>Replaces the comment window (tests, automation). Return null to cancel the pin.</summary>
        internal static Func<ReviewPin, string> CommentProvider;

        public static bool IsActive { get { return _instance != null && _instance._active; } }

        internal static WinFormsReviewOverlay Instance { get { return _instance; } }

        public static void Install()
        {
            if (_instance != null) return;
            _instance = new WinFormsReviewOverlay();
            Application.AddMessageFilter(_instance);
            Debug.WriteLine("[" + ReviewCore.Sentinel + "] WinForms review overlay v" + ReviewCore.Version +
                            " installed. Ctrl+Alt+Shift+R toggles review mode. Pins: " + ReviewCore.ProjectRoot + "\\.review");
        }

        public static void Uninstall()
        {
            if (_instance == null) return;
            _instance.Disable();
            HideLabels();
            Application.RemoveMessageFilter(_instance);
            _instance = null;
        }

        public static void Toggle()
        {
            if (_instance != null) _instance.ToggleCore();
        }

        private void ToggleCore()
        {
            if (_active) Disable(); else Enable();
        }

        private void Enable()
        {
            _active = true;
            SpecMap.Refresh();
            EnsureHighlight();
            Toast("리뷰 모드 ON — 컨트롤을 클릭하세요 (Esc: 끄기)");
        }

        private void Disable()
        {
            _active = false;
            _hoverKey = null;
            _hoverTarget = null;
            if (_highlight != null && !_highlight.IsDisposed) _highlight.Hide();
        }

        private Control _hoverTarget;
        private System.Windows.Forms.Timer _watch;

        // hide the border when the hovered control's window hides, closes or navigates away
        private void CheckTarget()
        {
            if (_suspended || _highlight == null || _highlight.IsDisposed || !_highlight.Visible) return;
            Control t = _hoverTarget;
            if (t != null && !t.IsDisposed && t.Visible) return;
            _highlight.Hide();
            _hoverKey = null;
            _hoverTarget = null;
        }

        private void EnsureHighlight()
        {
            if (_watch == null)
            {
                _watch = new System.Windows.Forms.Timer { Interval = 200 };
                _watch.Tick += (s, e) => CheckTarget();
                _watch.Start();
            }
            if (_highlight == null || _highlight.IsDisposed)
            {
                _highlight = new HighlightForm();
                IntPtr unused = _highlight.Handle; // create the handle so BeginInvoke works
            }
        }

        // ---------- message filter ----------
        public bool PreFilterMessage(ref Message m)
        {
            int msg = m.Msg;
            if (msg == WM_KEYDOWN || msg == WM_SYSKEYDOWN)
            {
                if (_suspended) return false;
                var key = (Keys)(int)((long)m.WParam & 0xFFFF);
                const Keys all = Keys.Control | Keys.Alt | Keys.Shift;
                if (key == Keys.R && (Control.ModifierKeys & all) == all)
                {
                    ToggleCore();
                    return true;
                }
                if (key == Keys.T && (Control.ModifierKeys & all) == all)
                {
                    ToggleLabels();
                    return true;
                }
                if (_active && key == Keys.Escape)
                {
                    Disable();
                    return true;
                }
                return false;
            }
            if (!_active || _suspended) return false;
            if (msg == WM_MOUSEMOVE)
            {
                if (!IsOurs(m.HWnd)) Hover(m.HWnd, ScreenPoint(m.HWnd, m.LParam));
                return false;
            }
            if (msg >= WM_LBUTTONDOWN && msg <= WM_XBUTTONDBLCLK && msg != WM_MOUSEWHEEL)
            {
                if (IsOurs(m.HWnd)) return false;
                if (msg == WM_LBUTTONDOWN)
                {
                    IntPtr hwnd = m.HWnd;
                    Point screen = ScreenPoint(hwnd, m.LParam);
                    EnsureHighlight();
                    _highlight.BeginInvoke(new Action(() => Pick(hwnd, screen)));
                }
                return true; // swallowed: no click, focus change, drag or context menu
            }
            return false;
        }

        private static bool IsOurs(IntPtr hwnd)
        {
            Control c = Control.FromChildHandle(hwnd);
            Control top = c != null ? c.TopLevelControl ?? c : null;
            return top is HighlightForm || top is SpecLabelsForm || (top != null && ReferenceEquals(top.Tag, HighlightForm.OverlayTag));
        }

        [StructLayout(LayoutKind.Sequential)]
        private struct NativePoint
        {
            public int X;
            public int Y;
        }

        [DllImport("user32.dll")]
        private static extern bool ClientToScreen(IntPtr hWnd, ref NativePoint point);

        private static Point ScreenPoint(IntPtr hwnd, IntPtr lParam)
        {
            long lp = (long)lParam;
            var pt = new NativePoint { X = (short)(lp & 0xFFFF), Y = (short)((lp >> 16) & 0xFFFF) };
            ClientToScreen(hwnd, ref pt);
            return new Point(pt.X, pt.Y);
        }

        // ---------- targeting ----------
        internal sealed class Hit
        {
            public Control Control;
            public ToolStripItem Item;   // toolbar / menu / status bar item under the mouse
            public int Index = -1;       // row of ListBox / ListView / DataGridView
            public string Cell;          // DataGridView "row,column"
        }

        /// <summary>Innermost control at the screen point (disabled controls count), plus list row / ToolStrip item.</summary>
        internal static Hit FindHit(IntPtr hwnd, Point screen)
        {
            Control c = Control.FromChildHandle(hwnd);
            if (c == null) return null;
            for (int i = 0; i < 64; i++)
            {
                Control child = c.GetChildAtPoint(c.PointToClient(screen), GetChildAtPointSkip.Invisible);
                if (child == null || child == c) break;
                c = child;
            }
            var h = new Hit { Control = c };
            Point client = c.PointToClient(screen);
            var strip = c as ToolStrip;
            if (strip != null) h.Item = strip.GetItemAt(client);
            var lb = c as ListBox;
            if (lb != null)
            {
                int i = lb.IndexFromPoint(client);
                if (i != ListBox.NoMatches) h.Index = i;
            }
            var lv = c as ListView;
            if (lv != null)
            {
                ListViewHitTestInfo info = lv.HitTest(client);
                if (info.Item != null) h.Index = info.Item.Index;
            }
            var grid = c as DataGridView;
            if (grid != null)
            {
                DataGridView.HitTestInfo info = grid.HitTest(client.X, client.Y);
                if (info.RowIndex >= 0)
                {
                    h.Index = info.RowIndex;
                    h.Cell = info.RowIndex.ToString(CultureInfo.InvariantCulture) + "," + info.ColumnIndex.ToString(CultureInfo.InvariantCulture);
                }
            }
            return h;
        }

        private static Rectangle ScreenBounds(Hit h)
        {
            if (h.Item != null) return h.Control.RectangleToScreen(h.Item.Bounds);
            Control c = h.Control;
            return c.Parent != null ? c.Parent.RectangleToScreen(c.Bounds) : c.Bounds;
        }

        private static string SpecOf(Hit h, out string nativeId, out bool self)
        {
            self = true;
            if (h.Item != null)
            {
                string s = ReviewCore.ToSpecId(h.Item.Name);
                if (s != null) { nativeId = h.Item.Name; return s; }
                self = false;
            }
            for (Control c = h.Control; c != null; c = c.Parent)
            {
                string s = ReviewCore.ToSpecId(c.Name);
                if (s != null) { nativeId = c.Name; return s; }
                self = false;
            }
            nativeId = null;
            return null;
        }

        private static string LabelOf(Hit h)
        {
            string nativeId;
            bool self;
            string spec = SpecOf(h, out nativeId, out self);
            string type = h.Item != null ? h.Item.GetType().Name : h.Control.GetType().Name;
            if (spec == null) return type;
            return self ? ReviewCore.SpecLabelText(spec) : type + " ⊂ " + ReviewCore.SpecLabelText(spec);
        }

        private void Hover(IntPtr hwnd, Point screen)
        {
            Hit h = FindHit(hwnd, screen);
            if (h == null) return;
            string key = h.Control.Handle.ToString() + "|" + (h.Item != null ? h.Item.GetHashCode().ToString(CultureInfo.InvariantCulture) : "");
            if (key == _hoverKey) return;
            _hoverKey = key;
            _hoverTarget = h.Control;
            EnsureHighlight();
            _highlight.ShowAt(ScreenBounds(h), LabelOf(h));
        }

        private void Pick(IntPtr hwnd, Point screen)
        {
            if (!_active || _suspended) return;
            Hit h = FindHit(hwnd, screen);
            if (h == null) return;
            ReviewPin pin = BuildPin(h, screen);
            _suspended = true;
            EnsureHighlight();
            _highlight.ShowAt(ScreenBounds(h), LabelOf(h));
            try
            {
                string comment = CommentProvider != null ? CommentProvider(pin) : AskComment(pin, h.Control.TopLevelControl ?? h.Control);
                if (string.IsNullOrWhiteSpace(comment)) return;
                pin["comment"] = comment.Trim();
                string markdown = ReviewCore.Save(pin);
                CopyToClipboard(markdown);
                Toast(pin.Get("pinId") + " 저장됨 · 클립보드에 복사됨 → AI 채팅에 붙여넣기");
            }
            catch (Exception ex)
            {
                MessageBox.Show("리뷰 핀을 저장하지 못했어요: " + ex.Message, "DevReviewOverlay");
            }
            finally
            {
                _suspended = false;
                _hoverKey = null;
                if (_highlight != null && !_highlight.IsDisposed) _highlight.Hide();
            }
        }

        // ---------- pin ----------
        internal static ReviewPin BuildPin(Hit h, Point? screen)
        {
            var pin = new ReviewPin();
            pin["pinId"] = null;
            pin["status"] = "open";
            pin["platform"] = "winforms";
            pin["comment"] = null;
            Control target = h.Control;
            string nativeId;
            bool self;
            string specId = SpecOf(h, out nativeId, out self);
            pin["specId"] = specId;
            if (specId != null)
            {
                pin["specIdAttr"] = h.Item != null && self ? "ToolStripItem.Name" : "Name";
                pin["specIdFrom"] = self ? "self" : "ancestor";
            }
            ReviewCore.AddSpecInfo(pin); // specLabel / specBehavior from .review/spec-map.tsv
            if (h.Index >= 0) pin["specIndex"] = h.Index.ToString(CultureInfo.InvariantCulture);
            if (nativeId == null)
            {
                if (h.Item != null && !string.IsNullOrEmpty(h.Item.Name)) nativeId = h.Item.Name;
                else if (!string.IsNullOrEmpty(target.Name)) nativeId = target.Name;
            }
            pin["nativeId"] = nativeId;

            var names = new List<string>();
            if (h.Item != null) names.Add(h.Item.GetType().Name);
            names.Add(target.GetType().Name);
            for (Control c = target.Parent; c != null && names.Count < 3; c = c.Parent)
                if (IsUserType(c.GetType())) names.Add(c.GetType().Name);
            pin["componentHint"] = string.Join(" < ", names.ToArray());

            pin["selector"] = PathOf(h);
            Control top = target.TopLevelControl ?? target;
            pin["window"] = "\"" + (top.Text ?? "") + "\" (" + top.GetType().FullName + ")";
            pin["textSnippet"] = TextOf(h);

            Rectangle sr = ScreenBounds(h);
            Rectangle box = top.RectangleToClient(sr);
            pin["boundingBox"] = ReviewCore.Obj("x", box.X, "y", box.Y, "width", box.Width, "height", box.Height);
            pin["units"] = "px";
            pin["screenRect"] = ReviewCore.Obj("x", sr.X, "y", sr.Y, "width", sr.Width, "height", sr.Height);
            try
            {
                using (Graphics g = target.CreateGraphics()) pin["dpiScale"] = Math.Round(g.DpiX / 96.0, 2);
            }
            catch (Exception) { }
            if (screen.HasValue && sr.Width > 0 && sr.Height > 0)
                pin["clickPoint"] = ReviewCore.Obj("xPct", Pct((screen.Value.X - sr.X) / (double)sr.Width), "yPct", Pct((screen.Value.Y - sr.Y) / (double)sr.Height));
            pin["uiState"] = StateOf(h);
            if (h.Cell != null) pin["cell"] = h.Cell;
            for (Control c = target; c != null; c = c.Parent)
            {
                if ((c is Form || c is UserControl) && IsUserType(c.GetType())) { pin["container"] = c.GetType().FullName; break; }
            }
            return pin;
        }

        private static double Pct(double v)
        {
            return Math.Round(Math.Max(0, Math.Min(1, v)) * 1000) / 10;
        }

        private static bool IsUserType(Type t)
        {
            string asm = t.Assembly.GetName().Name;
            return !(asm.StartsWith("System", StringComparison.Ordinal) || asm == "mscorlib" ||
                     asm.StartsWith("Microsoft.", StringComparison.Ordinal));
        }

        private static string PathOf(Hit h)
        {
            var segs = new List<string>();
            for (Control c = h.Control; c != null; c = c.Parent)
            {
                string s;
                if (!string.IsNullOrEmpty(c.Name)) s = c.Name;
                else
                {
                    s = c.GetType().Name;
                    if (c.Parent != null) s += "[" + c.Parent.Controls.GetChildIndex(c).ToString(CultureInfo.InvariantCulture) + "]";
                }
                segs.Add(s);
            }
            segs.Reverse();
            if (segs.Count > 10) segs.RemoveRange(1, segs.Count - 10);
            string path = string.Join(" > ", segs.ToArray());
            if (h.Item != null) path += " > " + (string.IsNullOrEmpty(h.Item.Name) ? h.Item.GetType().Name : h.Item.Name);
            if (h.Index >= 0) path += "[" + h.Index.ToString(CultureInfo.InvariantCulture) + "]";
            return path;
        }

        private static bool IsTextInput(Control c)
        {
            return c is TextBoxBase || c is ComboBox || c is UpDownBase || c is DateTimePicker;
        }

        private static string TextOf(Hit h)
        {
            if (h.Item != null) return ReviewCore.Clip(h.Item.Text, 80) ?? ReviewCore.Clip(h.Item.ToolTipText, 80);
            Control c = h.Control;
            if (IsTextInput(c))
            {
                // never read typed values
                string hint = !string.IsNullOrEmpty(c.AccessibleName) ? c.AccessibleName : c.AccessibleDescription;
                return "[" + c.GetType().Name + "]" + (string.IsNullOrEmpty(hint) ? "" : " " + ReviewCore.Clip(hint, 60));
            }
            if (c is DataGridView) return "[DataGridView]" + (h.Cell != null ? " cell " + h.Cell : "");
            var lb = c as ListBox;
            if (lb != null && h.Index >= 0) return ReviewCore.Clip(lb.GetItemText(lb.Items[h.Index]), 80);
            var lv = c as ListView;
            if (lv != null && h.Index >= 0) return ReviewCore.Clip(lv.Items[h.Index].Text, 80);
            return ReviewCore.Clip(c.Text, 80) ?? (string.IsNullOrEmpty(c.AccessibleName) ? null : ReviewCore.Clip(c.AccessibleName, 80));
        }

        private static List<KeyValuePair<string, object>> StateOf(Hit h)
        {
            var s = new List<KeyValuePair<string, object>>();
            Control c = h.Control;
            if (h.Item != null)
            {
                s.Add(new KeyValuePair<string, object>("enabled", h.Item.Enabled));
                var mi = h.Item as ToolStripMenuItem;
                if (mi != null && mi.Checked) s.Add(new KeyValuePair<string, object>("checked", true));
                var tb = h.Item as ToolStripButton;
                if (tb != null && tb.CheckOnClick) s.Add(new KeyValuePair<string, object>("checked", tb.Checked));
                return s;
            }
            s.Add(new KeyValuePair<string, object>("enabled", c.Enabled));
            if (c.Focused || c.ContainsFocus) s.Add(new KeyValuePair<string, object>("focused", true));
            var cb = c as CheckBox;
            if (cb != null) s.Add(new KeyValuePair<string, object>("checked", cb.CheckState == CheckState.Indeterminate ? (object)"indeterminate" : cb.Checked));
            var rb = c as RadioButton;
            if (rb != null) s.Add(new KeyValuePair<string, object>("checked", rb.Checked));
            var page = c as TabPage;
            var tabs = page != null ? page.Parent as TabControl : null;
            if (tabs != null) s.Add(new KeyValuePair<string, object>("selected", tabs.SelectedTab == page));
            var lb = c as ListBox;
            if (lb != null && h.Index >= 0) s.Add(new KeyValuePair<string, object>("selected", lb.GetSelected(h.Index)));
            var lv = c as ListView;
            if (lv != null && h.Index >= 0) s.Add(new KeyValuePair<string, object>("selected", lv.Items[h.Index].Selected));
            var tb2 = c as TextBoxBase;
            if (tb2 != null && tb2.ReadOnly) s.Add(new KeyValuePair<string, object>("readOnly", true));
            return s;
        }

        // ---------- spec label view (Ctrl+Alt+Shift+T, references/spec-labels-and-mentions.md section 2) ----------
        internal const int MaxLabels = 300;
        private static bool _labels;
        private static Timer _labelTimer;
        private static readonly List<SpecLabelsForm> LabelForms = new List<SpecLabelsForm>();

        /// <summary>True while the spec label view is on (independent of review mode).</summary>
        public static bool LabelsVisible { get { return _labels; } }

        public static void ToggleLabels()
        {
            if (_labels) HideLabels(); else ShowLabels();
        }

        public static void ShowLabels()
        {
            if (_labels) return;
            _labels = true;
            SpecMap.Refresh(); // re-read the spec-map when the file changed
            _labelTimer = new Timer { Interval = 500 }; // max 2 refreshes/s
            _labelTimer.Tick += OnLabelTimer;
            _labelTimer.Start();
            int shown = RefreshLabels();
            Toast("라벨 보기 ON — " + shown.ToString(CultureInfo.InvariantCulture) + "개 · " +
                  (SpecMap.Count > 0 ? "spec-map " + SpecMap.Count.ToString(CultureInfo.InvariantCulture) + "개" : "spec-map 없음 (ID만 표시)") +
                  " (Ctrl+Alt+Shift+T: 끄기)");
        }

        /// <summary>Closes every label window and stops the refresh timer.</summary>
        public static void HideLabels()
        {
            _labels = false;
            if (_labelTimer != null)
            {
                _labelTimer.Stop();
                _labelTimer.Tick -= OnLabelTimer;
                _labelTimer.Dispose();
                _labelTimer = null;
            }
            foreach (SpecLabelsForm f in LabelForms) if (!f.IsDisposed) f.Dispose();
            LabelForms.Clear();
        }

        /// <summary>Label texts currently drawn (tests, diagnostics).</summary>
        internal static List<string> LabelTexts()
        {
            var list = new List<string>();
            foreach (SpecLabelsForm f in LabelForms) if (!f.IsDisposed) list.AddRange(f.Texts);
            return list;
        }

        internal static int LabelFormCount { get { return LabelForms.Count; } }

        /// <summary>Spec owners not drawn because of the 300 cap (shown as +N).</summary>
        internal static int LabelOverflow()
        {
            int n = 0;
            foreach (SpecLabelsForm f in LabelForms) if (!f.IsDisposed) n += f.Overflow;
            return n;
        }

        private static void OnLabelTimer(object sender, EventArgs e)
        {
            if (!_labels || (_instance != null && _instance._suspended)) return;
            RefreshLabels();
        }

        /// <summary>One click-through window over the client area of each visible form of this thread; returns the number of labels drawn.</summary>
        internal static int RefreshLabels()
        {
            if (!_labels) return 0;
            SpecMap.Refresh();
            var forms = new List<Form>();
            foreach (Form f in Application.OpenForms) forms.Add(f); // copy: showing a label window changes OpenForms
            var targets = new List<Form>();
            foreach (Form f in forms)
            {
                if (f.IsDisposed || f.InvokeRequired || !f.IsHandleCreated || IsOurs(f.Handle)) continue;
                if (!f.Visible || !f.TopLevel || f.IsMdiChild || f.WindowState == FormWindowState.Minimized) continue;
                targets.Add(f);
            }
            for (int i = LabelForms.Count - 1; i >= 0; i--)
            {
                SpecLabelsForm lf = LabelForms[i];
                if (lf.IsDisposed || !targets.Contains(lf.Target))
                {
                    if (!lf.IsDisposed) lf.Dispose();
                    LabelForms.RemoveAt(i);
                }
            }
            int budget = MaxLabels, shown = 0;
            foreach (Form target in targets)
            {
                SpecLabelsForm lf = null;
                foreach (SpecLabelsForm x in LabelForms) if (x.Target == target) { lf = x; break; }
                Rectangle client = target.RectangleToScreen(target.ClientRectangle);
                var boxes = new List<Rectangle>();
                var texts = new List<string>();
                int total = 0;
                string own = ReviewCore.ToSpecId(target.Name);
                if (own != null && client.Width > 0 && client.Height > 0)
                {
                    total++;
                    if (boxes.Count < budget) { boxes.Add(client); texts.Add(ReviewCore.SpecLabelText(own)); }
                }
                CollectSpecOwners(target, client, boxes, texts, ref total, budget, 0);
                if (lf == null)
                {
                    if (total == 0) continue;
                    lf = new SpecLabelsForm(target);
                    LabelForms.Add(lf);
                }
                lf.ShowItems(client, boxes, texts, total - boxes.Count);
                budget -= boxes.Count;
                shown += boxes.Count;
            }
            return shown;
        }

        /// <summary>Controls and ToolStrip items whose own Name is a spec ID, visible inside every parent's client area (screen px).</summary>
        private static void CollectSpecOwners(Control parent, Rectangle clip, List<Rectangle> boxes, List<string> texts, ref int total, int budget, int depth)
        {
            if (depth > 64) return;
            foreach (Control c in parent.Controls)
            {
                if (!c.Visible) continue;
                Rectangle r = parent.RectangleToScreen(c.Bounds);
                if (!r.IntersectsWith(clip)) continue; // scrolled out or clipped: children are hidden too
                string spec = ReviewCore.ToSpecId(c.Name);
                if (spec != null && r.Width > 0 && r.Height > 0)
                {
                    total++;
                    if (boxes.Count < budget) { boxes.Add(r); texts.Add(ReviewCore.SpecLabelText(spec)); }
                }
                var strip = c as ToolStrip;
                if (strip != null)
                {
                    foreach (ToolStripItem item in strip.Items)
                    {
                        string s = ReviewCore.ToSpecId(item.Name);
                        if (s == null || !item.Visible || item.Placement != ToolStripItemPlacement.Main) continue;
                        Rectangle ir = strip.RectangleToScreen(item.Bounds);
                        if (ir.Width <= 0 || ir.Height <= 0 || !ir.IntersectsWith(clip)) continue;
                        total++;
                        if (boxes.Count < budget) { boxes.Add(ir); texts.Add(ReviewCore.SpecLabelText(s)); }
                    }
                }
                if (c.HasChildren)
                {
                    Rectangle inner = Rectangle.Intersect(clip, c.RectangleToScreen(c.ClientRectangle));
                    if (inner.Width > 0 && inner.Height > 0) CollectSpecOwners(c, inner, boxes, texts, ref total, budget, depth + 1);
                }
            }
        }

        // ---------- UI ----------
        private static string AskComment(ReviewPin pin, Control owner)
        {
            using (var f = new Form())
            {
                f.Text = "리뷰 코멘트 — " + (pin.Get("specId") ?? pin.Get("componentHint") ?? "컨트롤");
                f.StartPosition = FormStartPosition.CenterParent;
                f.Size = new Size(480, 300);
                f.MinimumSize = new Size(320, 200);
                f.MinimizeBox = false;
                f.MaximizeBox = false;
                f.ShowInTaskbar = false;
                f.KeyPreview = true;
                f.Tag = HighlightForm.OverlayTag;
                var details = new StringBuilder();
                details.Append(pin.Get("specId") ?? "(spec ID 없음)");
                if (pin.Get("componentHint") != null) details.Append("  ·  ").Append(pin.Get("componentHint"));
                string spec = ReviewCore.SpecSummary(pin.Get("specId"));
                if (spec != null) details.Append("\r\n설계서: ").Append(spec);
                if (pin.Get("textSnippet") != null) details.Append("\r\n\"").Append(pin.Get("textSnippet")).Append('"');
                var box = new TextBox { Multiline = true, AcceptsReturn = true, ScrollBars = ScrollBars.Vertical, Dock = DockStyle.Fill };
                box.Font = new Font(f.Font.FontFamily, 10f);
                var info = new Label { Dock = DockStyle.Top, AutoSize = false, Height = spec != null ? 80 : 48, Text = details.ToString(), ForeColor = Color.DimGray, Padding = new Padding(0, 0, 0, 6), UseMnemonic = false };
                var panel = new FlowLayoutPanel { Dock = DockStyle.Bottom, FlowDirection = FlowDirection.RightToLeft, Height = 40, Padding = new Padding(0, 6, 0, 0) };
                var cancel = new Button { Text = "취소 (Esc)", DialogResult = DialogResult.Cancel, AutoSize = true };
                var save = new Button { Text = "저장 (Ctrl+Enter)", AutoSize = true };
                panel.Controls.Add(cancel);
                panel.Controls.Add(save);
                f.Padding = new Padding(12);
                f.Controls.Add(box);   // Fill first so Top/Bottom dock around it
                f.Controls.Add(panel);
                f.Controls.Add(info);
                f.CancelButton = cancel;
                string result = null;
                Action commit = () =>
                {
                    if (box.Text.Trim().Length == 0) { box.Focus(); return; }
                    result = box.Text.Trim();
                    f.DialogResult = DialogResult.OK;
                };
                save.Click += (s, e) => commit();
                f.KeyDown += (s, e) =>
                {
                    if (e.KeyCode == Keys.Enter && e.Control) { e.Handled = true; e.SuppressKeyPress = true; commit(); }
                };
                f.Shown += (s, e) => box.Focus();
                f.ShowDialog(owner);
                return result;
            }
        }

        private static void CopyToClipboard(string text)
        {
            for (int i = 0; i < 5; i++)
            {
                try { Clipboard.SetText(text); return; }
                catch (ExternalException) { System.Threading.Thread.Sleep(80); }
            }
        }

        private static void Toast(string text)
        {
            try
            {
                Form anchor = Form.ActiveForm;
                var tip = new ToastForm(text);
                Rectangle area = anchor != null && anchor.WindowState != FormWindowState.Minimized
                    ? anchor.Bounds
                    : Screen.PrimaryScreen.WorkingArea;
                tip.Location = new Point(area.Left + (area.Width - tip.Width) / 2, area.Bottom - tip.Height - 48);
                tip.Show();
                var timer = new Timer { Interval = 2400 };
                timer.Tick += (s, e) => { timer.Stop(); timer.Dispose(); tip.Close(); };
                timer.Start();
            }
            catch (Exception) { /* a toast must never break the app */ }
        }
    }

    internal sealed class HighlightForm : Form
    {
        internal static readonly object OverlayTag = new object();
        private static readonly Color Accent = Color.FromArgb(0xFF, 0x3B, 0x6B);
        private const int WS_EX_TRANSPARENT = 0x20;
        private const int WS_EX_TOOLWINDOW = 0x80;
        private const int WS_EX_LAYERED = 0x80000;
        private const int WS_EX_NOACTIVATE = 0x8000000;
        private Rectangle _box;
        private Rectangle _labelBox;
        private string _label = "";

        public HighlightForm()
        {
            FormBorderStyle = FormBorderStyle.None;
            ShowInTaskbar = false;
            StartPosition = FormStartPosition.Manual;
            BackColor = Color.Magenta;
            TransparencyKey = Color.Magenta;
            TopMost = true;
            DoubleBuffered = true;
            Tag = OverlayTag;
        }

        protected override bool ShowWithoutActivation { get { return true; } }

        protected override CreateParams CreateParams
        {
            get
            {
                CreateParams cp = base.CreateParams;
                cp.ExStyle |= WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_LAYERED | WS_EX_NOACTIVATE;
                return cp;
            }
        }

        public void ShowAt(Rectangle target, string label)
        {
            _label = label ?? "";
            Size text = TextRenderer.MeasureText(_label, Font);
            int labelH = text.Height + 4;
            Rectangle frame = Rectangle.Inflate(target, 2, 2);
            bool above = frame.Top - labelH >= SystemInformation.VirtualScreen.Top;
            var labelRect = new Rectangle(frame.Left, above ? frame.Top - labelH : frame.Bottom, text.Width + 10, labelH);
            Rectangle outer = Rectangle.Union(frame, labelRect);
            _box = new Rectangle(frame.Left - outer.Left, frame.Top - outer.Top, frame.Width, frame.Height);
            _labelBox = new Rectangle(labelRect.Left - outer.Left, labelRect.Top - outer.Top, labelRect.Width, labelRect.Height);
            Bounds = outer;
            if (!Visible) Show();
            Invalidate();
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            e.Graphics.Clear(Color.Magenta);
            using (var pen = new Pen(Accent, 2))
                e.Graphics.DrawRectangle(pen, _box.X + 1, _box.Y + 1, Math.Max(0, _box.Width - 2), Math.Max(0, _box.Height - 2));
            if (_label.Length == 0) return;
            using (var brush = new SolidBrush(Accent)) e.Graphics.FillRectangle(brush, _labelBox);
            TextRenderer.DrawText(e.Graphics, _label, Font, _labelBox, Color.White, Accent,
                TextFormatFlags.VerticalCenter | TextFormatFlags.HorizontalCenter | TextFormatFlags.NoPrefix);
        }
    }

    /// <summary>Spec label view over one form's client area: dashed outline + "ID · label" tag per control. Click-through.</summary>
    internal sealed class SpecLabelsForm : Form
    {
        private static readonly Color LineColor = Color.FromArgb(0x25, 0x63, 0xEB);
        private static readonly Color LabelColor = Color.FromArgb(0x1D, 0x4E, 0xD8);
        private const int WS_EX_TRANSPARENT = 0x20;
        private const int WS_EX_TOOLWINDOW = 0x80;
        private const int WS_EX_LAYERED = 0x80000;
        private const int WS_EX_NOACTIVATE = 0x8000000;
        private readonly Font _labelFont = new Font("Segoe UI", 11f, GraphicsUnit.Pixel);
        private List<Rectangle> _boxes = new List<Rectangle>();
        private List<string> _texts = new List<string>();
        private int _overflow;

        public SpecLabelsForm(Form target)
        {
            Target = target;
            FormBorderStyle = FormBorderStyle.None;
            ShowInTaskbar = false;
            StartPosition = FormStartPosition.Manual;
            BackColor = Color.Magenta;
            TransparencyKey = Color.Magenta;
            DoubleBuffered = true;
            Tag = HighlightForm.OverlayTag;
            Owner = target; // stays just above its form (not above other apps), hides when the form is minimized
        }

        internal Form Target { get; private set; }

        internal List<string> Texts { get { return _texts; } }

        internal int Overflow { get { return _overflow; } }

        protected override bool ShowWithoutActivation { get { return true; } }

        protected override CreateParams CreateParams
        {
            get
            {
                CreateParams cp = base.CreateParams;
                cp.ExStyle |= WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_LAYERED | WS_EX_NOACTIVATE;
                return cp;
            }
        }

        /// <summary>client: the target's client area on screen; boxes: screen rectangles.</summary>
        internal void ShowItems(Rectangle client, List<Rectangle> boxes, List<string> texts, int overflow)
        {
            var local = new List<Rectangle>(boxes.Count);
            foreach (Rectangle r in boxes) local.Add(new Rectangle(r.X - client.X, r.Y - client.Y, r.Width, r.Height));
            bool same = Bounds == client && overflow == _overflow && local.Count == _boxes.Count;
            for (int i = 0; same && i < local.Count; i++) same = local[i] == _boxes[i] && texts[i] == _texts[i];
            _boxes = local;
            _texts = texts;
            _overflow = overflow;
            if (local.Count == 0 && overflow == 0)
            {
                if (Visible) Hide();
                return;
            }
            if (Bounds != client) Bounds = client;
            if (!Visible) Show();
            if (!same) Invalidate();
        }

        protected override void OnPaint(PaintEventArgs e)
        {
            Graphics g = e.Graphics;
            g.Clear(Color.Magenta);
            const TextFormatFlags flags = TextFormatFlags.NoPrefix | TextFormatFlags.SingleLine | TextFormatFlags.NoPadding;
            using (var pen = new Pen(LineColor, 1) { DashStyle = DashStyle.Dash })
            using (var bg = new SolidBrush(LabelColor))
            {
                for (int i = 0; i < _boxes.Count; i++)
                {
                    Rectangle r = _boxes[i];
                    g.DrawRectangle(pen, r.X, r.Y, Math.Max(0, r.Width - 1), Math.Max(0, r.Height - 1));
                    Size text = TextRenderer.MeasureText(g, _texts[i], _labelFont, Size.Empty, flags);
                    int h = text.Height + 2;
                    int top = r.Y - h >= 0 ? r.Y - h : r.Y; // above the control, inside when there is no room
                    var label = new Rectangle(r.X, top, text.Width + 8, h);
                    g.FillRectangle(bg, label);
                    TextRenderer.DrawText(g, _texts[i], _labelFont, new Point(label.X + 4, label.Y + 1), Color.White, LabelColor, flags);
                }
                if (_overflow > 0)
                {
                    string more = "+" + _overflow.ToString(CultureInfo.InvariantCulture);
                    Size text = TextRenderer.MeasureText(g, more, _labelFont, Size.Empty, flags);
                    var label = new Rectangle(Math.Max(0, ClientSize.Width - text.Width - 12), Math.Max(0, ClientSize.Height - text.Height - 6), text.Width + 8, text.Height + 2);
                    g.FillRectangle(bg, label);
                    TextRenderer.DrawText(g, more, _labelFont, new Point(label.X + 4, label.Y + 1), Color.White, LabelColor, flags);
                }
            }
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing) _labelFont.Dispose();
            base.Dispose(disposing);
        }
    }

    internal sealed class ToastForm : Form
    {
        public ToastForm(string text)
        {
            FormBorderStyle = FormBorderStyle.None;
            ShowInTaskbar = false;
            StartPosition = FormStartPosition.Manual;
            TopMost = true;
            BackColor = Color.FromArgb(0x1D, 0x1F, 0x23);
            Tag = HighlightForm.OverlayTag;
            var label = new Label { Text = text, ForeColor = Color.White, AutoSize = true, Padding = new Padding(12, 8, 12, 8), Font = new Font(Font.FontFamily, 10f) };
            Controls.Add(label);
            Size pref = label.GetPreferredSize(Size.Empty);
            ClientSize = new Size(pref.Width, pref.Height);
        }

        protected override bool ShowWithoutActivation { get { return true; } }
    }
}
#endif
