// DevReviewOverlay.Wpf.cs - Figma-style click-to-review for WPF apps. DEBUG ONLY.
// Skill: storyboard-to-screen-review v3.1.0. Needs ../dotnet/DevReviewCore.cs. Copy both verbatim.
// Install once on the UI thread, e.g. in App.OnStartup:
//     #if DEBUG
//     DevTools.Review.WpfReviewOverlay.Install();
//     #endif
// Use: Ctrl+Alt+Shift+R toggles review mode -> click an element -> comment (Ctrl+Enter saves) -> Esc leaves.
// Ctrl+Alt+Shift+T toggles the spec label view (ID · label from .review/spec-map.tsv on every element that owns a spec ID).
// Pins: clipboard (Markdown) + <project>/.review/pins.md and pins.jsonl.
// Spec ID slot: AutomationProperties.AutomationId="SCR01-BTN-SUBMIT" (x:Name="SCR01_BTN_SUBMIT" also works).
// Requires .NET Framework 4.6.2+ or .NET Core 3.1+/.NET 5+ (UseWPF). C# 7.3 compatible.
// Release-scan marker: VISUAL_REVIEW_OVERLAY_SENTINEL
#if DEBUG
#pragma warning disable // also silences nullable warnings; no #nullable here so C# 7.3 on .NET Core/5+ compiles

namespace DevTools.Review
{
    // usings inside the namespace win over global usings (e.g. System.Windows.Forms in mixed projects)
    using System;
    using System.Collections.Generic;
    using System.Diagnostics;
    using System.Globalization;
    using System.Text;
    using System.Windows;
    using System.Windows.Automation;
    using System.Windows.Controls;
    using System.Windows.Controls.Primitives;
    using System.Windows.Data;
    using System.Windows.Documents;
    using System.Windows.Input;
    using System.Windows.Media;
    using System.Windows.Media.Media3D;
    using System.Windows.Navigation;
    using System.Windows.Threading;

    public static class WpfReviewOverlay
    {
        private static readonly object OverlayTag = new object();
        private static bool _installed;
        private static bool _active;
        private static bool _suspended;
        private static bool _hoverQueued;
        private static UIElement _hoverRoot;
        private static Point _hoverPoint;
        private static DependencyObject _hoverTarget;
        private static HighlightAdorner _adorner;

        /// <summary>Replaces the comment window (tests, automation). Return null to cancel the pin.</summary>
        internal static Func<ReviewPin, string> CommentProvider;

        public static bool IsActive { get { return _active; } }

        public static void Install()
        {
            if (_installed) return;
            _installed = true;
            InputManager.Current.PreProcessInput += OnPreProcessInput;
            Debug.WriteLine("[" + ReviewCore.Sentinel + "] WPF review overlay v" + ReviewCore.Version +
                            " installed. Ctrl+Alt+Shift+R toggles review mode. Pins: " + ReviewCore.ProjectRoot + "\\.review");
        }

        public static void Uninstall()
        {
            if (!_installed) return;
            Disable();
            HideLabels();
            InputManager.Current.PreProcessInput -= OnPreProcessInput;
            _installed = false;
        }

        public static void Toggle()
        {
            if (_active) Disable(); else Enable();
        }

        public static void Enable()
        {
            _active = true;
            SpecMap.Refresh();
            Mouse.OverrideCursor = Cursors.Cross;
            if (_watch == null)
            {
                _watch = new DispatcherTimer(DispatcherPriority.Background) { Interval = TimeSpan.FromMilliseconds(200) };
                _watch.Tick += (s, e) => CheckTarget();
            }
            _watch.Start();
            Toast("리뷰 모드 ON — 요소를 클릭하세요 (Esc: 끄기)");
        }

        public static void Disable()
        {
            _active = false;
            _hoverTarget = null;
            if (_watch != null) _watch.Stop();
            Mouse.OverrideCursor = null;
            SetHighlight(null);
        }

        private static DispatcherTimer _watch;

        // hide the border when the hovered element or its window hides, closes or navigates away
        private static void CheckTarget()
        {
            if (_suspended || _adorner == null) return;
            UIElement t = _adorner.AdornedElement;
            if (t != null && t.IsVisible && PresentationSource.FromVisual(t) != null) return;
            SetHighlight(null);
            _hoverTarget = null;
        }

        // ---------- input interception ----------
        private static void OnPreProcessInput(object sender, PreProcessInputEventArgs e)
        {
            InputEventArgs input = e.StagingItem.Input;
            RoutedEvent re = input.RoutedEvent;
            if (re == Keyboard.PreviewKeyDownEvent)
            {
                var k = input as KeyEventArgs;
                if (k == null || _suspended) return;
                Key key = k.Key == Key.System ? k.SystemKey : k.Key;
                const ModifierKeys all = ModifierKeys.Control | ModifierKeys.Alt | ModifierKeys.Shift;
                if ((key == Key.R || key == Key.T) && (Keyboard.Modifiers & all) == all)
                {
                    e.Cancel();
                    if (key == Key.R) Toggle(); else ToggleLabels();
                }
                else if (_active && key == Key.Escape)
                {
                    e.Cancel();
                    Disable();
                }
                return;
            }
            if (!_active || _suspended) return;
            if (re == Mouse.PreviewMouseMoveEvent)
            {
                var mm = input as MouseEventArgs;
                if (mm != null) QueueHover(mm);
                return;
            }
            if (re == Mouse.PreviewMouseDownEvent || re == Mouse.PreviewMouseUpEvent)
            {
                // Cancelled staging items are never routed: no Click, focus change, drag or context menu.
                e.Cancel();
                var mb = input as MouseButtonEventArgs;
                if (mb == null || re != Mouse.PreviewMouseDownEvent || mb.ChangedButton != MouseButton.Left) return;
                UIElement root = RootOf(mb.MouseDevice);
                if (root == null || IsOurs(root)) return;
                Point pt = mb.GetPosition(root);
                Dispatcher.CurrentDispatcher.BeginInvoke(DispatcherPriority.Input, new Action(() => Pick(root, pt)));
            }
        }

