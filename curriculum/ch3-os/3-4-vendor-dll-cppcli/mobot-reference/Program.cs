// [정답] Ch 3-4 제조사 DLL 연동 — 모션 보드 DLL 을 C# 에서 안전하게 감싸기
// 원본: 05-mobot/WPF/RobotFactory.Admin/MainWindow.xaml.cs   [DllImport("user32.dll")] GetWindowRect(out NativeRect)
//       제조사 DLL 은 포트폴리오에 없다. FakeVendor 가 C 함수처럼 동작하는 가짜 DLL 역할을 한다(함수 포인터, Cdecl).
// 실제 DLL 이면 FakeVendor 자리에 [LibraryImport("vendor.dll")] 선언이 온다. C++/CLI 래퍼는 윈도우의 C++ 빌드 도구가
// 필요해서 만들지 않았다. 대신 파일 끝에 모양만 적어 둔다.
// 실행: dotnet run -c Release
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Threading.Channels;

Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 반환 코드: 제조사 함수는 예외를 던지지 않는다 ─────────────────
Console.WriteLine("1. 반환 코드 확인");
using (var board = new MotionBoard())
{
    Try("축 0 을 100mm 로", () => board.Move(0, 100));
    Try("축 9 를 100mm 로", () => board.Move(9, 100));
    Try("축 0 을 9999mm 로", () => board.Move(0, 9999));
}
static void Try(string name, Action work)
{
    try { work(); Console.WriteLine($"   {name} → 성공"); } catch (VendorException e) { Console.WriteLine($"   {name} → {e.Message}"); }
}

// ── 2. 구조체·문자열 넘기기 ──────────────────────────────────────────
Console.WriteLine("\n2. 구조체 배치");
Console.WriteLine($"   헤더(.h)에 적힌 크기 32바이트, C# 구조체 {Marshal.SizeOf<AxisInfo>()}바이트");
using (var board = new MotionBoard()) { var (name, position, limit) = board.Info(0); Console.WriteLine($"   축 0: 이름 \"{name}\", 위치 {position}, 리밋 {limit}"); }

// ── 3. 콜백은 다른 스레드에서 온다 ───────────────────────────────────
Console.WriteLine("\n3. 이동 완료 콜백을 UI 스레드로 넘기기");
var ui = Channel.CreateUnbounded<string>();              // 실제 WPF 라면 Dispatcher.BeginInvoke 가 이 역할이다
int uiThread = Environment.CurrentManagedThreadId; bool otherThread = false;
using (var board = new MotionBoard())
{
    board.MoveDone += (axis, position) => { otherThread = Environment.CurrentManagedThreadId != uiThread; ui.Writer.TryWrite($"축 {axis} 도착 {position}mm"); };
    board.Move(0, 50); board.Move(1, 75);
    GC.Collect(); GC.WaitForPendingFinalizers();         // 콜백이 오기 전에 GC 가 돌아도 괜찮아야 한다
    for (int i = 0; i < 2; i++)
    {
        using var limit = new CancellationTokenSource(1000);
        try { Console.WriteLine($"   화면: {await ui.Reader.ReadAsync(limit.Token)}"); } catch (OperationCanceledException) { Console.WriteLine("   콜백이 오지 않음"); }
    }
    Console.WriteLine($"   콜백은 UI 와 다른 스레드에서 왔다: {otherThread}");
}

// ── 4. delegate 를 붙잡지 않으면 ─────────────────────────────────────
Console.WriteLine("\n4. DLL 에는 주소만 넘어간다. C# 쪽에서 아무도 안 잡고 있으면");
Console.WriteLine($"   지역 변수로만 넘김 → GC 뒤 살아 있나? {Survives(keep: false)}   (이때 DLL 이 부르면 프로그램이 죽는다)");
Console.WriteLine($"   필드에 보관       → GC 뒤 살아 있나? {Survives(keep: true)}");
Console.WriteLine($"\n5. 비트 수: 이 프로그램은 {IntPtr.Size * 8}비트. 32비트 DLL 을 부르면 BadImageFormatException 이 난다");
Console.WriteLine("→ 함수 몇 개면 P/Invoke, C++ 클래스·복잡한 구조체가 많으면 C++/CLI 래퍼를 고른다.");

static bool Survives(bool keep)
{
    var weak = Pass(keep); GC.Collect(); GC.WaitForPendingFinalizers(); GC.Collect();
    bool alive = weak.IsAlive; Keeper.Field = null; return alive;
}
[MethodImpl(MethodImplOptions.NoInlining)]
static WeakReference Pass(bool keep)
{
    var tag = new object(); FakeVendor.Callback callback = (_, _, _) => tag.GetHashCode();
    _ = Marshal.GetFunctionPointerForDelegate(callback);          // DLL 이 갖게 되는 것은 이 숫자(주소)뿐
    if (keep) Keeper.Field = callback;
    return new WeakReference(callback);
}
static class Keeper { public static Delegate? Field; }

