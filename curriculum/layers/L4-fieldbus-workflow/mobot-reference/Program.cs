// [정답] 상부 ④ 상위 시스템 통신 — 장비가 공장 서버(호스트)와 SECS/GEM 으로 말하기
// 원본: 해당 코드 없음. 05-mobot 은 장비 어댑터가 서버에 HTTP 로 보고한다(devices/line_pi/adapter.py). 요청·응답 짝 맞추기와 끊김 처리는 같은 문제다.
// TASK 의 'SECS/GEM 추가 실습'을 만들었다. OPC UA 는 넣지 않았다. SEMI 규격의 일부만 다루고, 실제 호스트로는 확인하지 않았다.
// 실행: dotnet run -c Release
using System.Buffers.Binary;
using System.Collections.Concurrent;
using System.Net;
using System.Net.Sockets;
using System.Text;

Console.OutputEncoding = Encoding.UTF8;

// ── 1. SECS-II: 형식이 붙은 값 ───────────────────────────────────────
Console.WriteLine("1. SECS-II 항목 만들기");
var alarm = Item.L(Item.B(0x81), Item.U4(1001), Item.A("OVERHEAT"));
byte[] bytes = alarm.Encode();
Console.WriteLine($"   {alarm}\n   → {BitConverter.ToString(bytes).Replace('-', ' ')}");
Console.WriteLine($"   다시 읽기 → {Item.Decode(bytes)}");

// ── 2. 연결 → 대화 ───────────────────────────────────────────────────
Console.WriteLine("\n2. 호스트가 장비에 접속해 명령하기");
var log = new ConcurrentQueue<string>();
var equipment = new Equipment();
await using (var link = await Pair.ConnectAsync(equipment.Handle, (m, _) => { log.Enqueue($"호스트가 받음 S{m.Stream}F{m.Function} {m.Body}"); return m.Function % 2 == 1 ? Item.B(0) : null; }))
{
    var host = link.Host; equipment.Report = (s, f, body) => link.Equipment.RequestAsync(s, f, body, 1000);
    Console.WriteLine($"   Select       → {await host.ControlAsync(1, 500)}");
    Console.WriteLine($"   S1F13 통신 연결 → {await Ask(host, 1, 13, Item.L())}");
    Console.WriteLine($"   S2F41 START     → {await Ask(host, 2, 41, Item.L(Item.A("START"), Item.L()))}   (0 = 받아들임)");
    Console.WriteLine($"   S2F41 START 또  → {await Ask(host, 2, 41, Item.L(Item.A("START"), Item.L()))}   (2 = 지금은 할 수 없음)");
    await equipment.RaiseAlarmAsync(1001, "OVERHEAT"); await equipment.EventAsync(3001);
    foreach (string line in log) Console.WriteLine($"   {line}");
    // ── 3. 응답이 안 오거나 뒤섞이면 ─────────────────────────────────
    Console.WriteLine("\n3. 요청과 응답 짝 맞추기");
    var slow = Ask(host, 9, 1, Item.A("SLOW")); var fast = Ask(host, 9, 1, Item.A("FAST"));
    Console.WriteLine($"   느린 요청과 빠른 요청을 함께 보냄 → 느린 쪽 답 {await slow}, 빠른 쪽 답 {await fast}");
    Console.WriteLine($"   답이 없는 요청 → {await Ask(host, 9, 1, Item.A("NEVER"), 200)}");
}

// ── 4. 끊긴 동안의 생산 기록 ─────────────────────────────────────────
Console.WriteLine("\n4. 호스트가 꺼진 사이에 제품 3개를 생산");
equipment.Report = null; foreach (uint id in new uint[] { 1, 2, 3 }) await equipment.EventAsync(id);
Console.WriteLine($"   장비에 쌓인 보고 {equipment.Spool.Count}건"); log.Clear();
await using (var link = await Pair.ConnectAsync(equipment.Handle, (m, _) => { log.Enqueue($"{m.Body.Children[1]}"); return Item.B(0); }))
{ equipment.Report = (s, f, body) => link.Equipment.RequestAsync(s, f, body, 1000); await equipment.FlushAsync(); }
Console.WriteLine($"   다시 연결 → 호스트가 받은 순서 {string.Join(" ", log)}, 남은 보고 {equipment.Spool.Count}건");
Console.WriteLine("\n→ 홀수 펑션이 요청, 바로 다음 짝수가 응답이다. 짝은 System Bytes 로 맞춘다. 도착 순서로 맞추면 3번에서 뒤바뀐다.");