        private static UIElement RootOf(MouseDevice device)
        {
            PresentationSource src = device != null ? device.ActiveSource : null;
            return src != null ? src.RootVisual as UIElement : null;
        }

        private static bool IsOurs(UIElement root)
        {
            var w = root as Window;
            return w != null && ReferenceEquals(w.Tag, OverlayTag);
        }

        private static void QueueHover(MouseEventArgs m)
        {
            UIElement root = RootOf(m.MouseDevice);
            if (root == null || IsOurs(root)) return;
            _hoverRoot = root;
            _hoverPoint = m.GetPosition(root);
            if (_hoverQueued) return;
            _hoverQueued = true;
            Dispatcher.CurrentDispatcher.BeginInvoke(DispatcherPriority.Background, new Action(() =>
            {
                _hoverQueued = false;
                if (!_active || _suspended || _hoverRoot == null) return;
                DependencyObject t = FindTarget(_hoverRoot, _hoverPoint);
                if (t == _hoverTarget) return;
                _hoverTarget = t;
                SetHighlight(t);
            }));
        }

        private static void Pick(UIElement root, Point rootPoint)
        {
            if (!_active || _suspended) return;
            DependencyObject target = FindTarget(root, rootPoint);
            var targetUi = target as UIElement;
            if (targetUi == null) return;
            Point? inTarget = null;
            try { inTarget = root.TranslatePoint(rootPoint, targetUi); } catch (InvalidOperationException) { }
            ReviewPin pin = BuildPin(target, inTarget);
            _suspended = true;
            Mouse.OverrideCursor = null;
            SetHighlight(target);
            try
            {
                string comment = CommentProvider != null ? CommentProvider(pin) : AskComment(pin, OwnerWindow(target));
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
                _hoverTarget = null;
                SetHighlight(null);
                if (_active) Mouse.OverrideCursor = Cursors.Cross;
            }
        }

        // ---------- targeting ----------
        /// <summary>Innermost element under rootPoint as written in XAML (template parts are skipped; disabled elements count).</summary>
        internal static DependencyObject FindTarget(UIElement root, Point rootPoint)
        {
            DependencyObject hit = null;
            VisualTreeHelper.HitTest(root,
                d => d is HighlightAdorner || d is SpecLabelsAdorner ? HitTestFilterBehavior.ContinueSkipSelfAndChildren : HitTestFilterBehavior.Continue,
                r => { hit = r.VisualHit; return HitTestResultBehavior.Stop; },
                new PointHitTestParameters(rootPoint));
            DependencyObject cur = hit;
            for (int guard = 0; cur != null && guard < 200; guard++)
            {
                var fe = cur as FrameworkElement;
                if (fe == null || IsFrameworkInternal(cur)) { cur = VisualParent(cur) ?? LogicalTreeHelper.GetParent(cur); continue; }
                if (IsTemplatePart(cur)) { cur = fe.TemplatedParent; continue; }
                break;
            }
            return cur;
        }

        private static bool IsTemplatePart(DependencyObject d)
        {
            var fe = d as FrameworkElement;
            if (fe == null || fe.TemplatedParent == null) return false;
            var cp = fe.TemplatedParent as ContentPresenter;
            if (cp != null) return cp.Content is string; // auto-generated text for string content; DataTemplate content is kept
            return true; // part of a ControlTemplate
        }

        private static bool IsFrameworkInternal(DependencyObject d)
        {
            Type t = d.GetType();
            if (t.IsPublic || t.IsNestedPublic) return false;
            string asm = t.Assembly.GetName().Name;
            return asm.StartsWith("Presentation", StringComparison.Ordinal) || asm == "WindowsBase";
        }

        private static DependencyObject VisualParent(DependencyObject d)
        {
            return d is Visual || d is Visual3D ? VisualTreeHelper.GetParent(d) : null;
        }

        /// <summary>Ancestor chain [d, parent, ...]: visual tree first, logical tree as a bridge (popups, menus, tooltips).</summary>
        private static List<DependencyObject> Chain(DependencyObject start, int max)
        {
            var list = new List<DependencyObject>();
            var seen = new HashSet<DependencyObject>();
            DependencyObject cur = start;
            DependencyObject bridge = null;
            while (cur != null && list.Count < max && seen.Add(cur))
            {
                list.Add(cur);
                DependencyObject vp = VisualParent(cur);
                DependencyObject lp = LogicalTreeHelper.GetParent(cur);
                if (lp != null && lp != vp) bridge = lp; // e.g. Popup.Child -> Popup
                DependencyObject next = vp ?? lp;
                if (next == null)
                {
                    var fe = cur as FrameworkElement;
                    if (fe != null) next = fe.TemplatedParent;
                }
                if (next == null)
                {
                    if (cur is ContextMenu) next = ((ContextMenu)cur).PlacementTarget;
                    else if (cur is ToolTip) next = ((ToolTip)cur).PlacementTarget;
                    else if (cur is Popup) next = ((Popup)cur).PlacementTarget;
                }
                if (next == null && bridge != null && !seen.Contains(bridge)) { next = bridge; bridge = null; }
                cur = next;
            }
            return list;
        }

