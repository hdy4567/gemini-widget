// DevReviewCore.cs - shared core of the .NET desktop review adapters (WPF / WinForms). DEBUG ONLY.
// Skill: storyboard-to-screen-review v2.0.0. Copy this file verbatim; do not retype it.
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
        public const string Version = "2.0.0";

        private static readonly Regex SpecToken = new Regex(
            @"^(?:IDC_|IDD_)?((?:SCR\d{2,3}|CMN)(?:[-_][A-Z0-9]+){2,})$",
            RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

        private static readonly string[] KnownKeys =
        {
            "pinId", "status", "platform", "comment", "specId", "specIdAttr", "specIdFrom", "specIndex", "nativeId",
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
}
#endif
