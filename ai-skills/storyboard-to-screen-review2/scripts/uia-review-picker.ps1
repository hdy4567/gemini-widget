<#
.SYNOPSIS
  External click-to-review picker for any Windows desktop app (UI Automation). Zero lines of app code.
  Skill: storyboard-to-screen-review2 v3.0.0. Guide: references/adapter-desktop-uia.md.

.DESCRIPTION
  Opens a small always-on-top window and registers the hotkey Ctrl+Shift+Alt+P.
  Hover an element of any desktop app (WPF, WinForms, MFC/Win32, Qt, Electron, ...) and press the hotkey:
  the element is highlighted, a comment box opens, and the pin is appended to <ProjectRoot>\.review\pins.md and
  pins.jsonl and copied to the clipboard as "# Visual UI Review Feedback" Markdown (references/review-contract.md).

  Spec ID: the UI Automation AutomationId (WPF AutomationProperties.AutomationId or x:Name, WinForms Name).
  Win32/MFC controls report their numeric control ID; it is mapped back to the IDC_ name through resource.h
  (searched under -ProjectRoot, or given with -ResourceHeader). Typed values of text and password boxes are never read.
  Spec map: when <ProjectRoot>\.review\spec-map.tsv (or $env:DEV_REVIEW_SPEC_MAP) has the spec ID, the pin also gets
  specLabel / specBehavior. The picker has no label view (Ctrl+Alt+Shift+L is an in-app adapter feature).

  Project root: -ProjectRoot, else $env:DEV_REVIEW_ROOT, else the nearest folder above the current folder that has
  .git or a .sln/.slnx, else the current folder.
  Runs in Windows PowerShell 5.1 (STA). From PowerShell 7 or an MTA host it relaunches itself in powershell.exe.
  Needs ..\assets\dotnet\DevReviewCore.cs (same pin format as the in-app adapters); pass -CorePath if you moved it.
  Close the picker window to stop.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File uia-review-picker.ps1 -ProjectRoot C:\src\MyApp

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File uia-review-picker.ps1 -ResourceHeader "MyApp\resource.h;Common\resource.h"

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File uia-review-picker.ps1 -SelfTest -X 800 -Y 600
  No UI: prints the pin JSON (ASCII-escaped) for the element at that screen point (physical pixels; default: the
  mouse position). Add -Comment "text" to also save the pin to .review.
#>
[CmdletBinding()]
param(
    [string]$ProjectRoot = '',
    [string[]]$ResourceHeader = @(),
    [string]$CorePath = '',
    [switch]$SelfTest,
    [int]$X = 0,
    [int]$Y = 0,
    [string]$Comment = ''
)

$ErrorActionPreference = 'Stop'

function Find-ReviewRoot([string]$start) {
    $dir = $start
    for ($i = 0; $i -lt 10 -and $dir; $i++) {
        if (Test-Path -LiteralPath (Join-Path $dir '.git')) { return $dir }
        if (@(Get-ChildItem -LiteralPath $dir -File -Filter '*.sln*' -ErrorAction SilentlyContinue |
                Where-Object { $_.Extension -eq '.sln' -or $_.Extension -eq '.slnx' }).Count -gt 0) { return $dir }
        $dir = Split-Path -Parent $dir
    }
    return $start
}

if ($ProjectRoot) { $ProjectRoot = (Resolve-Path -LiteralPath $ProjectRoot).Path }
elseif ($env:DEV_REVIEW_ROOT -and (Test-Path -LiteralPath $env:DEV_REVIEW_ROOT)) { $ProjectRoot = (Resolve-Path -LiteralPath $env:DEV_REVIEW_ROOT).Path }
else { $ProjectRoot = Find-ReviewRoot (Get-Location).Path }

$headers = @()
foreach ($item in $ResourceHeader) {
    foreach ($one in ($item -split ';')) {
        if ($one.Trim()) { $headers += (Resolve-Path -LiteralPath $one.Trim()).Path }
    }
}

if (-not $CorePath) { $CorePath = Join-Path $PSScriptRoot '..\assets\dotnet\DevReviewCore.cs' }
if (-not (Test-Path -LiteralPath $CorePath)) { throw "DevReviewCore.cs not found: $CorePath (pass -CorePath <path to assets\dotnet\DevReviewCore.cs>)" }
$CorePath = (Resolve-Path -LiteralPath $CorePath).Path

$isCore = $PSVersionTable.PSEdition -eq 'Core'
$isSta = [Threading.Thread]::CurrentThread.GetApartmentState() -eq [Threading.ApartmentState]::STA
if ($isCore -or -not $isSta) {
    $exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $argList = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-STA', '-File', $PSCommandPath, '-ProjectRoot', $ProjectRoot, '-CorePath', $CorePath)
    if ($headers.Count -gt 0) { $argList += @('-ResourceHeader', ($headers -join ';')) }
    if ($SelfTest) { $argList += '-SelfTest' }
    if ($PSBoundParameters.ContainsKey('X')) { $argList += @('-X', $X) }
    if ($PSBoundParameters.ContainsKey('Y')) { $argList += @('-Y', $Y) }
    if ($Comment) { $argList += @('-Comment', $Comment) }
    & $exe @argList
    exit $LASTEXITCODE
}

$env:DEV_REVIEW_ROOT = $ProjectRoot

$pickerSource = @'
namespace DevTools.Review.Uia
{
    using System;
    using System.Collections.Generic;
    using System.Diagnostics;
    using System.Drawing;
    using System.Globalization;
    using System.IO;
    using System.Reflection;
    using System.Runtime.InteropServices;
    using System.Text;
    using System.Text.RegularExpressions;
    using System.Threading;
    using System.Windows.Automation;
    using System.Windows.Forms;

