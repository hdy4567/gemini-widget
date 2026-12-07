// DevReviewCore.cs - shared core of the .NET desktop review adapters (WPF / WinForms). DEBUG ONLY.
// Skill: storyboard-to-screen-review2 v3.0.0. Copy this file verbatim; do not retype it.
// Pin format and ID rules: references/review-contract.md (sections 1-3, 6).
// Removal: everything is inside #if DEBUG, and the project also excludes this folder from
// non-Debug builds (see references/adapter-wpf.md or adapter-winforms.md).
// Release-scan marker: VISUAL_REVIEW_OVERLAY_SENTINEL
// C# 7.3 compatible (.NET Framework 4.6.2+ and .NET Core 3.1+/.NET 5+).
#if DEBUG
#pragma warning disable // also silences nullable warnings; no #nullable here so C# 7.3 on .NET Core/5+ compiles

namespace DevTools.Review
{
    // usings inside the namespace win over the project's global usings (no ambiguity in mixed projects)
    using System;
    using System.Collections;
    using System.Collections.Generic;
    using System.Globalization;
    using System.IO;
    using System.Text;
    using System.Text.RegularExpressions;

    /// <summary>One review pin. Keys keep insertion order so JSON and Markdown stay readable.</summary>
    internal sealed class ReviewPin
    {
        private readonly List<KeyValuePair<string, object>> _fields = new List<KeyValuePair<string, object>>();

        public object this[string key]
        {
            get
            {
                foreach (var kv in _fields) if (kv.Key == key) return kv.Value;
                return null;
            }
            set
            {
                for (int i = 0; i < _fields.Count; i++)
                {
                    if (_fields[i].Key == key) { _fields[i] = new KeyValuePair<string, object>(key, value); return; }
                }
                _fields.Add(new KeyValuePair<string, object>(key, value));
            }
        }

        public IEnumerable<KeyValuePair<string, object>> Fields { get { return _fields; } }

        public string Get(string key)
        {
            object v = this[key];
            return v == null ? null : Convert.ToString(v, CultureInfo.InvariantCulture);
        }
    }

    internal static class ReviewCore
    {
        public const string Sentinel = "VISUAL_REVIEW_OVERLAY_SENTINEL";
        public const string Version = "3.0.0";

