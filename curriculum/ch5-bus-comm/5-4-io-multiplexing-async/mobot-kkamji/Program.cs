// [깜지] Ch 5-4 비동기 I/O — 05-mobot 관제: 장비가 많아져도 스레드는 늘지 않게
// 원본: 05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs   카메라 여러 대를 async 로 함께 기다린다(Task.WhenAll)
// 과제는 연결 1000개지만 PC 부하를 생각해 200개로 줄였다. 숫자를 바꾸려면 -- 1000 을 붙인다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
using System.Collections.Concurrent;
using System.Diagnostics;
using System.Net;
using System.Net.Sockets;
using System.Reflection;

Console.OutputEncoding = System.Text.Encoding.UTF8;
int connections = args.Length > 0 && int.TryParse(args[0], out int n) ? Math.Clamp(n, 1, 1000) : 200;

// ── 1. 연결마다 스레드 하나 vs async ─────────────────────────────────
Console.WriteLine($"1. 연결 {connections}개를 열어 두고 대부분 조용할 때 서버가 쓰는 스레드");
foreach (bool threads in new[] { true, false })
{
    var (extra, echoed, ms) = await Load.RunAsync(connections, threads);
    Console.WriteLine($"   {(threads ? "연결당 스레드" : "async        ")} → 늘어난 스레드 {extra,4}개, 응답 {echoed}/{connections}, 전체 {ms}ms");
}
Console.WriteLine("   (스레드 하나는 스택으로 보통 1~8MB 의 주소 공간을 예약한다)");

// ── 2. await 는 기다리는 동안 스레드를 놓아 준다 ─────────────────────
Console.WriteLine("\n2. 100ms 짜리 대기 50개를 한꺼번에 (스레드 풀 최소 크기 " + Environment.ProcessorCount + ")");
var clock = Stopwatch.StartNew(); await Waiting.AsyncWaits(50); long good = clock.ElapsedMilliseconds;
clock.Restart(); await Waiting.BlockingWaits(50); long bad = clock.ElapsedMilliseconds;
Console.WriteLine($"   await Task.Delay {good}ms  |  Task.Run 안에서 Thread.Sleep {bad}ms (스레드가 모자라 줄을 선다)");

// ── 3. async 메서드의 정체 ───────────────────────────────────────────
Console.WriteLine("\n3. 컴파일러가 만든 것");
var method = typeof(Sample).GetMethod(nameof(Sample.ReadTwiceAsync))!;
var machine = method.GetCustomAttribute<System.Runtime.CompilerServices.AsyncStateMachineAttribute>()?.StateMachineType;
Console.WriteLine(machine is null ? "   상태머신 형식 없음 (런타임이 직접 처리하는 async)" :
    $"   {method.Name} → 형식 {machine.Name}, 칸: {string.Join(", ", machine.GetFields(BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic).Select(f => f.Name))}");
Console.WriteLine("   <>1__state 는 '몇 번째 await 에서 멈췄나', first 는 await 를 건너 살아남아야 하는 지역 변수다.");

// ── 4. UI 스레드에서 .Result 로 기다리면 ─────────────────────────────
Console.WriteLine("\n4. 화면 스레드가 하나인 프로그램 (WPF·WinForms 와 같은 구조)");
Console.WriteLine($"   버튼 핸들러에서 await   → {UiThread.Run(blocking: false)}");
Console.WriteLine($"   버튼 핸들러에서 .Result → {UiThread.Run(blocking: true)}");
Console.WriteLine("\n→ .Result 는 UI 스레드를 막고, 이어질 코드는 그 UI 스레드를 기다린다. 서로 기다리며 멈춘다.");
// TODO ⑥ (졸업): await 뒤의 코드는 어느 스레드에서 실행되나? 콘솔과 WPF 가 다른 이유는?