    public static class UiaPicker
    {
        internal const string Caption = "DevReview UIA picker";
        // Korean UI text as \u escapes: this script must stay ASCII (Windows PowerShell 5.1 reads BOM-less files as ANSI).
        internal const string TitlePrefix = "\uB9AC\uBDF0 \uCF54\uBA58\uD2B8 \u2014 ";
        internal const string SaveText = "\uC800\uC7A5 (Ctrl+Enter)";
        internal const string CancelText = "\uCDE8\uC18C (Esc)";
        internal const string SavedSuffix = " \uC800\uC7A5\uB428 \u00B7 \uD074\uB9BD\uBCF4\uB4DC\uC5D0 \uBCF5\uC0AC\uB428 \u2192 AI \uCC44\uD305\uC5D0 \uBD99\uC5EC\uB123\uAE30";
        internal const string NoSpec = "(spec ID \uC5C6\uC74C)";
        internal const string Hint = "\uB9C8\uC6B0\uC2A4\uB97C \uC694\uC18C \uC704\uC5D0 \uB450\uACE0 Ctrl+Shift+Alt+P \u2192 \uCF54\uBA58\uD2B8 \uC785\uB825 \u2192 \uC800\uC7A5. \uC774 \uCC3D\uC744 \uB2EB\uC73C\uBA74 \uB05D.";
        internal const string NotFound = "\uC694\uC18C\uB97C \uCC3E\uC9C0 \uBABB\uD588\uC5B4\uC694 (UI Automation \uC751\uB2F5 \uC5C6\uC74C)";
        internal const string HotkeyFailed = "\uB2E8\uCD95\uD0A4 Ctrl+Shift+Alt+P \uB4F1\uB85D \uC2E4\uD328 \u2014 \uB2E4\uB978 \uD504\uB85C\uADF8\uB7A8\uC774 \uC4F0\uB294 \uC911\uC77C \uC218 \uC788\uC5B4\uC694";
        internal const string PinsAt = "\uD540 \uC800\uC7A5 \uC704\uCE58: ";
        internal const string Failed = "\uB9AC\uBDF0 \uD540\uC744 \uC800\uC7A5\uD558\uC9C0 \uBABB\uD588\uC5B4\uC694: ";
        internal const string OwnWindow = "\uD53C\uCEE4 \uC790\uC2E0\uC758 \uCC3D\uC740 \uB9AC\uBDF0\uD560 \uC218 \uC5C6\uC5B4\uC694";

        private static readonly AutomationProperty PositionInSet = FindProperty("PositionInSetProperty");
        private static float _dpiFactor;

        // ---------- entry points (called from PowerShell) ----------
        public static void Run(string[] resourceHeaders)
        {
            MakeDpiAware();
            Application.EnableVisualStyles();
            var res = new ResourceIds(ReviewCore.ProjectRoot, resourceHeaders);
            using (var form = new HintForm(res)) Application.Run(form);
        }

        public static string SelfTest(bool hasPoint, int x, int y, string comment, string[] resourceHeaders)
        {
            MakeDpiAware();
            if (!hasPoint)
            {
                Native.POINT p;
                Native.GetCursorPos(out p);
                x = p.X;
                y = p.Y;
            }
            var res = new ResourceIds(ReviewCore.ProjectRoot, resourceHeaders);
            string error;
            Capture cap = CaptureWithTimeout(x, y, res, out error);
            if (cap == null)
                return Ascii("{\"ok\":false,\"x\":" + x.ToString(CultureInfo.InvariantCulture) + ",\"y\":" + y.ToString(CultureInfo.InvariantCulture) +
                             ",\"error\":" + ReviewCore.JsonString(NotFound + (error == null ? "" : " - " + error)) + "}");
            if (!string.IsNullOrEmpty(comment))
            {
                cap.Pin["comment"] = comment;
                ReviewCore.Save(cap.Pin);
            }
            return Ascii(ReviewCore.ToJson(cap.Pin));
        }

        // ---------- capture (runs on an MTA worker thread, as UI Automation clients should) ----------
        internal static Capture CaptureWithTimeout(int x, int y, ResourceIds res, out string error)
        {
            Capture result = null;
            string err = null;
            var worker = new Thread(() =>
            {
                try
                {
                    MakeThreadDpiAware();
                    result = CaptureAt(x, y, res);
                }
                catch (Exception ex) { err = ex.GetType().Name + ": " + ex.Message; }
            });
            worker.SetApartmentState(ApartmentState.MTA);
            worker.IsBackground = true;
            worker.Start();
            if (!worker.Join(8000))
            {
                error = "timeout (8 s)";
                return null;
            }
            error = err;
            return result;
        }