        private static readonly Regex SpecToken = new Regex(
            @"^(?:IDC_|IDD_)?((?:SCR\d{2,3}|CMN)(?:[-_][A-Z0-9]+){2,})$",
            RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

        private static readonly string[] KnownKeys =
        {
            "pinId", "status", "platform", "comment", "specId", "specIdAttr", "specIdFrom", "specLabel", "specBehavior", "specIndex", "nativeId",
            "componentHint", "framework", "source", "selector", "window", "route", "url", "title", "tag", "role",
            "textSnippet", "boundingBox", "units", "screenRect", "dpiScale", "pagePosition", "viewport", "clickPoint",
            "uiState", "createdAt", "updatedAt", "overlayVersion",
        };

        private static string _root;

        /// <summary>Native ID (IDC_SCR01_BTN_SUBMIT, SCR01_BTN_SUBMIT, scr01_btn_submit, SCR01-BTN-SUBMIT) to the canonical spec ID, or null.</summary>
        public static string ToSpecId(string nativeId)
        {
            if (string.IsNullOrEmpty(nativeId)) return null;
            Match m = SpecToken.Match(nativeId.Trim());
            if (!m.Success) return null;
            return m.Groups[1].Value.ToUpperInvariant().Replace('_', '-');
        }

        /// <summary>Ordered JSON object helper: Obj("x", 1, "y", 2).</summary>
        public static List<KeyValuePair<string, object>> Obj(params object[] keyValues)
        {
            var list = new List<KeyValuePair<string, object>>();
            for (int i = 0; i + 1 < keyValues.Length; i += 2)
                list.Add(new KeyValuePair<string, object>((string)keyValues[i], keyValues[i + 1]));
            return list;
        }

        public static double R(double v)
        {
            if (double.IsNaN(v) || double.IsInfinity(v)) return 0;
            return Math.Round(v, 1);
        }

        public static string Clip(string s, int max)
        {
            if (s == null) return null;
            string t = Regex.Replace(s, @"\s+", " ").Trim();
            if (t.Length == 0) return null;
            return t.Length > max ? t.Substring(0, max - 1) + "…" : t;
        }

        public static string Now()
        {
            return DateTime.UtcNow.ToString("yyyy-MM-dd'T'HH:mm:ss.fff'Z'", CultureInfo.InvariantCulture);
        }

        /// <summary>Project root: DEV_REVIEW_ROOT, else the nearest folder above the exe with .git or a .sln/.slnx, else the exe folder.</summary>
        public static string ProjectRoot
        {
            get
            {
                if (_root != null) return _root;
                string env = Environment.GetEnvironmentVariable("DEV_REVIEW_ROOT");
                if (!string.IsNullOrEmpty(env) && Directory.Exists(env)) return _root = Path.GetFullPath(env);
                string start = AppDomain.CurrentDomain.BaseDirectory;
                string dir = start;
                for (int i = 0; i < 10 && !string.IsNullOrEmpty(dir); i++)
                {
                    try
                    {
                        if (Directory.Exists(Path.Combine(dir, ".git")) || File.Exists(Path.Combine(dir, ".git")) ||
                            Directory.GetFiles(dir, "*.sln").Length > 0 || Directory.GetFiles(dir, "*.slnx").Length > 0)
                            return _root = dir.TrimEnd('\\', '/');
                    }
                    catch (Exception) { /* unreadable folder: keep walking */ }
                    dir = Path.GetDirectoryName(dir.TrimEnd('\\', '/'));
                }
                return _root = start.TrimEnd('\\', '/');
            }
        }

        public static string ReviewDir()
        {
            string dir = Path.Combine(ProjectRoot, ".review");
            Directory.CreateDirectory(dir);
            string ignore = Path.Combine(dir, ".gitignore");
            if (!File.Exists(ignore)) File.WriteAllText(ignore, "*\n", new UTF8Encoding(false));
            return dir;
        }

        /// <summary>Path relative to the project root when possible (forward slashes).</summary>
        public static string Relative(string path)
        {
            if (string.IsNullOrEmpty(path)) return path;
            try
            {
                string full = Path.GetFullPath(path);
                string root = ProjectRoot.TrimEnd('\\', '/') + Path.DirectorySeparatorChar;
                if (full.StartsWith(root, StringComparison.OrdinalIgnoreCase)) full = full.Substring(root.Length);
                return full.Replace('\\', '/');
            }
            catch (Exception) { return path; }
        }

        public static string NextPinId(string pinsMdPath)
        {
            int max = 0;
            if (File.Exists(pinsMdPath))
            {
                foreach (Match m in Regex.Matches(File.ReadAllText(pinsMdPath, Encoding.UTF8), @"^## R-(\d+)", RegexOptions.Multiline))
                {
                    int n;
                    if (int.TryParse(m.Groups[1].Value, NumberStyles.Integer, CultureInfo.InvariantCulture, out n) && n > max) max = n;
                }
            }
            return "R-" + (max + 1).ToString("000", CultureInfo.InvariantCulture);
        }

        /// <summary>Appends the pin to .review/pins.md and pins.jsonl. Returns a complete Markdown document for the clipboard.</summary>
        public static string Save(ReviewPin pin)
        {
            string dir = ReviewDir();
            string md = Path.Combine(dir, "pins.md");
            if (pin["pinId"] == null) pin["pinId"] = NextPinId(md);
            if (pin["status"] == null) pin["status"] = "open";
            if (pin["createdAt"] == null) pin["createdAt"] = Now();
            pin["overlayVersion"] = Version;
            string header = Header(pin.Get("platform"));
            string section = ToMarkdownSection(pin);
            var utf8 = new UTF8Encoding(false);
            if (!File.Exists(md) || new FileInfo(md).Length == 0) File.WriteAllText(md, header, utf8);
            File.AppendAllText(md, section, utf8);
            File.AppendAllText(Path.Combine(dir, "pins.jsonl"), ToJson(pin) + "\n", utf8);
            return header + section;
        }

        public static string Header(string platform)
        {
            return "# Visual UI Review Feedback\n\n" +
                   "> DevReviewOverlay v" + Version + " · platform: " + (platform ?? "desktop") +
                   " · newest pin at the bottom · status: open / resolved / wontfix / needs-info\n" +
                   "> How to resolve: grep the `specId` (also its native form, review-contract §2) → open `source` → " +
                   "fall back to `selector` / `textSnippet`. Record each pinId in QA-REVIEW.md.\n";
        }

        public static string ToMarkdownSection(ReviewPin p)
        {
            var sb = new StringBuilder();
            sb.Append("\n## ").Append(p.Get("pinId") ?? "R-???").Append(" · ")
              .Append(p.Get("specId") ?? p.Get("tag") ?? "element").Append(" · ")
              .Append(p.Get("status") ?? "open").Append('\n');

            string comment = (p.Get("comment") ?? "").Replace("\r\n", "\n");
            if (comment.IndexOf('\n') < 0) Line(sb, "comment", comment);
            else
            {
                sb.Append("- **comment**:\n");
                foreach (string l in comment.Split('\n')) sb.Append("  > ").Append(l).Append('\n');
            }

            string spec = p.Get("specId");
            var specInfo = new List<string>();
            if (p.Get("specIdAttr") != null) specInfo.Add(p.Get("specIdAttr"));
            if (p.Get("specIdFrom") != null) specInfo.Add(p.Get("specIdFrom"));
            if (p.Get("specIndex") != null) specInfo.Add("index " + p.Get("specIndex"));
            Line(sb, "specId", spec == null ? "(none)" : Code(spec) + (specInfo.Count > 0 ? " (" + string.Join(", ", specInfo.ToArray()) + ")" : ""));
            if (p.Get("specLabel") != null) Line(sb, "specLabel", OneLine(p.Get("specLabel")));
            if (p.Get("specBehavior") != null) Line(sb, "specBehavior", OneLine(p.Get("specBehavior")));
            if (p.Get("nativeId") != null) Line(sb, "nativeId", Code(p.Get("nativeId")));
            Line(sb, "componentHint", (p.Get("componentHint") == null ? "(none)" : Code(p.Get("componentHint"))) +
                                      (p.Get("platform") != null ? " (" + p.Get("platform") + ")" : ""));
            if (p.Get("source") != null) Line(sb, "source", Code(p.Get("source")));
            Line(sb, "selector", p.Get("selector") == null ? "(none)" : Code(p.Get("selector")));
            if (p.Get("window") != null) Line(sb, "window", p.Get("window"));
            Line(sb, "textSnippet", p.Get("textSnippet") == null ? "(none)" : JsonString(p.Get("textSnippet")));

            string box = Box(p["boundingBox"]);
            if (box != null) Line(sb, "boundingBox", box + " (" + (p.Get("units") ?? "px") + ", relative to the window client area)");
            string screen = Box(p["screenRect"]);
            if (screen != null) Line(sb, "screenRect", screen + " (physical px" + (p.Get("dpiScale") != null ? ", dpiScale " + p.Get("dpiScale") : "") + ")");
            var cp = p["clickPoint"] as IEnumerable<KeyValuePair<string, object>>;
            if (cp != null) Line(sb, "clickPoint", Field(cp, "xPct") + "% / " + Field(cp, "yPct") + "% of the element");
            var st = p["uiState"] as IEnumerable<KeyValuePair<string, object>>;
            if (st != null)
            {
                var parts = new List<string>();
                foreach (var kv in st) parts.Add(kv.Key + "=" + Scalar(kv.Value));
                if (parts.Count > 0) Line(sb, "uiState", string.Join(", ", parts.ToArray()));
            }
            foreach (var kv in p.Fields)
            {
                if (kv.Value == null || Array.IndexOf(KnownKeys, kv.Key) >= 0) continue;
                string s = kv.Value as string;
                var list = kv.Value as IList;
                if (s != null) Line(sb, kv.Key, s.Replace("\r", " ").Replace("\n", " "));
                else if (list != null && !(kv.Value is IEnumerable<KeyValuePair<string, object>>))
                {
                    var items = new List<string>();
                    foreach (object o in list) items.Add(Convert.ToString(o, CultureInfo.InvariantCulture));
                    Line(sb, kv.Key, string.Join("; ", items.ToArray()));
                }
                else Line(sb, kv.Key, ToJson(kv.Value));
            }
            return sb.ToString();
        }

        private static void Line(StringBuilder sb, string key, string value)
        {
            sb.Append("- **").Append(key).Append("**: ").Append(value).Append('\n');
        }

        private static string OneLine(string s)
        {
            return s.Replace("\r", " ").Replace("\n", " ").Replace("\t", " ");
        }

        // ---------- spec-map (references/spec-labels-and-mentions.md sections 1-3) ----------
        public const int SpecLabelMax = 24;

        /// <summary>Label text for the label view and the hover highlight: "ID · label" (label clipped to 24 chars),
        /// "ID ?" when a spec-map is loaded but has no row for the ID, plain "ID" when there is no spec-map.</summary>
        public static string SpecLabelText(string specId)
        {
            if (string.IsNullOrEmpty(specId)) return specId;
            SpecEntry e = SpecMap.Find(specId);
            if (e == null) return SpecMap.Count > 0 ? specId + " ?" : specId;
            string label = Clip(e.Label, SpecLabelMax);
            return label == null ? specId : specId + " · " + label;
        }

        /// <summary>Adds specLabel / specBehavior to the pin when its specId is in the spec-map (re-reads the file if it changed).</summary>
        public static SpecEntry AddSpecInfo(ReviewPin pin)
        {
            if (pin == null) return null;
            SpecMap.Refresh();
            SpecEntry e = SpecMap.Find(pin.Get("specId"));
            if (e == null) return null;
            if (e.Label.Length > 0) pin["specLabel"] = e.Label;
            if (e.Behavior.Length > 0) pin["specBehavior"] = e.Behavior;
            return e;
        }

        /// <summary>"label · behavior · screen" (empty parts left out) for the comment window header, or null.</summary>
        public static string SpecSummary(string specId)
        {
            SpecEntry e = SpecMap.Find(specId);
            if (e == null) return null;
            var parts = new List<string>();
            if (e.Label.Length > 0) parts.Add(e.Label);
            if (e.Behavior.Length > 0) parts.Add(e.Behavior);
            if (e.Screen.Length > 0) parts.Add("[" + e.Screen + "]");
            return parts.Count == 0 ? null : string.Join(" · ", parts.ToArray());
        }

        private static string Code(string s)
        {
            return s.IndexOf('`') < 0 ? "`" + s + "`" : "`` " + s + " ``";
        }

        private static object FieldObj(IEnumerable<KeyValuePair<string, object>> o, string key)
        {
            foreach (var kv in o) if (kv.Key == key) return kv.Value;
            return null;
        }

        private static string Field(IEnumerable<KeyValuePair<string, object>> o, string key)
        {
            return Scalar(FieldObj(o, key));
        }

        private static string Box(object v)
        {
            var o = v as IEnumerable<KeyValuePair<string, object>>;
            if (o == null) return null;
            return "x " + Field(o, "x") + ", y " + Field(o, "y") + ", w " + Field(o, "width") + ", h " + Field(o, "height");
        }

        private static string Scalar(object v)
        {
            if (v == null) return "null";
            if (v is bool) return (bool)v ? "true" : "false";
            if (v is double || v is float || v is decimal)
                return Convert.ToDouble(v, CultureInfo.InvariantCulture).ToString("0.###", CultureInfo.InvariantCulture);
            return Convert.ToString(v, CultureInfo.InvariantCulture);
        }

        public static string ToJson(object v)
        {
            var sb = new StringBuilder();
            WriteJson(sb, v);
            return sb.ToString();
        }

        public static string JsonString(string s)
        {
            var sb = new StringBuilder();
            WriteString(sb, s);
            return sb.ToString();
        }

        private static void WriteJson(StringBuilder sb, object v)
        {
            if (v == null) { sb.Append("null"); return; }
            string s = v as string;
            if (s != null) { WriteString(sb, s); return; }
            if (v is bool) { sb.Append((bool)v ? "true" : "false"); return; }
            if (v is int || v is long || v is short || v is byte || v is uint || v is ulong || v is ushort)
            {
                sb.Append(Convert.ToString(v, CultureInfo.InvariantCulture));
                return;
            }
            if (v is double || v is float || v is decimal)
            {
                double d = Convert.ToDouble(v, CultureInfo.InvariantCulture);
                sb.Append(double.IsNaN(d) || double.IsInfinity(d) ? "null" : d.ToString("0.###", CultureInfo.InvariantCulture));
                return;
            }
            var pin = v as ReviewPin;
            if (pin != null) { WriteObject(sb, pin.Fields); return; }
            var kvs = v as IEnumerable<KeyValuePair<string, object>>;
            if (kvs != null) { WriteObject(sb, kvs); return; }
            var en = v as IEnumerable;
            if (en != null)
            {
                sb.Append('[');
                bool first = true;
                foreach (object x in en)
                {
                    if (!first) sb.Append(',');
                    first = false;
                    WriteJson(sb, x);
                }
                sb.Append(']');
                return;
            }
            WriteString(sb, Convert.ToString(v, CultureInfo.InvariantCulture));
        }

        private static void WriteObject(StringBuilder sb, IEnumerable<KeyValuePair<string, object>> fields)
        {
            sb.Append('{');
            bool first = true;
            foreach (var kv in fields)
            {
                if (!first) sb.Append(',');
                first = false;
                WriteString(sb, kv.Key);
                sb.Append(':');
                WriteJson(sb, kv.Value);
            }
            sb.Append('}');
        }

        private static void WriteString(StringBuilder sb, string s)
        {
            sb.Append('"');
            foreach (char c in s)
            {
                switch (c)
                {
                    case '"': sb.Append("\\\""); break;
                    case '\\': sb.Append("\\\\"); break;
                    case '\n': sb.Append("\\n"); break;
                    case '\r': sb.Append("\\r"); break;
                    case '\t': sb.Append("\\t"); break;
                    default:
                        if (c < 0x20) sb.Append("\\u").Append(((int)c).ToString("x4", CultureInfo.InvariantCulture));
                        else sb.Append(c);
                        break;
                }
            }
            sb.Append('"');
        }
    }

