// DevReviewOverlay.cpp - Figma-style click-to-review for MFC / Win32 apps. DEBUG ONLY.
// Skill: storyboard-to-screen-review v3.1.0. Copy DevReviewOverlay.h/.cpp verbatim (ASCII only).
// Build settings for this file: "Not Using Precompiled Headers" + excluded from Release builds
// (see references/adapter-mfc.md). Everything below compiles only when _DEBUG is defined.
// MFC apps (_AFXDLL, or define DEVREVIEW_MFC for static MFC) also get dialog/view class names.
// Release-scan marker: VISUAL_REVIEW_OVERLAY_SENTINEL
#ifdef _DEBUG

#if defined(_AFXDLL) || defined(DEVREVIEW_MFC)
#include <afxwin.h>
#define DEVREVIEW_HAS_MFC 1
#else
#include <windows.h>
#endif
#include <commctrl.h>
#include <algorithm>
#include <cstring>
#include <cwchar>
#include <cwctype>
#include <map>
#include <string>
#include <typeinfo>
#include <utility>
#include <vector>
#include "DevReviewOverlay.h"

namespace
{
// ---------- constants ----------
const wchar_t kSentinel[] = L"VISUAL_REVIEW_OVERLAY_SENTINEL";
const wchar_t kVersion[] = L"3.1.0";
const UINT kPickMsg = WM_APP + 0x5A1;
const COLORREF kAccent = RGB(0xFF, 0x3B, 0x6B);
const COLORREF kColorKey = RGB(0xFF, 0x00, 0xFF);
const COLORREF kToastBack = RGB(0x1D, 0x1F, 0x23);
const wchar_t kHighlightClass[] = L"DevReviewOverlayHighlight";
const wchar_t kCommentClass[] = L"DevReviewOverlayComment";
const wchar_t kToastClass[] = L"DevReviewOverlayToast";
const wchar_t kLabelClass[] = L"DevReviewOverlayLabels";
const COLORREF kLabelLine = RGB(0x25, 0x63, 0xEB);
const COLORREF kLabelBack = RGB(0x1D, 0x4E, 0xD8);
const size_t kLabelMax = 300;     // labels drawn at once (the rest are counted as +N)
const size_t kLabelChars = 24;    // spec label characters before the ellipsis
const UINT kLabelRefreshMs = 500; // at most twice per second, only while labels are on
const int kInfoId = 100;
const int kEditId = 101;
const int kSaveId = IDOK;
const int kCancelId = IDCANCEL;

// Korean UI text (same wording as the WPF / WinForms adapters), escaped to keep this file ASCII.
const wchar_t kTitlePrefix[] = L"\uB9AC\uBDF0 \uCF54\uBA58\uD2B8 \u2014 "; // review comment -
const wchar_t kSave[] = L"\uC800\uC7A5 (Ctrl+Enter)"; // save
const wchar_t kCancel[] = L"\uCDE8\uC18C (Esc)"; // cancel
const wchar_t kSavedSuffix[] = L" \uC800\uC7A5\uB428 \u00B7 \uD074\uB9BD\uBCF4\uB4DC\uC5D0 \uBCF5\uC0AC\uB428 \u2192 AI \uCC44\uD305\uC5D0 \uBD99\uC5EC\uB123\uAE30"; // saved, copied to clipboard
const wchar_t kModeOn[] = L"\uB9AC\uBDF0 \uBAA8\uB4DC ON \u2014 \uCEE8\uD2B8\uB864\uC744 \uD074\uB9AD\uD558\uC138\uC694 (Esc: \uB044\uAE30)"; // review mode on
const wchar_t kSaveFailed[] = L"\uB9AC\uBDF0 \uD540\uC744 \uC800\uC7A5\uD558\uC9C0 \uBABB\uD588\uC5B4\uC694: .review \uD3F4\uB354\uC5D0 \uC4F8 \uC218 \uC5C6\uC74C"; // could not save
const wchar_t kNoSpec[] = L"(spec ID \uC5C6\uC74C)"; // no spec ID

// ---------- state ----------
HHOOK g_mouseHook = nullptr;
HHOOK g_keyHook = nullptr;
HWND g_highlight = nullptr;
HWND g_commentWnd = nullptr;
HFONT g_font = nullptr;
bool g_active = false;
bool g_suspended = false;
std::wstring g_hlLabel;
RECT g_hlBox = {};
RECT g_hlLabelBox = {};
std::wstring g_hoverKey;
DevReview::CustomHitTestFn g_customHitTest = nullptr;
// Replaces the comment window (tests / automation). Return an empty string to cancel.
std::wstring (*g_commentOverride)(const std::wstring& title, const std::wstring& details) = nullptr;

struct ResourceName
{
    std::wstring name;
    std::wstring header;
};
std::multimap<int, ResourceName> g_ids;
std::vector<std::wstring> g_headers;
bool g_idsLoaded = false;
std::wstring g_rootCache;
std::map<std::wstring, std::wstring> g_rcCache;

// spec-map (.review/spec-map.tsv): spec ID -> design-spec row
struct SpecInfo
{
    std::wstring kind, label, behavior, screen;
};
std::map<std::wstring, SpecInfo> g_specMap;
std::wstring g_specMapPath;
FILETIME g_specMapTime = {};
bool g_specMapChecked = false;
bool g_specMapExists = false;

// label view: one click-through layer per visible top-level window of this thread
struct LabelItem
{
    RECT box; // layer coordinates
    RECT tag;
    std::wstring text;
};
struct LabelLayer
{
    HWND owner;
    RECT frame; // owner window rect (screen)
    UINT dpi;
    std::vector<LabelItem> items;
    std::wstring more; // "+N" when over kLabelMax
    RECT moreBox;
    LabelLayer() : owner(nullptr), dpi(96)
    {
        frame.left = frame.top = frame.right = frame.bottom = 0;
        moreBox = frame;
    }
};
std::map<HWND, LabelLayer> g_labelLayers; // key: our layer window
std::map<UINT, HFONT> g_labelFonts;       // key: dpi
bool g_labelsOn = false;
UINT_PTR g_labelTimer = 0;

struct Target
{
    HWND hwnd;
    RECT screen;
    std::wstring customId;
    int index;
    Target() : hwnd(nullptr), index(-1) { screen.left = screen.top = screen.right = screen.bottom = 0; }
};

struct Box
{
    long x, y, w, h;
};

struct Pin
{
    std::wstring pinId, status, platform, comment;
    std::wstring specId, specIdAttr, specIdFrom, specIndex, nativeId, componentHint, source, selector, window, textSnippet;
    bool hasSpecInfo; // specId found in the spec-map -> specLabel / specBehavior
    std::wstring specLabel, specBehavior;
    bool hasBox;
    Box box, screen;
    double dpiScale;
    bool hasDlu;
    Box dlu;
    bool hasClick;
    double clickX, clickY;
    std::vector<std::pair<std::wstring, std::wstring> > uiState; // name -> JSON literal
    std::wstring className, resourceHeader, createdAt;
    int controlId;
    Pin() : hasSpecInfo(false), hasBox(false), dpiScale(1.0), hasDlu(false), hasClick(false), clickX(0), clickY(0), controlId(0)
    {
        box.x = box.y = box.w = box.h = 0;
        screen = dlu = box;
    }
};

// ---------- string helpers ----------
std::wstring Trim(const std::wstring& s)
{
    size_t a = s.find_first_not_of(L" \t\r\n");
    if (a == std::wstring::npos) return std::wstring();
    size_t b = s.find_last_not_of(L" \t\r\n");
    return s.substr(a, b - a + 1);
}

std::wstring Clip(const std::wstring& s, size_t max)
{
    std::wstring o;
    bool space = false;
    for (size_t i = 0; i < s.size(); ++i)
    {
        wchar_t c = s[i];
        if (c == L' ' || c == L'\t' || c == L'\r' || c == L'\n') { space = !o.empty(); continue; }
        if (space) { o += L' '; space = false; }
        o += c;
    }
    if (o.size() > max) o = o.substr(0, max - 1) + L"\u2026";
    return o;
}

std::wstring StripAmp(const std::wstring& s)
{
    std::wstring o;
    for (size_t i = 0; i < s.size(); ++i)
    {
        if (s[i] == L'&')
        {
            if (i + 1 < s.size() && s[i + 1] == L'&') { o += L'&'; ++i; }
            continue;
        }
        o += s[i];
    }
    return o;
}

bool StartsWith(const std::wstring& s, const wchar_t* prefix)
{
    size_t n = wcslen(prefix);
    return s.size() >= n && s.compare(0, n, prefix) == 0;
}

bool IsAsciiUpperOrDigit(wchar_t c)
{
    return (c >= L'A' && c <= L'Z') || (c >= L'0' && c <= L'9');
}

std::wstring Num(double v)
{
    wchar_t b[48];
    if (v == static_cast<double>(static_cast<long long>(v)))
    {
        swprintf_s(b, L"%lld", static_cast<long long>(v));
        return b;
    }
    swprintf_s(b, L"%.2f", v);
    std::wstring s = b;
    while (!s.empty() && s[s.size() - 1] == L'0') s.erase(s.size() - 1);
    if (!s.empty() && s[s.size() - 1] == L'.') s.erase(s.size() - 1);
    return s;
}

std::wstring Int(long long v)
{
    wchar_t b[32];
    swprintf_s(b, L"%lld", v);
    return b;
}

// IDC_SCR01_BTN_SUBMIT / SCR01_BTN_SUBMIT / scr01-btn-submit -> SCR01-BTN-SUBMIT, otherwise empty.
std::wstring ToSpecId(const std::wstring& raw)
{
    std::wstring s = Trim(raw);
    for (size_t i = 0; i < s.size(); ++i)
    {
        if (s[i] >= L'a' && s[i] <= L'z') s[i] = static_cast<wchar_t>(s[i] - L'a' + L'A');
        else if (s[i] == L'_') s[i] = L'-';
    }
    if (StartsWith(s, L"IDC-") || StartsWith(s, L"IDD-")) s = s.substr(4);
    size_t i = 0;
    if (StartsWith(s, L"SCR"))
    {
        i = 3;
        size_t digits = 0;
        while (i < s.size() && s[i] >= L'0' && s[i] <= L'9') { ++i; ++digits; }
        if (digits < 2 || digits > 3) return std::wstring();
    }
    else if (StartsWith(s, L"CMN")) i = 3;
    else return std::wstring();
    int segments = 0;
    while (i < s.size())
    {
        if (s[i] != L'-') return std::wstring();
        size_t start = ++i;
        while (i < s.size() && IsAsciiUpperOrDigit(s[i])) ++i;
        if (i == start) return std::wstring();
        ++segments;
    }
    return segments >= 2 ? s : std::wstring();
}

std::wstring J(const std::wstring& s) // JSON string literal
{
    std::wstring o = L"\"";
    for (size_t i = 0; i < s.size(); ++i)
    {
        wchar_t c = s[i];
        switch (c)
        {
        case L'"': o += L"\\\""; break;
        case L'\\': o += L"\\\\"; break;
        case L'\n': o += L"\\n"; break;
        case L'\r': o += L"\\r"; break;
        case L'\t': o += L"\\t"; break;
        default:
            if (c < 0x20)
            {
                wchar_t b[8];
                swprintf_s(b, L"\\u%04x", static_cast<unsigned>(c));
                o += b;
            }
            else o += c;
        }
    }
    return o + L"\"";
}

std::wstring Code(const std::wstring& s)
{
    return s.find(L'`') == std::wstring::npos ? L"`" + s + L"`" : L"`` " + s + L" ``";
}

// ---------- files ----------
std::string Utf8(const std::wstring& w)
{
    if (w.empty()) return std::string();
    int n = WideCharToMultiByte(CP_UTF8, 0, w.c_str(), static_cast<int>(w.size()), nullptr, 0, nullptr, nullptr);
    std::string s(static_cast<size_t>(n), '\0');
    WideCharToMultiByte(CP_UTF8, 0, w.c_str(), static_cast<int>(w.size()), &s[0], n, nullptr, nullptr);
    return s;
}

bool PathExists(const std::wstring& p)
{
    return GetFileAttributesW(p.c_str()) != INVALID_FILE_ATTRIBUTES;
}

bool IsDirectory(const std::wstring& p)
{
    DWORD a = GetFileAttributesW(p.c_str());
    return a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_DIRECTORY) != 0;
}

