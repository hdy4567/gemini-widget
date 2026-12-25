// [정답] 상부 ⑦-1 Docker — 05-mobot 라인 옆에 브로커·DB·수집 API 를 한 번에 띄우기
// 원본: 05-mobot/server/mobot/README.md   서버를 파이썬으로 직접 실행한다. 저장소에 Dockerfile 이나 compose 파일은 없다.
// 같은 폴더의 compose.yaml 과 Dockerfile 이 이 실습의 절반이다. 이 프로그램은 세 가지로 실행된다.
//   (인자 없음)  Docker 없이 수집 규칙만 확인      api  컨테이너 안에서 도는 수집 서버      device  가짜 장비. 값 20개를 보낸다
// 실행: dotnet run -c Release
//   Docker 가 있으면: docker compose up -d --build --wait → dotnet run -c Release -- device → http://localhost:8080/readings/count
//   지웠다 다시 띄우기: docker compose down → up → 개수가 그대로인가?   볼륨까지 지우기: docker compose down -v
using System.Globalization;
using MQTTnet;
using MQTTnet.Protocol;
using Npgsql;

Console.OutputEncoding = System.Text.Encoding.UTF8;
if (args.Contains("api")) { await Api.RunAsync(); return; }
if (args.Contains("device")) { await FakeLine.SendAsync(20); return; }

// ── 1. DB 가 늦게 뜰 때 ──────────────────────────────────────────────
Console.WriteLine("1. DB 가 세 번 실패한 뒤에 뜨는 경우 (기다리는 시간은 1/100 로 줄임)");
int tries = 0; var waits = new List<int>();
bool ready = await Retry.UntilReadyAsync(() => ++tries <= 3 ? throw new TimeoutException("DB 없음") : Task.CompletedTask, 6, ms => { waits.Add(ms); return Task.Delay(ms / 100); });
Console.WriteLine($"   {(ready ? $"{tries}번째에 연결" : "연결 못 함")}, 기다린 시간 {string.Join(" → ", waits)}ms");
tries = -100; waits.Clear();
Console.WriteLine($"   계속 안 뜨면 → {(await Retry.UntilReadyAsync(() => { tries++; throw new TimeoutException(); }, 6, ms => { waits.Add(ms); return Task.CompletedTask; }) ? "연결" : "포기하고 종료 (Docker 가 다시 띄운다)")}, {waits.Count}번 기다림");

// ── 2. 받은 값 저장 ──────────────────────────────────────────────────
Console.WriteLine("\n2. 받은 메시지 → 저장할 값");
foreach (var (topic, text) in new[] { ("factory/line1/temp", "1|36.5"), ("factory/line1/temp", "1|36.5"), ("factory/line1/temp", "2|뜨거움"), ("other/x", "3|1") })
    Console.WriteLine($"   {topic} \"{text}\" → {Reading.Parse(topic, text)?.ToString() ?? "버림"}");
Console.WriteLine("   같은 (장비, 번호)가 두 번 오면 DB 의 기본 키가 막는다: ON CONFLICT DO NOTHING");

// ── 3. compose.yaml 점검 ─────────────────────────────────────────────
Console.WriteLine("\n3. compose.yaml 점검 (글자만 확인한다. 실제로 뜨는지는 docker compose 로)");
string? file = new[] { "compose.yaml", Path.Combine(AppContext.BaseDirectory, "../../../compose.yaml") }.FirstOrDefault(File.Exists);
string yaml = file is null ? "" : string.Join("\n", File.ReadLines(file).Where(l => !l.TrimStart().StartsWith('#')));
foreach (var (what, mark) in new[] { ("브로커", "eclipse-mosquitto"), ("DB", "postgres:"), ("DB 데이터를 볼륨에", "db-data:/var/lib/postgresql"), ("DB 준비 확인", "pg_isready"), ("DB 가 준비된 뒤 API 시작", "service_healthy"), ("이 PC 에서만 접속", "127.0.0.1:"), ("꺼지면 다시 켜기", "restart:") })
    Console.WriteLine($"   {(yaml.Contains(mark) ? "O" : "X")} {what}");
Console.WriteLine("\n→ depends_on 만 쓰면 '컨테이너가 켜짐'만 기다린다. DB 가 준비됐는지는 healthcheck 가 알려 준다. 그래도 재시도는 필요하다(나중에 DB 만 재시작될 수 있다).");