    /// <summary>One row of spec-map.tsv: ID, kind, label, behavior, screen (missing cells are "").</summary>
    internal sealed class SpecEntry
    {
        public string Id = "";
        public string Kind = "";
        public string Label = "";
        public string Behavior = "";
        public string Screen = "";
    }

    /// <summary>
    /// The screen spec as the app reads it: DEV_REVIEW_SPEC_MAP, else &lt;project root&gt;/.review/spec-map.tsv.
    /// TSV (UTF-8, LF): ID, kind, label, behavior, screen; '#' lines are comments; the first row for an ID wins.
    /// A missing or unreadable file is an empty map (labels then show the ID only). Refresh() re-reads the file
    /// only when its path, write time or size changed. Thread-safe (the UIA picker reads it from a worker thread).
    /// </summary>
    internal static class SpecMap
    {
        private static readonly object Gate = new object();
        private static Dictionary<string, SpecEntry> _entries = new Dictionary<string, SpecEntry>(StringComparer.Ordinal);
        private static string _path;
        private static DateTime _stamp = DateTime.MinValue;
        private static long _length = -2;

        /// <summary>The file in use: DEV_REVIEW_SPEC_MAP when it names an existing file, else the project root one.</summary>
        public static string FilePath
        {
            get
            {
                string env = Environment.GetEnvironmentVariable("DEV_REVIEW_SPEC_MAP");
                if (!string.IsNullOrEmpty(env))
                {
                    try
                    {
                        string full = Path.GetFullPath(env.Trim().Trim('"'));
                        if (File.Exists(full)) return full;
                    }
                    catch (Exception) { /* bad path: fall back to the project root */ }
                }
                return Path.Combine(Path.Combine(ReviewCore.ProjectRoot, ".review"), "spec-map.tsv");
            }
        }

