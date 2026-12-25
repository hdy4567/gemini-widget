// [정답] Ch 5-2 TCP 프레이밍 — 04-moblekurly CCTV: TCP 에는 메시지 경계가 없다
// 원본: 04-moblekurly/MobleKurlyDashboard/CctvReceiver.cpp   MJPEG 스트림을 읽어 버퍼에 쌓고 한 장씩 잘라 낸다
//       05-mobot 은 HTTP 라서 Content-Length 가 이 일을 대신한다. 여기서는 길이 접두를 직접 만든다.
// 실행: dotnet run -c Release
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
        var frame = new byte[4 + body.Length];
        BinaryPrimitives.WriteInt32BigEndian(frame, body.Length);
        body.CopyTo(frame, 4);
        await stream.WriteAsync(frame);
    }

    /// 메시지 하나를 돌려준다. 상대가 메시지 경계에서 닫았으면 null
    public static async Task<byte[]?> ReadAsync(Stream stream)
    {
        var header = new byte[4];
        int got = await Fill(stream, header);
        if (got == 0) return null;
        if (got < 4) throw new EndOfStreamException($"길이 4바이트 중 {got}바이트에서 끊김");
        int length = BinaryPrimitives.ReadInt32BigEndian(header);
        if (length is < 0 or > MaxLength) throw new InvalidDataException($"길이 {length:N0} 은 허용 범위 밖");
        var body = new byte[length];
        got = await Fill(stream, body);
        return got == length ? body : throw new EndOfStreamException($"내용 {length}바이트 중 {got}바이트에서 끊김");
    }

    /// 버퍼가 찰 때까지 읽는다. 읽은 바이트 수를 돌려준다 (직접 만든 ReadAtLeast)
    static async Task<int> Fill(Stream stream, Memory<byte> buffer)
    {
        int total = 0;
        while (total < buffer.Length)
        {
            int n = await stream.ReadAsync(buffer[total..]);
            if (n == 0) break;
            total += n;
        }
        return total;
    }
}