        private static string SpecOf(DependencyObject d, out string nativeId, out string attr)
        {
            nativeId = AutomationProperties.GetAutomationId(d);
            attr = "AutomationId";
            string spec = ReviewCore.ToSpecId(nativeId);
            if (spec != null) return spec;
            var fe = d as FrameworkElement;
            nativeId = fe != null ? fe.Name : null;
            attr = "x:Name";
            spec = ReviewCore.ToSpecId(nativeId);
            if (spec != null) return spec;
            nativeId = null;
            attr = null;
            return null;
        }

        private static int ItemIndex(DependencyObject d)
        {
            try
            {
                ItemsControl owner = ItemsControl.ItemsControlFromItemContainer(d);
                return owner != null ? owner.ItemContainerGenerator.IndexFromContainer(d) : -1;
            }
            catch (Exception) { return -1; }
        }

        // ---------- pin ----------
        internal static ReviewPin BuildPin(DependencyObject target, Point? pointInTarget)
        {
            var pin = new ReviewPin();
            pin["pinId"] = null;
            pin["status"] = "open";
            pin["platform"] = "wpf";
            pin["comment"] = null;

            List<DependencyObject> chain = Chain(target, 200);
            DependencyObject owner = null;
            int ownerAt = -1;
            string specId = null, nativeId = null, attr = null;
            for (int i = 0; i < chain.Count; i++)
            {
                specId = SpecOf(chain[i], out nativeId, out attr);
                if (specId != null) { owner = chain[i]; ownerAt = i; break; }
            }
            pin["specId"] = specId;
            if (owner != null)
            {
                pin["specIdAttr"] = attr;
                pin["specIdFrom"] = ownerAt == 0 ? "self" : "ancestor";
            }
            ReviewCore.AddSpecInfo(pin); // specLabel / specBehavior from .review/spec-map.tsv
            int limit = Math.Min(chain.Count, (ownerAt >= 0 ? ownerAt : 0) + 16);
            for (int i = 0; i < limit; i++)
            {
                int idx = ItemIndex(chain[i]);
                if (idx >= 0) { pin["specIndex"] = idx.ToString(CultureInfo.InvariantCulture); break; }
            }
            if (nativeId == null)
            {
                string aid = AutomationProperties.GetAutomationId(target);
                var tfe = target as FrameworkElement;
                nativeId = !string.IsNullOrEmpty(aid) ? aid : (tfe != null && !string.IsNullOrEmpty(tfe.Name) ? tfe.Name : null);
            }
            pin["nativeId"] = nativeId;
            pin["componentHint"] = ComponentHint(target, chain);
            pin["source"] = SourceOf(target) ?? (owner != null && owner != target ? SourceOf(owner) : null);
            pin["selector"] = PathOf(chain);
            Window window = null;
            foreach (DependencyObject d in chain) { window = d as Window; if (window != null) break; }
            if (window == null) window = Window.GetWindow(target);
            if (window != null) pin["window"] = "\"" + (window.Title ?? "") + "\" (" + window.GetType().FullName + ")";
            pin["textSnippet"] = TextOf(target);

            var ui = target as UIElement;
            PresentationSource source = ui != null ? PresentationSource.FromVisual(ui) : null;
            if (ui != null && source != null && source.RootVisual != null)
            {
                var local = new Rect(ui.RenderSize);
                try
                {
                    Rect r = ui.TransformToAncestor(source.RootVisual).TransformBounds(local);
                    pin["boundingBox"] = ReviewCore.Obj("x", ReviewCore.R(r.X), "y", ReviewCore.R(r.Y), "width", ReviewCore.R(r.Width), "height", ReviewCore.R(r.Height));
                    pin["units"] = "dip";
                }
                catch (InvalidOperationException) { }
                try
                {
                    Point a = ui.PointToScreen(new Point(0, 0));
                    Point b = ui.PointToScreen(new Point(local.Width, local.Height));
                    pin["screenRect"] = ReviewCore.Obj("x", ReviewCore.R(Math.Min(a.X, b.X)), "y", ReviewCore.R(Math.Min(a.Y, b.Y)),
                        "width", ReviewCore.R(Math.Abs(b.X - a.X)), "height", ReviewCore.R(Math.Abs(b.Y - a.Y)));
                }
                catch (InvalidOperationException) { }
                pin["dpiScale"] = Math.Round(VisualTreeHelper.GetDpi(ui).DpiScaleX, 2);
                if (pointInTarget.HasValue && local.Width > 0 && local.Height > 0)
                    pin["clickPoint"] = ReviewCore.Obj("xPct", Pct(pointInTarget.Value.X / local.Width), "yPct", Pct(pointInTarget.Value.Y / local.Height));
            }
            pin["uiState"] = StateOf(target);
            var tfe2 = target as FrameworkElement;
            if (tfe2 != null && tfe2.DataContext != null) pin["viewModel"] = tfe2.DataContext.GetType().FullName;
            var bindings = BindingsOf(target);
            if (owner != null && owner != target)
                foreach (string b in BindingsOf(owner)) if (!bindings.Contains(b)) bindings.Add(b);
            if (bindings.Count > 0) pin["bindings"] = bindings;
            return pin;
        }