static async Task<string> Ask(Hsms h, byte s, byte f, Item body, int t3 = 1000)
{ try { return (await h.RequestAsync(s, f, body, t3)).ToString(); } catch (TimeoutException) { return "T3 시간 초과 → 통신 이상으로 처리"; } }

/// SECS-II 항목. 형식 바이트 = 형식 코드 6비트 + 길이 바이트 수 2비트
sealed record Item(byte Format, byte[] Data, Item[] Children)
{
    const byte List = 0x00, Binary = 0x20, Ascii = 0x40, Unsigned4 = 0xB0;
    public static Item L(params Item[] items) => new(List, [], items);
    public static Item B(params byte[] b) => new(Binary, b, []);
    public static Item A(string s) => new(Ascii, Encoding.ASCII.GetBytes(s), []);
    public static Item U4(uint v) { var b = new byte[4]; BinaryPrimitives.WriteUInt32BigEndian(b, v); return new(Unsigned4, b, []); }

    public byte[] Encode()
    {
        return Format == List
            ? [List | 1, (byte)Children.Length, .. Children.SelectMany(c => c.Encode())]
            : [(byte)(Format | 1), checked((byte)Data.Length), .. Data];
    }
    public static Item Decode(ReadOnlySpan<byte> bytes) { int at = 0; return bytes.Length == 0 ? L() : Read(bytes, ref at); }
    static Item Read(ReadOnlySpan<byte> bytes, ref int at)
    {
        byte format = (byte)(bytes[at] & 0xFC);
        int lengthBytes = bytes[at++] & 3, length = 0;
        for (int i = 0; i < lengthBytes; i++) length = length << 8 | bytes[at++];
        if (format == List) { var items = new Item[length]; for (int i = 0; i < length; i++) items[i] = Read(bytes, ref at); return L(items); }
        var data = bytes.Slice(at, length).ToArray(); at += length;
        return new(format, data, []);
    }
    public override string ToString() => Format switch
    {
        List => $"L[{string.Join(", ", (object[])Children)}]", Ascii => $"A\"{Encoding.ASCII.GetString(Data)}\"",
        Unsigned4 when Data.Length == 4 => $"U4 {BinaryPrimitives.ReadUInt32BigEndian(Data)}", _ => $"B {Convert.ToHexString(Data)}",
    };
}

sealed record Message(byte Stream, byte Function, bool WantsReply, byte SType, uint SystemBytes, Item Body);

/// HSMS: [길이 4][세션 2][W+스트림 1][펑션 1][PType 1][SType 1][System Bytes 4][내용]
sealed class Hsms
{
    readonly NetworkStream stream; readonly Func<Message, Hsms, Item?> onRequest; readonly SemaphoreSlim writing = new(1);
    readonly ConcurrentDictionary<uint, TaskCompletionSource<Message>> waiting = new(); uint next; public Task Loop { get; }
    public Hsms(NetworkStream stream, uint firstId, Func<Message, Hsms, Item?> onRequest) { this.stream = stream; next = firstId; this.onRequest = onRequest; Loop = ReceiveAsync(); }

    public async Task<Item> RequestAsync(byte s, byte f, Item body, int t3Ms) => (await ExchangeAsync(new(s, f, true, 0, Interlocked.Increment(ref next), body), t3Ms)).Body;
    public async Task<string> ControlAsync(byte sType, int t6Ms)
    { try { var r = await ExchangeAsync(new(0, 0, false, sType, Interlocked.Increment(ref next), Item.L()), t6Ms); return r.SType == sType + 1 ? "연결됨" : "거절"; } catch (TimeoutException) { return "시간 초과"; } }

