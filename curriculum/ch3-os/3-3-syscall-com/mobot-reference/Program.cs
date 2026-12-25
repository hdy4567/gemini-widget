// [정답] Ch 3-3 네이티브 호출·COM — 05-mobot 관제 창: 운영체제 함수를 직접 부르기
// 원본: 05-mobot/WPF/RobotFactory.Admin/MainWindow.xaml.cs   [DllImport("user32.dll")] GetWindowRect(IntPtr, out NativeRect)
// 윈도우에서는 user32·kernel32 와 COM 을, 리눅스에서는 libc 를 부른다. 배우는 규칙은 같다. COM 은 윈도우에서만 돈다.
// 실행: dotnet run -c Release      (윈도우에서 메시지 상자까지 보려면: dotnet run -c Release -- box)
using System.ComponentModel;
using System.Runtime.InteropServices;

Console.OutputEncoding = System.Text.Encoding.UTF8;
bool windows = OperatingSystem.IsWindows();

// ── 1. 부르기 ────────────────────────────────────────────────────────
Console.WriteLine($"1. 부팅 뒤 지난 시간을 운영체제에 직접 묻기 ({(windows ? "kernel32 GetTickCount64" : "libc clock_gettime")})");
long mine = Native.UptimeMs(), dotnet = Environment.TickCount64;
Console.WriteLine($"   직접 부른 값과 Environment.TickCount64 의 차이가 1초 미만인가? {Math.Abs(mine - dotnet) < 1000}");
if (windows) Console.WriteLine($"   앞에 있는 창의 핸들을 얻었나? {Native.GetForegroundWindow() != 0} (서비스·원격 실행이면 없을 수 있다)");
if (windows && args.Contains("box")) Native.MessageBox(0, "P/Invoke 로 띄운 창", "Ch 3-3", 0);

// ── 2. 실패를 읽기 ───────────────────────────────────────────────────
Console.WriteLine("\n2. 없는 파일 지우기: 반환 값은 '실패'만 알려 준다. 이유는 오류 코드에 있다");
var (ok, code) = Native.DeleteMissing();
Console.WriteLine($"   성공? {ok}, 오류 코드 {code}, 뜻: {(code == 0 ? "?" : new Win32Exception(code).Message)}");

// ── 3. 구조체 배치가 틀리면 ──────────────────────────────────────────
Console.WriteLine("\n3. 같은 바이트를 틀린 구조체로 읽으면 (창 위치 100, 50, 900, 650)");
byte[] raw = new byte[16];                               // 운영체제가 채워 준 메모리라고 생각한다
MemoryMarshal.Write(raw, new NativeRect { Left = 100, Top = 50, Right = 900, Bottom = 650 });
var right = MemoryMarshal.Read<NativeRect>(raw); var wrong = MemoryMarshal.Read<WrongRect>(raw);
Console.WriteLine($"   int 4개      → 왼쪽 {right.Left}, 위 {right.Top}, 너비 {right.Right - right.Left}");
Console.WriteLine($"   앞을 long 으로 → 왼쪽 {wrong.Left}, 위 {wrong.Top}   ← 오류 없이 엉뚱한 값");

// ── 4. COM: 참조 횟수를 직접 줄인다 ──────────────────────────────────
Console.WriteLine("\n4. COM 객체");
if (OperatingSystem.IsWindows()) ComDemo(); else Console.WriteLine("   (리눅스에는 COM 이 없다. 윈도우 PC 에서 실행하면 보인다)");
Console.WriteLine("\n→ 네이티브 함수의 선언이 틀려도 컴파일은 된다. 크기와 형식은 헤더를 보고 사람이 맞춘다.");
Console.WriteLine("→ 오류 코드는 다음 네이티브 호출이 덮어쓴다. 실패한 바로 다음 줄에서 읽는다.");

[System.Runtime.Versioning.SupportedOSPlatform("windows")]
static void ComDemo()
{
    var type = Type.GetTypeFromProgID("Scripting.FileSystemObject");
    if (type is null) { Console.WriteLine("   이 PC 에 Scripting.FileSystemObject 가 없다"); return; }
    object fso = Activator.CreateInstance(type)!;
    try
    {
        var found = type.InvokeMember("FileExists", System.Reflection.BindingFlags.InvokeMethod, null, fso, [Environment.ProcessPath!]);
        Console.WriteLine($"   FileSystemObject.FileExists(이 프로그램) = {found}");
    }
    finally
    {
        Console.WriteLine($"   놓아 준 뒤 남은 참조 {Marshal.ReleaseComObject(fso)}개");
    }
}

struct NativeRect { public int Left, Top, Right, Bottom; }
struct WrongRect { public long Left; public int Top, Right; }

static class Native
{
    [DllImport("kernel32.dll")] static extern ulong GetTickCount64();
    [DllImport("libc")] static extern int clock_gettime(int clock, out Timespec time);
    struct Timespec { public long Seconds, Nanoseconds; }      // 64비트 리눅스의 배치
    public static long UptimeMs()
    {
        if (OperatingSystem.IsWindows()) return (long)GetTickCount64();
        const int Boottime = 7;                                // 절전 시간까지 포함하는 시계
        clock_gettime(Boottime, out var t);
        return t.Seconds * 1000 + t.Nanoseconds / 1_000_000;
    }
    [DllImport("user32.dll")] public static extern nint GetForegroundWindow();
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int MessageBox(nint owner, string text, string title, uint type);

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)] static extern bool DeleteFile(string path);
    [DllImport("libc", SetLastError = true)] static extern int unlink([MarshalAs(UnmanagedType.LPUTF8Str)] string path);
    public static (bool Ok, int Code) DeleteMissing()
    {
        const string path = "없는-파일-3-3.tmp";
        bool ok = OperatingSystem.IsWindows() ? DeleteFile(path) : unlink(path) == 0;
        return (ok, ok ? 0 : Marshal.GetLastPInvokeError());
    }
}