sealed class VendorException(string function, int axis, int code)
    : Exception($"{function}(축 {axis}) 실패, 코드 {code} ({code switch { -2 => "없는 축", -3 => "이동 범위 밖", -1 => "초기화 안 됨", _ => "?" }})");

/// vendor.h:  struct AxisInfo { int axis; double position; int limit; char name[8]; };   // 기본 정렬
[StructLayout(LayoutKind.Sequential)]
unsafe struct AxisInfo { public int Axis; public double Position; public int Limit; public fixed byte Name[8]; }

/// 앱은 이 클래스만 안다. 반환 코드 → 예외, 콜백 → 이벤트, 닫기 → Dispose
sealed unsafe class MotionBoard : IDisposable
{
    public event Action<int, double>? MoveDone;
    readonly FakeVendor.Callback callback;               // 필드로 붙잡아야 GC 가 치우지 않는다
    bool disposed;

    public MotionBoard()
    {
        callback = OnNative;
        Check(FakeVendor.Init(), "Init", -1);
        FakeVendor.SetCallback(Marshal.GetFunctionPointerForDelegate(callback), 0);
    }
    void OnNative(int axis, double position, nint context)
    {
        try { MoveDone?.Invoke(axis, position); }
        catch (Exception e) { Console.Error.WriteLine($"콜백 오류: {e.Message}"); }
    }
    public void Move(int axis, double position) => Check(FakeVendor.Move(axis, position), "Move", axis);

    public (string Name, double Position, int Limit) Info(int axis)
    {
        AxisInfo info = default;
        if (sizeof(AxisInfo) != 32) return ("(구조체 크기가 달라 부르지 않음)", 0, 0);     // 틀린 크기로 부르면 옆 메모리를 덮어쓴다
        Check(FakeVendor.GetInfo(axis, (nint)(&info)), "GetInfo", axis);
        return (Marshal.PtrToStringUTF8((nint)info.Name) ?? "", info.Position, info.Limit);
    }
    static void Check(int code, string function, int axis)
    {
        if (code != 0) throw new VendorException(function, axis, code);
    }
    public void Dispose()
    {
        if (disposed) return;
        disposed = true;
        FakeVendor.SetCallback(0, 0); FakeVendor.Close();
        GC.KeepAlive(callback);
    }
}

/// 가짜 제조사 DLL. 함수 포인터(주소)로만 콜백을 부른다. 실습할 때 고치지 않는다
static unsafe class FakeVendor
{
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)] public delegate void Callback(int axis, double position, nint context);
    static bool open; static int session; static nint function, context; static readonly double[] positions = new double[4]; static readonly Lock gate = new();
    public static int Init() { open = true; session++; return 0; }
    public static void Close() => open = false;
    public static void SetCallback(nint pointer, nint user) { lock (gate) (function, context) = (pointer, user); }     // 부르는 중이면 끝날 때까지 기다린다
    public static int Move(int axis, double position)
    {
        if (!open) return -1;
        if (axis is < 0 or > 3) return -2;
        if (position is < 0 or > 500) return -3;
        positions[axis] = position; int mine = session;
        new Thread(() =>                                                        // 보드의 감시 스레드
        {
            Thread.Sleep(20 + axis * 20);
            lock (gate) if (function != 0 && mine == session) ((delegate* unmanaged[Cdecl]<int, double, nint, void>)function)(axis, position, context);
        }) { IsBackground = true }.Start();
        return 0;
    }
    public static int GetInfo(int axis, nint memory)                            // 헤더의 배치대로 바이트를 쓴다
    {
        if (axis is < 0 or > 3) return -2;
        byte* p = (byte*)memory; *(int*)p = axis; *(double*)(p + 8) = 12.5; *(int*)(p + 16) = 500;
        "X-AXIS\0"u8.CopyTo(new Span<byte>(p + 20, 8));
        return 0;
    }
}

/* C++/CLI 래퍼의 모양 (윈도우, /clr 프로젝트. 이 저장소에서는 빌드하지 않았다)
public ref class MotionBoardWrapper {
    VendorBoard* native;                                 // 진짜 C++ 객체
public:
    MotionBoardWrapper() : native(new VendorBoard()) {}
    ~MotionBoardWrapper() { this->!MotionBoardWrapper(); }   // C# 의 Dispose
    !MotionBoardWrapper() { delete native; native = nullptr; }   // 파이널라이저
    void Move(int axis, double pos) {
        int code = native->Move(axis, pos);
        if (code != 0) throw gcnew System::Exception("Move 실패 " + code);
    }
};
*/