        internal static Capture CaptureAt(int x, int y, ResourceIds res)
        {
            AutomationElement hit = AutomationElement.FromPoint(new System.Windows.Point(x, y));
            if (hit == null) return null;
            TreeWalker walker = TreeWalker.ControlViewWalker;
            AutomationElement first = walker.Normalize(hit) ?? hit;
            AutomationElement root = AutomationElement.RootElement;
            var chain = new List<AutomationElement>();
            for (AutomationElement cur = first; cur != null && chain.Count < 64; cur = walker.GetParent(cur))
            {
                if (Automation.Compare(cur, root)) break;
                chain.Add(cur);
            }
            if (chain.Count == 0) return null;
            if (chain.Count > 1)
            {
                // text or icon inside a button / list item: review the button / item
                ControlType t0 = TypeOf(chain[0]);
                if ((t0 == ControlType.Text || t0 == ControlType.Image) && Str(chain[0], AutomationElement.AutomationIdProperty) == null &&
                    IsInteractive(TypeOf(chain[1])))
                    chain.RemoveAt(0);
            }
            AutomationElement t = chain[0];
            AutomationElement top = chain[chain.Count - 1];

            // spec ID: nearest element (target first, then ancestors) whose AutomationId or control ID name is a spec ID
            string specId = null, specAttr = null, nativeId = null, header = null;
            int specAt = -1;
            for (int i = 0; i < chain.Count && specAt < 0; i++)
            {
                string aid = Str(chain[i], AutomationElement.AutomationIdProperty);
                string s = ReviewCore.ToSpecId(aid);
                if (s != null)
                {
                    specId = s; specAttr = "AutomationId"; nativeId = aid; specAt = i;
                    break;
                }
                int cid;
                if (IsWin32(chain[i]) && TryControlId(aid, out cid))
                {
                    string hdr;
                    string sym = res.NameOf(cid, out hdr);
                    s = ReviewCore.ToSpecId(sym);
                    if (s != null) { specId = s; specAttr = "resource.h"; nativeId = sym; header = hdr; specAt = i; }
                }
            }

            ControlType type = TypeOf(t);
            string typeName = TypeName(type);
            string tAid = Str(t, AutomationElement.AutomationIdProperty);
            string tName = Str(t, AutomationElement.NameProperty);
            string tClass = Str(t, AutomationElement.ClassNameProperty);
            string tFw = Str(t, AutomationElement.FrameworkIdProperty);
            bool isPassword = Bool(t, AutomationElement.IsPasswordProperty);
            int controlId = 0;
            int parsed;
            if (IsWin32(t) && TryControlId(tAid, out parsed)) controlId = parsed;
            if (specAt < 0)
            {
                if (controlId != 0)
                {
                    string hdr;
                    string sym = res.NameOf(controlId, out hdr);
                    if (sym != null) { nativeId = sym; header = hdr; }
                }
                else nativeId = tAid;
            }

            // repeated items: index of the nearest list / grid / tree item
            int index = -1, itemAt = -1;
            string cell = null;
            object pat;
            if (t.TryGetCurrentPattern(GridItemPattern.Pattern, out pat))
            {
                GridItemPattern gi = (GridItemPattern)pat;
                index = gi.Current.Row;
                itemAt = 0;
                cell = "row " + gi.Current.Row.ToString(CultureInfo.InvariantCulture) + ", column " + gi.Current.Column.ToString(CultureInfo.InvariantCulture);
            }
            else
            {
                for (int i = 0; i < chain.Count; i++)
                {
                    ControlType ct = TypeOf(chain[i]);
                    if (ct == ControlType.ListItem || ct == ControlType.DataItem || ct == ControlType.TreeItem || (i == 0 && ct == ControlType.TabItem))
                    {
                        index = IndexOf(chain[i], walker);
                        itemAt = index >= 0 ? i : -1;
                        break;
                    }
                }
            }

            var pin = new ReviewPin();
            pin["pinId"] = null;
            pin["status"] = "open";
            pin["platform"] = "uia";
            pin["comment"] = null;
            pin["specId"] = specId;
            if (specId != null)
            {
                pin["specIdAttr"] = specAttr;
                pin["specIdFrom"] = specAt == 0 ? "self" : "ancestor";
            }
            ReviewCore.AddSpecInfo(pin); // specLabel / specBehavior from .review/spec-map.tsv (or DEV_REVIEW_SPEC_MAP)
            if (index >= 0) pin["specIndex"] = index.ToString(CultureInfo.InvariantCulture);
            pin["nativeId"] = nativeId;

            string topName = Str(top, AutomationElement.NameProperty);
            string topClass = Str(top, AutomationElement.ClassNameProperty);
            var hint = new StringBuilder(typeName);
            if (tClass != null) hint.Append(':').Append(ShortClass(tClass));
            if (tFw != null) hint.Append(" (").Append(tFw).Append(')');
            if (chain.Count > 1)
            {
                hint.Append(" < ").Append(TypeName(TypeOf(top)));
                if (topClass != null) hint.Append(':').Append(ShortClass(topClass));
                if (topName != null) hint.Append(" \"").Append(ReviewCore.Clip(topName, 40)).Append('"');
            }
            pin["componentHint"] = hint.ToString();
            if (nativeId != null && header != null) pin["source"] = res.RcSourceOf(nativeId, header);

            var segs = new List<string>();
            for (int i = chain.Count - 1; i >= 0; i--)
            {
                string seg = Segment(chain[i], res, i == chain.Count - 1);
                if (i == itemAt) seg += "[" + index.ToString(CultureInfo.InvariantCulture) + "]";
                segs.Add(seg);
            }
            if (segs.Count > 10) segs.RemoveRange(1, segs.Count - 10);
            pin["selector"] = string.Join(" > ", segs.ToArray());

            int pid = Int(t, AutomationElement.ProcessIdProperty);
            string proc = ProcessName(pid);
            pin["window"] = "\"" + (topName ?? "") + "\" (" + proc + (topClass != null ? ", " + ShortClass(topClass) : "") + ")";

            bool input = isPassword || IsTextInput(type);
            string inputLabel = input ? ReviewCore.Clip(InputLabel(t, type, isPassword), 60) : null;
            if (input) pin["textSnippet"] = "[" + typeName + (isPassword ? ":password" : "") + "]" + (inputLabel == null ? "" : " " + inputLabel);
            else pin["textSnippet"] = ReviewCore.Clip(tName, 80) ?? ReviewCore.Clip(Str(t, AutomationElement.HelpTextProperty), 80);

            Rectangle sr = RectOf(t);
            if (!sr.IsEmpty)
            {
                IntPtr topHwnd = new IntPtr(Int(top, AutomationElement.NativeWindowHandleProperty));
                var origin = new Native.POINT();
                if (topHwnd == IntPtr.Zero || !Native.ClientToScreen(topHwnd, ref origin))
                {
                    Rectangle tr = RectOf(top);
                    origin.X = tr.X;
                    origin.Y = tr.Y;
                }
                pin["boundingBox"] = ReviewCore.Obj("x", sr.X - origin.X, "y", sr.Y - origin.Y, "width", sr.Width, "height", sr.Height);
                pin["units"] = "px";
                pin["screenRect"] = ReviewCore.Obj("x", sr.X, "y", sr.Y, "width", sr.Width, "height", sr.Height);
                pin["dpiScale"] = DpiScaleAt(sr);
                if (sr.Width > 0 && sr.Height > 0)
                    pin["clickPoint"] = ReviewCore.Obj("xPct", Pct((x - sr.X) / (double)sr.Width), "yPct", Pct((y - sr.Y) / (double)sr.Height));
            }
            pin["uiState"] = StateOf(t, type);
            if (tFw != null) pin["frameworkId"] = tFw;
            if (tClass != null) pin["className"] = tClass;
            if (controlId != 0) pin["controlId"] = controlId;
            if (header != null) pin["resourceHeader"] = ReviewCore.Relative(header);
            if (cell != null) pin["cell"] = cell;
            pin["process"] = proc + " (pid " + pid.ToString(CultureInfo.InvariantCulture) + ")";

            string name = input ? ReviewCore.Clip(inputLabel, 24) : ReviewCore.Clip(tName, 24);
            string own = typeName + (name != null ? " \"" + name + "\"" : "");
            return new Capture
            {
                Pin = pin,
                ScreenRect = sr,
                Label = specId == null ? own : specAt == 0 ? ReviewCore.SpecLabelText(specId) : typeName + " \u2282 " + ReviewCore.SpecLabelText(specId),
            };
        }