        public static int Count
        {
            get
            {
                if (_path == null) Refresh(); // first use: load once
                lock (Gate) return _entries.Count;
            }
        }

        /// <summary>Re-reads the file when it changed since the last read. Never throws.</summary>
        public static void Refresh()
        {
            lock (Gate)
            {
                string path;
                DateTime stamp = DateTime.MinValue;
                long length = -1;
                try
                {
                    path = FilePath;
                    var fi = new FileInfo(path);
                    if (fi.Exists)
                    {
                        stamp = fi.LastWriteTimeUtc;
                        length = fi.Length;
                    }
                }
                catch (Exception) { return; }
                if (string.Equals(path, _path, StringComparison.OrdinalIgnoreCase) && stamp == _stamp && length == _length) return;
                var map = new Dictionary<string, SpecEntry>(StringComparer.Ordinal);
                if (length >= 0)
                {
                    try { Parse(File.ReadAllLines(path, Encoding.UTF8), map); }
                    catch (Exception) { return; } // locked while being written: keep the old map, retry next time
                }
                _entries = map;
                _path = path;
                _stamp = stamp;
                _length = length;
            }
        }

        /// <summary>Row for a spec ID in any notation (SCR01_BTN_SUBMIT, scr01-btn-submit ...), or null. Does not re-read the file.</summary>
        public static SpecEntry Find(string specId)
        {
            if (string.IsNullOrEmpty(specId)) return null;
            string key = ReviewCore.ToSpecId(specId) ?? specId.Trim().ToUpperInvariant();
            if (_path == null) Refresh(); // first use: load once
            lock (Gate)
            {
                SpecEntry e;
                return _entries.TryGetValue(key, out e) ? e : null;
            }
        }

        internal static void Parse(IEnumerable<string> lines, Dictionary<string, SpecEntry> map)
        {
            foreach (string raw in lines)
            {
                if (raw == null) continue;
                string line = raw.TrimEnd('\r', '\n');
                string trimmed = line.Trim();
                if (trimmed.Length == 0 || trimmed[0] == '#') continue;
                string[] c = line.Split('\t');
                string first = c[0].Trim().TrimStart('﻿');
                string id = ReviewCore.ToSpecId(first) ?? first.ToUpperInvariant();
                if (id.Length == 0 || map.ContainsKey(id)) continue; // first row wins
                var e = new SpecEntry();
                e.Id = id;
                e.Kind = Cell(c, 1);
                e.Label = Cell(c, 2);
                e.Behavior = Cell(c, 3);
                e.Screen = Cell(c, 4);
                map.Add(id, e);
            }
        }

        private static string Cell(string[] cells, int i)
        {
            return i < cells.Length ? cells[i].Trim() : "";
        }
    }
}
#endif
