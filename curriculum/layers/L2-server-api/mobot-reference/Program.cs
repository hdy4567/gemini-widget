// [정답] 상부 ② 서버 API — 05-mobot 서버: 관제 화면이 부르는 쪽의 반대편
// 원본: 05-mobot/server/mobot/app.py, server/mobot/factory_v1/api.py   Flask 방식의 HTTP API. 서버는 팀원 담당이었다.
//       05-mobot/WPF/RobotFactory.Admin/Services/FactoryApiClient.cs  이 API 를 부르는 클라이언트
// ASP.NET Core 로 작은 서버를 띄우고, 같은 프로그램이 HttpClient 로 불러 본다. 로그인·HTTPS 는 넣지 않았다.
// 실행: dotnet run -c Release      (브라우저로 보려면: dotnet run -c Release -- serve)
using System.Collections.Concurrent;
using System.Diagnostics;
using System.Net;
using System.Net.Http.Json;

Console.OutputEncoding = System.Text.Encoding.UTF8;
var builder = WebApplication.CreateSlimBuilder();
builder.Logging.ClearProviders();
builder.WebHost.ConfigureKestrel(k => k.Listen(IPAddress.Loopback, args.Contains("serve") ? 5080 : 0));      // 0 = 빈 포트. 이 PC 안에서만 접속된다
builder.Services.AddSingleton<LineState>();
var app = builder.Build();
Endpoints.Map(app);
if (args.Contains("serve")) { Console.WriteLine("http://localhost:5080/api/devices  (끝내기: Ctrl+C)"); await app.RunAsync(); return; }

await app.StartAsync();
using var http = new HttpClient(new SocketsHttpHandler { MaxConnectionsPerServer = 100 }) { BaseAddress = new Uri(app.Urls.First()), Timeout = TimeSpan.FromSeconds(20) };

// ── 1. 조회와 오류 ───────────────────────────────────────────────────
Console.WriteLine("1. 상태 코드로 결과 알리기");
foreach (string path in new[] { "/api/devices", "/api/devices/cam1", "/api/devices/none" })
{ using var r = await http.GetAsync(path); Console.WriteLine($"   GET {path,-18} → {(int)r.StatusCode} {await r.Content.ReadAsStringAsync()}"); }

// ── 2. 명령: 같은 요청이 두 번 와도 한 번만 ──────────────────────────
Console.WriteLine("\n2. 벨트 10mm 이동 명령");
await Send("처음", new("a1", 10)); await Send("응답을 못 받아 같은 번호로 다시", new("a1", 10));
await Send("같은 번호인데 내용이 다름", new("a1", 50)); await Send("범위 밖", new("a2", 5000));
Console.WriteLine($"   실제 이동 {app.Services.GetRequiredService<LineState>().Position}mm");
async Task Send(string name, MoveCommand command)
{ using var r = await http.PostAsJsonAsync("/api/moves", command); Console.WriteLine($"   {name} → {(int)r.StatusCode} {await r.Content.ReadAsStringAsync()}"); }

// ── 3. 요청이 몰릴 때 ────────────────────────────────────────────────
Console.WriteLine($"\n3. 50ms 걸리는 장비 조회 100개가 한꺼번에 오면 (CPU {Environment.ProcessorCount}개)");
foreach (string path in new[] { "/api/slow/block", "/api/slow/async" })
{
    using (await http.GetAsync("/api/devices")) { }
    var clock = Stopwatch.StartNew(); var each = new ConcurrentBag<long>();
    await Task.WhenAll(Enumerable.Range(0, 100).Select(async _ => { using var r = await http.GetAsync(path); each.Add(clock.ElapsedMilliseconds); }));
    Console.WriteLine($"   {path} → 모두 끝날 때까지 {clock.ElapsedMilliseconds}ms, 가운데 요청 {each.Order().ElementAt(50)}ms");
}
await app.StopAsync();
Console.WriteLine("\n→ 서버도 결국 소켓을 받아(5-2) 요청을 잘라 읽고, 기다리는 동안 스레드를 놓아 준다(5-4).");
Console.WriteLine("→ 조회는 몇 번을 불러도 같다. 명령은 번호가 있어야 다시 보낼 수 있다.");

record MoveCommand(string Id, int Mm);

sealed class LineState
{
    public readonly Dictionary<string, string> Devices = new() { ["cam1"] = "ONLINE", ["agv1"] = "OFFLINE" };
    readonly Dictionary<string, (MoveCommand Command, int After)> done = []; readonly Lock gate = new();
    public int Position { get; private set; }
    /// 처음이면 실행하고 결과를 기억한다. 같은 번호에 다른 내용이면 null
    public int? Move(MoveCommand command)
    {
        lock (gate)
        {
            if (done.TryGetValue(command.Id, out var before)) return before.Command == command ? before.After : null;
            Position += command.Mm;
            done[command.Id] = (command, Position);
            return Position;
        }
    }
}

static class Endpoints
{
    public static void Map(WebApplication app)
    {
        app.MapGet("/api/devices", (LineState s) => s.Devices);                    // LineState 는 DI 가 넣어 준다
        app.MapGet("/api/devices/{id}", (string id, LineState s) =>
            s.Devices.TryGetValue(id, out var status) ? Results.Ok(new { id, status }) : Results.NotFound(new { error = "없는 장비" }));
        app.MapPost("/api/moves", (MoveCommand command, LineState s) =>
        {
            if (command.Mm is < 1 or > 1000) return Results.BadRequest(new { error = "이동은 1~1000mm" });
            return s.Move(command) is { } position ? Results.Ok(new { position }) : Results.Conflict(new { error = "같은 번호의 다른 명령" });
        });
        app.MapGet("/api/slow/block", () => { Thread.Sleep(50); return "ok"; });
        app.MapGet("/api/slow/async", async (CancellationToken token) => { await Task.Delay(50, token); return "ok"; });
    }
}
