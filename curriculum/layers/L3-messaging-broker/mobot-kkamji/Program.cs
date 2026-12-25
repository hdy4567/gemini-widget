// [깜지] 상부 ③ MQTT — 05-mobot 설비 상태: 묻지 않아도 바뀔 때마다 알려 주기
// 원본: 05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs   화면이 HTTP 로 주기마다 묻는다(폴링). MQTT 는 쓰지 않았다.
// 브로커(MQTTnet)를 프로그램 안에 띄운다. 이 PC 안에서만 접속되고, 암호·TLS 는 넣지 않았다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
using System.Collections.Concurrent;
using System.Net;
using System.Net.Sockets;
using MQTTnet;
using MQTTnet.Protocol;
using MQTTnet.Server;

Console.OutputEncoding = System.Text.Encoding.UTF8;
int port = FreePort();
var broker = await StartBroker(port);

// ── 1. 발행·구독, 보관 메시지, 유언 ──────────────────────────────────
Console.WriteLine("1. 실제 브로커");
await using (var agv = await Device.ConnectAsync(port, "agv1", will: ("factory/agv1/status", "OFFLINE")))
{
    await agv.PublishAsync("factory/agv1/status", "ONLINE", retain: true);
    await agv.PublishAsync("factory/agv1/battery", "87", retain: false);
    await using var late = await Device.ConnectAsync(port, "dashboard-1");         // 발행이 끝난 뒤에 켜진 화면
    await late.SubscribeAsync("factory/+/#"); await late.WaitAsync(1);
    Console.WriteLine($"   늦게 켜진 화면이 받은 것: {late.Text()}   (보관하지 않은 battery 는 못 받는다)");
    late.Clear(); agv.CutCable(); await late.WaitAsync(1);
    Console.WriteLine($"   AGV 가 갑자기 끊기면 브로커가 대신 알림: {late.Text()}");
}

// ── 2. 화면이 잠깐 꺼져 있던 동안 ────────────────────────────────────
Console.WriteLine("\n2. 화면이 꺼진 사이에 알람이 발생 (구독 QoS 1)");
foreach (bool keepSession in new[] { false, true })
{
    string id = "panel-" + keepSession;
    await using (var panel = await Device.ConnectAsync(port, id, keepSession)) await panel.SubscribeAsync("alarm/#");
    await using (var line = await Device.ConnectAsync(port, "line-" + keepSession)) await line.PublishAsync("alarm/estop", "비상정지", retain: false);
    await using var back = await Device.ConnectAsync(port, id, keepSession);
    if (!keepSession) await back.SubscribeAsync("alarm/#");
    await back.WaitAsync(1, 400);
    Console.WriteLine($"   세션 {(keepSession ? "유지  " : "새로  ")} → 다시 켠 뒤 받은 알람: {back.Text()}");
}

// ── 3. 브로커가 다시 켜지면 ──────────────────────────────────────────
Console.WriteLine("\n3. 브로커 재시작 (저장 기능을 켜지 않은 상태)");
await broker.StopAsync(); broker.Dispose(); broker = await StartBroker(port);
await using (var after = await Device.ConnectAsync(port, "dashboard-2"))
{ await after.SubscribeAsync("factory/#"); await after.WaitAsync(1, 300); Console.WriteLine($"   보관 메시지: {after.Text()} → 장비가 다시 연결될 때마다 상태를 새로 발행해야 한다"); }
await broker.StopAsync(); broker.Dispose();

// ── 4. QoS 0·1·2: 선이 나쁠 때 ───────────────────────────────────────
Console.WriteLine("\n4. 메시지나 확인이 30% 사라지는 선에서 100개 보내기 (흉내 낸 선, 결과 고정)");
foreach (int qos in new[] { 0, 1, 2 })
{ var (received, duplicates, sent) = Lossy.Run(qos, 100, 0.3); Console.WriteLine($"   QoS {qos} → 받은 종류 {received,3}/100, 중복 {duplicates,2}개, 선에 보낸 횟수 {sent}"); }
Console.WriteLine("\n→ QoS 0: 잃을 수 있다(온도). QoS 1: 중복될 수 있다(알람 + 번호로 거르기). QoS 2: 정확히 한 번이지만 오가는 말이 많다.");
Console.WriteLine("→ QoS 는 브로커까지의 약속이다. 장비가 '실행했다'는 응답은 따로 받아야 한다.");
// TODO ⑦ (졸업): 브로커가 재시작되면 메시지는 어떻게 되나? 보관·세션을 디스크에 저장하려면?
// TODO ⑧ (졸업): 비상정지를 MQTT 로 보내도 되나? 안 된다면 무엇으로 하나?