        private static double Pct(double v)
        {
            return Math.Round(Math.Max(0, Math.Min(1, v)) * 1000) / 10;
        }

        private static string ComponentHint(DependencyObject target, List<DependencyObject> chain)
        {
            var names = new List<string> { target.GetType().Name };
            for (int i = 1; i < chain.Count && names.Count < 3; i++)
            {
                DependencyObject d = chain[i];
                if (d is FrameworkElement && IsUserType(d.GetType())) names.Add(d.GetType().Name);
            }
            return string.Join(" < ", names.ToArray());
        }

        private static bool IsUserType(Type t)
        {
            string asm = t.Assembly.GetName().Name;
            return !(asm.StartsWith("Presentation", StringComparison.Ordinal) || asm.StartsWith("System", StringComparison.Ordinal) ||
                     asm == "WindowsBase" || asm == "mscorlib" || asm.StartsWith("Microsoft.", StringComparison.Ordinal) ||
                     asm.StartsWith("UIAutomation", StringComparison.Ordinal));
        }

        private static string PathOf(List<DependencyObject> chain)
        {
            var segs = new List<string>();
            foreach (DependencyObject d in chain)
            {
                if (!(d is FrameworkElement) || IsTemplatePart(d) || IsFrameworkInternal(d)) continue;
                string s = d.GetType().Name;
                string aid = AutomationProperties.GetAutomationId(d);
                string name = ((FrameworkElement)d).Name;
                if (!string.IsNullOrEmpty(aid)) s += "#" + aid;
                else if (!string.IsNullOrEmpty(name)) s += "#" + name;
                int idx = ItemIndex(d);
                if (idx >= 0) s += "[" + idx.ToString(CultureInfo.InvariantCulture) + "]";
                segs.Add(s);
                if (d is Window) break;
            }
            segs.Reverse();
            if (segs.Count > 10) segs.RemoveRange(1, segs.Count - 10);
            return string.Join(" > ", segs.ToArray());
        }

        private static string SourceOf(DependencyObject d)
        {
            try
            {
                // File + line when XAML source info is on (Visual Studio debugging, or ENABLE_XAML_DIAGNOSTICS_SOURCE_INFO=1 before start)
                var info = System.Windows.Diagnostics.VisualDiagnostics.GetXamlSourceInfo(d);
                if (info != null && info.SourceUri != null)
                {
                    string path = info.SourceUri.IsAbsoluteUri && info.SourceUri.IsFile ? ReviewCore.Relative(info.SourceUri.LocalPath) : info.SourceUri.ToString();
                    return path + (info.LineNumber > 0 ? ":" + info.LineNumber.ToString(CultureInfo.InvariantCulture) : "");
                }
            }
            catch (Exception) { }
            try
            {
                // Otherwise the XAML file the element was loaded from (no line number; BAML paths are lower-case)
                Uri baseUri = BaseUriHelper.GetBaseUri(d);
                if (baseUri != null)
                {
                    string s = Uri.UnescapeDataString(baseUri.IsAbsoluteUri ? baseUri.AbsolutePath : baseUri.OriginalString);
                    const string marker = ";component/";
                    int c = s.IndexOf(marker, StringComparison.OrdinalIgnoreCase);
                    if (c >= 0) return s.Substring(c + marker.Length) + " (" + s.Substring(0, c).TrimStart('/') + ")";
                    if (s.EndsWith(".xaml", StringComparison.OrdinalIgnoreCase)) return s.TrimStart('/');
                }
            }
            catch (Exception) { }
            return null;
        }

        private static bool IsTextInput(DependencyObject d)
        {
            return d is TextBoxBase || d is PasswordBox || d is ComboBox || d is DatePicker;
        }

        private static string TextOf(DependencyObject d)
        {
            if (IsTextInput(d)) return "[" + d.GetType().Name + "]" + Hint(d); // never read typed values
            var tb = d as TextBlock;
            if (tb != null) return ReviewCore.Clip(tb.Text, 80);
            var hcc = d as HeaderedContentControl;
            if (hcc != null && hcc.Header is string) return ReviewCore.Clip((string)hcc.Header, 80);
            var hic = d as HeaderedItemsControl;
            if (hic != null && hic.Header is string) return ReviewCore.Clip((string)hic.Header, 80);
            var cc = d as ContentControl;
            if (cc != null && cc.Content is string) return ReviewCore.Clip((string)cc.Content, 80);
            var sb = new StringBuilder();
            CollectText(d, sb, 0);
            string t = ReviewCore.Clip(sb.ToString(), 80);
            if (t != null) return t;
            string name = AutomationProperties.GetName(d);
            return string.IsNullOrEmpty(name) ? null : ReviewCore.Clip(name, 80);
        }

        private static void CollectText(DependencyObject d, StringBuilder sb, int depth)
        {
            if (sb.Length > 200 || depth > 40 || IsTextInput(d)) return;
            var tb = d as TextBlock;
            if (tb != null)
            {
                if (!string.IsNullOrWhiteSpace(tb.Text)) sb.Append(tb.Text).Append(' ');
                return;
            }
            if (!(d is Visual) && !(d is Visual3D)) return;
            int n = VisualTreeHelper.GetChildrenCount(d);
            for (int i = 0; i < n; i++) CollectText(VisualTreeHelper.GetChild(d, i), sb, depth + 1);
        }

