// [깜지] Ch 3-2 동기화 — 05-mobot 관제: 수신·시퀀스·화면 스레드를 나누고 안전하게 끄기
// 원본: 05-mobot/WPF/RobotFactory.Admin/ViewModels/QrRoiViewModel.cs
//       lifetime(CancellationTokenSource), Start(), PollFrames(), Dispose() → DisposeAfterLoops()
//       04-moblekurly/MobleKurlyDashboard/CctvReceiver.cpp  generation_(탭을 바꾸면 늦게 온 옛 결과를 버림), Close()
// 카메라 프레임과 장비 명령은 '가득 찼을 때' 규칙이 정반대다. 그 차이를 Channel 두 개로 확인한다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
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
    // TODO ①: 크기 4, FullMode = mode 인 Channel 을 만든다  (키워드: Channel.CreateBounded, BoundedChannelOptions)
    // TODO ②: 읽는 Task 를 띄운다. ReadAllAsync 로 하나씩 꺼내 received 에 넣고 5ms 씩 쉰다
    var received = new List<int>();
    var clock = Stopwatch.StartNew();
    // TODO ③: 1~20 을 WriteAsync 로 넣는다
    long blocked = clock.ElapsedMilliseconds;
    // TODO ④: 쓰기가 끝났다고 알리고(Complete) 읽는 Task 를 기다린다. Complete 를 빼먹으면 어떻게 되나?
    await Task.CompletedTask;
    Console.WriteLine($"  {received.Count,2}/20개 도착, 넣는 데 {blocked,3}ms | {name} | 마지막 {received.LastOrDefault()}");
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

// TODO ⑪ (졸업): 카메라 프레임 큐와 장비 명령 큐가 가득 찼을 때, 둘 다 오래된 것을 버려도 되나? 1번 결과로 답한다
// TODO ⑫ (졸업): 락을 잡은 채 Dispatcher.Invoke 를 부르면 왜 서로 기다리다 멈출 수 있나?

sealed class LineMonitor(Action<string> post) : IAsyncDisposable
{
    readonly CancellationTokenSource lifetime = new();
    readonly Channel<int> frames = Channel.CreateBounded<int>(new BoundedChannelOptions(2) { FullMode = BoundedChannelFullMode.DropOldest });
    Task loops = Task.CompletedTask; bool started, disposed;
    public int LoopsStarted;

    public void Start()
    {
        // TODO ⑤: 두 번 불러도 루프가 하나만 돌게 하고, 두 루프를 띄워 loops 에 담는다  (키워드: Task.WhenAll, Task.Run)
    }

    async Task ReceiveLoop()                       // 통신: 응답을 기다리는 일이므로 async
    {
        Interlocked.Increment(ref LoopsStarted);
        // TODO ⑥: 15ms 마다 frames 에 번호를 넣는다. Task.Delay 에 lifetime.Token 을 넘긴다. 안 넘기면 종료가 얼마나 늦어지나?
        // TODO ⑦: 취소 예외는 정상 종료로 처리하고, finally 에서 Writer 를 닫아 다음 루프도 끝나게 한다
        await Task.CompletedTask;
    }

    async Task ViewLoop()
    {
        // TODO ⑧: frames 에서 꺼내 post 로 화면에 보낸다. 취소됐으면 화면을 건드리지 않고 나간다
        await Task.CompletedTask;
    }

    public async ValueTask DisposeAsync()
    {
        // TODO ⑨: 두 번 불러도 안전하게 / 취소 → loops 를 기다림 → lifetime 해제 순서로 끝낸다
        await Task.CompletedTask;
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
        // TODO ⑩: guard 가 켜져 있고 mine 이 최신 generation 이 아니면 아무것도 하지 않고 나간다
        Shown = camera;
    }
}
