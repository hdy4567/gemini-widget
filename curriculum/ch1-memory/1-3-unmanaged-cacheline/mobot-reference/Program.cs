// [정답] Ch 1-3 비관리 메모리·캐시 라인 — GC 밖의 메모리와, 붙어 있는 변수의 함정
// 원본: 해당 코드 없음. 05-mobot 은 관리 메모리만 쓴다. 카메라 SDK 가 넘기는 포인터, 카메라별 카운터를 떠올리면 된다.
// 실행: dotnet run -c Release
using System.Diagnostics;
using System.Runtime.InteropServices;

Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 직접 잡고 직접 해제 ───────────────────────────────────────────
Console.WriteLine("1. 비관리 버퍼 (GC 가 모르는 메모리)");
long before = GC.GetAllocatedBytesForCurrentThread();
using (var buffer = new NativeBuffer(1_000_000, alignment: 64))
{
    long managed = GC.GetAllocatedBytesForCurrentThread() - before;
    Console.WriteLine($"   100만 바이트를 잡았지만 관리 힙은 {managed}바이트만 늘었다. 주소를 64로 나눈 나머지 {buffer.Address % 64}");
    var span = buffer.Span; span.Fill(7);
    Console.WriteLine($"   Span 으로 읽기: 처음 {(span.IsEmpty ? 0 : span[0])}, 마지막 {(span.IsEmpty ? 0 : span[^1])}");
    buffer.Dispose(); buffer.Dispose();
    Console.WriteLine("   두 번 해제해도 안전 (한 번만 실제로 해제)");
    try { _ = buffer.Span; Console.WriteLine("   해제 뒤 접근 → 막지 못함"); } catch (ObjectDisposedException) { Console.WriteLine("   해제 뒤 접근 → ObjectDisposedException"); }
}

// ── 2. 가짜 공유: 서로 다른 변수인데 서로 느려진다 ───────────────────
Console.WriteLine($"\n2. 스레드 2개가 각자 자기 변수만 증가 (CPU {Environment.ProcessorCount}개, 3번 중 가장 빠른 값)");
FalseSharing.Run(8, 1_000);                                          // JIT 을 미리 끝낸다
long near = FalseSharing.Best(8), far = FalseSharing.Best(128);
Console.WriteLine($"   8바이트 간격 (같은 캐시 라인)     {near,5} ms");
Console.WriteLine($"   128바이트 간격 (다른 캐시 라인)   {far,5} ms");
if (far > 0) Console.WriteLine($"   → {(double)near / far:F1}배 차이. 코어 수와 배치에 따라 크게 달라진다");
Console.WriteLine("\n→ CPU 는 64바이트(캐시 라인) 단위로 주고받는다. 남이 같은 줄을 고치면 내 캐시도 무효가 된다.");
Console.WriteLine("→ 여기서 128을 쓴 이유: 어떤 CPU 는 이웃한 두 줄을 함께 가져온다.");

sealed unsafe class NativeBuffer : IDisposable
{
    void* pointer; readonly int length;
    public nint Address => (nint)pointer;
    public NativeBuffer(int length, int alignment)
    {
        this.length = length;
        pointer = NativeMemory.AlignedAlloc((nuint)length, (nuint)alignment);
    }
    public Span<byte> Span
    {
        get
        {
            ObjectDisposedException.ThrowIf(pointer is null, this);
            return new Span<byte>(pointer, length);
        }
    }
    public void Dispose()
    {
        NativeMemory.AlignedFree(pointer);          // null 을 넘기면 아무 일도 하지 않는다
        pointer = null;
    }
}

static unsafe class FalseSharing
{
    public static long Best(int gap) => Enumerable.Range(0, 3).Min(_ => Run(gap, 5_000_000));
    public static long Run(int gap, int count)
    {
        byte* block = (byte*)NativeMemory.AlignedAlloc(256, 128);
        long* a = (long*)block, b = (long*)(block + gap); *a = *b = 0;
        using var ready = new Barrier(3);
        var t1 = new Thread(() => { ready.SignalAndWait(); Work(a, count); });
        var t2 = new Thread(() => { ready.SignalAndWait(); Work(b, count); });
        t1.Start(); t2.Start();
        ready.SignalAndWait(); var clock = Stopwatch.StartNew();
        t1.Join(); t2.Join();
        if (*a != count || *b != count) throw new InvalidOperationException("값이 틀림");
        NativeMemory.AlignedFree(block);
        return clock.ElapsedMilliseconds;
    }
    // Interlocked 는 매번 캐시 라인을 독점해야 끝난다. 그래서 다른 코어와 같은 줄을 쓰면 차이가 뚜렷하다
    static void Work(long* p, int count) { for (int i = 0; i < count; i++) Interlocked.Increment(ref *p); }
}