        private static string Hint(DependencyObject d)
        {
            string h = AutomationProperties.GetName(d);
            if (string.IsNullOrEmpty(h)) h = AutomationProperties.GetHelpText(d);
            if (string.IsNullOrEmpty(h))
            {
                UIElement label = AutomationProperties.GetLabeledBy(d);
                if (label != null && !IsTextInput(label)) h = TextOf(label);
            }
            if (string.IsNullOrEmpty(h)) return "";
            return " " + ReviewCore.Clip(h, 60);
        }

        private static List<KeyValuePair<string, object>> StateOf(DependencyObject d)
        {
            var s = new List<KeyValuePair<string, object>>();
            var ui = d as UIElement;
            if (ui != null)
            {
                s.Add(new KeyValuePair<string, object>("enabled", ui.IsEnabled));
                if (ui.IsKeyboardFocusWithin) s.Add(new KeyValuePair<string, object>("focused", true));
                if (ui.Visibility != Visibility.Visible) s.Add(new KeyValuePair<string, object>("visibility", ui.Visibility.ToString()));
            }
            var toggle = d as ToggleButton;
            if (toggle != null) s.Add(new KeyValuePair<string, object>("checked", toggle.IsChecked.HasValue ? (object)toggle.IsChecked.Value : "indeterminate"));
            var lbi = d as ListBoxItem;
            if (lbi != null) s.Add(new KeyValuePair<string, object>("selected", lbi.IsSelected));
            var tvi = d as TreeViewItem;
            if (tvi != null)
            {
                s.Add(new KeyValuePair<string, object>("selected", tvi.IsSelected));
                s.Add(new KeyValuePair<string, object>("expanded", tvi.IsExpanded));
            }
            var tab = d as TabItem;
            if (tab != null) s.Add(new KeyValuePair<string, object>("selected", tab.IsSelected));
            var exp = d as Expander;
            if (exp != null) s.Add(new KeyValuePair<string, object>("expanded", exp.IsExpanded));
            var combo = d as ComboBox;
            if (combo != null) s.Add(new KeyValuePair<string, object>("dropDownOpen", combo.IsDropDownOpen));
            if (Validation.GetHasError(d)) s.Add(new KeyValuePair<string, object>("validationError", true));
            return s;
        }

        private static List<string> BindingsOf(DependencyObject d)
        {
            var list = new List<string>();
            LocalValueEnumerator en = d.GetLocalValueEnumerator();
            while (en.MoveNext())
            {
                DependencyProperty dp = en.Current.Property;
                BindingExpressionBase expr = BindingOperations.GetBindingExpressionBase(d, dp);
                if (expr == null) continue;
                var be = expr as BindingExpression;
                if (be != null)
                {
                    Binding b = be.ParentBinding;
                    string from = b.ElementName != null ? "#" + b.ElementName + "." : (b.RelativeSource != null ? "(" + b.RelativeSource.Mode + ")." : "");
                    list.Add(dp.Name + " <- " + from + (b.Path != null ? b.Path.Path : ""));
                    continue;
                }
                var mbe = expr as MultiBindingExpression;
                if (mbe != null)
                {
                    var parts = new List<string>();
                    foreach (BindingBase bb in mbe.ParentMultiBinding.Bindings)
                    {
                        var b = bb as Binding;
                        parts.Add(b != null && b.Path != null ? b.Path.Path : "?");
                    }
                    list.Add(dp.Name + " <- multi(" + string.Join(", ", parts.ToArray()) + ")");
                    continue;
                }
                list.Add(dp.Name + " <- " + expr.GetType().Name);
            }
            return list;
        }

        // ---------- spec label view (Ctrl+Alt+Shift+T, references/spec-labels-and-mentions.md section 2) ----------
        internal const int MaxLabels = 300;
        private static bool _labels;
        private static DispatcherTimer _labelTimer;
        private static readonly List<SpecLabelsAdorner> LabelAdorners = new List<SpecLabelsAdorner>();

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
            _labelTimer = new DispatcherTimer(DispatcherPriority.Background) { Interval = TimeSpan.FromMilliseconds(500) }; // max 2 refreshes/s
            _labelTimer.Tick += OnLabelTimer;
            _labelTimer.Start();
            int shown = RefreshLabels();
            Toast("라벨 보기 ON — " + shown.ToString(CultureInfo.InvariantCulture) + "개 · " +
                  (SpecMap.Count > 0 ? "spec-map " + SpecMap.Count.ToString(CultureInfo.InvariantCulture) + "개" : "spec-map 없음 (ID만 표시)") +
                  " (Ctrl+Alt+Shift+T: 끄기)");
        }

        /// <summary>Removes every label adorner and stops the refresh timer.</summary>
        public static void HideLabels()
        {
            _labels = false;
            if (_labelTimer != null)
            {
                _labelTimer.Stop();
                _labelTimer.Tick -= OnLabelTimer;
                _labelTimer = null;
            }
            foreach (SpecLabelsAdorner a in LabelAdorners) RemoveAdorner(a);
            LabelAdorners.Clear();
        }

        /// <summary>Label texts currently drawn (tests, diagnostics).</summary>
        internal static List<string> LabelTexts()
        {
            var list = new List<string>();
            foreach (SpecLabelsAdorner a in LabelAdorners) list.AddRange(a.Texts);
            return list;
        }

