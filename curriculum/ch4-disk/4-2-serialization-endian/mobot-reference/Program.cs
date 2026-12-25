// [정답] Ch 4-2 직렬화 & 엔디언 — 컨베이어 상태를 JSON / 텍스트 / 바이너리로 주고받기
// 원본: 05-mobot/WPF/RobotFactory.Admin/Services/FactoryApiClient.cs   Json = SnakeCaseLower, 응답 필수 필드 검사
//       04-moblekurly/MobleKurlyDashboard/ConveyorProtocol.h           ParseConveyorReply("ACK|id|CONVEYOR,RUNNING,RELEASED,12")
// 바이너리 형식은 실습용으로 정했다: [0xA5][버전 1][플래그 1][revision 4, 빅엔디언][검사합 1] = 8바이트
// 실행: dotnet run -c Release
using System.Buffers.Binary;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;

Console.OutputEncoding = System.Text.Encoding.UTF8;
var json = new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower };
var state = new ConveyorSnapshot(IsRunning: true, IsPressed: false, Revision: 258);

// ── 1. 같은 값, 다른 그릇 ────────────────────────────────────────────
byte[] asJson = JsonSerializer.SerializeToUtf8Bytes(state, json);
var asBinary = new byte[Packet.Size]; Packet.Write(asBinary, state);
Console.WriteLine($"1. JSON {asJson.Length}바이트: {Encoding.UTF8.GetString(asJson)}");
Console.WriteLine($"   바이너리 {asBinary.Length}바이트: {Convert.ToHexString(asBinary)}");
Console.WriteLine($"   이름 규칙을 빼먹고 읽으면: {JsonSerializer.Deserialize<ConveyorSnapshot>(asJson)}  ← 오류 없이 전부 기본값");

// ── 2. 엔디언 ────────────────────────────────────────────────────────
Console.WriteLine($"\n2. revision 258 = 00 00 01 02 (빅엔디언). 이 PC 는 리틀엔디언: {BitConverter.IsLittleEndian}");
Console.WriteLine($"   맞게 읽기 {BinaryPrimitives.ReadUInt32BigEndian(asBinary.AsSpan(3))},  거꾸로 읽기 {BinaryPrimitives.ReadUInt32LittleEndian(asBinary.AsSpan(3)):N0}");

// ── 3. 구조체 크기: 패딩 ─────────────────────────────────────────────
Console.WriteLine($"\n3. byte + uint + byte 구조체: 기본 {Unsafe.SizeOf<Padded>()}바이트, Pack=1 이면 {Unsafe.SizeOf<Packed>()}바이트");

// ── 4. 깨진 입력 ─────────────────────────────────────────────────────
Console.WriteLine("\n4. 깨진 패킷");
var flipped = asBinary.ToArray(); flipped[5] ^= 0x10;
var oldVersion = asBinary.ToArray(); oldVersion[1] = 9; oldVersion[^1] = Packet.Checksum(oldVersion);
foreach (var (name, bytes) in new (string, byte[])[] { ("정상", asBinary), ("5바이트만 도착", asBinary[..5]), ("1비트 뒤집힘", flipped), ("모르는 버전", oldVersion) })
    Console.WriteLine($"   {name} → {(Packet.TryRead(bytes, out var got, out string why) ? got : "거절: " + why)}");

Console.WriteLine("\n   텍스트 응답 (요청 번호 7)");
foreach (string line in new[] { "ACK|7|CONVEYOR,RUNNING,RELEASED,12", "ACK|8|CONVEYOR,RUNNING,RELEASED,12", "ACK|7|CONVEYOR,RUNNING,PRESSED,12", "ACK|7|CONVEYOR,STOPPED,PRESSED,4294967296", "ACK|7|CONVEYOR,STOPPED,PRESSED," })
    Console.WriteLine($"   {line,-42} → {(TextReply.TryParse(line, "7", out var got) ? got : "거절")}");