        private static List<KeyValuePair<string, object>> StateOf(AutomationElement t, ControlType type)
        {
            var s = new List<KeyValuePair<string, object>>();
            try
            {
                s.Add(KV("enabled", Bool(t, AutomationElement.IsEnabledProperty)));
                if (Bool(t, AutomationElement.HasKeyboardFocusProperty)) s.Add(KV("focused", true));
                object pat;
                if (t.TryGetCurrentPattern(TogglePattern.Pattern, out pat))
                {
                    ToggleState ts = ((TogglePattern)pat).Current.ToggleState;
                    s.Add(KV("checked", ts == ToggleState.Indeterminate ? (object)"indeterminate" : (object)(ts == ToggleState.On)));
                }
                if (t.TryGetCurrentPattern(SelectionItemPattern.Pattern, out pat))
                    s.Add(KV("selected", ((SelectionItemPattern)pat).Current.IsSelected));
                if (t.TryGetCurrentPattern(ExpandCollapsePattern.Pattern, out pat))
                {
                    ExpandCollapseState es = ((ExpandCollapsePattern)pat).Current.ExpandCollapseState;
                    if (es != ExpandCollapseState.LeafNode)
                        s.Add(KV("expanded", es == ExpandCollapseState.PartiallyExpanded ? (object)"partial" : (object)(es == ExpandCollapseState.Expanded)));
                }
                if (IsTextInput(type) && t.TryGetCurrentPattern(ValuePattern.Pattern, out pat) && ((ValuePattern)pat).Current.IsReadOnly)
                    s.Add(KV("readOnly", true));
                if (Bool(t, AutomationElement.IsOffscreenProperty)) s.Add(KV("offscreen", true));
            }
            catch (Exception) { /* element went away while reading: keep what we have */ }
            return s;
        }

        private static int IndexOf(AutomationElement e, TreeWalker walker)
        {
            if (PositionInSet != null)
            {
                object v = Prop(e, PositionInSet);
                if (v is int && (int)v > 0) return (int)v - 1;
            }
            AutomationElement parent = walker.GetParent(e);
            if (parent == null) return -1;
            ControlType type = TypeOf(e);
            int i = 0, seen = 0;
            for (AutomationElement s = walker.GetFirstChild(parent); s != null && seen < 500; s = walker.GetNextSibling(s), seen++)
            {
                if (Automation.Compare(s, e)) return i;
                if (TypeOf(s) == type) i++;
            }
            return -1;
        }

        private static string Segment(AutomationElement e, ResourceIds res, bool isTop)
        {
            string s = TypeName(TypeOf(e));
            string aid = Str(e, AutomationElement.AutomationIdProperty);
            if (aid != null)
            {
                int cid;
                if (IsWin32(e) && IsDigits(aid))
                {
                    if (TryControlId(aid, out cid))
                    {
                        string hdr;
                        s += "#" + (res.NameOf(cid, out hdr) ?? aid);
                    }
                }
                else s += "#" + aid;
            }
            // text inputs and password boxes: no name at all (some frameworks report the typed text as the Name)
            if (IsTextInput(TypeOf(e)) || Bool(e, AutomationElement.IsPasswordProperty)) return s;
            string name = ReviewCore.Clip(Str(e, AutomationElement.NameProperty), isTop ? 40 : 24);
            if (name != null) s += " \"" + name.Replace('"', '\'') + "\"";
            return s;
        }

        /// <summary>
        /// Label of a text input without ever returning its typed value. WinForms (and others) report the text as the
        /// UIA Name when there is no label, so the Name is only used when it is verifiably not the value.
        /// </summary>
        private static string InputLabel(AutomationElement e, ControlType type, bool isPassword)
        {
            var labeledBy = Prop(e, AutomationElement.LabeledByProperty) as AutomationElement;
            string label = labeledBy != null ? Str(labeledBy, AutomationElement.NameProperty) : null;
            if (label != null) return label;
            string name = Str(e, AutomationElement.NameProperty);
            if (name != null && !isPassword && type != ControlType.Document)
            {
                bool notTheValue = false;
                try
                {
                    object pat;
                    if (e.TryGetCurrentPattern(ValuePattern.Pattern, out pat))
                    {
                        // compared in memory only; the value is never stored or shown
                        string v = (((ValuePattern)pat).Current.Value ?? "").Trim();
                        string n = name.Trim();
                        notTheValue = v.Length == 0 ||
                                      (v.IndexOf(n, StringComparison.OrdinalIgnoreCase) < 0 && n.IndexOf(v, StringComparison.OrdinalIgnoreCase) < 0);
                    }
                }
                catch (Exception) { notTheValue = false; }
                if (notTheValue) return name;
            }
            return Str(e, AutomationElement.HelpTextProperty);
        }

        // ---------- UI Automation helpers ----------
        private static object Prop(AutomationElement e, AutomationProperty p)
        {
            try
            {
                object v = e.GetCurrentPropertyValue(p);
                return v == AutomationElement.NotSupported ? null : v;
            }
            catch (Exception) { return null; }
        }