bool HasMatch(const std::wstring& dir, const wchar_t* pattern)
{
    WIN32_FIND_DATAW fd;
    HANDLE h = FindFirstFileW((dir + L"\\" + pattern).c_str(), &fd);
    if (h == INVALID_HANDLE_VALUE) return false;
    FindClose(h);
    return true;
}

std::string ReadBytes(const std::wstring& path)
{
    std::string data;
    HANDLE h = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (h == INVALID_HANDLE_VALUE) return data;
    LARGE_INTEGER size;
    if (GetFileSizeEx(h, &size) && size.QuadPart > 0 && size.QuadPart < 64LL * 1024 * 1024)
    {
        data.resize(static_cast<size_t>(size.QuadPart));
        DWORD read = 0;
        if (!ReadFile(h, &data[0], static_cast<DWORD>(data.size()), &read, nullptr)) read = 0;
        data.resize(read);
    }
    CloseHandle(h);
    return data;
}

// resource.h / .rc text: UTF-16LE (BOM), UTF-8 (BOM or valid), else the ANSI code page.
std::wstring ReadText(const std::wstring& path)
{
    std::string b = ReadBytes(path);
    if (b.size() >= 2 && static_cast<unsigned char>(b[0]) == 0xFF && static_cast<unsigned char>(b[1]) == 0xFE)
        return std::wstring(reinterpret_cast<const wchar_t*>(b.data() + 2), (b.size() - 2) / 2);
    size_t skip = (b.size() >= 3 && static_cast<unsigned char>(b[0]) == 0xEF && static_cast<unsigned char>(b[1]) == 0xBB &&
                   static_cast<unsigned char>(b[2]) == 0xBF) ? 3 : 0;
    if (b.size() <= skip) return std::wstring();
    const char* src = b.data() + skip;
    int len = static_cast<int>(b.size() - skip);
    UINT cp = CP_UTF8;
    int n = MultiByteToWideChar(cp, MB_ERR_INVALID_CHARS, src, len, nullptr, 0);
    if (n <= 0) { cp = CP_ACP; n = MultiByteToWideChar(cp, 0, src, len, nullptr, 0); }
    if (n <= 0) return std::wstring();
    std::wstring w(static_cast<size_t>(n), L'\0');
    MultiByteToWideChar(cp, 0, src, len, &w[0], n);
    return w;
}

