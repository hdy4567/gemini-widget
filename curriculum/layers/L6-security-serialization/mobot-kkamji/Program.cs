// [깜지] 상부 ⑥ 암호화·직렬화 — 05-mobot 통신을 엿볼 수 없게, 그리고 작게
// 원본: 05-mobot/AGV/device_adapter.py   hmac.compare_digest(…, "Bearer " + controller_token) 으로 요청한 쪽을 확인한다
//       05-mobot/AGV/agv_client.py        주소가 https 면 HTTPSConnection 을 쓴다. 메시지는 JSON 이다.
// 인증서는 실행할 때마다 메모리에서 새로 만든다(파일로 남기지 않음). Protobuf 는 라이브러리 없이 규칙대로 직접 쓴다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
using System.Buffers;
using System.Diagnostics;
using System.Net;
using System.Net.Security;
using System.Net.Sockets;
using System.Security.Authentication;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text;
using System.Text.Json;

Console.OutputEncoding = Encoding.UTF8;

// ── 1. 같은 말을 평문과 TLS 로 ───────────────────────────────────────
Console.WriteLine("1. 중간에서 엿보면 (PIN 1234 를 보냄)");
using var good = Certificates.Create("line-pi.local", DateTimeOffset.Now.AddDays(-1), DateTimeOffset.Now.AddDays(30));
foreach (bool tls in new[] { false, true })
{
    var (reply, wire, protocol) = await Secure.TalkAsync("PIN 1234", tls ? good : null, tls ? good : null, "line-pi.local");
    Console.WriteLine($"   {(tls ? "TLS " : "평문")} → 서버가 받음 \"{reply}\", 선에서 \"1234\" 가 보이나? {Encoding.ASCII.GetString(wire).Contains("1234")}, 오간 양 {wire.Length}바이트 {protocol}");
}

// ── 2. 믿으면 안 되는 인증서 ─────────────────────────────────────────
Console.WriteLine("\n2. 인증서 확인");
using var expired = Certificates.Create("line-pi.local", DateTimeOffset.Now.AddDays(-30), DateTimeOffset.Now.AddDays(-1));
using var stranger = Certificates.Create("line-pi.local", DateTimeOffset.Now.AddDays(-1), DateTimeOffset.Now.AddDays(30));
foreach (var (name, server, trusted, host) in new[] { ("정상", good, good, "line-pi.local"), ("기간이 지남", expired, expired, "line-pi.local"), ("다른 사람이 만든 것", stranger, good, "line-pi.local"), ("이름이 다름", good, good, "agv.local") })
    Console.WriteLine($"   {name} → {(await Secure.TalkAsync("hi", server, trusted, host)).Reply}");
Console.WriteLine($"   남은 기간 {Certificates.DaysLeft(good)}일 → {(Certificates.DaysLeft(good) < 14 ? "지금 갱신" : "아직 괜찮음, 14일 전부터 알람")}");