        private static string Str(AutomationElement e, AutomationProperty p)
        {
            string s = Prop(e, p) as string;
            return string.IsNullOrEmpty(s) ? null : s;
        }

        private static bool Bool(AutomationElement e, AutomationProperty p)
        {
            object v = Prop(e, p);
            return v is bool && (bool)v;
        }

        private static int Int(AutomationElement e, AutomationProperty p)
        {
            object v = Prop(e, p);
            return v is int ? (int)v : 0;
        }

        private static ControlType TypeOf(AutomationElement e)
        {
            return Prop(e, AutomationElement.ControlTypeProperty) as ControlType ?? ControlType.Custom;
        }

        private static string TypeName(ControlType ct)
        {
            string n = ct.ProgrammaticName ?? "Custom";
            int dot = n.LastIndexOf('.');
            return dot >= 0 ? n.Substring(dot + 1) : n;
        }

        private static bool IsWin32(AutomationElement e)
        {
            return Str(e, AutomationElement.FrameworkIdProperty) == "Win32";
        }

        private static bool IsInteractive(ControlType ct)
        {
            return ct == ControlType.Button || ct == ControlType.CheckBox || ct == ControlType.RadioButton || ct == ControlType.ComboBox ||
                   ct == ControlType.ListItem || ct == ControlType.DataItem || ct == ControlType.TreeItem || ct == ControlType.TabItem ||
                   ct == ControlType.MenuItem || ct == ControlType.Hyperlink || ct == ControlType.SplitButton || ct == ControlType.HeaderItem;
        }

        private static bool IsTextInput(ControlType ct)
        {
            return ct == ControlType.Edit || ct == ControlType.Document || ct == ControlType.ComboBox || ct == ControlType.Spinner;
        }

        private static bool IsDigits(string s)
        {
            if (string.IsNullOrEmpty(s)) return false;
            foreach (char c in s) if (c < '0' || c > '9') return false;
            return true;
        }

        private static bool TryControlId(string aid, out int id)
        {
            id = 0;
            return IsDigits(aid) && int.TryParse(aid, NumberStyles.None, CultureInfo.InvariantCulture, out id) && id > 0 && id < 0xFFFF;
        }

        private static Rectangle RectOf(AutomationElement e)
        {
            object v = Prop(e, AutomationElement.BoundingRectangleProperty);
            if (!(v is System.Windows.Rect)) return Rectangle.Empty;
            var r = (System.Windows.Rect)v;
            if (r.IsEmpty || double.IsInfinity(r.X) || double.IsNaN(r.X) || r.Width <= 0 || r.Height <= 0) return Rectangle.Empty;
            return new Rectangle((int)Math.Round(r.X), (int)Math.Round(r.Y), (int)Math.Round(r.Width), (int)Math.Round(r.Height));
        }

        private static AutomationProperty FindProperty(string field)
        {
            try
            {
                FieldInfo f = typeof(AutomationElement).GetField(field, BindingFlags.Public | BindingFlags.Static) ??
                              typeof(AutomationElementIdentifiers).GetField(field, BindingFlags.Public | BindingFlags.Static);
                return f == null ? null : f.GetValue(null) as AutomationProperty;
            }
            catch (Exception) { return null; }
        }

        private static string ShortClass(string c)
        {
            Match m = Regex.Match(c, @"^(WindowsForms10\.[^.]+)\.");
            if (m.Success) return m.Groups[1].Value;
            int b = c.IndexOf('[');
            if (b > 0) c = c.Substring(0, b);
            return c.Length > 40 ? c.Substring(0, 40) : c;
        }

        private static string ProcessName(int pid)
        {
            try
            {
                using (Process p = Process.GetProcessById(pid)) return p.ProcessName + ".exe";
            }
            catch (Exception) { return "pid " + pid.ToString(CultureInfo.InvariantCulture); }
        }

        private static KeyValuePair<string, object> KV(string k, object v)
        {
            return new KeyValuePair<string, object>(k, v);
        }

        private static double Pct(double v)
        {
            return Math.Round(Math.Max(0, Math.Min(1, v)) * 1000) / 10;
        }

        private static string Ascii(string s)
        {
            var sb = new StringBuilder(s.Length + 16);
            foreach (char c in s)
            {
                if (c > 0x7E) sb.Append("\\u").Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
                else sb.Append(c);
            }
            return sb.ToString();
        }

        // ---------- DPI ----------
        internal static void MakeDpiAware()
        {
            try { if (Native.SetProcessDpiAwarenessContext(new IntPtr(-4))) return; }
            catch (EntryPointNotFoundException) { }
            try { if (Native.SetThreadDpiAwarenessContext(new IntPtr(-4)) != IntPtr.Zero) return; }
            catch (EntryPointNotFoundException) { }
            try { Native.SetProcessDPIAware(); }
            catch (Exception) { }
        }

        internal static void MakeThreadDpiAware()
        {
            try { Native.SetThreadDpiAwarenessContext(new IntPtr(-4)); }
            catch (EntryPointNotFoundException) { }
        }

        private static double DpiScaleAt(Rectangle r)
        {
            try
            {
                var center = new Native.POINT { X = r.X + r.Width / 2, Y = r.Y + r.Height / 2 };
                IntPtr mon = Native.MonitorFromPoint(center, 2 /* MONITOR_DEFAULTTONEAREST */);
                uint dx, dy;
                if (mon != IntPtr.Zero && Native.GetDpiForMonitor(mon, 0 /* MDT_EFFECTIVE_DPI */, out dx, out dy) == 0 && dx > 0)
                    return Math.Round(dx / 96.0, 2);
            }
            catch (Exception) { /* Windows 7/8: no per-monitor DPI */ }
            return Math.Round(DpiFactor, 2);
        }