bool WriteBytes(const std::wstring& path, const std::string& bytes, bool append)
{
    HANDLE h = CreateFileW(path.c_str(), append ? FILE_APPEND_DATA : GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE,
                           nullptr, append ? OPEN_ALWAYS : CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (h == INVALID_HANDLE_VALUE) return false;
    DWORD written = 0;
    BOOL ok = bytes.empty() ? TRUE : WriteFile(h, bytes.data(), static_cast<DWORD>(bytes.size()), &written, nullptr);
    CloseHandle(h);
    return ok && written == bytes.size();
}

std::wstring ExeDir()
{
    std::vector<wchar_t> buf(32768);
    DWORD n = GetModuleFileNameW(nullptr, &buf[0], static_cast<DWORD>(buf.size()));
    std::wstring s(&buf[0], n);
    size_t p = s.find_last_of(L"\\/");
    return p == std::wstring::npos ? s : s.substr(0, p);
}

std::wstring ParentDir(const std::wstring& dir)
{
    size_t p = dir.find_last_of(L"\\/");
    if (p == std::wstring::npos || p < 2) return std::wstring();
    return dir.substr(0, p);
}

std::wstring EnvVar(const wchar_t* name)
{
    std::vector<wchar_t> buf(32768);
    DWORD n = GetEnvironmentVariableW(name, &buf[0], static_cast<DWORD>(buf.size()));
    return n > 0 && n < buf.size() ? std::wstring(&buf[0], n) : std::wstring();
}

// DEV_REVIEW_ROOT, else the nearest folder above the exe with .git or a .sln/.slnx, else the exe folder.
std::wstring ProjectRoot()
{
    if (!g_rootCache.empty()) return g_rootCache;
    std::wstring env = EnvVar(L"DEV_REVIEW_ROOT");
    if (!env.empty() && IsDirectory(env)) return g_rootCache = env;
    std::wstring start = ExeDir();
    std::wstring dir = start;
    for (int i = 0; i < 10 && !dir.empty(); ++i)
    {
        if (PathExists(dir + L"\\.git") || HasMatch(dir, L"*.sln") || HasMatch(dir, L"*.slnx")) return g_rootCache = dir;
        dir = ParentDir(dir);
    }
    return g_rootCache = start;
}

std::wstring Relative(const std::wstring& path)
{
    std::wstring root = ProjectRoot() + L"\\";
    std::wstring r = (path.size() > root.size() && _wcsnicmp(path.c_str(), root.c_str(), root.size()) == 0) ? path.substr(root.size()) : path;
    std::replace(r.begin(), r.end(), L'\\', L'/');
    return r;
}

std::wstring ReviewDir()
{
    std::wstring dir = ProjectRoot() + L"\\.review";
    CreateDirectoryW(dir.c_str(), nullptr);
    std::wstring ignore = dir + L"\\.gitignore";
    if (!PathExists(ignore)) WriteBytes(ignore, "*\n", false);
    return dir;
}

// ---------- resource.h ----------
bool IsSkippedDir(const std::wstring& n)
{
    static const wchar_t* const skip[] = { L".git", L".vs", L"x64", L"x86", L"Win32", L"ARM64", L"Debug", L"Release",
                                           L"packages", L"node_modules", L"obj", L"bin", L".review" };
    for (size_t i = 0; i < sizeof(skip) / sizeof(skip[0]); ++i)
        if (_wcsicmp(n.c_str(), skip[i]) == 0) return true;
    return false;
}

void AddHeader(const std::wstring& path)
{
    if (!PathExists(path) || IsDirectory(path)) return;
    for (size_t i = 0; i < g_headers.size(); ++i)
        if (_wcsicmp(g_headers[i].c_str(), path.c_str()) == 0) return;
    g_headers.push_back(path);
}

void ParseHeader(const std::wstring& path)
{
    std::wstring text = ReadText(path);
    size_t pos = 0;
    while (pos < text.size())
    {
        size_t eol = text.find(L'\n', pos);
        if (eol == std::wstring::npos) eol = text.size();
        std::wstring line = text.substr(pos, eol - pos);
        pos = eol + 1;
        size_t i = line.find_first_not_of(L" \t");
        if (i == std::wstring::npos || line.compare(i, 7, L"#define") != 0) continue;
        size_t ns = line.find_first_not_of(L" \t", i + 7);
        if (ns == std::wstring::npos) continue;
        size_t ne = ns;
        while (ne < line.size() && (iswalnum(line[ne]) || line[ne] == L'_')) ++ne;
        if (ne == ns) continue;
        size_t vs = line.find_first_not_of(L" \t(", ne);
        if (vs == std::wstring::npos) continue;
        wchar_t* end = nullptr;
        long v = wcstol(line.c_str() + vs, &end, 0);
        if (end == line.c_str() + vs) continue;
        ResourceName rn;
        rn.name = line.substr(ns, ne - ns);
        rn.header = path;
        g_ids.insert(std::make_pair(static_cast<int>(v), rn));
    }
}

void LoadResourceIds(const wchar_t* explicitPaths)
{
    g_ids.clear();
    g_headers.clear();
    std::wstring list = explicitPaths ? explicitPaths : L"";
    if (list.empty()) list = EnvVar(L"DEV_REVIEW_RESOURCE_H");
    if (!list.empty())
    {
        size_t start = 0;
        while (start <= list.size())
        {
            size_t semi = list.find(L';', start);
            if (semi == std::wstring::npos) semi = list.size();
            std::wstring one = Trim(list.substr(start, semi - start));
            if (!one.empty()) AddHeader(one);
            start = semi + 1;
        }
    }
    else
    {
        std::wstring dir = ExeDir();
        for (int level = 0; level < 6 && !dir.empty() && g_headers.empty(); ++level)
        {
            AddHeader(dir + L"\\resource.h");
            WIN32_FIND_DATAW fd;
            HANDLE h = FindFirstFileW((dir + L"\\*").c_str(), &fd);
            if (h != INVALID_HANDLE_VALUE)
            {
                do
                {
                    std::wstring n = fd.cFileName;
                    if (!(fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) || n == L"." || n == L".." || IsSkippedDir(n)) continue;
                    AddHeader(dir + L"\\" + n + L"\\resource.h");
                } while (FindNextFileW(h, &fd));
                FindClose(h);
            }
            dir = ParentDir(dir);
        }
    }
    for (size_t i = 0; i < g_headers.size(); ++i) ParseHeader(g_headers[i]);
    g_idsLoaded = true;
}

std::wstring IdName(int id, std::wstring* header)
{
    if (id == 0 || id == -1 || id == 0xFFFF) return std::wstring();
    std::pair<std::multimap<int, ResourceName>::const_iterator, std::multimap<int, ResourceName>::const_iterator> range = g_ids.equal_range(id);
    std::wstring best, bestHeader;
    int bestScore = -1;
    for (std::multimap<int, ResourceName>::const_iterator it = range.first; it != range.second; ++it)
    {
        const std::wstring& n = it->second.name;
        int score = !ToSpecId(n).empty() ? 3 : (StartsWith(n, L"IDC_") ? 2 : (StartsWith(n, L"ID") ? 1 : 0));
        if (score > bestScore) { best = n; bestHeader = it->second.header; bestScore = score; }
    }
    if (best.empty())
    {
        static const wchar_t* const std_ids[] = { L"", L"IDOK", L"IDCANCEL", L"IDABORT", L"IDRETRY", L"IDIGNORE", L"IDYES", L"IDNO", L"IDCLOSE", L"IDHELP" };
        if (id > 0 && id < 10) best = std_ids[id];
    }
    if (header) *header = bestHeader;
    return best;
}

// First line of a .rc file (next to resource.h) that uses the symbol, as "path:line".
std::wstring RcSourceOf(const std::wstring& symbol, const std::wstring& header)
{
    std::wstring dir = ParentDir(header);
    if (dir.empty() || symbol.empty()) return std::wstring();
    WIN32_FIND_DATAW fd;
    HANDLE h = FindFirstFileW((dir + L"\\*.rc").c_str(), &fd);
    if (h == INVALID_HANDLE_VALUE) return std::wstring();
    std::wstring result;
    do
    {
        std::wstring path = dir + L"\\" + fd.cFileName;
        std::map<std::wstring, std::wstring>::iterator cached = g_rcCache.find(path);
        if (cached == g_rcCache.end()) cached = g_rcCache.insert(std::make_pair(path, ReadText(path))).first;
        const std::wstring& text = cached->second;
        size_t at = 0;
        while ((at = text.find(symbol, at)) != std::wstring::npos)
        {
            bool left = at == 0 || !(iswalnum(text[at - 1]) || text[at - 1] == L'_');
            size_t after = at + symbol.size();
            bool right = after >= text.size() || !(iswalnum(text[after]) || text[after] == L'_');
            if (left && right)
            {
                long line = 1 + static_cast<long>(std::count(text.begin(), text.begin() + static_cast<std::ptrdiff_t>(at), L'\n'));
                result = Relative(path) + L":" + Int(line);
                break;
            }
            at = after;
        }
    } while (result.empty() && FindNextFileW(h, &fd));
    FindClose(h);
    return result;
}

// ---------- spec-map (references/spec-labels-and-mentions.md section 1) ----------
std::wstring FromUtf8(const std::string& b)
{
    size_t skip = (b.size() >= 3 && static_cast<unsigned char>(b[0]) == 0xEF && static_cast<unsigned char>(b[1]) == 0xBB &&
                   static_cast<unsigned char>(b[2]) == 0xBF) ? 3 : 0;
    if (b.size() <= skip) return std::wstring();
    int len = static_cast<int>(b.size() - skip);
    int n = MultiByteToWideChar(CP_UTF8, 0, b.data() + skip, len, nullptr, 0);
    if (n <= 0) return std::wstring();
    std::wstring w(static_cast<size_t>(n), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, b.data() + skip, len, &w[0], n);
    return w;
}

// DEV_REVIEW_SPEC_MAP (when that file exists), else <project root>\.review\spec-map.tsv.
std::wstring SpecMapPath()
{
    std::wstring env = Trim(EnvVar(L"DEV_REVIEW_SPEC_MAP"));
    if (!env.empty() && PathExists(env) && !IsDirectory(env)) return env;
    return ProjectRoot() + L"\\.review\\spec-map.tsv";
}

// Re-reads the TSV only when its path or write time changed. A missing file is an empty map (not an error).
void LoadSpecMap()
{
    std::wstring path = SpecMapPath();
    WIN32_FILE_ATTRIBUTE_DATA fa;
    ZeroMemory(&fa, sizeof(fa));
    bool exists = GetFileAttributesExW(path.c_str(), GetFileExInfoStandard, &fa) && !(fa.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY);
    FILETIME stamp = {};
    if (exists) stamp = fa.ftLastWriteTime;
    if (g_specMapChecked && exists == g_specMapExists && path == g_specMapPath && CompareFileTime(&stamp, &g_specMapTime) == 0) return;
    g_specMapChecked = true;
    g_specMapExists = exists;
    g_specMapPath = path;
    g_specMapTime = stamp;
    g_specMap.clear();
    if (!exists) return;
    std::wstring text = FromUtf8(ReadBytes(path));
    size_t pos = 0;
    while (pos < text.size())
    {
        size_t eol = text.find(L'\n', pos);
        if (eol == std::wstring::npos) eol = text.size();
        std::wstring line = text.substr(pos, eol - pos);
        pos = eol + 1;
        if (!line.empty() && line[line.size() - 1] == L'\r') line.erase(line.size() - 1);
        if (Trim(line).empty() || line[0] == L'#') continue; // comment / header
        std::vector<std::wstring> f; // ID, kind, label, behavior, screen
        size_t start = 0;
        for (;;)
        {
            size_t tab = line.find(L'\t', start);
            if (tab == std::wstring::npos) { f.push_back(Trim(line.substr(start))); break; }
            f.push_back(Trim(line.substr(start, tab - start)));
            start = tab + 1;
        }
        std::wstring id = ToSpecId(f[0]);
        if (id.empty() || g_specMap.find(id) != g_specMap.end()) continue; // first row wins
        SpecInfo s;
        if (f.size() > 1) s.kind = f[1];
        if (f.size() > 2) s.label = f[2];
        if (f.size() > 3) s.behavior = f[3];
        if (f.size() > 4) s.screen = f[4];
        g_specMap.insert(std::make_pair(id, s));
    }
}

const SpecInfo* FindSpec(const std::wstring& specId)
{
    if (specId.empty()) return nullptr;
    std::map<std::wstring, SpecInfo>::const_iterator it = g_specMap.find(specId);
    return it == g_specMap.end() ? nullptr : &it->second;
}

// Whitespace collapsed; more than kLabelChars characters -> first kLabelChars + U+2026.
std::wstring ShortLabel(const std::wstring& s)
{
    std::wstring o = Clip(s, static_cast<size_t>(-1));
    if (o.size() <= kLabelChars) return o;
    size_t n = kLabelChars;
    if (o[n - 1] >= 0xD800 && o[n - 1] <= 0xDBFF) --n; // do not split a surrogate pair
    return o.substr(0, n) + L"\u2026";
}

// "SCR01-BTN-SUBMIT \u00B7 label"; an ID missing from an existing spec-map gets " ?" when markUnknown.
std::wstring SpecCaption(const std::wstring& specId, bool markUnknown)
{
    const SpecInfo* s = FindSpec(specId);
    if (!s) return markUnknown && g_specMapExists ? specId + L" ?" : specId;
    std::wstring label = ShortLabel(s->label);
    return label.empty() ? specId : specId + L" \u00B7 " + label;
}

// ---------- windows ----------
std::wstring ClassOf(HWND h)
{
    wchar_t b[256];
    int n = GetClassNameW(h, b, 256);
    return std::wstring(b, n > 0 ? n : 0);
}

std::wstring WindowText(HWND h)
{
    int n = GetWindowTextLengthW(h);
    if (n <= 0) return std::wstring();
    std::vector<wchar_t> b(static_cast<size_t>(n) + 1);
    n = GetWindowTextW(h, &b[0], n + 1);
    return std::wstring(&b[0], n > 0 ? n : 0);
}

std::wstring FriendlyType(HWND h)
{
    std::wstring c = ClassOf(h);
    if (_wcsicmp(c.c_str(), L"Button") == 0)
    {
        switch (GetWindowLongW(h, GWL_STYLE) & BS_TYPEMASK)
        {
        case BS_CHECKBOX: case BS_AUTOCHECKBOX: case BS_3STATE: case BS_AUTO3STATE: return L"CheckBox";
        case BS_RADIOBUTTON: case BS_AUTORADIOBUTTON: return L"RadioButton";
        case BS_GROUPBOX: return L"GroupBox";
        default: return L"Button";
        }
    }
    static const wchar_t* const map[][2] = {
        { L"Edit", L"Edit" }, { L"Static", L"Static" }, { L"ComboBox", L"ComboBox" }, { L"ComboBoxEx32", L"ComboBox" },
        { L"ListBox", L"ListBox" }, { L"SysListView32", L"ListView" }, { L"SysTreeView32", L"TreeView" },
        { L"SysTabControl32", L"Tab" }, { L"msctls_trackbar32", L"Slider" }, { L"msctls_progress32", L"ProgressBar" },
        { L"msctls_updown32", L"Spin" }, { L"SysDateTimePick32", L"DateTimePicker" }, { L"SysMonthCal32", L"MonthCalendar" },
        { L"SysIPAddress32", L"IPAddress" }, { L"SysLink", L"Link" }, { L"RichEdit20W", L"RichEdit" },
        { L"RICHEDIT50W", L"RichEdit" }, { L"ScrollBar", L"ScrollBar" }, { L"#32770", L"Dialog" },
        { L"msctls_statusbar32", L"StatusBar" }, { L"ToolbarWindow32", L"Toolbar" }, { L"SysHeader32", L"Header" },
        { L"MDIClient", L"MDIClient" },
    };
    for (size_t i = 0; i < sizeof(map) / sizeof(map[0]); ++i)
        if (_wcsicmp(c.c_str(), map[i][0]) == 0) return map[i][1];
    return c; // MFC Afx* windows and custom classes keep their class name
}

bool IsTextInput(const std::wstring& type)
{
    return type == L"Edit" || type == L"RichEdit" || type == L"ComboBox" || type == L"DateTimePicker" || type == L"IPAddress";
}

std::wstring MfcClassOf(HWND h)
{
#ifdef DEVREVIEW_HAS_MFC
    CWnd* w = CWnd::FromHandlePermanent(h);
    if (!w) return std::wstring();
    const char* raw = nullptr;
#ifdef _CPPRTTI
    raw = typeid(*w).name();
#else
    CRuntimeClass* rc = w->GetRuntimeClass();
    raw = rc ? rc->m_lpszClassName : nullptr;
#endif
    if (!raw) return std::wstring();
    std::string s = raw;
    if (s.compare(0, 6, "class ") == 0) s = s.substr(6);
    else if (s.compare(0, 7, "struct ") == 0) s = s.substr(7);
    return std::wstring(s.begin(), s.end());
#else
    (void)h;
    return std::wstring();
#endif
}

UINT DpiOf(HWND h)
{
    typedef UINT(WINAPI * GetDpiForWindowFn)(HWND);
    static GetDpiForWindowFn fn = reinterpret_cast<GetDpiForWindowFn>(GetProcAddress(GetModuleHandleW(L"user32.dll"), "GetDpiForWindow"));
    if (fn && h)
    {
        UINT d = fn(h);
        if (d) return d;
    }
    HDC dc = GetDC(nullptr);
    int d = GetDeviceCaps(dc, LOGPIXELSX);
    ReleaseDC(nullptr, dc);
    return d > 0 ? static_cast<UINT>(d) : 96;
}

bool IsOurWindow(HWND h)
{
    if (!h) return false;
    HWND root = GetAncestor(h, GA_ROOT);
    if (root == g_highlight || (g_commentWnd && root == g_commentWnd)) return true;
    std::wstring c = ClassOf(root);
    return c == kToastClass || c == kHighlightClass || c == kCommentClass || c == kLabelClass;
}

bool IsMenuWindow(HWND h)
{
    return h && ClassOf(h) == L"#32768";
}

// ---------- targeting ----------
struct EnumCtx
{
    POINT pt;
    HWND best;
    LONGLONG area;
};

BOOL CALLBACK EnumSmallest(HWND h, LPARAM lp)
{
    EnumCtx* c = reinterpret_cast<EnumCtx*>(lp);
    if (!IsWindowVisible(h)) return TRUE;
    RECT r;
    if (!GetWindowRect(h, &r) || !PtInRect(&r, c->pt)) return TRUE;
    LONGLONG a = static_cast<LONGLONG>(r.right - r.left) * (r.bottom - r.top);
    if (!c->best || a <= c->area) { c->best = h; c->area = a; }
    return TRUE;
}

int ItemIndexAt(HWND h, const std::wstring& type, POINT screen)
{
    POINT pt = screen;
    ScreenToClient(h, &pt);
    if (type == L"ListBox")
    {
        DWORD r = static_cast<DWORD>(SendMessageW(h, LB_ITEMFROMPOINT, 0, MAKELPARAM(pt.x, pt.y)));
        if (HIWORD(r) == 0 && LOWORD(r) < static_cast<WORD>(SendMessageW(h, LB_GETCOUNT, 0, 0))) return LOWORD(r);
    }
    else if (type == L"ListView")
    {
        LVHITTESTINFO hi;
        ZeroMemory(&hi, sizeof(hi));
        hi.pt = pt;
        int i = static_cast<int>(SendMessageW(h, LVM_HITTEST, 0, reinterpret_cast<LPARAM>(&hi)));
        if (i >= 0) return i;
    }
    return -1;
}

// Smallest visible window under the point inside the clicked top-level window (disabled controls and
// controls inside group boxes count), refined by the optional custom hit test for drawn items.
bool FindTarget(HWND hwndMsg, POINT pt, Target& t)
{
    HWND root = GetAncestor(hwndMsg, GA_ROOT);
    if (!root || IsOurWindow(root)) return false;
    EnumCtx ctx;
    ctx.pt = pt;
    ctx.best = nullptr;
    ctx.area = 0;
    RECT rr;
    if (GetWindowRect(root, &rr) && PtInRect(&rr, pt))
    {
        ctx.best = root;
        ctx.area = static_cast<LONGLONG>(rr.right - rr.left) * (rr.bottom - rr.top);
    }
    EnumChildWindows(root, EnumSmallest, reinterpret_cast<LPARAM>(&ctx));
    if (!ctx.best) return false;
    t.hwnd = ctx.best;
    GetWindowRect(t.hwnd, &t.screen);
    if (g_customHitTest)
    {
        POINT cp = pt;
        ScreenToClient(t.hwnd, &cp);
        wchar_t id[128] = {};
        RECT item = {};
        if (g_customHitTest(t.hwnd, cp, id, 128, &item) && id[0])
        {
            t.customId = id;
            MapWindowPoints(t.hwnd, nullptr, reinterpret_cast<POINT*>(&item), 2);
            t.screen = item;
        }
    }
    if (t.customId.empty()) t.index = ItemIndexAt(t.hwnd, FriendlyType(t.hwnd), pt);
    return true;
}

std::wstring SpecForTarget(const Target& t, std::wstring& nativeId, std::wstring& attr, bool& self, std::wstring& header)
{
    self = true;
    if (!t.customId.empty())
    {
        std::wstring s = ToSpecId(t.customId);
        if (!s.empty()) { nativeId = t.customId; attr = L"customHitTest"; return s; }
        self = false;
    }
    HWND desktop = GetDesktopWindow();
    for (HWND h = t.hwnd; h && h != desktop; h = GetAncestor(h, GA_PARENT))
    {
        if (!(GetWindowLongW(h, GWL_STYLE) & WS_CHILD)) break;
        std::wstring hdr;
        std::wstring name = IdName(GetDlgCtrlID(h), &hdr);
        std::wstring s = ToSpecId(name);
        if (!s.empty()) { nativeId = name; attr = L"resource.h"; header = hdr; return s; }
        self = false;
    }
    return std::wstring();
}

std::wstring LabelOf(const Target& t)
{
    std::wstring nativeId, attr, header;
    bool self = true;
    std::wstring spec = SpecForTarget(t, nativeId, attr, self, header);
    std::wstring type = t.customId.empty() ? FriendlyType(t.hwnd) : L"item " + t.customId;
    if (spec.empty()) return type;
    std::wstring caption = SpecCaption(spec, false); // "ID \u00b7 label" when the spec-map knows the ID
    return self ? caption : type + L" \u2282 " + caption;
}

std::wstring LabelBefore(HWND h)
{
    HWND prev = GetWindow(h, GW_HWNDPREV);
    for (int i = 0; prev && i < 3; ++i, prev = GetWindow(prev, GW_HWNDPREV))
    {
        std::wstring type = FriendlyType(prev);
        if (type == L"Static")
        {
            std::wstring s = Clip(StripAmp(WindowText(prev)), 60);
            if (!s.empty()) return s;
        }
        if (IsTextInput(type)) break;
    }
    return std::wstring();
}

std::wstring ItemText(HWND h, const std::wstring& type, int index)
{
    if (type == L"ListBox")
    {
        LRESULT n = SendMessageW(h, LB_GETTEXTLEN, static_cast<WPARAM>(index), 0);
        if (n == LB_ERR || n > 4096) return std::wstring();
        std::vector<wchar_t> b(static_cast<size_t>(n) + 1);
        LRESULT got = SendMessageW(h, LB_GETTEXT, static_cast<WPARAM>(index), reinterpret_cast<LPARAM>(&b[0]));
        return got == LB_ERR ? std::wstring() : std::wstring(&b[0], static_cast<size_t>(got));
    }
    if (type == L"ListView")
    {
        wchar_t b[512] = {};
        LVITEMW item;
        ZeroMemory(&item, sizeof(item));
        item.iSubItem = 0;
        item.pszText = b;
        item.cchTextMax = 512;
        SendMessageW(h, LVM_GETITEMTEXTW, static_cast<WPARAM>(index), reinterpret_cast<LPARAM>(&item));
        return b;
    }
    return std::wstring();
}

Pin BuildPin(const Target& t, POINT pt)
{
    Pin p;
    p.status = L"open";
#ifdef DEVREVIEW_HAS_MFC
    p.platform = L"mfc";
#else
    p.platform = L"win32";
#endif
    if (!g_idsLoaded) LoadResourceIds(nullptr);
    std::wstring nativeId, attr, header;
    bool self = true;
    p.specId = SpecForTarget(t, nativeId, attr, self, header);
    if (!p.specId.empty())
    {
        p.specIdAttr = attr;
        p.specIdFrom = self ? L"self" : L"ancestor";
        LoadSpecMap();
        if (const SpecInfo* si = FindSpec(p.specId))
        {
            p.hasSpecInfo = true;
            p.specLabel = si->label;
            p.specBehavior = si->behavior;
        }
    }
    if (t.index >= 0) p.specIndex = Int(t.index);
    std::wstring type = FriendlyType(t.hwnd);
    LONG style = GetWindowLongW(t.hwnd, GWL_STYLE);
    int id = (style & WS_CHILD) ? GetDlgCtrlID(t.hwnd) : 0;
    if (nativeId.empty())
    {
        if (!t.customId.empty()) nativeId = t.customId;
        else
        {
            std::wstring hdr;
            nativeId = IdName(id, &hdr);
            if (header.empty()) header = hdr;
        }
    }
    p.nativeId = nativeId;
    if (id > 0 && id != 0xFFFF) p.controlId = id;
    if (!nativeId.empty() && !header.empty())
    {
        p.source = RcSourceOf(nativeId, header);
        p.resourceHeader = Relative(header);
    }

    HWND desktop = GetDesktopWindow();
    HWND root = GetAncestor(t.hwnd, GA_ROOT);
    std::vector<std::wstring> names;
    names.push_back(t.customId.empty() ? type : L"(drawn item) " + type);
    for (HWND h = GetAncestor(t.hwnd, GA_PARENT); h && h != desktop && names.size() < 3; h = GetAncestor(h, GA_PARENT))
    {
        std::wstring c = MfcClassOf(h);
        bool top = (GetWindowLongW(h, GWL_STYLE) & WS_CHILD) == 0;
        if (!c.empty()) names.push_back(c);
        else if (top) names.push_back(FriendlyType(h));
        if (top) break;
    }
    for (size_t i = 0; i < names.size(); ++i) p.componentHint += (i ? L" < " : L"") + names[i];
    for (HWND h = t.hwnd; h && h != desktop && p.className.empty(); h = GetAncestor(h, GA_PARENT)) p.className = MfcClassOf(h);

    std::vector<std::wstring> segs;
    for (HWND h = t.hwnd; h && h != desktop; h = GetAncestor(h, GA_PARENT))
    {
        std::wstring s = FriendlyType(h);
        if (GetWindowLongW(h, GWL_STYLE) & WS_CHILD)
        {
            int cid = GetDlgCtrlID(h);
            std::wstring nm = IdName(cid, nullptr);
            if (!nm.empty()) s += L"#" + nm;
            else if (cid > 0 && cid != 0xFFFF) s += L"#" + Int(cid);
            segs.push_back(s);
            continue;
        }
        std::wstring c = MfcClassOf(h);
        if (!c.empty()) s += L"(" + c + L")";
        std::wstring title = Clip(WindowText(h), 30);
        if (!title.empty()) s += L" \"" + title + L"\"";
        segs.push_back(s);
        break;
    }
    std::reverse(segs.begin(), segs.end());
    for (size_t i = 0; i < segs.size(); ++i) p.selector += (i ? L" > " : L"") + segs[i];
    if (!t.customId.empty()) p.selector += L" > item#" + t.customId;
    if (t.index >= 0) p.selector += L"[" + Int(t.index) + L"]";

    std::wstring rootMfc = MfcClassOf(root);
    p.window = L"\"" + WindowText(root) + L"\" (" + FriendlyType(root) + (rootMfc.empty() ? L"" : L", " + rootMfc) + L")";

    if (!t.customId.empty()) p.textSnippet = std::wstring();
    else if (IsTextInput(type))
    {
        // never read typed values
        bool password = type == L"Edit" && (style & ES_PASSWORD);
        std::wstring label = LabelBefore(t.hwnd);
        p.textSnippet = L"[" + type + (password ? L":password" : L"") + L"]" + (label.empty() ? L"" : L" " + label);
    }
    else if (t.index >= 0) p.textSnippet = Clip(ItemText(t.hwnd, type, t.index), 80);
    else p.textSnippet = Clip(StripAmp(WindowText(t.hwnd)), 80);

    RECT client = t.screen;
    MapWindowPoints(nullptr, root, reinterpret_cast<POINT*>(&client), 2);
    p.hasBox = true;
    p.box.x = client.left;
    p.box.y = client.top;
    p.box.w = client.right - client.left;
    p.box.h = client.bottom - client.top;
    p.screen.x = t.screen.left;
    p.screen.y = t.screen.top;
    p.screen.w = t.screen.right - t.screen.left;
    p.screen.h = t.screen.bottom - t.screen.top;
    p.dpiScale = DpiOf(t.hwnd) / 96.0;
    HWND parent = GetAncestor(t.hwnd, GA_PARENT);
    if (t.customId.empty() && (style & WS_CHILD) && parent && ClassOf(parent) == L"#32770")
    {
        RECT base = { 0, 0, 4, 8 };
        if (MapDialogRect(parent, &base) && base.right > 0 && base.bottom > 0)
        {
            RECT r = t.screen;
            MapWindowPoints(nullptr, parent, reinterpret_cast<POINT*>(&r), 2);
            p.hasDlu = true;
            p.dlu.x = MulDiv(r.left, 4, base.right);
            p.dlu.y = MulDiv(r.top, 8, base.bottom);
            p.dlu.w = MulDiv(r.right - r.left, 4, base.right);
            p.dlu.h = MulDiv(r.bottom - r.top, 8, base.bottom);
        }
    }
    if (p.screen.w > 0 && p.screen.h > 0)
    {
        p.hasClick = true;
        // (std::min) in parentheses: windows.h defines min/max macros
        p.clickX = static_cast<long long>((std::min)(1.0, (std::max)(0.0, (pt.x - p.screen.x) / static_cast<double>(p.screen.w))) * 1000) / 10.0;
        p.clickY = static_cast<long long>((std::min)(1.0, (std::max)(0.0, (pt.y - p.screen.y) / static_cast<double>(p.screen.h))) * 1000) / 10.0;
    }
    p.uiState.push_back(std::make_pair(std::wstring(L"enabled"), std::wstring(IsWindowEnabled(t.hwnd) ? L"true" : L"false")));
    if (GetFocus() == t.hwnd) p.uiState.push_back(std::make_pair(std::wstring(L"focused"), std::wstring(L"true")));
    if (type == L"CheckBox" || type == L"RadioButton")
    {
        LRESULT c = SendMessageW(t.hwnd, BM_GETCHECK, 0, 0);
        p.uiState.push_back(std::make_pair(std::wstring(L"checked"),
            std::wstring(c == BST_CHECKED ? L"true" : (c == BST_INDETERMINATE ? L"\"indeterminate\"" : L"false"))));
    }
    if (type == L"Edit" && (style & ES_READONLY)) p.uiState.push_back(std::make_pair(std::wstring(L"readOnly"), std::wstring(L"true")));
    if (t.index >= 0 && type == L"ListBox")
    {
        LRESULT sel = SendMessageW(t.hwnd, LB_GETSEL, static_cast<WPARAM>(t.index), 0);
        p.uiState.push_back(std::make_pair(std::wstring(L"selected"), std::wstring(sel > 0 ? L"true" : L"false")));
    }
    return p;
}

// ---------- output ----------
std::wstring BoxJson(const Box& b)
{
    return L"{\"x\":" + Int(b.x) + L",\"y\":" + Int(b.y) + L",\"width\":" + Int(b.w) + L",\"height\":" + Int(b.h) + L"}";
}

std::wstring BoxText(const Box& b)
{
    return L"x " + Int(b.x) + L", y " + Int(b.y) + L", w " + Int(b.w) + L", h " + Int(b.h);
}

void AddJson(std::wstring& o, const wchar_t* key, const std::wstring& value)
{
    if (o.size() > 1) o += L",";
    o += J(key) + L":" + value;
}

void AddJsonStr(std::wstring& o, const wchar_t* key, const std::wstring& value, bool keepNull)
{
    if (!value.empty()) AddJson(o, key, J(value));
    else if (keepNull) AddJson(o, key, L"null");
}

std::wstring ToJson(const Pin& p)
{
    std::wstring o = L"{";
    AddJsonStr(o, L"pinId", p.pinId, true);
    AddJsonStr(o, L"status", p.status, true);
    AddJsonStr(o, L"platform", p.platform, true);
    AddJsonStr(o, L"comment", p.comment, true);
    AddJsonStr(o, L"specId", p.specId, true);
    AddJsonStr(o, L"specIdAttr", p.specIdAttr, false);
    AddJsonStr(o, L"specIdFrom", p.specIdFrom, false);
    AddJsonStr(o, L"specIndex", p.specIndex, false);
    if (p.hasSpecInfo)
    {
        AddJson(o, L"specLabel", J(p.specLabel));
        AddJson(o, L"specBehavior", J(p.specBehavior));
    }
    AddJsonStr(o, L"nativeId", p.nativeId, false);
    AddJsonStr(o, L"componentHint", p.componentHint, true);
    AddJsonStr(o, L"source", p.source, false);
    AddJsonStr(o, L"selector", p.selector, true);
    AddJsonStr(o, L"window", p.window, false);
    AddJsonStr(o, L"textSnippet", p.textSnippet, true);
    AddJson(o, L"boundingBox", p.hasBox ? BoxJson(p.box) : std::wstring(L"null"));
    if (p.hasBox)
    {
        AddJson(o, L"units", J(L"px"));
        AddJson(o, L"screenRect", BoxJson(p.screen));
        AddJson(o, L"dpiScale", Num(p.dpiScale));
    }
    if (p.hasDlu) AddJson(o, L"boundingBoxDlu", BoxJson(p.dlu));
    if (p.hasClick) AddJson(o, L"clickPoint", L"{\"xPct\":" + Num(p.clickX) + L",\"yPct\":" + Num(p.clickY) + L"}");
    std::wstring st = L"{";
    for (size_t i = 0; i < p.uiState.size(); ++i) AddJson(st, p.uiState[i].first.c_str(), p.uiState[i].second);
    AddJson(o, L"uiState", st + L"}");
    AddJsonStr(o, L"className", p.className, false);
    if (p.controlId) AddJson(o, L"controlId", Int(p.controlId));
    AddJsonStr(o, L"resourceHeader", p.resourceHeader, false);
    AddJsonStr(o, L"createdAt", p.createdAt, true);
    AddJson(o, L"overlayVersion", J(kVersion));
    return o + L"}";
}

std::wstring Header(const std::wstring& platform)
{
    return std::wstring(L"# Visual UI Review Feedback\n\n> DevReviewOverlay v") + kVersion + L" \u00B7 platform: " + platform +
           L" \u00B7 newest pin at the bottom \u00B7 status: open / resolved / wontfix / needs-info\n"
           L"> How to resolve: grep the `specId` (also its native form, review-contract \u00A72) \u2192 open `source` \u2192 "
           L"fall back to `selector` / `textSnippet`. Record each pinId in QA-REVIEW.md.\n";
}

void Line(std::wstring& o, const wchar_t* key, const std::wstring& value)
{
    o += L"- **";
    o += key;
    o += L"**: " + value + L"\n";
}

std::wstring ToMarkdownSection(const Pin& p)
{
    std::wstring o = L"\n## " + p.pinId + L" \u00B7 " + (p.specId.empty() ? std::wstring(L"element") : p.specId) + L" \u00B7 " + p.status + L"\n";
    std::wstring comment = p.comment;
    for (size_t at; (at = comment.find(L"\r\n")) != std::wstring::npos;) comment.replace(at, 2, L"\n");
    if (comment.find(L'\n') == std::wstring::npos) Line(o, L"comment", comment);
    else
    {
        o += L"- **comment**:\n";
        size_t start = 0;
        while (start <= comment.size())
        {
            size_t nl = comment.find(L'\n', start);
            if (nl == std::wstring::npos) nl = comment.size();
            o += L"  > " + comment.substr(start, nl - start) + L"\n";
            start = nl + 1;
        }
    }
    std::wstring info;
    if (!p.specIdAttr.empty()) info += p.specIdAttr;
    if (!p.specIdFrom.empty()) info += (info.empty() ? L"" : L", ") + p.specIdFrom;
    if (!p.specIndex.empty()) info += (info.empty() ? L"" : L", ") + std::wstring(L"index ") + p.specIndex;
    Line(o, L"specId", p.specId.empty() ? std::wstring(L"(none)") : Code(p.specId) + (info.empty() ? L"" : L" (" + info + L")"));
    if (p.hasSpecInfo)
    {
        Line(o, L"specLabel", p.specLabel.empty() ? std::wstring(L"(none)") : p.specLabel);
        Line(o, L"specBehavior", p.specBehavior.empty() ? std::wstring(L"(none)") : p.specBehavior);
    }
    if (!p.nativeId.empty()) Line(o, L"nativeId", Code(p.nativeId));
    Line(o, L"componentHint", (p.componentHint.empty() ? std::wstring(L"(none)") : Code(p.componentHint)) + L" (" + p.platform + L")");
    if (!p.source.empty()) Line(o, L"source", Code(p.source));
    Line(o, L"selector", p.selector.empty() ? std::wstring(L"(none)") : Code(p.selector));
    if (!p.window.empty()) Line(o, L"window", p.window);
    Line(o, L"textSnippet", p.textSnippet.empty() ? std::wstring(L"(none)") : J(p.textSnippet));
    if (p.hasBox)
    {
        Line(o, L"boundingBox", BoxText(p.box) + L" (px, relative to the window client area)");
        Line(o, L"screenRect", BoxText(p.screen) + L" (physical px, dpiScale " + Num(p.dpiScale) + L")");
    }
    if (p.hasDlu) Line(o, L"boundingBoxDlu", BoxText(p.dlu) + L" (dialog units, as in the .rc file)");
    if (p.hasClick) Line(o, L"clickPoint", Num(p.clickX) + L"% / " + Num(p.clickY) + L"% of the element");
    std::wstring st;
    for (size_t i = 0; i < p.uiState.size(); ++i)
    {
        std::wstring v = p.uiState[i].second;
        if (v.size() >= 2 && v[0] == L'"') v = v.substr(1, v.size() - 2);
        st += (i ? L", " : L"") + p.uiState[i].first + L"=" + v;
    }
    if (!st.empty()) Line(o, L"uiState", st);
    if (!p.className.empty()) Line(o, L"className", Code(p.className));
    if (p.controlId) Line(o, L"controlId", Int(p.controlId));
    if (!p.resourceHeader.empty()) Line(o, L"resourceHeader", Code(p.resourceHeader));
    return o;
}

std::wstring NowIso()
{
    SYSTEMTIME st;
    GetSystemTime(&st);
    wchar_t b[40];
    swprintf_s(b, L"%04u-%02u-%02uT%02u:%02u:%02u.%03uZ", st.wYear, st.wMonth, st.wDay, st.wHour, st.wMinute, st.wSecond, st.wMilliseconds);
    return b;
}

std::wstring NextPinId(const std::wstring& pinsMd)
{
    std::string text = ReadBytes(pinsMd);
    int max = 0;
    size_t at = 0;
    while ((at = text.find("## R-", at)) != std::string::npos)
    {
        if (at == 0 || text[at - 1] == '\n')
        {
            int n = atoi(text.c_str() + at + 5);
            if (n > max) max = n;
        }
        at += 5;
    }
    wchar_t b[16];
    swprintf_s(b, L"R-%03d", max + 1);
    return b;
}

// Appends the pin to .review/pins.md + pins.jsonl; returns a complete Markdown document (empty on failure).
std::wstring SavePin(Pin& p)
{
    std::wstring dir = ReviewDir();
    std::wstring md = dir + L"\\pins.md";
    if (p.pinId.empty()) p.pinId = NextPinId(md);
    p.createdAt = NowIso();
    std::wstring header = Header(p.platform);
    std::wstring section = ToMarkdownSection(p);
    if (ReadBytes(md).empty() && !WriteBytes(md, Utf8(header), false)) return std::wstring();
    if (!WriteBytes(md, Utf8(section), true)) return std::wstring();
    WriteBytes(dir + L"\\pins.jsonl", Utf8(ToJson(p) + L"\n"), true);
    return header + section;
}

bool CopyToClipboard(HWND owner, const std::wstring& text)
{
    for (int attempt = 0; attempt < 5; ++attempt)
    {
        if (OpenClipboard(owner))
        {
            EmptyClipboard();
            size_t bytes = (text.size() + 1) * sizeof(wchar_t);
            HGLOBAL mem = GlobalAlloc(GMEM_MOVEABLE, bytes);
            bool ok = false;
            if (mem)
            {
                void* dst = GlobalLock(mem);
                if (dst)
                {
                    memcpy(dst, text.c_str(), bytes);
                    GlobalUnlock(mem);
                    ok = SetClipboardData(CF_UNICODETEXT, mem) != nullptr;
                }
                if (!ok) GlobalFree(mem);
            }
            CloseClipboard();
            return ok;
        }
        Sleep(60);
    }
    return false;
}

// ---------- highlight / toast / comment windows ----------
void EnsureFont()
{
    if (g_font) return;
    NONCLIENTMETRICSW ncm;
    ZeroMemory(&ncm, sizeof(ncm));
    ncm.cbSize = sizeof(ncm);
    if (SystemParametersInfoW(SPI_GETNONCLIENTMETRICS, sizeof(ncm), &ncm, 0)) g_font = CreateFontIndirectW(&ncm.lfMessageFont);
    if (!g_font) g_font = static_cast<HFONT>(GetStockObject(DEFAULT_GUI_FONT));
}

void Pick(HWND hwndMsg, POINT pt);

LRESULT CALLBACK HighlightProc(HWND h, UINT msg, WPARAM wp, LPARAM lp)
{
    if (msg == kPickMsg)
    {
        POINT pt;
        pt.x = static_cast<short>(LOWORD(lp));
        pt.y = static_cast<short>(HIWORD(lp));
        Pick(reinterpret_cast<HWND>(wp), pt);
        return 0;
    }
    switch (msg)
    {
    case WM_NCHITTEST: return HTTRANSPARENT;
    case WM_MOUSEACTIVATE: return MA_NOACTIVATE;
    case WM_ERASEBKGND: return 1;
    case WM_PAINT:
    {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT rc;
        GetClientRect(h, &rc);
        HBRUSH key = CreateSolidBrush(kColorKey);
        FillRect(dc, &rc, key);
        DeleteObject(key);
        HPEN pen = CreatePen(PS_INSIDEFRAME, 2, kAccent);
        HGDIOBJ oldPen = SelectObject(dc, pen);
        HGDIOBJ oldBrush = SelectObject(dc, GetStockObject(NULL_BRUSH));
        Rectangle(dc, g_hlBox.left, g_hlBox.top, g_hlBox.right, g_hlBox.bottom);
        SelectObject(dc, oldBrush);
        SelectObject(dc, oldPen);
        DeleteObject(pen);
        if (!g_hlLabel.empty())
        {
            HBRUSH accent = CreateSolidBrush(kAccent);
            FillRect(dc, &g_hlLabelBox, accent);
            DeleteObject(accent);
            SetBkMode(dc, TRANSPARENT);
            SetTextColor(dc, RGB(255, 255, 255));
            HGDIOBJ oldFont = SelectObject(dc, g_font);
            RECT tr = g_hlLabelBox;
            DrawTextW(dc, g_hlLabel.c_str(), -1, &tr, DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
            SelectObject(dc, oldFont);
        }
        EndPaint(h, &ps);
        return 0;
    }
    }
    return DefWindowProcW(h, msg, wp, lp);
}

void ShowHighlight(const RECT& target, const std::wstring& label)
{
    if (!g_highlight) return;
    g_hlLabel = label;
    HDC dc = GetDC(g_highlight);
    HGDIOBJ oldFont = SelectObject(dc, g_font);
    SIZE sz = {};
    GetTextExtentPoint32W(dc, label.c_str(), static_cast<int>(label.size()), &sz);
    SelectObject(dc, oldFont);
    ReleaseDC(g_highlight, dc);
    int labelH = sz.cy + 4;
    int labelW = sz.cx + 12;
    RECT frame = target;
    InflateRect(&frame, 2, 2);
    bool above = frame.top - labelH >= GetSystemMetrics(SM_YVIRTUALSCREEN);
    RECT lab = { frame.left, above ? frame.top - labelH : frame.bottom, frame.left + labelW, above ? frame.top : frame.bottom + labelH };
    RECT outer;
    UnionRect(&outer, &frame, &lab);
    g_hlBox = frame;
    OffsetRect(&g_hlBox, -outer.left, -outer.top);
    g_hlLabelBox = lab;
    OffsetRect(&g_hlLabelBox, -outer.left, -outer.top);
    SetWindowPos(g_highlight, HWND_TOPMOST, outer.left, outer.top, outer.right - outer.left, outer.bottom - outer.top,
                 SWP_NOACTIVATE | SWP_SHOWWINDOW);
    InvalidateRect(g_highlight, nullptr, FALSE);
}

void HideHighlight()
{
    if (g_highlight) ShowWindow(g_highlight, SW_HIDE);
    g_hoverKey.clear();
}

LRESULT CALLBACK ToastProc(HWND h, UINT msg, WPARAM wp, LPARAM lp)
{
    switch (msg)
    {
    case WM_TIMER: KillTimer(h, 1); DestroyWindow(h); return 0;
    case WM_NCHITTEST: return HTTRANSPARENT;
    case WM_MOUSEACTIVATE: return MA_NOACTIVATE;
    case WM_PAINT:
    {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT rc;
        GetClientRect(h, &rc);
        HBRUSH back = CreateSolidBrush(kToastBack);
        FillRect(dc, &rc, back);
        DeleteObject(back);
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, RGB(255, 255, 255));
        HGDIOBJ oldFont = SelectObject(dc, g_font);
        int n = GetWindowTextLengthW(h);
        std::vector<wchar_t> b(static_cast<size_t>(n) + 1);
        GetWindowTextW(h, &b[0], n + 1);
        DrawTextW(dc, &b[0], -1, &rc, DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
        SelectObject(dc, oldFont);
        EndPaint(h, &ps);
        return 0;
    }
    }
    return DefWindowProcW(h, msg, wp, lp);
}

void Toast(HWND anchor, const std::wstring& text)
{
    EnsureFont();
    HINSTANCE hi = GetModuleHandleW(nullptr);
    HWND h = CreateWindowExW(WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE, kToastClass, text.c_str(), WS_POPUP,
                             0, 0, 10, 10, nullptr, nullptr, hi, nullptr);
    if (!h) return;
    HDC dc = GetDC(h);
    HGDIOBJ oldFont = SelectObject(dc, g_font);
    SIZE sz = {};
    GetTextExtentPoint32W(dc, text.c_str(), static_cast<int>(text.size()), &sz);
    SelectObject(dc, oldFont);
    ReleaseDC(h, dc);
    int w = sz.cx + 28;
    int hgt = sz.cy + 18;
    RECT area;
    if (!anchor || !IsWindowVisible(anchor) || IsIconic(anchor) || !GetWindowRect(anchor, &area))
        SystemParametersInfoW(SPI_GETWORKAREA, 0, &area, 0);
    SetWindowPos(h, HWND_TOPMOST, area.left + (area.right - area.left - w) / 2, area.bottom - hgt - 48, w, hgt,
                 SWP_NOACTIVATE | SWP_SHOWWINDOW);
    SetTimer(h, 1, 2400, nullptr);
}

struct CommentState
{
    HWND edit;
    bool done;
    bool ok;
    std::wstring text;
};
CommentState* g_comment = nullptr;

// Lines of the details text shown above the comment box (3..6).
int InfoLines(const std::wstring& details)
{
    int lines = 1 + static_cast<int>(std::count(details.begin(), details.end(), L'\n'));
    return (std::max)(3, (std::min)(6, lines));
}

void LayoutComment(HWND dlg)
{
    RECT rc;
    GetClientRect(dlg, &rc);
    int dpi = static_cast<int>(DpiOf(dlg));
    int m = MulDiv(12, dpi, 96);
    int lineH = MulDiv(18, dpi, 96);
    int btnH = MulDiv(28, dpi, 96);
    int btnW = MulDiv(140, dpi, 96);
    int infoH = lineH * InfoLines(WindowText(GetDlgItem(dlg, kInfoId)));
    MoveWindow(GetDlgItem(dlg, kInfoId), m, m, rc.right - 2 * m, infoH, TRUE);
    MoveWindow(GetDlgItem(dlg, kEditId), m, m + infoH + m / 2, rc.right - 2 * m, rc.bottom - (m + infoH + m / 2) - btnH - 2 * m, TRUE);
    MoveWindow(GetDlgItem(dlg, kCancelId), rc.right - m - btnW, rc.bottom - m - btnH, btnW, btnH, TRUE);
    MoveWindow(GetDlgItem(dlg, kSaveId), rc.right - 2 * m - 2 * btnW, rc.bottom - m - btnH, btnW + m / 2, btnH, TRUE);
}

void CommitComment()
{
    if (!g_comment) return;
    int n = GetWindowTextLengthW(g_comment->edit);
    std::vector<wchar_t> b(static_cast<size_t>(n) + 1);
    GetWindowTextW(g_comment->edit, &b[0], n + 1);
    std::wstring text = Trim(std::wstring(&b[0]));
    if (text.empty()) { SetFocus(g_comment->edit); return; }
    g_comment->text = text;
    g_comment->ok = true;
    g_comment->done = true;
}

LRESULT CALLBACK CommentProc(HWND h, UINT msg, WPARAM wp, LPARAM lp)
{
    switch (msg)
    {
    case WM_COMMAND:
        if (LOWORD(wp) == kSaveId) { CommitComment(); return 0; }
        if (LOWORD(wp) == kCancelId) { if (g_comment) g_comment->done = true; return 0; }
        break;
    case WM_CLOSE:
        if (g_comment) g_comment->done = true;
        return 0;
    case WM_SIZE:
        LayoutComment(h);
        return 0;
    case WM_GETMINMAXINFO:
    {
        MINMAXINFO* mm = reinterpret_cast<MINMAXINFO*>(lp);
        mm->ptMinTrackSize.x = MulDiv(340, static_cast<int>(DpiOf(h)), 96);
        mm->ptMinTrackSize.y = MulDiv(220, static_cast<int>(DpiOf(h)), 96);
        return 0;
    }
    }
    return DefWindowProcW(h, msg, wp, lp);
}

std::wstring AskComment(HWND owner, const std::wstring& title, const std::wstring& details)
{
    if (g_commentOverride) return g_commentOverride(title, details);
    EnsureFont();
    HINSTANCE hi = GetModuleHandleW(nullptr);
    CommentState st;
    st.edit = nullptr;
    st.done = false;
    st.ok = false;
    int dpi = static_cast<int>(DpiOf(owner));
    int w = MulDiv(480, dpi, 96);
    int hgt = MulDiv(300 + 18 * (InfoLines(details) - 3), dpi, 96);
    RECT area;
    if (!owner || !GetWindowRect(owner, &area)) SystemParametersInfoW(SPI_GETWORKAREA, 0, &area, 0);
    HWND dlg = CreateWindowExW(WS_EX_DLGMODALFRAME | WS_EX_CONTROLPARENT, kCommentClass, title.c_str(),
                               WS_POPUP | WS_CAPTION | WS_SYSMENU | WS_THICKFRAME | WS_CLIPCHILDREN,
                               area.left + (area.right - area.left - w) / 2, area.top + (area.bottom - area.top - hgt) / 2, w, hgt,
                               owner, nullptr, hi, nullptr);
    if (!dlg) return std::wstring();
    g_commentWnd = dlg;
    g_comment = &st;
    HWND info = CreateWindowExW(0, L"Static", details.c_str(), WS_CHILD | WS_VISIBLE | SS_LEFT | SS_NOPREFIX,
                                0, 0, 10, 10, dlg, reinterpret_cast<HMENU>(static_cast<INT_PTR>(kInfoId)), hi, nullptr);
    st.edit = CreateWindowExW(WS_EX_CLIENTEDGE, L"Edit", L"", WS_CHILD | WS_VISIBLE | WS_TABSTOP | WS_VSCROLL | ES_MULTILINE | ES_AUTOVSCROLL | ES_WANTRETURN,
                              0, 0, 10, 10, dlg, reinterpret_cast<HMENU>(static_cast<INT_PTR>(kEditId)), hi, nullptr);
    HWND save = CreateWindowExW(0, L"Button", kSave, WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_PUSHBUTTON,
                                0, 0, 10, 10, dlg, reinterpret_cast<HMENU>(static_cast<INT_PTR>(kSaveId)), hi, nullptr);
    HWND cancel = CreateWindowExW(0, L"Button", kCancel, WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_PUSHBUTTON,
                                  0, 0, 10, 10, dlg, reinterpret_cast<HMENU>(static_cast<INT_PTR>(kCancelId)), hi, nullptr);
    HWND children[] = { info, st.edit, save, cancel };
    for (size_t i = 0; i < 4; ++i) SendMessageW(children[i], WM_SETFONT, reinterpret_cast<WPARAM>(g_font), TRUE);
    LayoutComment(dlg);
    bool ownerEnabled = owner && IsWindowEnabled(owner);
    if (ownerEnabled) EnableWindow(owner, FALSE);
    ShowWindow(dlg, SW_SHOW);
    SetForegroundWindow(dlg);
    SetFocus(st.edit);
    MSG msg;
    bool quit = false;
    WPARAM quitCode = 0;
    while (!st.done)
    {
        BOOL r = GetMessageW(&msg, nullptr, 0, 0);
        if (r == 0) { quit = true; quitCode = msg.wParam; break; }
        if (r == -1) break;
        if (msg.message == WM_KEYDOWN && (msg.hwnd == dlg || IsChild(dlg, msg.hwnd)))
        {
            if (msg.wParam == VK_RETURN && GetKeyState(VK_CONTROL) < 0) { CommitComment(); continue; }
            if (msg.wParam == VK_ESCAPE) { st.done = true; continue; }
        }
        if (!IsDialogMessageW(dlg, &msg))
        {
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
        }
    }
    if (ownerEnabled) EnableWindow(owner, TRUE);
    DestroyWindow(dlg);
    g_commentWnd = nullptr;
    g_comment = nullptr;
    if (owner) SetForegroundWindow(owner);
    if (quit) PostQuitMessage(static_cast<int>(quitCode));
    return st.ok ? st.text : std::wstring();
}

// ---------- label view (references/spec-labels-and-mentions.md section 2) ----------
// Ctrl+Alt+Shift+T: every visible control whose OWN id maps to a spec ID gets a dashed outline and an
// "ID \u00B7 label" tag. Drawn on click-through layered windows owned by each top-level window of this thread.
HFONT LabelFont(UINT dpi)
{
    std::map<UINT, HFONT>::iterator it = g_labelFonts.find(dpi);
    if (it != g_labelFonts.end()) return it->second;
    EnsureFont();
    LOGFONTW lf;
    ZeroMemory(&lf, sizeof(lf));
    HFONT f = nullptr;
    if (GetObjectW(g_font, sizeof(lf), &lf))
    {
        lf.lfHeight = -MulDiv(11, static_cast<int>(dpi), 96); // 11px at 96 DPI, same face as the overlay font
        lf.lfWidth = 0;
        f = CreateFontIndirectW(&lf);
    }
    if (!f) return g_font; // not cached: g_font is never deleted here
    g_labelFonts[dpi] = f;
    return f;
}

LRESULT CALLBACK LabelProc(HWND h, UINT msg, WPARAM wp, LPARAM lp)
{
    switch (msg)
    {
    case WM_NCHITTEST: return HTTRANSPARENT;
    case WM_MOUSEACTIVATE: return MA_NOACTIVATE;
    case WM_ERASEBKGND: return 1;
    case WM_NCDESTROY: g_labelLayers.erase(h); break; // also when the owner window is destroyed
    case WM_PAINT:
    {
        PAINTSTRUCT ps;
        HDC dc = BeginPaint(h, &ps);
        RECT rc;
        GetClientRect(h, &rc);
        HBRUSH key = CreateSolidBrush(kColorKey);
        FillRect(dc, &rc, key);
        DeleteObject(key);
        std::map<HWND, LabelLayer>::const_iterator it = g_labelLayers.find(h);
        if (it != g_labelLayers.end())
        {
            const LabelLayer& layer = it->second;
            SetBkMode(dc, TRANSPARENT); // dash gaps stay color-keyed (see-through)
            HPEN pen = CreatePen(PS_DASH, 1, kLabelLine);
            HGDIOBJ oldPen = SelectObject(dc, pen);
            HGDIOBJ oldBrush = SelectObject(dc, GetStockObject(NULL_BRUSH));
            for (size_t i = 0; i < layer.items.size(); ++i)
                Rectangle(dc, layer.items[i].box.left, layer.items[i].box.top, layer.items[i].box.right, layer.items[i].box.bottom);
            SelectObject(dc, oldBrush);
            SelectObject(dc, oldPen);
            DeleteObject(pen);
            HBRUSH back = CreateSolidBrush(kLabelBack);
            SetTextColor(dc, RGB(255, 255, 255));
            HGDIOBJ oldFont = SelectObject(dc, LabelFont(layer.dpi));
            for (size_t i = 0; i < layer.items.size(); ++i)
            {
                RECT tr = layer.items[i].tag;
                FillRect(dc, &tr, back);
                DrawTextW(dc, layer.items[i].text.c_str(), -1, &tr, DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
            }
            if (!layer.more.empty())
            {
                RECT tr = layer.moreBox;
                FillRect(dc, &tr, back);
                DrawTextW(dc, layer.more.c_str(), -1, &tr, DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
            }
            SelectObject(dc, oldFont);
            DeleteObject(back);
        }
        EndPaint(h, &ps);
        return 0;
    }
    }
    return DefWindowProcW(h, msg, wp, lp);
}

BOOL CALLBACK CollectWindows(HWND h, LPARAM lp)
{
    reinterpret_cast<std::vector<HWND>*>(lp)->push_back(h);
    return TRUE;
}

// The part of the control not clipped away by its parents' client areas (screen coordinates).
bool VisibleRect(HWND c, RECT& vis)
{
    if (!GetWindowRect(c, &vis) || IsRectEmpty(&vis)) return false;
    HWND desktop = GetDesktopWindow();
    for (HWND p = GetAncestor(c, GA_PARENT); p && p != desktop; p = GetAncestor(p, GA_PARENT))
    {
        RECT cr;
        if (!GetClientRect(p, &cr)) return false;
        MapWindowPoints(p, nullptr, reinterpret_cast<POINT*>(&cr), 2);
        if (!IntersectRect(&vis, &vis, &cr)) return false;
        if (!(GetWindowLongW(p, GWL_STYLE) & WS_CHILD)) break;
    }
    return true;
}

bool SameLayer(const LabelLayer& a, const LabelLayer& b)
{
    if (!EqualRect(&a.frame, &b.frame) || a.dpi != b.dpi || a.more != b.more || !EqualRect(&a.moreBox, &b.moreBox) ||
        a.items.size() != b.items.size())
        return false;
    for (size_t i = 0; i < a.items.size(); ++i)
        if (!EqualRect(&a.items[i].box, &b.items[i].box) || !EqualRect(&a.items[i].tag, &b.items[i].tag) || a.items[i].text != b.items[i].text)
            return false;
    return true;
}

// Tag above the element's top-left corner (inside when there is no room), kept inside the layer.
void LayoutTags(LabelLayer& layer)
{
    HDC dc = GetDC(nullptr);
    HGDIOBJ oldFont = SelectObject(dc, LabelFont(layer.dpi));
    int dpi = static_cast<int>(layer.dpi);
    int padX = MulDiv(4, dpi, 96);
    int padY = MulDiv(1, dpi, 96);
    int fw = layer.frame.right - layer.frame.left;
    int fh = layer.frame.bottom - layer.frame.top;
    for (size_t i = 0; i < layer.items.size(); ++i)
    {
        LabelItem& it = layer.items[i];
        SIZE sz = {};
        GetTextExtentPoint32W(dc, it.text.c_str(), static_cast<int>(it.text.size()), &sz);
        int w = sz.cx + 2 * padX;
        int hgt = sz.cy + 2 * padY;
        int x = it.box.left;
        int y = it.box.top - hgt;
        if (y < 0) y = it.box.top;
        if (x + w > fw) x = fw - w;
        if (x < 0) x = 0;
        SetRect(&it.tag, x, y, x + w, y + hgt);
    }
    if (!layer.more.empty())
    {
        SIZE sz = {};
        GetTextExtentPoint32W(dc, layer.more.c_str(), static_cast<int>(layer.more.size()), &sz);
        int w = sz.cx + 2 * padX;
        int hgt = sz.cy + 2 * padY;
        SetRect(&layer.moreBox, (std::max)(0, fw - w - padX), (std::max)(0, fh - hgt - padX), 0, 0);
        layer.moreBox.right = layer.moreBox.left + w;
        layer.moreBox.bottom = layer.moreBox.top + hgt;
    }
    SelectObject(dc, oldFont);
    ReleaseDC(nullptr, dc);
}

void RefreshLabels()
{
    if (!g_labelsOn) return;
    LoadSpecMap();
    if (!g_idsLoaded) LoadResourceIds(nullptr);
    EnsureFont();
    std::vector<HWND> tops;
    EnumThreadWindows(GetCurrentThreadId(), CollectWindows, reinterpret_cast<LPARAM>(&tops));
    std::vector<LabelLayer> wanted;
    size_t drawn = 0, overflow = 0;
    size_t overflowLayer = static_cast<size_t>(-1);
    for (size_t t = 0; t < tops.size(); ++t)
    {
        HWND top = tops[t];
        if (!IsWindowVisible(top) || IsIconic(top) || IsOurWindow(top) || IsMenuWindow(top)) continue;
        if (GetWindowLongW(top, GWL_STYLE) & WS_CHILD) continue;
        LabelLayer layer;
        layer.owner = top;
        if (!GetWindowRect(top, &layer.frame) || IsRectEmpty(&layer.frame)) continue;
        layer.dpi = DpiOf(top);
        std::vector<HWND> kids;
        EnumChildWindows(top, CollectWindows, reinterpret_cast<LPARAM>(&kids));
        bool overflowHere = false;
        for (size_t k = 0; k < kids.size(); ++k)
        {
            HWND c = kids[k];
            if (!IsWindowVisible(c) || !(GetWindowLongW(c, GWL_STYLE) & WS_CHILD)) continue;
            std::wstring spec = ToSpecId(IdName(GetDlgCtrlID(c), nullptr)); // own id only, never an ancestor's
            if (spec.empty()) continue;
            RECT vis;
            if (!VisibleRect(c, vis)) continue;
            if (drawn >= kLabelMax) { ++overflow; overflowHere = true; continue; }
            ++drawn;
            LabelItem item;
            item.box = vis;
            OffsetRect(&item.box, -layer.frame.left, -layer.frame.top);
            SetRectEmpty(&item.tag);
            item.text = SpecCaption(spec, true);
            layer.items.push_back(item);
        }
        if (layer.items.empty() && !overflowHere) continue;
        if (overflowHere && overflowLayer == static_cast<size_t>(-1)) overflowLayer = wanted.size();
        wanted.push_back(layer);
    }
    if (overflow && overflowLayer < wanted.size()) wanted[overflowLayer].more = L"+" + Int(static_cast<long long>(overflow));
    for (size_t i = 0; i < wanted.size(); ++i) LayoutTags(wanted[i]);

    // drop layers whose owner no longer needs one
    std::vector<HWND> stale;
    for (std::map<HWND, LabelLayer>::const_iterator it = g_labelLayers.begin(); it != g_labelLayers.end(); ++it)
    {
        bool keep = IsWindow(it->first) != FALSE;
        if (keep)
        {
            keep = false;
            for (size_t i = 0; i < wanted.size() && !keep; ++i) keep = wanted[i].owner == it->second.owner;
        }
        if (!keep) stale.push_back(it->first);
    }
    for (size_t i = 0; i < stale.size(); ++i)
    {
        if (IsWindow(stale[i])) DestroyWindow(stale[i]);
        g_labelLayers.erase(stale[i]);
    }

    HINSTANCE hi = GetModuleHandleW(nullptr);
    for (size_t i = 0; i < wanted.size(); ++i)
    {
        const LabelLayer& want = wanted[i];
        HWND wnd = nullptr;
        for (std::map<HWND, LabelLayer>::const_iterator it = g_labelLayers.begin(); it != g_labelLayers.end() && !wnd; ++it)
            if (it->second.owner == want.owner) wnd = it->first;
        bool changed = true;
        if (!wnd)
        {
            wnd = CreateWindowExW(WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW, kLabelClass, L"", WS_POPUP,
                                  want.frame.left, want.frame.top, want.frame.right - want.frame.left, want.frame.bottom - want.frame.top,
                                  want.owner, nullptr, hi, nullptr); // owned: stays just above its window, hides with it
            if (!wnd) continue;
            SetLayeredWindowAttributes(wnd, kColorKey, 0, LWA_COLORKEY);
            g_labelLayers[wnd] = want;
        }
        else
        {
            changed = !SameLayer(g_labelLayers[wnd], want);
            if (changed) g_labelLayers[wnd] = want;
        }
        // keep the layer directly above its owner (not above other apps' windows)
        HWND prev = GetWindow(want.owner, GW_HWNDPREV);
        UINT flags = SWP_NOACTIVATE | SWP_SHOWWINDOW;
        HWND after = HWND_TOP;
        if (prev == wnd) flags |= SWP_NOZORDER;
        else if (prev && !((GetWindowLongW(prev, GWL_EXSTYLE) & WS_EX_TOPMOST) && !(GetWindowLongW(want.owner, GWL_EXSTYLE) & WS_EX_TOPMOST)))
            after = prev;
        RECT cur;
        GetWindowRect(wnd, &cur);
        if (!(flags & SWP_NOZORDER) || !EqualRect(&cur, &want.frame) || !IsWindowVisible(wnd))
            SetWindowPos(wnd, after, want.frame.left, want.frame.top, want.frame.right - want.frame.left, want.frame.bottom - want.frame.top, flags);
        if (changed) InvalidateRect(wnd, nullptr, FALSE);
    }
}

VOID CALLBACK LabelTimerProc(HWND, UINT, UINT_PTR, DWORD)
{
    RefreshLabels();
}

void RegisterClasses();

void ShowLabels()
{
    if (g_labelsOn) return;
    EnsureFont();
    RegisterClasses();
    g_labelsOn = true;
    RefreshLabels();
    g_labelTimer = SetTimer(nullptr, 0, kLabelRefreshMs, LabelTimerProc);
}

// Off: timer, every layer window and the label fonts are released.
void HideLabels()
{
    g_labelsOn = false;
    if (g_labelTimer) KillTimer(nullptr, g_labelTimer);
    g_labelTimer = 0;
    std::map<HWND, LabelLayer> layers;
    layers.swap(g_labelLayers);
    for (std::map<HWND, LabelLayer>::const_iterator it = layers.begin(); it != layers.end(); ++it)
        if (IsWindow(it->first)) DestroyWindow(it->first);
    for (std::map<UINT, HFONT>::const_iterator it = g_labelFonts.begin(); it != g_labelFonts.end(); ++it) DeleteObject(it->second);
    g_labelFonts.clear();
}

void RegisterClasses()
{
    HINSTANCE hi = GetModuleHandleW(nullptr);
    WNDCLASSEXW wc;
    ZeroMemory(&wc, sizeof(wc));
    wc.cbSize = sizeof(wc);
    wc.hInstance = hi;
    wc.hCursor = LoadCursorW(nullptr, MAKEINTRESOURCEW(32512)); // IDC_ARROW
    wc.lpfnWndProc = HighlightProc;
    wc.lpszClassName = kHighlightClass;
    RegisterClassExW(&wc);
    wc.lpfnWndProc = ToastProc;
    wc.lpszClassName = kToastClass;
    RegisterClassExW(&wc);
    wc.lpfnWndProc = LabelProc;
    wc.lpszClassName = kLabelClass;
    RegisterClassExW(&wc);
    wc.lpfnWndProc = CommentProc;
    wc.lpszClassName = kCommentClass;
    wc.hbrBackground = reinterpret_cast<HBRUSH>(COLOR_BTNFACE + 1);
    RegisterClassExW(&wc);
}

// ---------- review mode ----------
HWND g_hoverHwnd = nullptr;
UINT_PTR g_watchTimer = 0;

// Hide the border when the hovered control or its window is hidden, closed or navigated away.
void CALLBACK WatchTimerProc(HWND, UINT, UINT_PTR, DWORD)
{
    if (g_suspended || !g_highlight || !IsWindowVisible(g_highlight)) return;
    if (g_hoverHwnd && IsWindow(g_hoverHwnd) && IsWindowVisible(g_hoverHwnd)) return;
    HideHighlight();
    g_hoverHwnd = nullptr;
}

void Enable()
{
    if (!g_idsLoaded) LoadResourceIds(nullptr);
    LoadSpecMap(); // hover labels show "ID \u00B7 label"
    g_active = true;
    if (!g_watchTimer) g_watchTimer = SetTimer(nullptr, 0, 200, WatchTimerProc);
    Toast(GetActiveWindow(), kModeOn);
}

void Disable()
{
    g_active = false;
    if (g_watchTimer) { KillTimer(nullptr, g_watchTimer); g_watchTimer = 0; }
    g_hoverHwnd = nullptr;
    HideHighlight();
}

void Hover(HWND hwnd, POINT pt)
{
    if (IsOurWindow(hwnd) || IsMenuWindow(hwnd)) return;
    Target t;
    if (!FindTarget(hwnd, pt, t)) { HideHighlight(); return; }
    wchar_t key[96];
    swprintf_s(key, L"%p|%d|%ld,%ld,%ld,%ld", static_cast<void*>(t.hwnd), t.index, t.screen.left, t.screen.top, t.screen.right, t.screen.bottom);
    if (g_hoverKey == key) return;
    g_hoverKey = key;
    g_hoverHwnd = t.hwnd;
    ShowHighlight(t.screen, LabelOf(t));
}

void Pick(HWND hwndMsg, POINT pt)
{
    if (!g_active || g_suspended || !IsWindow(hwndMsg)) return;
    Target t;
    if (!FindTarget(hwndMsg, pt, t)) return;
    Pin p = BuildPin(t, pt);
    HWND root = GetAncestor(t.hwnd, GA_ROOT);
    g_suspended = true;
    ShowHighlight(t.screen, LabelOf(t));
    std::wstring title = kTitlePrefix + (p.specId.empty() ? p.componentHint : p.specId);
    std::wstring details = (p.specId.empty() ? std::wstring(kNoSpec) : p.specId) + L"  \u00B7  " + p.componentHint;
    if (const SpecInfo* si = p.hasSpecInfo ? FindSpec(p.specId) : nullptr)
    {
        // design spec row: "label  \u00B7  screen" then the behavior
        std::wstring head = Clip(si->label, 60);
        std::wstring screen = Clip(si->screen, 40);
        if (!screen.empty()) head += (head.empty() ? L"" : L"  \u00B7  ") + screen;
        if (!head.empty()) details += L"\n" + head;
        if (!si->behavior.empty()) details += L"\n" + Clip(si->behavior, 120);
    }
    if (!p.source.empty()) details += L"\n" + p.source;
    if (!p.textSnippet.empty()) details += L"\n\"" + p.textSnippet + L"\"";
    std::wstring comment = Trim(AskComment(root, title, details));
    if (!comment.empty())
    {
        p.comment = comment;
        std::wstring markdown = SavePin(p);
        if (markdown.empty()) MessageBoxW(root, kSaveFailed, L"DevReviewOverlay", MB_ICONWARNING | MB_OK);
        else
        {
            CopyToClipboard(root, markdown);
            Toast(root, p.pinId + kSavedSuffix);
        }
    }
    g_suspended = false;
    HideHighlight();
}

LRESULT CALLBACK MouseProc(int code, WPARAM wParam, LPARAM lParam)
{
    if (code == HC_ACTION && g_active && !g_suspended)
    {
        const MOUSEHOOKSTRUCT* m = reinterpret_cast<const MOUSEHOOKSTRUCT*>(lParam);
        switch (wParam)
        {
        case WM_MOUSEMOVE:
            Hover(m->hwnd, m->pt);
            break;
        case WM_LBUTTONDOWN:
            if (!IsOurWindow(m->hwnd) && !IsMenuWindow(m->hwnd))
            {
                PostMessageW(g_highlight, kPickMsg, reinterpret_cast<WPARAM>(m->hwnd), MAKELPARAM(m->pt.x, m->pt.y));
                return 1; // swallowed: the control never sees the press
            }
            break;
        case WM_LBUTTONUP: case WM_LBUTTONDBLCLK:
        case WM_RBUTTONDOWN: case WM_RBUTTONUP: case WM_RBUTTONDBLCLK:
        case WM_MBUTTONDOWN: case WM_MBUTTONUP: case WM_MBUTTONDBLCLK:
        case WM_XBUTTONDOWN: case WM_XBUTTONUP: case WM_XBUTTONDBLCLK:
            if (!IsOurWindow(m->hwnd) && !IsMenuWindow(m->hwnd)) return 1;
            break;
        default:
            break; // non-client clicks (title bar, close box) and the wheel pass through
        }
    }
    return CallNextHookEx(g_mouseHook, code, wParam, lParam);
}

LRESULT CALLBACK KeyboardProc(int code, WPARAM wParam, LPARAM lParam)
{
    if (code == HC_ACTION && !g_suspended && (lParam & 0x80000000) == 0)
    {
        bool ctrl = GetKeyState(VK_CONTROL) < 0;
        bool alt = GetKeyState(VK_MENU) < 0;
        bool shift = GetKeyState(VK_SHIFT) < 0;
        if (wParam == 'R' && ctrl && alt && shift)
        {
            if ((lParam & 0x40000000) == 0) { if (g_active) Disable(); else Enable(); } // ignore auto-repeat
            return 1;
        }
        if (wParam == 'T' && ctrl && alt && shift) // spec labels, independent of review mode
        {
            if ((lParam & 0x40000000) == 0) { if (g_labelsOn) HideLabels(); else ShowLabels(); }
            return 1;
        }
        if (g_active && wParam == VK_ESCAPE)
        {
            Disable();
            return 1;
        }
    }
    return CallNextHookEx(g_keyHook, code, wParam, lParam);
}
} // namespace

namespace DevReview
{
void Install(const wchar_t* resourceHeader)
{
    if (g_mouseHook) return;
    EnsureFont();
    RegisterClasses();
    g_highlight = CreateWindowExW(WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE,
                                  kHighlightClass, L"", WS_POPUP, 0, 0, 1, 1, nullptr, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (g_highlight) SetLayeredWindowAttributes(g_highlight, kColorKey, 0, LWA_COLORKEY);
    LoadResourceIds(resourceHeader);
    DWORD tid = GetCurrentThreadId();
    g_mouseHook = SetWindowsHookExW(WH_MOUSE, MouseProc, nullptr, tid);
    g_keyHook = SetWindowsHookExW(WH_KEYBOARD, KeyboardProc, nullptr, tid);
    std::wstring msg = std::wstring(L"[") + kSentinel + L"] DevReviewOverlay v" + kVersion +
                       L" installed. Ctrl+Alt+Shift+R toggles review mode, Ctrl+Alt+Shift+T spec labels. Pins: " + ProjectRoot() +
                       L"\\.review; resource.h: " + (g_headers.empty() ? std::wstring(L"(not found)") : g_headers[0]) +
                       L"; spec-map: " + SpecMapPath() + L"\n";
    OutputDebugStringW(msg.c_str());
}

void Uninstall()
{
    if (g_mouseHook) UnhookWindowsHookEx(g_mouseHook);
    if (g_keyHook) UnhookWindowsHookEx(g_keyHook);
    g_mouseHook = nullptr;
    g_keyHook = nullptr;
    Disable(); // also stops the hover watch timer
    HideLabels();
    if (g_highlight) DestroyWindow(g_highlight);
    g_highlight = nullptr;
}

bool IsActive()
{
    return g_active;
}

void Toggle()
{
    if (g_active) Disable(); else Enable();
}

void SetCustomHitTest(CustomHitTestFn fn)
{
    g_customHitTest = fn;
}

void ToggleLabels()
{
    if (g_labelsOn) HideLabels(); else ShowLabels();
}

bool LabelsVisible()
{
    return g_labelsOn;
}
} // namespace DevReview

#endif // _DEBUG
