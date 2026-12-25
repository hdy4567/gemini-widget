// [정답] Ch 8-2 프레임 버퍼 & 제로카피 — 05-mobot CAM4 실시간 영상: 촬영이 처리보다 빠를 때
// 원본: 05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs  FramesAsync() 안의 Decode(), Freeze(), framesRefreshing
//       원본은 프레임마다 새 byte[] 를 받고, 앞 프레임 처리가 안 끝났으면 새 요청을 건너뛴다. Freeze() 는 이미지를
//       '더는 안 바뀜'으로 만들어 다른 스레드(UI)가 안전하게 읽게 한다.
// 여기서는 WPF 없이, 버퍼 4개를 돌려 쓰는 링으로 같은 문제를 푼다. 핵심: 읽는 중인 버퍼를 카메라가 덮어쓰면 안 된다.
// 실행: dotnet run -c Release
using System.Diagnostics;

Console.OutputEncoding = System.Text.Encoding.UTF8;

const int FrameBytes = 640 * 480, Frames = 200, CaptureMs = 5, ProcessMs = 12;   // 처리가 촬영보다 2배 넘게 느리다
Console.WriteLine($"640×480 흑백 {Frames}장, 촬영 {CaptureMs}ms 간격, 처리 {ProcessMs}ms\n");
Console.WriteLine("방식              | 처리 | 버림 | 평균 지연 | 최대 지연 | 할당     | Gen2 | 찢어진 프레임");
Console.WriteLine("------------------+------+------+-----------+-----------+----------+------+--------------");
Measure("① 새 배열 + 무한 큐", new UnboundedQueue(FrameBytes));
Measure("② 링 버퍼 4개      ", new FrameRing(4, FrameBytes));
Console.WriteLine("\n→ ①은 하나도 안 버리지만 화면이 점점 과거가 된다. 오래 켜 두면 메모리도 계속 는다.");
Console.WriteLine("→ ②는 오래된 장면을 버려 지연을 묶어 둔다. 실시간 화면에는 맞지만, 전수 검사 영상이라면 버리면 안 된다.");

static void Measure(string name, IFrameSource source)
{
    GC.Collect(); GC.WaitForPendingFinalizers(); GC.Collect();
    long allocated = GC.GetTotalAllocatedBytes(true); int gen2 = GC.CollectionCount(2);

    var camera = new Thread(() =>
    {
        for (int id = 1; id <= Frames; id++)
        {
            source.Write(id);
            Thread.Sleep(CaptureMs);
        }
        source.Complete();
    });
    camera.Start();

    int done = 0, torn = 0; double total = 0, worst = 0;
    while (source.TryRead(out var frame))          // 이 스레드 = 처리(또는 화면) 스레드
    {
        byte first = frame.Data[0];
        Thread.Sleep(ProcessMs);                   // 디코드·검사하는 시간
        if (frame.Data[0] != first || frame.Data[^1] != first) torn++;   // 처리 중에 덮어써졌다면 앞뒤 값이 달라진다
        double late = Stopwatch.GetElapsedTime(frame.CapturedAt).TotalMilliseconds;
        total += late; worst = Math.Max(worst, late); done++;
        source.Release(frame);
    }
    camera.Join();
    allocated = GC.GetTotalAllocatedBytes(true) - allocated;
    Console.WriteLine($"{name}| {done,4} | {Frames - done,4} | {total / done,6:F0} ms | {worst,6:F0} ms | {allocated / 1048576.0,5:F1} MB | {GC.CollectionCount(2) - gen2,4} | {torn,4}");
}

sealed class Frame(int size) { public readonly byte[] Data = new byte[size]; public long CapturedAt; }

interface IFrameSource
{
    void Write(int id);                 // 촬영 스레드가 부른다
    bool TryRead(out Frame frame);      // 처리 스레드가 부른다. 끝났으면 false
    void Release(Frame frame);          // 다 쓴 버퍼를 돌려준다
    void Complete();
}

// ① 프레임마다 새로 만들고, 처리될 때까지 전부 쌓아 둔다
sealed class UnboundedQueue(int size) : IFrameSource
{
    readonly Queue<Frame> ready = new(); bool completed;
    public void Write(int id)
    {
        var frame = new Frame(size); Array.Fill(frame.Data, (byte)id); frame.CapturedAt = Stopwatch.GetTimestamp();
        lock (ready) { ready.Enqueue(frame); Monitor.Pulse(ready); }
    }
    public bool TryRead(out Frame frame)
    {
        lock (ready) { while (ready.Count == 0 && !completed) Monitor.Wait(ready); return ready.TryDequeue(out frame!); }
    }
    public void Release(Frame frame) { }
    public void Complete() { lock (ready) { completed = true; Monitor.PulseAll(ready); } }
}

// ② 버퍼 N개를 돌려 쓴다. 버퍼는 항상 한 곳에만 있다: free(빈 것) → 촬영 중 → ready(처리 대기) → 처리 중 → free
sealed class FrameRing : IFrameSource
{
    readonly object gate = new(); readonly Queue<Frame> free = new(), ready = new(); bool completed;
    public FrameRing(int count, int size)
    {
        if (count < 3) throw new ArgumentOutOfRangeException(nameof(count), "촬영 중 1 + 처리 중 1 + 대기 1 = 최소 3개");
        for (int i = 0; i < count; i++) free.Enqueue(new Frame(size));
    }
    public void Write(int id)
    {
        Frame frame;
        lock (gate) frame = free.Count > 0 ? free.Dequeue() : ready.Dequeue();   // 빈 버퍼가 없으면 '가장 오래된 대기 프레임'을 버리고 재사용
        Array.Fill(frame.Data, (byte)id); frame.CapturedAt = Stopwatch.GetTimestamp();   // 큰 쓰기는 락 밖에서 (이 버퍼는 나만 갖고 있다)
        lock (gate) { ready.Enqueue(frame); Monitor.Pulse(gate); }
    }
    public bool TryRead(out Frame frame)
    {
        lock (gate) { while (ready.Count == 0 && !completed) Monitor.Wait(gate); return ready.TryDequeue(out frame!); }
    }
    public void Release(Frame frame) { lock (gate) free.Enqueue(frame); }   // 돌려준 뒤에 읽으면 다음 장면으로 바뀌어 있을 수 있다
    public void Complete() { lock (gate) { completed = true; Monitor.PulseAll(gate); } }
}
