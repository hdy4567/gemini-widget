// [깜지] Ch 4-2 직렬화 & 엔디언 — 컨베이어 상태를 JSON / 텍스트 / 바이너리로 주고받기
// 원본: 05-mobot/WPF/RobotFactory.Admin/Services/FactoryApiClient.cs   Json = SnakeCaseLower, 응답 필수 필드 검사
//       04-moblekurly/MobleKurlyDashboard/ConveyorProtocol.h           ParseConveyorReply("ACK|id|CONVEYOR,RUNNING,RELEASED,12")
// 바이너리 형식은 실습용으로 정했다: [0xA5][버전 1][플래그 1][revision 4, 빅엔디언][검사합 1] = 8바이트
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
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
    for (int i = 0; i < N; i++) { Packet.Write(buffer, state); Packet.TryRead(buffer, out var got, out _); check += got?.Revision ?? 0; }
    double binaryMs = sw.Elapsed.TotalMilliseconds; long a2 = GC.GetAllocatedBytesForCurrentThread();
    if (warm == 1) Console.WriteLine($"\n5. 왕복 {N:N0}번: JSON {jsonMs:F0}ms · {(a1 - a0) / 1048576.0:F0}MB 할당,  바이너리 {binaryMs:F0}ms · {(a2 - a1) / 1048576.0:F0}MB 할당");
}
// TODO ⑪ (졸업): 장비 프로토콜이 빅엔디언일 때 C# 에서 어떻게 맞추나?
// TODO ⑫ (졸업): 1번에서 이름 규칙을 빼먹으면 오류 없이 기본값이 된다. 원본은 이 문제를 어디서 막나? (힌트: valid)

sealed record ConveyorSnapshot(bool IsRunning, bool IsPressed, uint Revision);

[StructLayout(LayoutKind.Sequential)] struct Padded { public byte Header; public uint Revision; public byte Checksum; }
[StructLayout(LayoutKind.Sequential, Pack = 1)] struct Packed { public byte Header; public uint Revision; public byte Checksum; }

static class Packet
{
    public const int Size = 8;
    public static void Write(Span<byte> target, ConveyorSnapshot s)
    {
        // TODO ①: [0]=0xA5, [1]=버전 1
        // TODO ②: [2] 에 IsRunning 을 비트 0, IsPressed 를 비트 1 로 넣는다
        // TODO ③: [3..7) 에 Revision 을 빅엔디언으로 쓴다  (키워드: BinaryPrimitives)
        // TODO ④: [7] 에 Checksum 을 넣는다. 왜 마지막에 넣어야 하나?
    }
    public static byte Checksum(ReadOnlySpan<byte> p) => 0;   // TODO ⑤: 앞 7바이트를 모두 XOR 한다

    public static bool TryRead(ReadOnlySpan<byte> p, out ConveyorSnapshot? s, out string why)
    {
        s = null; why = "TODO";
        // TODO ⑥: 길이 → 시작 바이트 → 검사합 → 버전 순서로 확인하고, 틀리면 why 에 이유를 적고 false
        //         길이를 가장 먼저 보지 않으면 "5바이트만 도착"에서 무슨 일이 생기나?
        // TODO ⑦: 모두 맞으면 비트와 빅엔디언 숫자를 되돌려 s 를 만들고 true
        return false;
    }
}

static class TextReply
{
    // 원본 ParseConveyorReply 와 같은 규칙: 내 요청 번호인지, 말이 되는 조합인지, 숫자가 넘치지 않는지
    public static bool TryParse(string line, string requestId, out ConveyorSnapshot? s)
    {
        s = null;
        // TODO ⑧: 내 요청 번호의 응답인지 확인한다 ("ACK|{번호}|CONVEYOR," 로 시작)
        // TODO ⑨: 세 칸으로 나눠 허용된 단어인지, 'RUNNING + PRESSED' 같은 말이 안 되는 조합은 아닌지 본다
        // TODO ⑩: revision 을 uint 로 바꾼다. 4294967296 은 왜 거절되어야 하나?
        return false;
    }
}
