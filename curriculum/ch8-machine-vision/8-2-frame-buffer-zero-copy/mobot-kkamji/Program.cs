// [깜지] Ch 8-2 프레임 버퍼 & 제로카피 — 05-mobot CAM4 실시간 영상: 촬영이 처리보다 빠를 때
// 원본: 05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs  FramesAsync() 안의 Decode(), Freeze(), framesRefreshing
//       원본은 프레임마다 새 byte[] 를 받고, 앞 프레임 처리가 안 끝났으면 새 요청을 건너뛴다. Freeze() 는 이미지를
//       '더는 안 바뀜'으로 만들어 다른 스레드(UI)가 안전하게 읽게 한다.
// 여기서는 WPF 없이, 버퍼 4개를 돌려 쓰는 링으로 같은 문제를 푼다. 핵심: 읽는 중인 버퍼를 카메라가 덮어쓰면 안 된다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
using System.Diagnostics;

Console.OutputEncoding = System.Text.Encoding.UTF8;

const int FrameBytes = 640 * 480, Frames = 200, CaptureMs = 5, ProcessMs = 12;   // 처리가 촬영보다 2배 넘게 느리다
Console.WriteLine($"640×480 흑백 {Frames}장, 촬영 {CaptureMs}ms 간격, 처리 {ProcessMs}ms\n");
Console.WriteLine("방식              | 처리 | 버림 | 평균 지연 | 최대 지연 | 할당     | Gen2 | 찢어진 프레임");
Console.WriteLine("------------------+------+------+-----------+-----------+----------+------+--------------");
Measure("① 새 배열 + 무한 큐", new UnboundedQueue(FrameBytes));
// TODO ⑦: FrameRing 을 다 채운 뒤 아래 줄의 주석을 푼다 (채우기 전에 풀면 끝나지 않는다)
// Measure("② 링 버퍼 4개      ", new FrameRing(4, FrameBytes));
// TODO ⑧: Release 를 '처리하기 전'에 부르도록 옮겨 본다. 찢어진 프레임이 몇 장 나오나? 확인하고 되돌린다
// TODO ⑨ (졸업): 실시간 화면은 오래된 프레임을 버려도 된다. 전수 검사 영상도 버려도 되나? 안 되면 어떻게 하나?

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
        // TODO ①: count 가 3보다 작으면 예외를 던진다. 왜 최소 3개인가?
        // TODO ②: Frame 을 count 개 만들어 free 에 넣는다. 이후로는 new 를 하지 않는다
    }
    public void Write(int id)
    {
        // TODO ③: 락 안에서 버퍼 하나를 꺼낸다. free 가 비었으면 ready 의 '가장 오래된 것'을 버리고 쓴다
        // TODO ④: 락 '밖'에서 Array.Fill 로 채우고 CapturedAt 을 적는다. 왜 락 밖이어도 안전한가?
        //         다시 락을 잡아 ready 에 넣고 Monitor.Pulse 로 깨운다
    }
    public bool TryRead(out Frame frame)
    {
        // TODO ⑤: ready 가 비어 있고 끝나지 않았으면 Monitor.Wait 로 기다린다 (if 가 아니라 while 인 이유는?)
        //         꺼낸 프레임을 돌려준다. UnboundedQueue 의 TryRead 를 참고한다
        frame = null!; return false;
    }
    public void Release(Frame frame)
    {
        // TODO ⑥: 다 쓴 버퍼를 free 로 돌려준다
    }
    public void Complete() { lock (gate) { completed = true; Monitor.PulseAll(gate); } }
}