    async Task<Message> ExchangeAsync(Message m, int timeoutMs)
    {
        var answer = new TaskCompletionSource<Message>(TaskCreationOptions.RunContinuationsAsynchronously); waiting[m.SystemBytes] = answer;
        try { await SendAsync(m); return await answer.Task.WaitAsync(TimeSpan.FromMilliseconds(timeoutMs)); }
        finally { waiting.TryRemove(m.SystemBytes, out _); }
    }
    async Task SendAsync(Message m)
    {
        byte[] body = m.SType == 0 ? m.Body.Encode() : []; var frame = new byte[14 + body.Length];
        if (m.SType != 0) frame[4] = frame[5] = 0xFF;                               // 제어 메시지의 세션 번호는 FFFF
        BinaryPrimitives.WriteInt32BigEndian(frame, 10 + body.Length);
        frame[6] = (byte)(m.Stream | (m.WantsReply ? 0x80 : 0)); frame[7] = m.Function; frame[9] = m.SType;
        BinaryPrimitives.WriteUInt32BigEndian(frame.AsSpan(10), m.SystemBytes);
        body.CopyTo(frame, 14);
        await writing.WaitAsync(); try { await stream.WriteAsync(frame); } finally { writing.Release(); }
    }
    async Task ReceiveAsync()
    {
        var length = new byte[4];
        try
        {
            while (true)
            {
                await stream.ReadExactlyAsync(length); int n = BinaryPrimitives.ReadInt32BigEndian(length);
                if (n is < 10 or > 1_000_000) return;                                  // 규약이 깨졌다. 연결을 버린다
                var b = new byte[n]; await stream.ReadExactlyAsync(b);
                var m = new Message((byte)(b[2] & 0x7F), b[3], (b[2] & 0x80) != 0, b[5], BinaryPrimitives.ReadUInt32BigEndian(b.AsSpan(6)), Item.Decode(b.AsSpan(10)));
                if (m.SType is 1 or 5) { await SendAsync(m with { SType = (byte)(m.SType + 1) }); continue; }       // Select, Linktest 에는 바로 답한다
                if (m.SType != 0 || m.Function % 2 == 0) { if (waiting.TryGetValue(m.SystemBytes, out var answer)) answer.TrySetResult(m); continue; }
                _ = Task.Run(async () =>
                {
                    var reply = onRequest(m, this);
                    if (reply is not null && m.WantsReply) await SendAsync(new(m.Stream, (byte)(m.Function + 1), false, 0, m.SystemBytes, reply));
                });
            }
        }
        catch (Exception e) when (e is IOException or ObjectDisposedException) { }
    }
}

/// 가짜 장비. GEM 의 일부: 통신 연결, 원격 명령, 알람·이벤트 보고, 끊긴 동안 쌓아 두기(스풀)
sealed class Equipment
{
    bool running; public Func<byte, byte, Item, Task<Item>>? Report; public readonly Queue<Item> Spool = new();
    public Item? Handle(Message m, Hsms link)
    {
        switch (m.Stream, m.Function)
        {
            case (1, 13): return Item.L(Item.B(0), Item.L(Item.A("MOBOT"), Item.A("1.0")));
            case (2, 41): bool ok = !running; running = true; return Item.L(Item.B((byte)(ok ? 0 : 2)), Item.L());
            case (9, 1): string kind = m.Body.ToString(); if (kind.Contains("NEVER")) return null; if (kind.Contains("SLOW")) Thread.Sleep(80); return m.Body;       // 실습용 메시지
            default: return null;
        }
    }
    public async Task RaiseAlarmAsync(uint id, string text) { if (Report is not null) try { await Report(5, 1, Item.L(Item.B(0x81), Item.U4(id), Item.A(text))); } catch (TimeoutException) { } }
    public async Task EventAsync(uint eventId)
    {
        Spool.Enqueue(Item.L(Item.U4(0), Item.U4(eventId), Item.L()));
        if (Report is not null) await FlushAsync();
    }
    public async Task FlushAsync()
    {
        while (Spool.TryPeek(out var report) && Report is not null)
        {
            try { await Report(6, 11, report); } catch (TimeoutException) { return; }
            Spool.Dequeue();
        }
    }
}

/// 이 PC 안에서 장비(기다리는 쪽)와 호스트(접속하는 쪽)를 연결한다
sealed class Pair : IAsyncDisposable
{
    TcpClient a = null!, b = null!; public Hsms Host = null!, Equipment = null!;
    public static async Task<Pair> ConnectAsync(Func<Message, Hsms, Item?> equipment, Func<Message, Hsms, Item?> host)
    {
        using var listener = new TcpListener(IPAddress.Loopback, 0); listener.Start();
        var p = new Pair { a = new TcpClient { NoDelay = true } }; var accepting = listener.AcceptTcpClientAsync();
        await p.a.ConnectAsync((IPEndPoint)listener.LocalEndpoint); p.b = await accepting; p.b.NoDelay = true;
        p.Host = new(p.a.GetStream(), 0, host); p.Equipment = new(p.b.GetStream(), 0x8000_0000, equipment); return p;
    }
    public async ValueTask DisposeAsync() { a.Dispose(); b.Dispose(); await Task.WhenAll(Host.Loop, Equipment.Loop); }
}