        internal static int LabelAdornerCount { get { return LabelAdorners.Count; } }

        /// <summary>Spec owners not drawn because of the 300 cap (shown as +N).</summary>
        internal static int LabelOverflow()
        {
            int n = 0;
            foreach (SpecLabelsAdorner a in LabelAdorners) n += a.Overflow;
            return n;
        }

        private static void OnLabelTimer(object sender, EventArgs e)
        {
            if (!_labels || _suspended) return;
            RefreshLabels();
        }

        private static void RemoveAdorner(Adorner a)
        {
            var layer = VisualTreeHelper.GetParent(a) as AdornerLayer;
            if (layer != null) layer.Remove(a);
        }

        /// <summary>One adorner per visible top-level window of this thread; returns the number of labels drawn.</summary>
        internal static int RefreshLabels()
        {
            if (!_labels) return 0;
            SpecMap.Refresh();
            var roots = new List<UIElement>();
            foreach (object o in PresentationSource.CurrentSources)
            {
                var src = o as PresentationSource;
                if (src == null || !src.CheckAccess() || src.IsDisposed) continue;
                Visual rv = src.RootVisual;
                var w = rv as Window;
                UIElement root;
                if (w != null)
                {
                    if (IsOurs(w) || !w.IsVisible || w.WindowState == WindowState.Minimized) continue;
                    root = w.Content as UIElement;
                }
                else root = rv as UIElement; // e.g. HwndSource without a Window (no adorner layer: skipped below)
                if (root != null && root.IsVisible && !roots.Contains(root)) roots.Add(root);
            }
            for (int i = LabelAdorners.Count - 1; i >= 0; i--)
            {
                SpecLabelsAdorner a = LabelAdorners[i];
                if (!roots.Contains(a.AdornedElement) || VisualTreeHelper.GetParent(a) == null)
                {
                    RemoveAdorner(a);
                    LabelAdorners.RemoveAt(i);
                }
            }
            int budget = MaxLabels, shown = 0;
            foreach (UIElement root in roots)
            {
                SpecLabelsAdorner a = null;
                foreach (SpecLabelsAdorner x in LabelAdorners) if (x.AdornedElement == root) { a = x; break; }
                if (a == null)
                {
                    AdornerLayer layer = AdornerLayer.GetAdornerLayer(root);
                    if (layer == null) continue;
                    a = new SpecLabelsAdorner(root);
                    layer.Add(a);
                    LabelAdorners.Add(a);
                }
                var boxes = new List<Rect>();
                var texts = new List<string>();
                int total = 0;
                CollectSpecOwners(root, root, new Rect(root.RenderSize), boxes, texts, ref total, budget, 0);
                a.Update(boxes, texts, total - boxes.Count);
                budget -= boxes.Count;
                shown += boxes.Count;
            }
            return shown;
        }

        /// <summary>Elements that own a spec ID themselves (AutomationId or x:Name), visible inside the window and every clipping ancestor.</summary>
        private static void CollectSpecOwners(UIElement root, DependencyObject d, Rect clip, List<Rect> boxes, List<string> texts, ref int total, int budget, int depth)
        {
            if (depth > 256 || !(d is Visual)) return;
            var ui = d as UIElement;
            if (ui != null)
            {
                if (!ui.IsVisible) return;
                string nativeId, attr;
                string spec = SpecOf(d, out nativeId, out attr);
                bool clips = ui.ClipToBounds || d is ScrollContentPresenter;
                if (spec != null || clips)
                {
                    Rect r;
                    if (ui == root) r = new Rect(root.RenderSize);
                    else
                    {
                        try { r = ui.TransformToAncestor(root).TransformBounds(new Rect(ui.RenderSize)); }
                        catch (InvalidOperationException) { return; }
                    }
                    if (spec != null && r.Width > 0 && r.Height > 0 && r.IntersectsWith(clip))
                    {
                        total++;
                        if (boxes.Count < budget)
                        {
                            boxes.Add(r);
                            texts.Add(ReviewCore.SpecLabelText(spec));
                        }
                    }
                    if (clips)
                    {
                        clip = Rect.Intersect(clip, r);
                        if (clip.IsEmpty) return;
                    }
                }
            }
            int n = VisualTreeHelper.GetChildrenCount(d);
            for (int i = 0; i < n; i++) CollectSpecOwners(root, VisualTreeHelper.GetChild(d, i), clip, boxes, texts, ref total, budget, depth + 1);
        }

        // ---------- UI ----------
        private static void SetHighlight(DependencyObject target)
        {
            if (_adorner != null)
            {
                AdornerLayer old = AdornerLayer.GetAdornerLayer(_adorner.AdornedElement);
                if (old != null) old.Remove(_adorner);
                _adorner = null;
            }
            var ui = target as UIElement;
            if (ui == null) return;
            AdornerLayer layer = AdornerLayer.GetAdornerLayer(ui);
            if (layer == null) return;
            _adorner = new HighlightAdorner(ui, LabelOf(target));
            layer.Add(_adorner);
        }

        private static string LabelOf(DependencyObject target)
        {
            List<DependencyObject> chain = Chain(target, 200);
            for (int i = 0; i < chain.Count; i++)
            {
                string nativeId, attr;
                string spec = SpecOf(chain[i], out nativeId, out attr);
                if (spec != null) return i == 0 ? ReviewCore.SpecLabelText(spec) : target.GetType().Name + " ⊂ " + ReviewCore.SpecLabelText(spec);
            }
            return target.GetType().Name;
        }