        internal static float DpiFactor
        {
            get
            {
                if (_dpiFactor > 0) return _dpiFactor;
                try
                {
                    using (Graphics g = Graphics.FromHwnd(IntPtr.Zero)) _dpiFactor = g.DpiX / 96f;
                }
                catch (Exception) { _dpiFactor = 1f; }
                return _dpiFactor;
            }
        }

        internal static int Px(int v)
        {
            return (int)Math.Round(v * DpiFactor);
        }

        // ---------- UI ----------
        internal static string AskComment(ReviewPin pin, Form owner, Rectangle near)
        {
            using (var f = new Form())
            {
                f.Text = TitlePrefix + (pin.Get("specId") ?? pin.Get("componentHint") ?? "UI");
                f.Font = new Font("Segoe UI", 9f);
                f.StartPosition = FormStartPosition.Manual;
                f.ClientSize = new Size(Px(480), Px(250));
                f.MinimumSize = new Size(Px(320), Px(200));
                f.MinimizeBox = false;
                f.MaximizeBox = false;
                f.ShowInTaskbar = false;
                f.TopMost = true;
                f.KeyPreview = true;
                var details = new StringBuilder();
                details.Append(pin.Get("specId") ?? NoSpec);
                if (pin.Get("componentHint") != null) details.Append("  \u00B7  ").Append(pin.Get("componentHint"));
                if (pin.Get("textSnippet") != null) details.Append("\r\n\"").Append(pin.Get("textSnippet")).Append('"');
                var box = new TextBox { Multiline = true, AcceptsReturn = true, ScrollBars = ScrollBars.Vertical, Dock = DockStyle.Fill };
                box.Font = new Font(f.Font.FontFamily, 10f);
                var info = new Label { Dock = DockStyle.Top, AutoSize = false, Height = Px(48), Text = details.ToString(), ForeColor = Color.DimGray, Padding = new Padding(0, 0, 0, Px(6)), UseMnemonic = false };
                var panel = new FlowLayoutPanel { Dock = DockStyle.Bottom, FlowDirection = FlowDirection.RightToLeft, Height = Px(40), Padding = new Padding(0, Px(6), 0, 0) };
                var cancel = new Button { Text = CancelText, DialogResult = DialogResult.Cancel, AutoSize = true };
                var save = new Button { Text = SaveText, AutoSize = true };
                panel.Controls.Add(cancel);
                panel.Controls.Add(save);
                f.Padding = new Padding(Px(12));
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
                f.Location = PlaceNear(f.Size, near);
                f.Shown += (s, e) =>
                {
                    f.Activate();
                    Native.SetForegroundWindow(f.Handle);
                    box.Focus();
                };
                f.ShowDialog(owner);
                return result;
            }
        }

        private static Point PlaceNear(Size size, Rectangle near)
        {
            Rectangle area = Screen.FromRectangle(near.IsEmpty ? new Rectangle(Cursor.Position, new Size(1, 1)) : near).WorkingArea;
            if (near.IsEmpty) return new Point(area.Left + (area.Width - size.Width) / 2, area.Top + (area.Height - size.Height) / 2);
            int gap = Px(8);
            int x = near.Left;
            int y = near.Bottom + gap;
            if (y + size.Height > area.Bottom) y = near.Top - size.Height - gap;
            if (y < area.Top) y = area.Top + (area.Height - size.Height) / 2;
            x = Math.Max(area.Left, Math.Min(x, area.Right - size.Width));
            y = Math.Max(area.Top, Math.Min(y, area.Bottom - size.Height));
            return new Point(x, y);
        }

        internal static void CopyToClipboard(string text)
        {
            for (int i = 0; i < 5; i++)
            {
                try { Clipboard.SetText(text); return; }
                catch (ExternalException) { Thread.Sleep(80); }
            }
        }

        internal static void Toast(string text, Rectangle near)
        {
            try
            {
                var tip = new ToastForm(text);
                tip.Location = PlaceNear(tip.Size, near);
                tip.Show();
                var timer = new System.Windows.Forms.Timer { Interval = 2600 };
                timer.Tick += (s, e) => { timer.Stop(); timer.Dispose(); tip.Close(); };
                timer.Start();
            }
            catch (Exception) { /* a toast must never break the picker */ }
        }
    }

    internal sealed class Capture
    {
        public ReviewPin Pin;
        public Rectangle ScreenRect;
        public string Label;
    }

    internal sealed class ResourceIds
    {
        private static readonly Regex Define = new Regex(
            @"^[ \t]*#[ \t]*define[ \t]+([A-Za-z_][A-Za-z0-9_]*)[ \t]+\(?[ \t]*(0[xX][0-9A-Fa-f]+|[0-9]+)",
            RegexOptions.Multiline | RegexOptions.CultureInvariant);
        private static readonly string[] StandardIds = { null, "IDOK", "IDCANCEL", "IDABORT", "IDRETRY", "IDIGNORE", "IDYES", "IDNO", "IDCLOSE", "IDHELP" };
        private static readonly HashSet<string> SkipDirs = new HashSet<string>(
            new[] { "x64", "x86", "Win32", "ARM64", "Debug", "Release", "packages", "node_modules", "obj", "bin" },
            StringComparer.OrdinalIgnoreCase);
        private readonly Dictionary<int, List<string[]>> _ids = new Dictionary<int, List<string[]>>();
        private readonly Dictionary<string, string> _rcText = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        public readonly List<string> Headers = new List<string>();

        public ResourceIds(string root, string[] explicitHeaders)
        {
            if (explicitHeaders != null)
                foreach (string h in explicitHeaders)
                    if (!string.IsNullOrEmpty(h) && File.Exists(h)) AddHeader(Path.GetFullPath(h));
            if (Headers.Count == 0 && !string.IsNullOrEmpty(root) && Directory.Exists(root)) Scan(root, 0);
            foreach (string h in Headers) Parse(h);
        }

        private void AddHeader(string path)
        {
            foreach (string h in Headers) if (string.Equals(h, path, StringComparison.OrdinalIgnoreCase)) return;
            Headers.Add(path);
        }