static class Load
{
    public static async Task<(int ExtraThreads, int Echoed, long Ms)> RunAsync(int count, bool threadPerConnection)
    {
        using var listener = new TcpListener(IPAddress.Loopback, 0); listener.Start(count);
        int before = ThreadCount(); var clock = Stopwatch.StartNew();
        var serving = threadPerConnection ? AcceptWithThreads(listener, count) : AcceptAsync(listener, count);
        var clients = new List<TcpClient>();
        for (int i = 0; i < count; i++) { var c = new TcpClient(); await c.ConnectAsync((IPEndPoint)listener.LocalEndpoint); clients.Add(c); }
        await Task.Delay(100);
        int extra = Math.Max(0, ThreadCount() - before);                 // 모두 연결된 채 조용한 순간에 잰다
        int echoed = 0; var one = new byte[1];
        foreach (var c in clients)
        {
            using var limit = new CancellationTokenSource(1000);
            try { await c.GetStream().WriteAsync(new byte[] { 7 }, limit.Token); if (await c.GetStream().ReadAsync(one, limit.Token) == 1 && one[0] == 7) echoed++; }
            catch (Exception e) when (e is IOException or OperationCanceledException) { break; }
            finally { c.Dispose(); }
        }
        foreach (var c in clients) c.Dispose();
        if (echoed == count) await serving;
        return (extra, echoed, clock.ElapsedMilliseconds);
    }
    static int ThreadCount() { using var me = Process.GetCurrentProcess(); return me.Threads.Count; }

    static Task AcceptWithThreads(TcpListener listener, int count) => Task.Factory.StartNew(() =>
    {
        var threads = new List<Thread>();
        for (int i = 0; i < count; i++)
        {
            var client = listener.AcceptTcpClient();
            var t = new Thread(() => { using (client) { var b = new byte[256]; var s = client.GetStream(); int n; while ((n = s.Read(b)) > 0) s.Write(b, 0, n); } }) { IsBackground = true };
            t.Start(); threads.Add(t);
        }
        foreach (var t in threads) t.Join();
    }, TaskCreationOptions.LongRunning);

    static async Task AcceptAsync(TcpListener listener, int count)
    {
        // TODO ①: count 번 AcceptTcpClientAsync 로 받고, 받을 때마다 EchoAsync 를 시작해 목록에 넣는다. 여기서 바로 await 하면 왜 안 되나?
        // TODO ②: 마지막에 모두 끝나기를 기다린다  (키워드: Task.WhenAll)
        _ = (listener, count); await Task.CompletedTask;
    }
    static async Task EchoAsync(TcpClient client)
    {
        using (client)
        {
            var buffer = new byte[256]; var stream = client.GetStream();
            // TODO ③: 0바이트가 올 때까지 ReadAsync 로 읽어 그대로 WriteAsync 로 돌려준다
            await Task.CompletedTask; _ = (buffer, stream);
        }
    }
}

static class Waiting
{
    // TODO ④: Task.Delay(100) 을 count 개 만들어 한꺼번에 기다린다
    public static Task AsyncWaits(int count) => Task.CompletedTask;
    public static Task BlockingWaits(int count) => Task.WhenAll(Enumerable.Range(0, count).Select(_ => Task.Run(() => Thread.Sleep(100))));
}

static class Sample
{
    public static async Task<int> ReadTwiceAsync(Stream stream)
    {
        var buffer = new byte[1];
        int first = await stream.ReadAsync(buffer);
        int second = await stream.ReadAsync(buffer);
        return first + second;
    }
}

/// 할 일 큐를 스레드 하나가 순서대로 처리한다. WPF Dispatcher 의 축소판
sealed class UiThread : SynchronizationContext
{
    readonly BlockingCollection<Action> queue = [];
    // TODO ⑤: await 뒤의 코드가 이 스레드로 돌아오게, 받은 일을 queue 에 넣는다
    public override void Post(SendOrPostCallback d, object? state) => base.Post(d, state);
    static async Task<int> AskDeviceAsync() { await Task.Delay(20); return 42; }

    public static string Run(bool blocking)
    {
        string result = "1초 동안 멈춤 (데드락)"; var done = new ManualResetEventSlim(); var ui = new UiThread();
        new Thread(() =>
        {
            SetSynchronizationContext(ui);
            ui.queue.Add(async () =>
            {
                int answer = blocking ? AskDeviceAsync().Result : await AskDeviceAsync();
                result = $"장비 응답 {answer}"; done.Set();
            });
            foreach (var work in ui.queue.GetConsumingEnumerable()) work();
        }) { IsBackground = true }.Start();
        done.Wait(1000); return result;
    }
}
