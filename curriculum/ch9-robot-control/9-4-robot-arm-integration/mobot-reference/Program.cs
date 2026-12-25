// [정답] Ch 9-4 로봇 팔 연동 — 05-mobot 로봇팔: 명령을 보내고, 정말 끝났는지 확인하기
// 원본: 05-mobot/devices/mycobot_pi/simple_move.py   send_coords 의 응답을 받은 뒤 get_coords 로 실제로 도착했는지 다시 읽는다
//       05-mobot/devices/mycobot_pi/adapter.py       서버의 명령을 팔에 전달한다. 로봇팔은 팀원 담당이었다.
// 이 PC 안에 TCP 로 도는 가짜 로봇을 띄운다. 규약은 실습용이고, 진짜 로봇에는 연결하지 않는다.
// 실행: dotnet run -c Release
using System.Collections.Concurrent;
using System.Net;
using System.Net.Sockets;

Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 집어서 옮기기 ─────────────────────────────────────────────────
Console.WriteLine("1. 명령 순서대로 실행 (ACK = 받았다, DONE = 끝났다)");
using (var robot = new FakeRobot())
{
    await using var arm = await RobotClient.ConnectAsync(robot.Port);
    foreach (string command in new[] { "HOME", "MOVE 200 50 80 400", "GRIP 1", "MOVE 180 -90 80 400", "GRIP 0" })
        Console.WriteLine($"   {command,-20} → {await arm.ExecuteAsync(command, 1500)}");
    Console.WriteLine($"   작업 영역 밖 MOVE    → {await arm.ExecuteAsync("MOVE 900 0 80 400", 1500)}");
    Console.WriteLine($"   실제 위치            → {await arm.ExecuteAsync("WHERE", 500)}");
}

// ── 2. 받았다는 말만 믿으면 ──────────────────────────────────────────
Console.WriteLine("\n2. 느린 이동(약 300ms)에서 ACK 만 보고 다음 일을 하면");
using (var robot = new FakeRobot())
{
    await using var arm = await RobotClient.ConnectAsync(robot.Port);
    var moving = arm.ExecuteAsync("MOVE 240 0 200 300", 2000);
    await Task.Delay(100);
    Console.WriteLine($"   100ms 뒤 실제 X 는 목표 240 에 도착했나? {robot.X >= 239.9} → 이때 그리퍼를 닫으면 허공을 집는다");
    Console.WriteLine($"   {await moving}, 도착했나? {robot.X >= 239.9}");
}

// ── 3. PC 가 죽으면 ──────────────────────────────────────────────────
Console.WriteLine("\n3. 이동 중에 PC 프로그램이 죽음 (로봇의 하트비트 제한 150ms)");
foreach (bool watchdog in new[] { false, true })
{
    using var robot = new FakeRobot { Watchdog = watchdog };
    var arm = await RobotClient.ConnectAsync(robot.Port);
    var lost = arm.ExecuteAsync("MOVE 270 0 200 150", 3000);
    await Task.Delay(100); arm.FreezeHeartbeat(); await Task.Delay(1100);          // 연결은 살아 있지만 PC 가 멈춘 상태
    Console.WriteLine($"   로봇 쪽 감시 {(watchdog ? "있음" : "없음")} → {(robot.X >= 269.9 ? "끝까지 혼자 움직임 (위험)" : "중간에 스스로 정지")}, 상태 {robot.State}");
    await arm.DisposeAsync(); try { await lost; } catch (IOException) { }
    if (!watchdog) continue;
    await using var again = await RobotClient.ConnectAsync(robot.Port);
    Console.WriteLine($"   다시 연결 → 바로 MOVE: {await again.ExecuteAsync("MOVE 270 0 200 400", 1000)}");
    Console.WriteLine($"   상태 확인 → RESET: {await again.ExecuteAsync("RESET", 500)} → HOME: {await again.ExecuteAsync("HOME", 2000)}");
}
Console.WriteLine("\n→ 끊긴 명령을 자동으로 다시 보내지 않는다. 어디까지 갔는지 읽고, 사람이 확인한 뒤 이어 간다.");
Console.WriteLine("→ PC 가 죽어도 멈추게 하려면 감시는 로봇 쪽에 있어야 한다. 그보다 바깥은 비상정지 회로가 맡는다(9-6).");

sealed class RobotClient : IAsyncDisposable
{
    readonly TcpClient tcp = new() { NoDelay = true }; readonly CancellationTokenSource life = new(), heart = new();
    readonly ConcurrentDictionary<int, TaskCompletionSource<string>> waiting = new(); readonly SemaphoreSlim writing = new(1);
    StreamWriter writer = null!; Task loops = Task.CompletedTask; int number;

    public static async Task<RobotClient> ConnectAsync(int port)
    {
        var c = new RobotClient(); await c.tcp.ConnectAsync(IPAddress.Loopback, port);
        c.writer = new StreamWriter(c.tcp.GetStream()) { AutoFlush = true, NewLine = "\n" };
        c.loops = Task.WhenAll(c.ReceiveAsync(), c.HeartbeatAsync()); return c;
    }
    async Task SendAsync(string line) { await writing.WaitAsync(); try { await writer.WriteLineAsync(line); } finally { writing.Release(); } }

