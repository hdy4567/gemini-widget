// [정답] Ch 5-3 비동기 취소 — 05-mobot 통신: 카메라가 '느릴' 때와 응답이 '사라졌을' 때
// 원본: 05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs
//       FramesAsync() → FetchCameraAsync() + Task.WhenAll,  RefreshSnapshotsAsync() 의 ticketId 재조회 (PR #44)
//       05-mobot/devices/line_pi/serial_link.py  "V1 SYNC" 를 보내고 응답을 기다림
// 원본은 카메라별로 '오류'는 나눴지만 WhenAll 로 함께 기다린다. 그래서 오류 없이 느린 카메라 한 대가 모두를 늦춘다.
// (전체 제한은 HttpClient 의 5초뿐이다) 2번은 그 개선안을 직접 만들어 보는 것이다. (면접에서 "지금 다시 만든다면?"의 답)
// 실행: dotnet run -c Release
using System.Diagnostics;
using System.Text;

Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1~2. 한 대만 느릴 때 ─────────────────────────────────────────────
(string Name, int DelayMs, bool Fail)[] cameras = [("CAM1", 30, false), ("CAM3", 20, true), ("CAM4", 1500, false)];
await Refresh("1. 원본 방식: 오류만 나누고 함께 기다림", null);
await Refresh("2. 개선안: 카메라별 제한 시간 300ms", TimeSpan.FromMilliseconds(300));

async Task Refresh(string title, TimeSpan? limit)
{
    using var session = new CancellationTokenSource();          // 로그아웃하면 취소되는 토큰
    var clock = Stopwatch.StartNew();
    string[] results = await Task.WhenAll(cameras.Select(c => FetchAsync(c.Name, c.DelayMs, c.Fail, limit, session.Token)));
    Console.WriteLine($"{title} → 화면 갱신까지 {clock.ElapsedMilliseconds}ms");
    foreach (var line in results) Console.WriteLine("   " + line);
}

static async Task<string> FetchAsync(string name, int delayMs, bool fail, TimeSpan? limit, CancellationToken session)
{
    using var cts = CancellationTokenSource.CreateLinkedTokenSource(session);   // 로그아웃 또는 제한 시간, 둘 중 먼저 온 쪽
    if (limit is { } time) cts.CancelAfter(time);
    try
    {
        await Task.Delay(delayMs, cts.Token);                    // 서버 응답을 기다리는 시간
        if (fail) throw new HttpRequestException("503 DEVICE_UNAVAILABLE");
        return $"{name} 영상 표시";
    }
    catch (OperationCanceledException) when (session.IsCancellationRequested) { throw; }   // 로그아웃은 위로 올린다
    catch (OperationCanceledException) { return $"{name} 응답 지연 · 다음 주기에 다시 요청"; }
    catch (HttpRequestException error) { return $"{name} 수신 오류 · {error.Message}"; }
}

// ── 3. 명령은 갔는데 응답이 사라졌다 ─────────────────────────────────
Console.WriteLine("\n3. 운전 시작 명령의 응답 유실");
foreach (bool keepId in new[] { false, true })
{
    var server = new FakeServer { LoseNextReply = true };
    var id = Guid.NewGuid();
    string result;
    try { result = await server.StartAsync(id); }
    catch (IOException)
    {
        // 실행됐는지 '모르는' 상태다. 실패로 보고 새 번호로 또 보내면 두 번 실행될 수 있다
        result = keepId ? await server.QueryAsync(id) ?? "미접수 → 번호를 지우고 다시 요청 안내"
                        : await server.StartAsync(Guid.NewGuid());
    }
    Console.WriteLine($"   {(keepId ? "같은 번호로 결과 조회" : "새 번호로 다시 전송  ")} → {result}, 장비가 실제로 움직인 횟수 {server.Executions}");
}
Console.WriteLine("   (같은 번호를 한 번만 처리하는 서버는 팀 구현, 응답 유실 뒤 결과를 조회하는 화면 쪽이 내 구현)");

// ── 4. 시리얼: 바이트는 메시지 단위로 오지 않는다 ─────────────────────
Console.WriteLine("\n4. 시리얼 수신: 조각나거나 붙어서 도착");
var framer = new LineFramer(maxLength: 32);
string[] chunks = ["V1 SY", "NC 7F\r\nV1 STA", "TE RUNNING\nV1 DO", "NE IR1_STOP\n", new string('#', 40), "##\nV1 OK\n"];
foreach (string chunk in chunks)
{
    var lines = framer.Push(Encoding.ASCII.GetBytes(chunk));
    string shown = chunk.Length > 20 ? chunk[..8] + $"…({chunk.Length}글자)" : chunk.Replace("\r", "\\r").Replace("\n", "\\n");
    Console.WriteLine($"   받음 \"{shown}\" → 완성된 줄 [{string.Join(" | ", lines)}]");
}
Console.WriteLine($"   너무 길어서 버린 줄: {framer.Dropped}개");

sealed class FakeServer
{
    readonly Dictionary<Guid, string> tickets = [];
    public bool LoseNextReply; public int Executions;
    public async Task<string> StartAsync(Guid id)
    {
        await Task.Delay(10);
        if (!tickets.ContainsKey(id)) { Executions++; tickets[id] = "COMPLETED"; }   // 같은 번호는 한 번만 실행
        if (LoseNextReply) { LoseNextReply = false; throw new IOException("응답을 받기 전에 연결이 끊김"); }
        return tickets[id];
    }
    public async Task<string?> QueryAsync(Guid id) { await Task.Delay(10); return tickets.GetValueOrDefault(id); }
}

sealed class LineFramer(int maxLength)
{
    readonly List<byte> buffer = []; bool discarding;
    public int Dropped { get; private set; }
    public List<string> Push(ReadOnlySpan<byte> data)
    {
        var lines = new List<string>();
        foreach (byte b in data)
        {
            if (b == '\n')
            {
                if (!discarding) lines.Add(Encoding.ASCII.GetString([.. buffer]).TrimEnd('\r'));
                buffer.Clear(); discarding = false;             // 줄 끝에서 다시 맞춘다
            }
            else if (discarding) { }
            else if (buffer.Count == maxLength) { discarding = true; Dropped++; buffer.Clear(); }   // 상한이 없으면 잡음에 메모리가 계속 는다
            else buffer.Add(b);
        }
        return lines;
    }
}
