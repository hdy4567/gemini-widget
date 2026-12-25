// [깜지] Ch 6-3 펜스 — GPU 가 끝나기 전에 결과를 읽으면 생기는 일
// 원본: 해당 코드 없음. 05-mobot 의 추론은 CPU 에서 끝날 때까지 기다리는 방식이다(inspection.py).
// GPU 없이 배우려고 '명령 큐를 순서대로 처리하는 스레드'를 가짜 GPU 로 쓴다. Signal·펜스 값의 규칙은 Direct3D 12 와 같다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
using System.Collections.Concurrent;
using System.Diagnostics;

Console.OutputEncoding = System.Text.Encoding.UTF8;
using var gpu = new FakeGpu();

// ── 1. 제출은 금방, 완료는 나중 ──────────────────────────────────────
Console.WriteLine("1. 80ms 걸리는 GPU 작업을 제출하고 바로 결과를 읽으면");
var result = new int[1]; var clock = Stopwatch.StartNew();
ulong ticket = gpu.Submit(() => { Thread.Sleep(80); result[0] = 42; });
Console.WriteLine($"   제출에 걸린 시간 {(clock.ElapsedMilliseconds < 20 ? "20ms 미만" : "20ms 이상")}, 바로 읽은 값 {result[0]} ← 아직 계산 전");
int busy = 0; while (!gpu.IsDone(ticket) && clock.ElapsedMilliseconds < 1000) { busy++; Thread.Sleep(5); }      // 기다리는 동안 CPU 는 다른 일을 한다
Console.WriteLine($"   펜스 {ticket} 완료 뒤 읽은 값 {result[0]}, 그동안 CPU 가 다른 일을 했나? {busy > 3}");

// ── 2. 프레임 3장 돌려쓰기 ───────────────────────────────────────────
Console.WriteLine("\n2. 업로드 버퍼 3개를 돌려쓰며 12프레임 그리기 (CPU 가 GPU 보다 빠르다)");
foreach (bool wait in new[] { false, true })
{
    var ring = new FrameRing(gpu, buffers: 3, wait); clock.Restart();
    for (int frame = 1; frame <= 12; frame++) ring.Draw(frame);
    gpu.Wait(gpu.Signal(), 2000);
    Console.WriteLine($"   {(wait ? "버퍼마다 펜스 확인" : "확인 안 함        ")} → 다른 프레임이 덮어쓴 그림 {ring.Corrupted}/12, 화면에 나온 순서 {string.Join(" ", ring.Shown)}");
}

// ── 3. 기다림에도 한계를 ─────────────────────────────────────────────
Console.WriteLine("\n3. GPU 가 멈췄을 때 (400ms 짜리 작업을 100ms 만 기다리기)");
ticket = gpu.Submit(() => Thread.Sleep(400));
Console.WriteLine($"   100ms 안에 끝났나? {gpu.Wait(ticket, 100)} → 화면을 멈추지 말고 장치 이상으로 처리한다");
Console.WriteLine($"   더 기다리면? {gpu.Wait(ticket, 2000)}");
Console.WriteLine("\n→ 펜스는 '여기까지 끝났다'는 번호표다. 번호는 커지기만 해서, 5번이 끝났으면 1~4번도 끝난 것이다.");
Console.WriteLine("→ 매번 끝까지 기다리면 CPU 와 GPU 가 번갈아 논다. 버퍼를 여러 개 두고 '그 버퍼'만 기다린다.");
// TODO ⑥ (졸업): 펜스는 3-2 의 어떤 동기화 객체와 닮았나? 다른 점은?

/// 명령을 순서대로 하나씩 처리하는 가짜 GPU
sealed class FakeGpu : IDisposable
{
    readonly BlockingCollection<Action> queue = []; readonly object gate = new(); readonly Thread thread;
    ulong next, completed;
    public FakeGpu() { thread = new Thread(() => { foreach (var command in queue.GetConsumingEnumerable()) command(); }) { IsBackground = true }; thread.Start(); }

    public ulong Submit(Action work) { queue.Add(work); return Signal(); }

    /// 지금까지 넣은 명령이 모두 끝나면 완료되는 번호를 돌려준다
    public ulong Signal()
    {
        ulong value = ++next;                                     // 번호는 제출하는 스레드 하나만 올린다
        // TODO ①: 큐에 '완료 번호를 value 로 바꾸고 기다리는 쪽을 깨우는 명령'을 넣는다  (키워드: lock, Monitor.PulseAll). 여기서 바로 completed 를 바꾸면 왜 안 되나?
        queue.Add(() => { });
        return value;
    }
    public bool IsDone(ulong value)
    {
        // TODO ②: 완료 번호가 value '이상'인지 본다. == 로 비교하면 언제 틀리나?
        return false;
    }
    public bool Wait(ulong value, int timeoutMs)
    {
        // TODO ③: 완료될 때까지 잠들어 기다린다. timeoutMs 를 넘기면 false. 깨어나도 조건을 다시 확인한다  (키워드: Monitor.Wait, while)
        Thread.Sleep(1); return false;
    }
    public void Dispose() { queue.CompleteAdding(); thread.Join(2000); }
}

sealed class FrameRing(FakeGpu gpu, int buffers, bool wait)
{
    readonly int[] upload = new int[buffers]; readonly ulong[] fence = new ulong[buffers];      // 버퍼마다 마지막으로 쓴 펜스 번호
    public int Corrupted; public readonly List<int> Shown = [];
    public void Draw(int frame)
    {
        int slot = frame % buffers;
        // TODO ④: wait 가 켜져 있으면, 이 버퍼를 GPU 가 다 읽을 때까지 기다린 뒤에 쓴다
        upload[slot] = frame;                                     // CPU 가 이번 프레임의 데이터를 쓴다
        ulong value = gpu.Submit(() =>
        {
            Thread.Sleep(5); int seen = upload[slot];             // GPU 는 나중에야 읽는다
            Shown.Add(seen); if (seen != frame) Corrupted++;
        });
        // TODO ⑤: 이 버퍼의 펜스 번호를 기억해 둔다
        _ = value;
    }
}