        private void Scan(string dir, int depth)
        {
            if (Headers.Count >= 64) return;
            try
            {
                foreach (string f in Directory.GetFiles(dir, "resource*.h")) AddHeader(f);
            }
            catch (Exception) { return; }
            if (depth >= 4) return;
            string[] subs;
            try { subs = Directory.GetDirectories(dir); }
            catch (Exception) { return; }
            foreach (string d in subs)
            {
                string n = Path.GetFileName(d);
                if (n.StartsWith(".", StringComparison.Ordinal) || SkipDirs.Contains(n)) continue;
                Scan(d, depth + 1);
            }
        }

        private void Parse(string path)
        {
            string text;
            try { text = File.ReadAllText(path); }
            catch (Exception) { return; }
            foreach (Match m in Define.Matches(text))
            {
                string symbol = m.Groups[1].Value;
                if (symbol.StartsWith("_APS_", StringComparison.Ordinal)) continue;
                string num = m.Groups[2].Value;
                int v;
                bool ok = num.StartsWith("0x", StringComparison.OrdinalIgnoreCase)
                    ? int.TryParse(num.Substring(2), NumberStyles.HexNumber, CultureInfo.InvariantCulture, out v)
                    : int.TryParse(num, NumberStyles.None, CultureInfo.InvariantCulture, out v);
                if (!ok) continue;
                List<string[]> list;
                if (!_ids.TryGetValue(v, out list)) _ids[v] = list = new List<string[]>();
                list.Add(new[] { symbol, path });
            }
        }

        /// <summary>Best #define name for a control ID: spec-shaped name, then IDC_, then ID*; standard IDOK..IDHELP as fallback.</summary>
        public string NameOf(int id, out string header)
        {
            header = null;
            string best = null;
            int bestScore = -1;
            List<string[]> list;
            if (_ids.TryGetValue(id, out list))
            {
                foreach (string[] e in list)
                {
                    string n = e[0];
                    int score = ReviewCore.ToSpecId(n) != null ? 3 : n.StartsWith("IDC_", StringComparison.Ordinal) ? 2 : n.StartsWith("ID", StringComparison.Ordinal) ? 1 : 0;
                    if (score > bestScore) { best = n; header = e[1]; bestScore = score; }
                }
            }
            if (best == null && id > 0 && id < StandardIds.Length) best = StandardIds[id];
            return best;
        }

        /// <summary>First line of a .rc file next to the header that uses the symbol, as "path:line".</summary>
        public string RcSourceOf(string symbol, string header)
        {
            if (string.IsNullOrEmpty(symbol) || string.IsNullOrEmpty(header)) return null;
            string[] rcs;
            try { rcs = Directory.GetFiles(Path.GetDirectoryName(header), "*.rc"); }
            catch (Exception) { return null; }
            var word = new Regex(@"(?<![A-Za-z0-9_])" + Regex.Escape(symbol) + @"(?![A-Za-z0-9_])", RegexOptions.CultureInvariant);
            foreach (string rc in rcs)
            {
                string text;
                lock (_rcText)
                {
                    if (!_rcText.TryGetValue(rc, out text))
                    {
                        try { text = File.ReadAllText(rc); }
                        catch (Exception) { text = ""; }
                        _rcText[rc] = text;
                    }
                }
                Match m = word.Match(text);
                if (!m.Success) continue;
                int line = 1;
                for (int i = 0; i < m.Index; i++) if (text[i] == '\n') line++;
                return ReviewCore.Relative(rc) + ":" + line.ToString(CultureInfo.InvariantCulture);
            }
            return null;
        }
    }

    internal sealed class HintForm : Form
    {
        private const int WM_HOTKEY = 0x0312;
        private const int HotkeyId = 0x5A1;
        private const uint MOD_ALT = 0x1, MOD_CONTROL = 0x2, MOD_SHIFT = 0x4, MOD_NOREPEAT = 0x4000;
        private const uint VK_P = 0x50;
        private readonly ResourceIds _res;
        private readonly Label _status;
        private HighlightForm _highlight;
        private bool _busy;
        private bool _registered;

        public HintForm(ResourceIds res)
        {
            _res = res;
            Text = UiaPicker.Caption + " v" + ReviewCore.Version;
            Font = new Font("Segoe UI", 9f);
            FormBorderStyle = FormBorderStyle.FixedSingle;
            MaximizeBox = false;
            TopMost = true;
            ShowInTaskbar = true;
            StartPosition = FormStartPosition.Manual;
            AutoSize = true;
            AutoSizeMode = AutoSizeMode.GrowAndShrink;
            int wrap = UiaPicker.Px(400);
            var hint = new Label { AutoSize = true, MaximumSize = new Size(wrap, 0), Text = UiaPicker.Hint, Margin = new Padding(0, 0, 0, UiaPicker.Px(6)), UseMnemonic = false };
            string where = Path.Combine(ReviewCore.ProjectRoot, ".review");
            _status = new Label { AutoSize = true, MaximumSize = new Size(wrap, 0), ForeColor = Color.DimGray, Text = UiaPicker.PinsAt + where, UseMnemonic = false };
            var flow = new FlowLayoutPanel { FlowDirection = FlowDirection.TopDown, WrapContents = false, AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, Padding = new Padding(UiaPicker.Px(10)) };
            flow.Controls.Add(hint);
            flow.Controls.Add(_status);
            Controls.Add(flow);
        }

        protected override void OnLoad(EventArgs e)
        {
            base.OnLoad(e);
            Rectangle wa = Screen.PrimaryScreen.WorkingArea;
            Location = new Point(wa.Right - Width - UiaPicker.Px(16), wa.Bottom - Height - UiaPicker.Px(16));
        }

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            _registered = Native.RegisterHotKey(Handle, HotkeyId, MOD_ALT | MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT, VK_P);
            if (!_registered)
            {
                BeginInvoke((Action)(() =>
                {
                    MessageBox.Show(this, UiaPicker.HotkeyFailed, UiaPicker.Caption, MessageBoxButtons.OK, MessageBoxIcon.Warning);
                    Close();
                }));
            }
        }

