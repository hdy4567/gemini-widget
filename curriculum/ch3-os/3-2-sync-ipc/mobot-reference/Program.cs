// [정답] Ch 3-2 동기화 — 05-mobot 관제: 수신·시퀀스·화면 스레드를 나누고 안전하게 끄기
// 원본: 05-mobot/WPF/RobotFactory.Admin/ViewModels/QrRoiViewModel.cs
//       lifetime(CancellationTokenSource), Start(), PollFrames(), Dispose() → DisposeAfterLoops()
//       04-moblekurly/MobleKurlyDashboard/CctvReceiver.cpp  generation_(탭을 바꾸면 늦게 온 옛 결과를 버림), Close()
// 카메라 프레임과 장비 명령은 '가득 찼을 때' 규칙이 정반대다. 그 차이를 Channel 두 개로 확인한다.
// 실행: dotnet run -c Release
using System.Diagnostics;
using System.Threading.Channels;

Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 큐가 가득 찼을 때: 프레임은 버리고, 명령은 기다린다 ────────────
Console.WriteLine("1. 크기 4짜리 큐에 20개를 빠르게 넣고, 느리게 꺼내기");
await Flood("프레임 + DropOldest", BoundedChannelFullMode.DropOldest);
await Flood("명령   + Wait", BoundedChannelFullMode.Wait);
await Flood("명령   + DropOldest (잘못)", BoundedChannelFullMode.DropOldest);

static async Task Flood(string name, BoundedChannelFullMode mode)
{
    var channel = Channel.CreateBounded<int>(new BoundedChannelOptions(4) { FullMode = mode, SingleReader = true });
    var received = new List<int>();
    var reader = Task.Run(async () => { await foreach (int item in channel.Reader.ReadAllAsync()) { received.Add(item); await Task.Delay(5); } });
    var clock = Stopwatch.StartNew();
    for (int i = 1; i <= 20; i++) await channel.Writer.WriteAsync(i);   // Wait 면 자리가 날 때까지 여기서 '비동기로' 기다린다
    long blocked = clock.ElapsedMilliseconds;
    channel.Writer.Complete();                                          // 더 없다고 알려야 읽는 쪽 반복문이 끝난다
    await reader;
    Console.WriteLine($"  {received.Count,2}/20개 도착, 넣는 데 {blocked,3}ms | {name} | 마지막 {received[^1]}");
}

// ── 2. 스레드 나누기와 안전 종료 ─────────────────────────────────────
Console.WriteLine("\n2. 폴링 루프 시작 → 0.3초 뒤 종료");
var ui = new List<string>();                     // UI 스레드 역할: 아래 Post 로만 건드린다
var monitor = new LineMonitor(text => { lock (ui) ui.Add(text); });
monitor.Start(); monitor.Start();                // 두 번 눌러도 루프는 하나
await Task.Delay(300);
var stop = Stopwatch.StartNew();
await monitor.DisposeAsync(); await monitor.DisposeAsync();   // 두 번 닫아도 안전
Console.WriteLine($"  종료까지 {stop.ElapsedMilliseconds}ms, 시작된 루프 {monitor.LoopsStarted}개, 화면 갱신 {ui.Count}번");
int after = ui.Count; await Task.Delay(100);
Console.WriteLine($"  종료 뒤 100ms 동안 추가된 갱신: {ui.Count - after}번 (0 이어야 한다)");

// ── 3. 늦게 도착한 옛 응답 버리기 ────────────────────────────────────
Console.WriteLine("\n3. 카메라를 CAM1 → CAM4 로 바꿨는데 CAM1 응답이 더 늦게 왔다");
foreach (bool guard in new[] { false, true })
{
    var viewer = new Viewer(guard);
    var slow = viewer.SelectAsync("CAM1", 80); var fast = viewer.SelectAsync("CAM4", 20);
    await Task.WhenAll(slow, fast);
    Console.WriteLine($"  세대 번호 {(guard ? "확인  " : "안 봄 ")} → 선택 {viewer.Selected}, 화면에 뜬 영상 {viewer.Shown} {(viewer.Selected == viewer.Shown ? "" : "← 틀린 카메라!")}");
}

Console.WriteLine("\n→ 프레임은 최신 것만 의미가 있고, 명령은 하나라도 사라지면 장비 상태가 어긋난다.");
Console.WriteLine("→ 끄는 순서: 취소 신호 → 루프가 끝나기를 기다림 → 자원 해제. 기다리지 않고 해제하면 닫힌 화면을 건드린다.");

sealed class LineMonitor(Action<string> post) : IAsyncDisposable
{
    readonly CancellationTokenSource lifetime = new();
    readonly Channel<int> frames = Channel.CreateBounded<int>(new BoundedChannelOptions(2) { FullMode = BoundedChannelFullMode.DropOldest });
    Task loops = Task.CompletedTask; bool started, disposed;
    public int LoopsStarted;

    public void Start()
    {
        if (started) return;
        started = true;
        loops = Task.WhenAll(Task.Run(ReceiveLoop), Task.Run(ViewLoop));
    }

    async Task ReceiveLoop()                       // 통신: 응답을 기다리는 일이므로 async
    {
        Interlocked.Increment(ref LoopsStarted);
        try
        {
            for (int id = 1; ; id++)
            {
                await Task.Delay(15, lifetime.Token);   // 서버 응답 대기. 토큰을 넘겨야 즉시 깨어난다
                frames.Writer.TryWrite(id);
            }
        }
        catch (OperationCanceledException) { }          // 정상 종료. 오류로 기록하지 않는다
        finally { frames.Writer.TryComplete(); }        // 다음 단계도 끝나게 한다
    }

    async Task ViewLoop()
    {
        await foreach (int id in frames.Reader.ReadAllAsync())
        {
            if (lifetime.IsCancellationRequested) return;
            post($"프레임 {id}");                       // WPF 라면 Dispatcher.InvokeAsync. 락을 잡은 채 부르지 않는다
        }
    }

    public async ValueTask DisposeAsync()
    {
        if (disposed) return;
        disposed = true;
        lifetime.Cancel();
        try { await loops; } finally { lifetime.Dispose(); }   // 루프가 토큰을 다 쓴 뒤에 해제
    }
}

sealed class Viewer(bool guard)
{
    int generation;
    public string Selected = "", Shown = "";
    public async Task SelectAsync(string camera, int responseMs)
    {
        Selected = camera;
        int mine = Interlocked.Increment(ref generation);
        await Task.Delay(responseMs);
        if (guard && mine != Volatile.Read(ref generation)) return;   // 그사이 다른 카메라를 골랐다면 버린다
        Shown = camera;
    }
}