static class Retry
{
    /// 준비될 때까지 시도한다. 끝내 안 되면 false
    public static async Task<bool> UntilReadyAsync(Func<Task> attempt, int maxTries, Func<int, Task> wait)
    {
        for (int i = 0; i < maxTries; i++)
        {
            try { await attempt(); return true; }
            catch (Exception) when (i < maxTries - 1) { await wait(Math.Min(2000, 200 << i)); }
            catch (Exception) { }
        }
        return false;
    }
}

/// 주제 = factory/{장비}/temp,  내용 = "번호|값"
sealed record Reading(string Device, long Number, double Value)
{
    public static Reading? Parse(string topic, string text)
    {
        if (topic.Split('/') is not ["factory", var device, "temp"] || text.Split('|') is not [var n, var v]) return null;
        return long.TryParse(n, out long number) && double.TryParse(v, NumberStyles.Float, CultureInfo.InvariantCulture, out double value) ? new(device, number, value) : null;
    }
}

static class Api
{
    public static async Task RunAsync()
    {
        string connection = Environment.GetEnvironmentVariable("DB_CONNECTION") ?? throw new InvalidOperationException("DB_CONNECTION 이 필요합니다");
        string broker = Environment.GetEnvironmentVariable("MQTT_HOST") ?? "mqtt";
        await using var db = NpgsqlDataSource.Create(connection);
        if (!await Retry.UntilReadyAsync(async () => { await using var c = db.CreateCommand("CREATE TABLE IF NOT EXISTS readings (device TEXT, number BIGINT, value DOUBLE PRECISION, PRIMARY KEY (device, number))"); await c.ExecuteNonQueryAsync(); }, 10, Task.Delay)) Environment.Exit(1);

        using var mqtt = new MqttClientFactory().CreateMqttClient();
        mqtt.ApplicationMessageReceivedAsync += async e =>
        {
            if (Reading.Parse(e.ApplicationMessage.Topic, e.ApplicationMessage.ConvertPayloadToString()) is not { } r) return;
            await using var c = db.CreateCommand("INSERT INTO readings VALUES ($1, $2, $3) ON CONFLICT DO NOTHING");
            c.Parameters.Add(new() { Value = r.Device }); c.Parameters.Add(new() { Value = r.Number }); c.Parameters.Add(new() { Value = r.Value });
            await c.ExecuteNonQueryAsync();
        };
        var options = new MqttClientOptionsBuilder().WithTcpServer(broker, 1883).WithClientId("collector").Build();
        if (!await Retry.UntilReadyAsync(async () => { await mqtt.ConnectAsync(options); await mqtt.SubscribeAsync("factory/+/temp", MqttQualityOfServiceLevel.AtLeastOnce); }, 10, Task.Delay)) Environment.Exit(1);
        mqtt.DisconnectedAsync += async _ => { if (!await Retry.UntilReadyAsync(async () => { await mqtt.ConnectAsync(options); await mqtt.SubscribeAsync("factory/+/temp", MqttQualityOfServiceLevel.AtLeastOnce); }, 10, Task.Delay)) Environment.Exit(1); };

        var app = WebApplication.CreateSlimBuilder().Build();
        app.MapGet("/readings/count", async () => { await using var c = db.CreateCommand("SELECT COUNT(*) FROM readings"); return Results.Ok(new { count = (long)(await c.ExecuteScalarAsync())! }); });
        await app.RunAsync("http://0.0.0.0:8080");                    // 컨테이너 안의 주소. 밖에서는 compose 가 127.0.0.1 로만 열어 준다
    }
}

static class FakeLine
{
    public static async Task SendAsync(int count)
    {
        using var mqtt = new MqttClientFactory().CreateMqttClient();
        await mqtt.ConnectAsync(new MqttClientOptionsBuilder().WithTcpServer("127.0.0.1", 1883).Build());
        for (int i = 1; i <= count; i++)
            await mqtt.PublishAsync(new MqttApplicationMessageBuilder().WithTopic("factory/line1/temp").WithPayload(string.Create(CultureInfo.InvariantCulture, $"{i}|{36 + i * 0.1:F1}")).WithQualityOfServiceLevel(MqttQualityOfServiceLevel.AtLeastOnce).Build());
        await mqtt.DisconnectAsync(); Console.WriteLine($"값 {count}개 보냄");
    }
}