// ── 3. JSON vs Protobuf ──────────────────────────────────────────────
Console.WriteLine("\n3. 같은 상태 메시지");
var status = new Status(150, "agv1", 87, -12);
byte[] json = JsonSerializer.SerializeToUtf8Bytes(status), proto = Proto.Encode(status);
Console.WriteLine($"   JSON     {json.Length,2}바이트 {Encoding.UTF8.GetString(json)}\n   Protobuf {proto.Length,2}바이트 {Convert.ToHexString(proto)}");
Console.WriteLine($"   150 의 varint = {Convert.ToHexString(Proto.Varint(150))} (공식 문서의 예: 9601), 되돌리면 {Proto.Decode(proto)}");
byte[] newer = [.. proto, 0x30, 0x01];                                // 새 버전이 6번 칸을 추가해서 보냈다
Console.WriteLine($"   모르는 칸이 붙어 와도 → {Proto.Decode(newer)}");
const int N = 200_000; int check = 0;
for (int i = 0; i < 20_000; i++) { check += JsonSerializer.SerializeToUtf8Bytes(status).Length + Proto.Encode(status).Length; }
var clock = Stopwatch.StartNew(); for (int i = 0; i < N; i++) check += JsonSerializer.Deserialize<Status>(JsonSerializer.SerializeToUtf8Bytes(status))!.Battery; long jsonMs = clock.ElapsedMilliseconds;
clock.Restart(); for (int i = 0; i < N; i++) check += Proto.Decode(Proto.Encode(status)).Battery; long protoMs = clock.ElapsedMilliseconds;
Console.WriteLine($"   {N:N0}번 왕복: JSON {jsonMs}ms, Protobuf {protoMs}ms{(check == 0 ? "" : "")}");
Console.WriteLine("\n→ TLS 는 엿보기와 바꿔치기를 막는다. '누가 요청했나'(로그인·토큰)와 '해도 되나'(권한)는 따로 확인한다.");
Console.WriteLine("→ 인증서 확인을 끄고 '일단 되게' 하면, 암호화는 됐지만 상대가 누구인지 모르는 연결이 된다.");
// TODO ⑥ (졸업): 인증서가 만료되면 현장에서 무슨 일이 생기나? 새벽 3시에 멈추지 않게 하려면?
// TODO ⑦ (졸업): 토큰을 비교할 때 == 대신 원본처럼 compare_digest 를 쓰는 이유는?

record Status(int Seq, string Id, int Battery, int Heading);

static class Certificates
{
    public static X509Certificate2 Create(string host, DateTimeOffset from, DateTimeOffset to)
    {
        using var key = ECDsa.Create(ECCurve.NamedCurves.nistP256); var request = new CertificateRequest($"CN={host}", key, HashAlgorithmName.SHA256);
        var names = new SubjectAlternativeNameBuilder(); names.AddDnsName(host); request.CertificateExtensions.Add(names.Build());
        using var made = request.CreateSelfSigned(from, to);
        return X509CertificateLoader.LoadPkcs12(made.Export(X509ContentType.Pkcs12), null);         // 윈도우의 TLS 는 이렇게 다시 읽은 키라야 쓴다
    }
    // TODO ①: 만료까지 남은 날 수
    public static int DaysLeft(X509Certificate2 c) => 999;
}

static class Secure
{
    /// 한마디 보내고 답을 받는다. certificate 가 null 이면 평문
    public static async Task<(string Reply, byte[] Wire, string Protocol)> TalkAsync(string text, X509Certificate2? certificate, X509Certificate2? trusted, string host)
    {
        using var listener = new TcpListener(IPAddress.Loopback, 0); listener.Start(); using var client = new TcpClient();
        var accepting = listener.AcceptTcpClientAsync(); await client.ConnectAsync((IPEndPoint)listener.LocalEndpoint); using var server = await accepting;
        var tap = new Tap(client.GetStream());
        Stream near = tap, far = server.GetStream(); string protocol = "";
        if (certificate is not null)
        {
            var farTls = new SslStream(far); var nearTls = new SslStream(near);
            // TODO ②: 양쪽이 '동시에' 인사하게 한다. 서버는 certificate 를 내놓고, 클라이언트는 trusted 만 뿌리로 믿고 host 이름까지 확인한다
            //  (키워드: AuthenticateAsServerAsync, AuthenticateAsClientAsync, CertificateChainPolicy, X509ChainTrustMode.CustomRootTrust)
            // TODO ③: 확인에 실패하면 AuthenticationException 이 난다. "거절" 을 돌려주고 아무 데이터도 보내지 않는다
            _ = (trusted, host, protocol); return ("아직 안 만듦", tap.Seen, "");
        }
        await near.WriteAsync(Encoding.UTF8.GetBytes(text)); await near.FlushAsync();
        var buffer = new byte[256]; int n = await far.ReadAsync(buffer);
        return (Encoding.UTF8.GetString(buffer, 0, n), tap.Seen, protocol);
    }
}

