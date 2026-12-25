// [깜지] Ch 5-3 비동기 취소 — 05-mobot 통신: 카메라가 '느릴' 때와 응답이 '사라졌을' 때
// 원본: 05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs
//       FramesAsync() → FetchCameraAsync() + Task.WhenAll,  RefreshSnapshotsAsync() 의 ticketId 재조회 (PR #44)
//       05-mobot/devices/line_pi/serial_link.py  "V1 SYNC" 를 보내고 응답을 기다림
// 원본은 카메라별로 '오류'는 나눴지만 WhenAll 로 함께 기다린다. 그래서 오류 없이 느린 카메라 한 대가 모두를 늦춘다.
// (전체 제한은 HttpClient 의 5초뿐이다) 2번은 그 개선안을 직접 만들어 보는 것이다. (면접에서 "지금 다시 만든다면?"의 답)
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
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
    // TODO ①: session 과 연결된 토큰을 만들고, limit 이 있으면 그 시간 뒤 취소되게 한다  (키워드: CreateLinkedTokenSource, CancelAfter)
    // TODO ②: try 안에서 delayMs 만큼 기다리고(토큰 전달), fail 이면 HttpRequestException("503 DEVICE_UNAVAILABLE") 을 던진다
    // TODO ③: catch 를 세 가지로 나눈다
    //         - 로그아웃(session) 때문에 취소됨 → 다시 던진다   (키워드: catch ... when)
    //         - 제한 시간 때문에 취소됨        → "응답 지연" 문구
    //         - HttpRequestException           → "수신 오류" 문구
    await Task.Yield();
    return $"{name} TODO";
}

// ── 3. 명령은 갔는데 응답이 사라졌다 ─────────────────────────────────
Console.WriteLine("\n3. 운전 시작 명령의 응답 유실");
foreach (bool keepId in new[] { false, true })
{
    var server = new FakeServer { LoseNextReply = true };
    var id = Guid.NewGuid();
    string result;
    // TODO ④: StartAsync(id) 를 부르고, IOException 이면 아래처럼 처리한다
    //         keepId 가 true  → 같은 번호로 QueryAsync. null(미접수)이면 "미접수 → 번호를 지우고 다시 요청 안내"
    //         keepId 가 false → 새 번호로 StartAsync (잘못된 방법. 몇 번 움직이는지 본다)
    result = "TODO"; await Task.Yield();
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

// TODO ⑦ (졸업): "카메라 한 대가 오류 없이 느리면 다른 화면은?" 1번과 2번의 시간으로 답한다
// TODO ⑧ (졸업): 응답이 없을 때 '실패'가 아니라 '모름'으로 다뤄야 하는 이유는?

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
    readonly List<byte> buffer = []; bool discarding = false;
    public int Dropped { get; private set; }
    public List<string> Push(ReadOnlySpan<byte> data)
    {
        var lines = new List<string>();
        // TODO ⑤: 한 바이트씩 본다. '\n' 이면 buffer 를 한 줄로 만들어 lines 에 넣고 비운다 (끝의 '\r' 은 뗀다)
        // TODO ⑥: 줄이 maxLength 를 넘으면 버리기 시작하고(discarding) Dropped 를 1 올린다. 다음 '\n' 에서 다시 맞춘다
        return lines;
    }
}