        protected override void OnFormClosed(FormClosedEventArgs e)
        {
            if (_registered) Native.UnregisterHotKey(Handle, HotkeyId);
            if (_highlight != null && !_highlight.IsDisposed) _highlight.Close();
            base.OnFormClosed(e);
        }

        protected override void WndProc(ref Message m)
        {
            if (m.Msg == WM_HOTKEY && m.WParam.ToInt64() == HotkeyId)
            {
                OnHotkey();
                return;
            }
            base.WndProc(ref m);
        }

        private void OnHotkey()
        {
            if (_busy) return;
            _busy = true;
            Rectangle near = Rectangle.Empty;
            try
            {
                Native.POINT pt;
                Native.GetCursorPos(out pt);
                near = new Rectangle(pt.X, pt.Y, 1, 1);
                uint pid;
                Native.GetWindowThreadProcessId(Native.WindowFromPoint(pt), out pid);
                if (pid == (uint)Process.GetCurrentProcess().Id)
                {
                    UiaPicker.Toast(UiaPicker.OwnWindow, near);
                    return;
                }
                string error;
                Capture cap = UiaPicker.CaptureWithTimeout(pt.X, pt.Y, _res, out error);
                if (cap == null)
                {
                    UiaPicker.Toast(UiaPicker.NotFound + (error == null ? "" : " \u2014 " + error), near);
                    return;
                }
                if (!cap.ScreenRect.IsEmpty)
                {
                    near = cap.ScreenRect;
                    if (_highlight == null || _highlight.IsDisposed) _highlight = new HighlightForm();
                    _highlight.ShowAt(cap.ScreenRect, cap.Label);
                }
                string comment = UiaPicker.AskComment(cap.Pin, this, near);
                if (string.IsNullOrWhiteSpace(comment)) return;
                cap.Pin["comment"] = comment.Trim();
                string markdown = ReviewCore.Save(cap.Pin);
                UiaPicker.CopyToClipboard(markdown);
                UiaPicker.Toast(cap.Pin.Get("pinId") + UiaPicker.SavedSuffix, near);
                _status.Text = UiaPicker.PinsAt + ReviewCore.ReviewDir() + "\r\n" + cap.Pin.Get("pinId") + "  \u00B7  " + (cap.Pin.Get("specId") ?? cap.Label);
            }
            catch (Exception ex)
            {
                MessageBox.Show(this, UiaPicker.Failed + ex.Message, UiaPicker.Caption, MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
            finally
            {
                if (_highlight != null && !_highlight.IsDisposed) _highlight.Hide();
                _busy = false;
            }
        }
    }

    internal sealed class HighlightForm : Form
    {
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
            Font = new Font("Segoe UI", 9f);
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
            Update();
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

    internal sealed class ToastForm : Form
    {
        public ToastForm(string text)
        {
            FormBorderStyle = FormBorderStyle.None;
            ShowInTaskbar = false;
            StartPosition = FormStartPosition.Manual;
            TopMost = true;
            BackColor = Color.FromArgb(0x1D, 0x1F, 0x23);
            var label = new Label { Text = text, ForeColor = Color.White, AutoSize = true, Padding = new Padding(12, 8, 12, 8), Font = new Font("Segoe UI", 10f), UseMnemonic = false };
            Controls.Add(label);
            Size pref = label.GetPreferredSize(Size.Empty);
            ClientSize = new Size(pref.Width, pref.Height);
        }

        protected override bool ShowWithoutActivation { get { return true; } }
    }

    internal static class Native
    {
        [StructLayout(LayoutKind.Sequential)]
        public struct POINT { public int X; public int Y; }

        [DllImport("user32.dll")] public static extern bool GetCursorPos(out POINT p);
        [DllImport("user32.dll")] public static extern IntPtr WindowFromPoint(POINT p);
        [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
        [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr hwnd, ref POINT p);
        [DllImport("user32.dll", SetLastError = true)] public static extern bool RegisterHotKey(IntPtr hwnd, int id, uint modifiers, uint vk);
        [DllImport("user32.dll")] public static extern bool UnregisterHotKey(IntPtr hwnd, int id);
        [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hwnd);
        [DllImport("user32.dll")] public static extern IntPtr MonitorFromPoint(POINT p, uint flags);
        [DllImport("user32.dll")] public static extern bool SetProcessDpiAwarenessContext(IntPtr context);
        [DllImport("user32.dll")] public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr context);
        [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
        [DllImport("shcore.dll")] public static extern int GetDpiForMonitor(IntPtr monitor, int type, out uint dpiX, out uint dpiY);
    }
}
'@

if (-not ('DevTools.Review.Uia.UiaPicker' -as [type])) {
    $core = [IO.File]::ReadAllText($CorePath, [Text.Encoding]::UTF8)
    # the C# 5 compiler of Windows PowerShell does not know #nullable
    $core = [regex]::Replace($core, '(?m)^#if NETCOREAPP3_0_OR_GREATER\r?\n#nullable disable\r?\n#endif\r?\n', '')
    $source = "#define DEBUG`r`n" + $core + "`r`n" + $pickerSource
    Add-Type -TypeDefinition $source -Language CSharp -ReferencedAssemblies @('System.Windows.Forms', 'System.Drawing', 'UIAutomationClient', 'UIAutomationTypes', 'WindowsBase')
}

if ($SelfTest) {
    $hasPoint = $PSBoundParameters.ContainsKey('X') -and $PSBoundParameters.ContainsKey('Y')
    Write-Output ([DevTools.Review.Uia.UiaPicker]::SelfTest($hasPoint, $X, $Y, $Comment, [string[]]$headers))
    exit 0
}

Write-Output ('DevReview UIA picker v3.0.0 - hotkey Ctrl+Shift+Alt+P - pins: ' + (Join-Path $ProjectRoot '.review') + ' - close the picker window to stop')
[DevTools.Review.Uia.UiaPicker]::Run([string[]]$headers)