    /// 명령을 보내고 DONE 이나 ERR 이 올 때까지 기다린다
    public async Task<string> ExecuteAsync(string command, int timeoutMs)
    {
        int id = Interlocked.Increment(ref number);
        var answer = new TaskCompletionSource<string>(TaskCreationOptions.RunContinuationsAsynchronously);
        waiting[id] = answer;
        try
        {
            await SendAsync($"{id} {command}");
            return await answer.Task.WaitAsync(TimeSpan.FromMilliseconds(timeoutMs));
        }
        catch (TimeoutException) { return "시간 초과: 로봇 상태를 모름"; }
        finally { waiting.TryRemove(id, out _); }
    }
    async Task ReceiveAsync()
    {
        try
        {
            using var reader = new StreamReader(tcp.GetStream(), leaveOpen: true);
            while (await reader.ReadLineAsync(life.Token) is { } line)
            {
                var part = line.Split(' ', 3);                                  // "번호 ACK|DONE|ERR 내용"
                if (part[1] == "ACK") continue;
                if (waiting.TryGetValue(int.Parse(part[0]), out var answer)) answer.TrySetResult(part[1] == "DONE" ? $"완료 {part[2]}" : $"거절: {part[2]}");
            }
        }
        catch (Exception e) when (e is IOException or OperationCanceledException) { }
        finally
        {
            foreach (var answer in waiting.Values) answer.TrySetException(new IOException("로봇과 연결이 끊김"));
        }
    }
    async Task HeartbeatAsync()
    {
        using var both = CancellationTokenSource.CreateLinkedTokenSource(life.Token, heart.Token);
        try
        {
            while (true) { await SendAsync("0 PING"); await Task.Delay(50, both.Token); }
        }
        catch (Exception e) when (e is IOException or OperationCanceledException or ObjectDisposedException) { }
    }
    public void FreezeHeartbeat() => heart.Cancel();
    public async ValueTask DisposeAsync() { life.Cancel(); tcp.Dispose(); await loops; }
}

/// 가짜 로봇 컨트롤러. 5ms 마다 움직인다. 고치지 않는다
sealed class FakeRobot : IDisposable
{
    readonly TcpListener listener = new(IPAddress.Loopback, 0); readonly CancellationTokenSource life = new();
    public bool Watchdog = true; public volatile string State = "READY"; long lastPing;
    double x = 150, y, z = 200; public double X => Volatile.Read(ref x);
    public int Port => ((IPEndPoint)listener.LocalEndpoint).Port;
    public FakeRobot() { listener.Start(); _ = AcceptAsync(); }
    async Task AcceptAsync() { try { while (true) _ = ServeAsync(await listener.AcceptTcpClientAsync(life.Token)); } catch (Exception e) when (e is OperationCanceledException or SocketException or ObjectDisposedException) { } }

    async Task ServeAsync(TcpClient tcp)
    {
        lastPing = Environment.TickCount64;
        try
        {
            using (tcp)
            {
                using var reader = new StreamReader(tcp.GetStream()); await using var writer = new StreamWriter(tcp.GetStream()) { AutoFlush = true, NewLine = "\n" };
                var gate = new SemaphoreSlim(1);
                async Task Say(string s) { await gate.WaitAsync(); try { await writer.WriteLineAsync(s); } catch (IOException) { } catch (ObjectDisposedException) { } finally { gate.Release(); } }
                while (await reader.ReadLineAsync(life.Token) is { } line)
                {
                    Volatile.Write(ref lastPing, Environment.TickCount64);
                    var p = line.Split(' '); if (p[1] == "PING") continue;
                    await Say($"{p[0]} ACK"); _ = Task.Run(async () => await Say($"{p[0]} {await RunAsync(p[1..])}"));
                }
            }
        }
        catch (Exception e) when (e is IOException or OperationCanceledException or ObjectDisposedException) { }
    }
    async Task<string> RunAsync(string[] p)
    {
        if (p[0] == "WHERE") return $"DONE ({x:F0}, {y:F0}, {z:F0}) {State}";
        if (p[0] == "RESET") { State = "READY"; return "DONE 해제"; }
        if (State != "READY") return $"ERR 상태 {State}, RESET 필요";
        if (p[0] == "GRIP") { await Task.Delay(30); return p[1] == "1" ? "DONE 닫힘" : "DONE 열림"; }
        double[] t = p[0] == "HOME" ? [150, 0, 200, 400] : p[1..].Select(double.Parse).ToArray();
        if (Math.Sqrt(t[0] * t[0] + t[1] * t[1]) > 280) return "ERR 작업 영역 밖";
        State = "MOVING"; double sx = x, sy = y, sz = z, length = Math.Sqrt((t[0] - x) * (t[0] - x) + (t[1] - y) * (t[1] - y) + (t[2] - z) * (t[2] - z)); long start = Environment.TickCount64;
        while (true)
        {
            if (Watchdog && Environment.TickCount64 - Volatile.Read(ref lastPing) > 150) { State = "SAFE_STOP"; return "ERR 하트비트 끊김"; }
            double done = length < 0.01 ? 1 : Math.Min(1, (Environment.TickCount64 - start) / 1000.0 * t[3] / length);
            Volatile.Write(ref x, sx + (t[0] - sx) * done); y = sy + (t[1] - sy) * done; z = sz + (t[2] - sz) * done;
            if (done >= 1) { State = "READY"; return $"({x:F0}, {y:F0}, {z:F0})" is var where ? $"DONE {where}" : ""; }
            await Task.Delay(5);
        }
    }
    public void Dispose() { life.Cancel(); listener.Dispose(); }
}