// ── 5. 속도 ──────────────────────────────────────────────────────────
const int N = 200_000; uint check = 0;
Span<byte> buffer = stackalloc byte[Packet.Size];          // 힙을 쓰지 않는 작은 버퍼. 반복문 안에서 만들면 스택이 넘칠 수 있다
for (int warm = 0; warm < 2; warm++)                     // 첫 바퀴는 준비 운동(JIT)
{
    var sw = Stopwatch.StartNew(); long a0 = GC.GetAllocatedBytesForCurrentThread();
    for (int i = 0; i < N; i++) check += JsonSerializer.Deserialize<ConveyorSnapshot>(JsonSerializer.SerializeToUtf8Bytes(state, json), json)!.Revision;
    double jsonMs = sw.Elapsed.TotalMilliseconds; long a1 = GC.GetAllocatedBytesForCurrentThread();
    sw.Restart();
    for (int i = 0; i < N; i++) { Packet.Write(buffer, state); Packet.TryRead(buffer, out var got, out _); check += got!.Revision; }
    double binaryMs = sw.Elapsed.TotalMilliseconds; long a2 = GC.GetAllocatedBytesForCurrentThread();
    if (warm == 1) Console.WriteLine($"\n5. 왕복 {N:N0}번: JSON {jsonMs:F0}ms · {(a1 - a0) / 1048576.0:F0}MB 할당,  바이너리 {binaryMs:F0}ms · {(a2 - a1) / 1048576.0:F0}MB 할당");
}
Console.WriteLine("\n→ 서버 API 는 사람이 읽고 필드를 늘리기 쉬운 JSON, 짧은 주기의 장비 통신은 작고 길이가 정해진 바이너리가 맞다.");
Console.WriteLine("→ 구조체를 통째로 복사해 보내면 패딩과 엔디언이 상대와 다를 수 있다. 필드마다 순서를 정해 쓰는 편이 안전하다.");

sealed record ConveyorSnapshot(bool IsRunning, bool IsPressed, uint Revision);

[StructLayout(LayoutKind.Sequential)] struct Padded { public byte Header; public uint Revision; public byte Checksum; }
[StructLayout(LayoutKind.Sequential, Pack = 1)] struct Packed { public byte Header; public uint Revision; public byte Checksum; }

static class Packet
{
    public const int Size = 8;
    public static void Write(Span<byte> target, ConveyorSnapshot s)
    {
        target[0] = 0xA5; target[1] = 1;
        target[2] = (byte)((s.IsRunning ? 1 : 0) | (s.IsPressed ? 2 : 0));    // 참/거짓 여러 개를 한 바이트의 비트로
        BinaryPrimitives.WriteUInt32BigEndian(target[3..], s.Revision);
        target[7] = Checksum(target);
    }
    public static byte Checksum(ReadOnlySpan<byte> p) { byte x = 0; foreach (byte b in p[..7]) x ^= b; return x; }

    public static bool TryRead(ReadOnlySpan<byte> p, out ConveyorSnapshot? s, out string why)
    {
        s = null;
        why = p.Length < Size ? "길이 부족" : p[0] != 0xA5 ? "시작 바이트 아님" : p[7] != Checksum(p) ? "검사합 불일치" : p[1] != 1 ? "모르는 버전" : "";
        if (why != "") return false;                                        // 값을 믿기 전에 모두 확인한다
        s = new((p[2] & 1) != 0, (p[2] & 2) != 0, BinaryPrimitives.ReadUInt32BigEndian(p[3..]));
        return true;
    }
}

static class TextReply
{
    // 원본 ParseConveyorReply 와 같은 규칙: 내 요청 번호인지, 말이 되는 조합인지, 숫자가 넘치지 않는지
    public static bool TryParse(string line, string requestId, out ConveyorSnapshot? s)
    {
        s = null;
        string prefix = $"ACK|{requestId}|CONVEYOR,";
        if (!line.StartsWith(prefix, StringComparison.Ordinal)) return false;
        string[] f = line[prefix.Length..].Split(',');
        if (f.Length != 3 || f[0] is not ("RUNNING" or "STOPPED") || f[1] is not ("PRESSED" or "RELEASED")) return false;
        if (f[0] == "RUNNING" && f[1] == "PRESSED") return false;           // 비상정지가 눌렸는데 운전 중일 수는 없다
        if (!uint.TryParse(f[2], System.Globalization.NumberStyles.None, null, out uint revision)) return false;
        s = new(f[0] == "RUNNING", f[1] == "PRESSED", revision);
        return true;
    }
}