static int FreePort() { using var l = new TcpListener(IPAddress.Loopback, 0); l.Start(); return ((IPEndPoint)l.LocalEndpoint).Port; }
static async Task<MqttServer> StartBroker(int port)
{
    var options = new MqttServerOptionsBuilder().WithDefaultEndpoint().WithDefaultEndpointBoundIPAddress(IPAddress.Loopback)
        .WithDefaultEndpointBoundIPV6Address(IPAddress.None).WithDefaultEndpointPort(port).WithPersistentSessions().Build();
    var server = new MqttServerFactory().CreateMqttServer(options); await server.StartAsync(); return server;
}

sealed class Device : IAsyncDisposable
{
    readonly IMqttClient client = new MqttClientFactory().CreateMqttClient(); readonly ConcurrentQueue<string> received = new();
    public static async Task<Device> ConnectAsync(int port, string id, bool keepSession = false, (string Topic, string Text)? will = null)
    {
        var d = new Device();
        d.client.ApplicationMessageReceivedAsync += e => { d.received.Enqueue($"{e.ApplicationMessage.Topic}={e.ApplicationMessage.ConvertPayloadToString()}"); return Task.CompletedTask; };
        var options = new MqttClientOptionsBuilder().WithTcpServer("127.0.0.1", port).WithClientId(id).WithCleanSession(!keepSession);
        if (keepSession) options.WithSessionExpiryInterval(3600);        // MQTT 5 는 이 시간을 안 주면 끊기는 순간 세션을 지운다
        if (will is { } w)
        {
            // TODO ①: 유언을 등록한다: 정상 종료 없이 끊기면 브로커가 w 를 대신 발행한다. 보관(retain)도 켠다. 안 켜면 나중에 켜진 화면은 무엇을 보나?  (키워드: WithWillTopic, WithWillPayload, WithWillRetain)
            _ = w;
        }
        await d.client.ConnectAsync(options.Build()); return d;
    }
    public Task PublishAsync(string topic, string text, bool retain)
    {
        // TODO ②: 주제·내용·보관 여부를 넣고 QoS 1 로 발행한다  (키워드: MqttApplicationMessageBuilder, WithRetainFlag)
        return Task.CompletedTask;
    }
    public Task SubscribeAsync(string filter)
    {
        // TODO ③: filter 를 QoS 1 로 구독한다. "+" 는 한 단계, "#" 은 그 아래 전부다
        return Task.CompletedTask;
    }
    public async Task WaitAsync(int count, int timeoutMs = 1000) { for (int t = 0; t < timeoutMs && received.Count < count; t += 10) await Task.Delay(10); }
    public string Text() => received.IsEmpty ? "없음" : string.Join(", ", received);
    public void Clear() => received.Clear();
    public void CutCable() => client.Dispose();                       // DISCONNECT 를 보내지 않고 사라진다
    public async ValueTask DisposeAsync() { try { if (client.IsConnected) await client.DisconnectAsync(); } catch (ObjectDisposedException) { } client.Dispose(); }
}

/// 메시지와 확인이 가끔 사라지는 선에서 QoS 별 약속을 흉내 낸다
static class Lossy
{
    public static (int Received, int Duplicates, int Sent) Run(int qos, int count, double loss)
    {
        var random = new Random(5); int sent = 0; var delivered = new Dictionary<int, int>(); var pending = new HashSet<int>();
        bool Pass() { sent++; return random.NextDouble() >= loss; }
        void Deliver(int id) => delivered[id] = delivered.GetValueOrDefault(id) + 1;
        for (int id = 0; id < count; id++)
        {
            switch (qos)
            {
                case 0: if (Pass()) Deliver(id); break;
                case 1:
                    // TODO ④: 확인(PUBACK)이 돌아올 때까지 다시 보낸다. 도착할 때마다 Deliver 한다. 확인만 사라지면 무슨 일이 생기나?
                    break;
                case 2:
                    // TODO ⑤: 1단계: 받는 쪽은 처음 본 번호만 Deliver 하고 pending 에 적은 뒤 PUBREC 로 답한다. PUBREC 가 올 때까지 반복
                    // TODO ⑥: 2단계: 보내는 쪽이 PUBREL 을 보내면 받는 쪽은 pending 에서 지우고 PUBCOMP 로 답한다. PUBCOMP 가 올 때까지 반복
                    _ = pending;
                    break;
            }
        }
        return (delivered.Count, delivered.Values.Sum() - delivered.Count, sent);
    }
}