/// 지나가는 바이트를 모두 적어 두는 스트림. 선을 엿보는 사람 역할
sealed class Tap(Stream inner) : Stream
{
    readonly MemoryStream copy = new(); public byte[] Seen { get { lock (copy) return copy.ToArray(); } }
    void Keep(ReadOnlySpan<byte> b) { lock (copy) copy.Write(b); }
    public override async ValueTask<int> ReadAsync(Memory<byte> b, CancellationToken t = default) { int n = await inner.ReadAsync(b, t); Keep(b.Span[..n]); return n; }
    public override async ValueTask WriteAsync(ReadOnlyMemory<byte> b, CancellationToken t = default) { Keep(b.Span); await inner.WriteAsync(b, t); }
    public override int Read(byte[] b, int o, int c) { int n = inner.Read(b, o, c); Keep(b.AsSpan(o, n)); return n; }
    public override void Write(byte[] b, int o, int c) { Keep(b.AsSpan(o, c)); inner.Write(b, o, c); }
    public override void Flush() => inner.Flush(); public override Task FlushAsync(CancellationToken t) => inner.FlushAsync(t);
    public override bool CanRead => true; public override bool CanWrite => true; public override bool CanSeek => false;
    public override long Length => throw new NotSupportedException(); public override long Position { get => throw new NotSupportedException(); set => throw new NotSupportedException(); }
    public override long Seek(long o, SeekOrigin s) => throw new NotSupportedException(); public override void SetLength(long v) => throw new NotSupportedException();
}

/// message Status { int32 seq = 1; string id = 2; int32 battery = 3; sint32 heading = 4; }
static class Proto
{
    public static byte[] Varint(uint value)
    {
        // TODO ④: 아래 7비트씩 잘라 내보낸다. 뒤에 더 있으면 최상위 비트를 켠다
        return [(byte)(value & 0x7F)];
    }
    // TODO ⑤: 음수를 작은 양수로 바꾼다: 0→0, -1→1, 1→2, -2→3 …  (zigzag: (n << 1) ^ (n >> 31))
    public static uint ZigZag(int n) => (uint)n;
    public static byte[] Encode(Status s)
    {
        byte[] id = Encoding.UTF8.GetBytes(s.Id);
        // 꼬리표 = 칸 번호 × 8 + 종류 (0 = varint, 2 = 길이가 붙은 것)
        return [1 << 3, .. Varint((uint)s.Seq), 2 << 3 | 2, .. Varint((uint)id.Length), .. id, 3 << 3, .. Varint((uint)s.Battery), 4 << 3, .. Varint(ZigZag(s.Heading))];
    }
    public static Status Decode(ReadOnlySpan<byte> bytes)
    {
        int at = 0, seq = 0, battery = 0, heading = 0; string id = "";
        while (at < bytes.Length)
        {
            uint tag = Read(bytes, ref at); int kind = (int)(tag & 7); uint value = kind is 0 or 2 ? Read(bytes, ref at) : throw new InvalidDataException("이 실습에서 다루지 않는 종류");
            var body = ReadOnlySpan<byte>.Empty; if (kind == 2) { body = bytes.Slice(at, (int)value); at += (int)value; }
            switch (tag >> 3)
            {
                case 1: seq = (int)value; break;
                case 2: id = Encoding.UTF8.GetString(body); break;
                case 3: battery = (int)value; break;
                case 4: heading = (int)(value >> 1) ^ -(int)(value & 1); break;
                default: break;                                              // 모르는 칸은 건너뛴다. 그래서 옛 프로그램도 새 메시지를 읽는다
            }
        }
        return new(seq, id, battery, heading);
    }
    static uint Read(ReadOnlySpan<byte> bytes, ref int at)
    {
        uint value = 0;
        for (int shift = 0; shift < 35; shift += 7) { byte b = bytes[at++]; value |= (uint)(b & 0x7F) << shift; if ((b & 0x80) == 0) return value; }
        throw new InvalidDataException("varint 가 너무 길다");
    }
}
