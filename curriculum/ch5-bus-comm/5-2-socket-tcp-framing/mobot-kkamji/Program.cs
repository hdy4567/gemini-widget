// [깜지] Ch 5-2 TCP 프레이밍 — 04-moblekurly CCTV: TCP 에는 메시지 경계가 없다
// 원본: 04-moblekurly/MobleKurlyDashboard/CctvReceiver.cpp   MJPEG 스트림을 읽어 버퍼에 쌓고 한 장씩 잘라 낸다
//       05-mobot 은 HTTP 라서 Content-Length 가 이 일을 대신한다. 여기서는 길이 접두를 직접 만든다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
using System.Buffers.Binary;
using System.Net;
using System.Net.Sockets;
using System.Text;

Console.OutputEncoding = Encoding.UTF8;
string[] messages = ["START", "PART 101", "PART 102", "상태:정상", "STOP"];

// ── 1. 경계 없이 보내기 ──────────────────────────────────────────────
Console.WriteLine("1. 메시지 5개를 연달아 보내고, ReadAsync 한 번 = 메시지 하나라고 믿으면");
await Link(async (client, server) =>
{
    foreach (var m in messages) await client.WriteAsync(Encoding.UTF8.GetBytes(m));
    client.Socket.Shutdown(SocketShutdown.Send);
    await Task.Delay(50);                                   // 모두 도착할 때까지 기다리면 붙어 있는 것이 잘 보인다
    var buffer = new byte[1024]; int reads = 0, n;
    while ((n = await server.ReadAsync(buffer)) > 0) Console.WriteLine($"   {++reads}번째 읽기 {n}바이트: \"{Encoding.UTF8.GetString(buffer, 0, n)}\"");
    Console.WriteLine($"   보낸 것 {messages.Length}개, 읽은 횟수 {reads}번 (횟수는 실행할 때마다 다를 수 있다)");
});

// ── 2. 길이 접두: [길이 4바이트][내용] ───────────────────────────────
Console.WriteLine("\n2. 4바이트 길이를 앞에 붙이면");
await Link(async (client, server) =>
{
    foreach (var m in messages) await Framing.WriteAsync(client, Encoding.UTF8.GetBytes(m));
    client.Socket.Shutdown(SocketShutdown.Send);
    await ReadAll(server);
});

// ── 3. 1바이트씩 쪼개져 와도 ─────────────────────────────────────────
Console.WriteLine("\n3. 같은 내용을 1바이트씩 끊어 보내면 (한글도 깨지면 안 된다)");
await Link(async (client, server) =>
{
    client.Socket.NoDelay = true;                           // Nagle 을 끈다: 작은 조각도 모으지 않고 바로 보낸다
    var sending = Task.Run(async () =>
    {
        using var whole = new MemoryStream();
        foreach (var m in messages[2..4]) await Framing.WriteAsync(whole, Encoding.UTF8.GetBytes(m));
        foreach (byte b in whole.ToArray()) { await client.WriteAsync(new[] { b }); await Task.Yield(); }
        client.Socket.Shutdown(SocketShutdown.Send);
    });
    await ReadAll(server); await sending;
});

// ── 4. 끊김과 이상한 길이 ────────────────────────────────────────────
Console.WriteLine("\n4. 비정상 입력");
await Bad("메시지 중간에 끊김", [0, 0, 0, 10, (byte)'P', (byte)'A']);
await Bad("길이가 20억", [0x77, 0x35, 0x94, 0x00]);
await Bad("길이 부분에서 끊김", [0, 0]);
Console.WriteLine("\n→ Read 는 '지금 있는 만큼'만 준다. 원하는 길이만큼 찰 때까지 반복해서 읽어야 한다.");
Console.WriteLine("→ 상대가 보낸 길이를 그대로 믿고 배열을 만들면 메모리가 터진다. 상한을 먼저 확인한다.");
// TODO ⑥ (졸업): Receive 가 요청한 길이보다 적게 돌려주면 어떻게 해야 하나? 0 을 돌려주면 무슨 뜻인가?
// TODO ⑦ (졸업): 1번에서 메시지마다 Delay 를 넣으면 경계가 맞아 보인다. 왜 해결책이 아닌가?

static async Task ReadAll(NetworkStream server)
{
    while (await Framing.ReadAsync(server) is { } body) Console.WriteLine($"   받음: \"{Encoding.UTF8.GetString(body)}\"");
    Console.WriteLine("   상대가 정상으로 닫음 (메시지 경계에서 0바이트)");
}

static Task Bad(string name, byte[] bytes) => Link(async (client, server) =>
{
    await client.WriteAsync(bytes); client.Socket.Shutdown(SocketShutdown.Send);
    try { var body = await Framing.ReadAsync(server); Console.WriteLine($"   {name} → {(body is null ? "정상 종료로 봄" : $"{body.Length}바이트를 메시지로 받음")}"); }
    catch (Exception e) when (e is EndOfStreamException or InvalidDataException) { Console.WriteLine($"   {name} → {e.GetType().Name}: {e.Message}"); }
});

/// 이 PC 안에서 서버와 클라이언트를 하나씩 연결한다
static async Task Link(Func<NetworkStream, NetworkStream, Task> body)
{
    using var listener = new TcpListener(IPAddress.Loopback, 0);    // 포트 0 = 빈 포트를 운영체제가 고른다
    listener.Start();
    using var client = new TcpClient();
    var accepting = listener.AcceptTcpClientAsync();
    await client.ConnectAsync((IPEndPoint)listener.LocalEndpoint);
    using var server = await accepting;
    await body(client.GetStream(), server.GetStream());
}

static class Framing
{
    const int MaxLength = 1_000_000;

    public static async Task WriteAsync(Stream stream, byte[] body)
    {
        // TODO ①: 4바이트 길이(빅 엔디언)와 내용을 한 배열에 담아 한 번에 쓴다  (키워드: BinaryPrimitives.WriteInt32BigEndian)
        await stream.WriteAsync(body);
    }

    /// 메시지 하나를 돌려준다. 상대가 메시지 경계에서 닫았으면 null
    public static async Task<byte[]?> ReadAsync(Stream stream)
    {
        var header = new byte[4];
        // TODO ②: Fill 로 헤더를 채운다. 0바이트에서 끝났으면 null, 1~3바이트에서 끝났으면 EndOfStreamException
        return await Task.FromResult<byte[]?>(null);
        // TODO ③: 길이를 읽어 0 미만이거나 MaxLength 를 넘으면 InvalidDataException. 배열을 만들기 '전에' 확인한다
        // TODO ④: 내용을 채우고, 모자라면 EndOfStreamException
    }

    /// 버퍼가 찰 때까지 읽는다. 읽은 바이트 수를 돌려준다 (직접 만든 ReadAtLeast)
    static async Task<int> Fill(Stream stream, Memory<byte> buffer)
    {
        int total = 0;
        // TODO ⑤: total 이 buffer 길이가 될 때까지 남은 부분에 이어서 읽는다. 0 을 받으면 멈춘다
        await Task.CompletedTask;
        return total;
    }
}