        private static Window OwnerWindow(DependencyObject target)
        {
            foreach (DependencyObject d in Chain(target, 200))
            {
                var w = d as Window;
                if (w != null) return w;
            }
            return Window.GetWindow(target);
        }

        private static Window ActiveWindow()
        {
            Application app = Application.Current;
            if (app == null) return null;
            foreach (Window w in app.Windows) if (w.IsActive && !ReferenceEquals(w.Tag, OverlayTag)) return w;
            return app.MainWindow;
        }

        private static string AskComment(ReviewPin pin, Window owner)
        {
            var w = new Window
            {
                Title = "리뷰 코멘트 — " + (pin.Get("specId") ?? pin.Get("componentHint") ?? "요소"),
                Width = 480,
                Height = 300,
                MinWidth = 320,
                MinHeight = 200,
                ShowInTaskbar = false,
                ResizeMode = ResizeMode.CanResizeWithGrip,
                WindowStartupLocation = WindowStartupLocation.CenterScreen,
                Tag = OverlayTag,
            };
            if (owner != null && owner.IsLoaded && owner.IsVisible)
            {
                w.Owner = owner;
                w.WindowStartupLocation = WindowStartupLocation.CenterOwner;
                w.Topmost = owner.Topmost;
            }
            var details = new StringBuilder();
            details.Append(pin.Get("specId") ?? "(spec ID 없음)");
            if (pin.Get("componentHint") != null) details.Append("  ·  ").Append(pin.Get("componentHint"));
            string spec = ReviewCore.SpecSummary(pin.Get("specId"));
            if (spec != null) details.Append("\n설계서: ").Append(spec);
            if (pin.Get("source") != null) details.Append("\n").Append(pin.Get("source"));
            if (pin.Get("textSnippet") != null) details.Append("\n\"").Append(pin.Get("textSnippet")).Append('"');
            var info = new TextBlock { Text = details.ToString(), TextWrapping = TextWrapping.Wrap, Foreground = Brushes.DimGray, Margin = new Thickness(0, 0, 0, 8) };
            var box = new TextBox { AcceptsReturn = true, TextWrapping = TextWrapping.Wrap, VerticalScrollBarVisibility = ScrollBarVisibility.Auto, FontSize = 14 };
            var save = new Button { Content = "저장 (Ctrl+Enter)", Padding = new Thickness(12, 4, 12, 4), Margin = new Thickness(0, 0, 8, 0) };
            var cancel = new Button { Content = "취소 (Esc)", Padding = new Thickness(12, 4, 12, 4), IsCancel = true };
            var buttons = new StackPanel { Orientation = Orientation.Horizontal, HorizontalAlignment = HorizontalAlignment.Right, Margin = new Thickness(0, 10, 0, 0) };
            buttons.Children.Add(save);
            buttons.Children.Add(cancel);
            var dock = new DockPanel { Margin = new Thickness(12) };
            DockPanel.SetDock(info, Dock.Top);
            DockPanel.SetDock(buttons, Dock.Bottom);
            dock.Children.Add(info);
            dock.Children.Add(buttons);
            dock.Children.Add(box);
            w.Content = dock;
            string result = null;
            Action commit = () =>
            {
                if (box.Text.Trim().Length == 0) { box.Focus(); return; }
                result = box.Text.Trim();
                w.DialogResult = true;
            };
            save.Click += (s, e) => commit();
            w.PreviewKeyDown += (s, e) =>
            {
                if (e.Key == Key.Enter && (Keyboard.Modifiers & ModifierKeys.Control) != 0) { e.Handled = true; commit(); }
            };
            w.Loaded += (s, e) => box.Focus();
            w.ShowDialog();
            return result;
        }

        private static void CopyToClipboard(string text)
        {
            for (int i = 0; i < 5; i++)
            {
                try { Clipboard.SetText(text); return; }
                catch (System.Runtime.InteropServices.COMException) { System.Threading.Thread.Sleep(80); }
            }
        }

        private static void Toast(string text)
        {
            try
            {
                Window anchor = ActiveWindow();
                var tip = new Window
                {
                    WindowStyle = WindowStyle.None,
                    ResizeMode = ResizeMode.NoResize,
                    ShowInTaskbar = false,
                    ShowActivated = false,
                    Topmost = true,
                    IsHitTestVisible = false,
                    SizeToContent = SizeToContent.WidthAndHeight,
                    WindowStartupLocation = WindowStartupLocation.Manual,
                    Background = new SolidColorBrush(Color.FromRgb(0x1D, 0x1F, 0x23)),
                    Content = new TextBlock { Text = text, Foreground = Brushes.White, Margin = new Thickness(12, 8, 12, 8), FontSize = 13 },
                    Tag = OverlayTag,
                    Left = -10000,
                    Top = -10000,
                };
                tip.ContentRendered += (s, e) =>
                {
                    if (anchor != null && anchor.IsVisible && anchor.WindowState != WindowState.Minimized)
                    {
                        tip.Left = anchor.Left + (anchor.ActualWidth - tip.ActualWidth) / 2;
                        tip.Top = anchor.Top + anchor.ActualHeight - tip.ActualHeight - 48;
                    }
                    else
                    {
                        tip.Left = (SystemParameters.WorkArea.Width - tip.ActualWidth) / 2;
                        tip.Top = SystemParameters.WorkArea.Bottom - tip.ActualHeight - 48;
                    }
                };
                tip.Show();
                var timer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(2400) };
                timer.Tick += (s, e) => { timer.Stop(); tip.Close(); };
                timer.Start();
            }
            catch (Exception) { /* a toast must never break the app */ }
        }
    }

    internal sealed class HighlightAdorner : Adorner
    {
        private static readonly Brush Fill = Frozen(new SolidColorBrush(Color.FromArgb(0x22, 0xFF, 0x3B, 0x6B)));
        private static readonly Brush Accent = Frozen(new SolidColorBrush(Color.FromRgb(0xFF, 0x3B, 0x6B)));
        private static readonly Pen Outline = FrozenPen(new Pen(Accent, 2));
        private readonly string _label;

        public HighlightAdorner(UIElement adorned, string label) : base(adorned)
        {
            _label = label;
            IsHitTestVisible = false;
        }

        private static Brush Frozen(Brush b) { b.Freeze(); return b; }

        private static Pen FrozenPen(Pen p) { p.Freeze(); return p; }

        protected override void OnRender(DrawingContext dc)
        {
            var r = new Rect(AdornedElement.RenderSize);
            dc.DrawRectangle(Fill, Outline, r);
            if (string.IsNullOrEmpty(_label)) return;
            var ft = new FormattedText(_label, CultureInfo.CurrentUICulture, FlowDirection.LeftToRight,
                new Typeface("Segoe UI"), 11, Brushes.White, VisualTreeHelper.GetDpi(this).PixelsPerDip);
            double h = ft.Height + 4;
            double top = -h - 2;
            try
            {
                PresentationSource src = PresentationSource.FromVisual(AdornedElement);
                var root = src != null ? src.RootVisual as UIElement : null;
                if (root != null && AdornedElement.TranslatePoint(new Point(0, 0), root).Y + top < 0) top = r.Height + 2;
            }
            catch (InvalidOperationException) { }
            var bg = new Rect(0, top, ft.Width + 10, h);
            dc.DrawRectangle(Accent, null, bg);
            dc.DrawText(ft, new Point(5, top + 2));
        }
    }

    /// <summary>Spec label view for one window: dashed outline + "ID · label" tag per spec-owning element. Click-through.</summary>
    internal sealed class SpecLabelsAdorner : Adorner
    {
        private static readonly Brush LineBrush = Frozen(new SolidColorBrush(Color.FromRgb(0x25, 0x63, 0xEB)));
        private static readonly Brush LabelBrush = Frozen(new SolidColorBrush(Color.FromRgb(0x1D, 0x4E, 0xD8)));
        private static readonly Pen Dashed = FrozenPen(new Pen(LineBrush, 1) { DashStyle = DashStyles.Dash });
        private static readonly Typeface Face = new Typeface("Segoe UI");
        private List<Rect> _boxes = new List<Rect>();
        private List<string> _texts = new List<string>();
        private int _overflow;

        public SpecLabelsAdorner(UIElement adorned) : base(adorned)
        {
            IsHitTestVisible = false;
        }

        internal List<string> Texts { get { return _texts; } }

        internal int Overflow { get { return _overflow; } }

        private static Brush Frozen(Brush b) { b.Freeze(); return b; }

        private static Pen FrozenPen(Pen p) { p.Freeze(); return p; }

        internal void Update(List<Rect> boxes, List<string> texts, int overflow)
        {
            bool same = overflow == _overflow && boxes.Count == _boxes.Count;
            for (int i = 0; same && i < boxes.Count; i++) same = boxes[i] == _boxes[i] && texts[i] == _texts[i];
            _boxes = boxes;
            _texts = texts;
            _overflow = overflow;
            if (!same) InvalidateVisual();
        }

        protected override void OnRender(DrawingContext dc)
        {
            double ppd = VisualTreeHelper.GetDpi(this).PixelsPerDip;
            for (int i = 0; i < _boxes.Count; i++)
            {
                Rect r = _boxes[i];
                dc.DrawRectangle(null, Dashed, new Rect(r.X + 0.5, r.Y + 0.5, Math.Max(0, r.Width - 1), Math.Max(0, r.Height - 1)));
                var ft = new FormattedText(_texts[i], CultureInfo.CurrentUICulture, FlowDirection.LeftToRight, Face, 11, Brushes.White, ppd);
                double h = ft.Height + 2;
                double top = r.Y - h >= 0 ? r.Y - h : r.Y; // above the element, inside when there is no room
                dc.DrawRectangle(LabelBrush, null, new Rect(r.X, top, ft.Width + 8, h));
                dc.DrawText(ft, new Point(r.X + 4, top + 1));
            }
            if (_overflow > 0)
            {
                var ft = new FormattedText("+" + _overflow.ToString(CultureInfo.InvariantCulture), CultureInfo.CurrentUICulture,
                    FlowDirection.LeftToRight, Face, 11, Brushes.White, ppd);
                Size s = AdornedElement.RenderSize;
                var bg = new Rect(Math.Max(0, s.Width - ft.Width - 12), Math.Max(0, s.Height - ft.Height - 6), ft.Width + 8, ft.Height + 2);
                dc.DrawRectangle(LabelBrush, null, bg);
                dc.DrawText(ft, new Point(bg.X + 4, bg.Y + 1));
            }
        }
    }
}
#endif
