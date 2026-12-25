// [깜지] 상부 ④-1 Modbus RTU/TCP — 05-mobot 라인: PLC 가 있었다면 컨베이어를 이렇게 읽고 쓴다
// 원본: 05-mobot/devices/line_pi/serial_link.py   "V1 SYNC" 로 시작하는 자체 텍스트 규약(115200bps). Modbus 는 쓰지 않았다.
// 라이브러리 없이 마스터와 가짜 슬레이브를 모두 만든다. 실제 PLC 로는 확인하지 않았다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
using System.Buffers.Binary;
using System.Net;
using System.Net.Sockets;

Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. RTU 프레임: CRC16 과 3.5문자 간격 ─────────────────────────────
Console.WriteLine("1. RTU: 1번 장비의 홀딩 레지스터 0번부터 10개 읽기");
byte[] request = Rtu.Frame(1, [0x03, 0x00, 0x00, 0x00, 0x0A]);
Console.WriteLine($"   보낼 프레임 {Hex(request)}   (알려진 정답 01 03 00 00 00 0A C5 CD)");
Console.WriteLine($"   CRC 검사: 그대로 {Rtu.IsValid(request)}, 한 비트 바뀜 {Rtu.IsValid([.. request[..3], (byte)(request[3] ^ 1), .. request[4..]])}");
Console.WriteLine($"   프레임 끝으로 보는 침묵 시간(3.5문자, 1문자 11비트): 9600bps {Rtu.SilenceMs(9600):F2}ms");

// ── 2. TCP: 읽기·쓰기·예외 응답 ──────────────────────────────────────
Console.WriteLine("\n2. TCP: 가짜 PLC 에 읽고 쓰기");
using var plc = new FakePlc();
using var master = new Master(plc.Port, timeoutMs: 100) { Trace = true };
await Try("상태 레지스터 0번부터 3개 읽기", async () => string.Join(", ", await master.ReadAsync(0, 3)));
await Try("5번에 1234 쓰기", async () => { await master.WriteAsync(5, 1234); return $"다시 읽음 {(await master.ReadAsync(5, 1))[0]}"; });
await Try("없는 주소 500번 읽기", async () => string.Join(", ", await master.ReadAsync(500, 1)));
master.Trace = false;

// ── 3. 32비트 값의 워드 순서 ─────────────────────────────────────────
Console.WriteLine("\n3. 실수 하나가 레지스터 2개에 나뉘어 있다 (PLC 안의 값 25.5, 하위 워드 먼저)");
var words = await master.ReadAsync(10, 2);
Console.WriteLine($"   상위 먼저로 읽으면 {Words.ToFloat(words[0], words[1]):G4}, 하위 먼저로 읽으면 {Words.ToFloat(words[1], words[0]):G4}");

// ── 4. 응답 없음과 늦은 응답 ─────────────────────────────────────────
Console.WriteLine("\n4. 통신 이상 (제한 100ms, 최대 3번)");
plc.Faults.Enqueue("무응답"); await Try("한 번 무응답", async () => $"{(await master.ReadAsync(0, 1))[0]} ({master.Attempts}번 만에)");
plc.Faults.Enqueue("지연"); await Try("첫 응답이 늦어 두 번째 응답 바로 앞에 옴", async () => $"{(await master.ReadAsync(1, 1))[0]} ({master.Attempts}번 만에, 번호가 다른 옛 응답 {master.Stale}개 버림)");
for (int i = 0; i < 3; i++) plc.Faults.Enqueue("무응답");
await Try("계속 무응답", async () => $"{(await master.ReadAsync(0, 1))[0]}");

// ── 5. PLC 스캔보다 짧은 신호 ────────────────────────────────────────
Console.WriteLine("\n5. 5ms 동안만 켜지는 센서를 10ms 스캔으로 볼 때 (시작 시각을 바꿔 가며 10번)");
int seen = Enumerable.Range(0, 10).Count(start => Enumerable.Range(0, 5).Any(scan => scan * 10 >= start && scan * 10 < start + 5));
Console.WriteLine($"   {seen}번만 봤다 → 신호를 10ms 넘게 늘리거나, 고속 카운터·인터럽트 입력을 쓴다");
Console.WriteLine("\n→ RTU 는 침묵 시간과 CRC 로, TCP 는 헤더의 길이로 프레임을 자른다.");
Console.WriteLine("→ 읽기는 다시 해도 안전하다. 쓰기는 '이동 1번'처럼 누적되는 명령이면 다시 보내기 전에 상태부터 읽는다.");
// TODO ⑨ (졸업): 비상정지에 A접점(평소 열림)을 쓰면 선이 끊겼을 때 어떻게 되나?
// TODO ⑩ (졸업): TCP 연결은 살아 있는데 PLC 프로그램만 멈췄다. 어떻게 알아내나? (키워드: 하트비트 레지스터)

static string Hex(ReadOnlySpan<byte> bytes) => BitConverter.ToString(bytes.ToArray()).Replace('-', ' ');
static async Task Try(string name, Func<Task<string>> work)
{
    try { Console.WriteLine($"   {name} → {await work()}"); }
    catch (Exception e) when (e is ModbusException or TimeoutException) { Console.WriteLine($"   {name} → {e.GetType().Name}: {e.Message}"); }
}

sealed class ModbusException(byte code) : Exception($"예외 코드 {code} ({code switch { 1 => "없는 기능", 2 => "없는 주소", 3 => "잘못된 값", _ => "기타" }})");

static class Rtu
{
    public static ushort Crc(ReadOnlySpan<byte> data)
    {
        ushort crc = 0xFFFF;
        // TODO ①: 바이트마다 crc 에 XOR 하고 8번 반복한다: 맨 아래 비트가 1 이면 오른쪽으로 민 뒤 0xA001 과 XOR, 아니면 밀기만
        return crc;
    }
    public static byte[] Frame(byte unit, byte[] pdu)
    {
        byte[] body = [unit, .. pdu]; ushort crc = Crc(body);
        // TODO ②: CRC 를 하위 바이트 먼저 붙인다. 나머지 필드는 상위 바이트가 먼저인데 CRC 만 반대다
        return body;
    }
    public static bool IsValid(byte[] frame) => frame.Length >= 4 && Crc(frame.AsSpan(..^2)) == BinaryPrimitives.ReadUInt16LittleEndian(frame.AsSpan(^2));
    // TODO ③: 3.5문자 × 11비트 ÷ 통신 속도, ms 로
    public static double SilenceMs(int baud) => 0;
}

static class Words
{
    // TODO ④: 상위 워드를 16비트 밀고 하위 워드와 합쳐 float 로 해석한다  (키워드: BitConverter.UInt32BitsToSingle)
    public static float ToFloat(ushort high, ushort low) => 0;
}

/// Modbus TCP 마스터. MBAP 헤더 = 거래 번호 2 + 규약 0 2 + 길이 2 + 장비 번호 1
sealed class Master : IDisposable
{
    readonly TcpClient client = new() { NoDelay = true }; readonly NetworkStream stream; readonly int timeoutMs; ushort transaction;
    readonly byte[] buffer = new byte[600]; int filled;
    public bool Trace; public int Attempts, Stale;
    public Master(int port, int timeoutMs) { this.timeoutMs = timeoutMs; client.Connect(IPAddress.Loopback, port); stream = client.GetStream(); }

    public async Task<ushort[]> ReadAsync(ushort address, ushort count)
    {
        var pdu = new byte[5]; pdu[0] = 0x03;
        BinaryPrimitives.WriteUInt16BigEndian(pdu.AsSpan(1), address); BinaryPrimitives.WriteUInt16BigEndian(pdu.AsSpan(3), count);
        var reply = await RequestAsync(pdu);                                     // [기능][바이트 수][값…]
        var values = new ushort[count];
        // TODO ⑤: reply 의 2번 바이트부터 레지스터를 빅 엔디언으로 읽어 values 에 담는다
        return values;
    }
    public Task WriteAsync(ushort address, ushort value)
    {
        var pdu = new byte[5]; pdu[0] = 0x06;
        BinaryPrimitives.WriteUInt16BigEndian(pdu.AsSpan(1), address); BinaryPrimitives.WriteUInt16BigEndian(pdu.AsSpan(3), value);
        return RequestAsync(pdu);                                                // 같은 값을 다시 쓰는 것이라 재시도해도 결과가 같다
    }

    async Task<byte[]> RequestAsync(byte[] pdu)
    {
        Stale = 0;
        for (Attempts = 1; Attempts <= 3; Attempts++)
        {
            ushort id = ++transaction;                                           // 다시 보낼 때도 새 번호를 쓴다
            var frame = new byte[7 + pdu.Length];
            // TODO ⑥: MBAP 헤더를 채운다: [0] 거래 번호, [4] 길이(= 장비 번호 1 + pdu), [6] 장비 번호 1. 그 뒤에 pdu 를 복사한다
            return new byte[2 + 250];   // 헤더를 채운 뒤 이 줄을 지운다
            await stream.WriteAsync(frame);
            if (Trace) Console.WriteLine($"   보냄 {BitConverter.ToString(frame).Replace('-', ' ')}");
            using var limit = new CancellationTokenSource(timeoutMs);
            try
            {
                while (true)
                {
                    var (replyId, reply) = await ReceiveAsync(limit.Token);
                    // TODO ⑦: 거래 번호가 id 와 다르면 Stale 을 올리고 다음 응답을 기다린다
                    if (Trace) Console.WriteLine($"   받음 {BitConverter.ToString(reply).Replace('-', ' ')}");
                    // TODO ⑧: 기능 코드의 최상위 비트(0x80)가 켜져 있으면 예외 응답이다. ModbusException(reply[1]) 을 던진다
                    return reply;
                }
            }
            catch (OperationCanceledException) { }                               // 시간 초과 → 다시. 예외 응답은 다시 하지 않는다
        }
        throw new TimeoutException("3번 모두 응답 없음 → 통신 알람");
    }

    async Task<(ushort Id, byte[] Pdu)> ReceiveAsync(CancellationToken token)
    {
        // 취소돼도 이미 받은 조각은 buffer 에 남겨 다음 호출이 이어서 읽는다
        while (true)
        {
            if (filled >= 7)
            {
                int total = 6 + BinaryPrimitives.ReadUInt16BigEndian(buffer.AsSpan(4));
                if (total > buffer.Length) throw new InvalidDataException("길이가 규약보다 큼");
                if (filled >= total)
                {
                    var result = (BinaryPrimitives.ReadUInt16BigEndian(buffer), buffer[7..total]);
                    buffer.AsSpan(total, filled - total).CopyTo(buffer); filled -= total;
                    return result;
                }
            }
            int n = await stream.ReadAsync(buffer.AsMemory(filled), token);
            if (n == 0) throw new EndOfStreamException("장비가 연결을 끊음");
            filled += n;
        }
    }
    public void Dispose() => client.Dispose();
}

/// 레지스터 100개짜리 가짜 PLC. 기능 03(읽기)과 06(하나 쓰기)만 안다
sealed class FakePlc : IDisposable
{
    readonly TcpListener listener = new(IPAddress.Loopback, 0); readonly ushort[] registers = new ushort[100];
    public readonly System.Collections.Concurrent.ConcurrentQueue<string> Faults = new();
    public int Port => ((IPEndPoint)listener.LocalEndpoint).Port;
    public FakePlc()
    {
        (registers[0], registers[1], registers[2]) = (1, 250, 3);
        uint bits = BitConverter.SingleToUInt32Bits(25.5f); registers[10] = (ushort)bits; registers[11] = (ushort)(bits >> 16);
        listener.Start(); _ = ServeAsync();
    }
    async Task ServeAsync()
    {
        try
        {
            using var client = await listener.AcceptTcpClientAsync(); var stream = client.GetStream(); var header = new byte[7];
            byte[]? held = null;
            while (true)
            {
                await stream.ReadExactlyAsync(header);
                var pdu = new byte[BinaryPrimitives.ReadUInt16BigEndian(header.AsSpan(4)) - 1]; await stream.ReadExactlyAsync(pdu);
                byte[] reply = Answer(pdu), frame = [.. header, .. reply];
                BinaryPrimitives.WriteUInt16BigEndian(frame.AsSpan(4), (ushort)(1 + reply.Length));
                if (Faults.TryDequeue(out var fault)) { held = fault == "지연" ? frame : null; continue; }
                if (held is not null) { await stream.WriteAsync(held); held = null; }
                await stream.WriteAsync(frame);
            }
        }
        catch (Exception e) when (e is IOException or SocketException or ObjectDisposedException) { }     // 끝날 때 연결이 닫힘
    }
    byte[] Answer(byte[] pdu)
    {
        int address = BinaryPrimitives.ReadUInt16BigEndian(pdu.AsSpan(1)), value = BinaryPrimitives.ReadUInt16BigEndian(pdu.AsSpan(3));
        switch (pdu[0])
        {
            case 0x03:
                if (address + value > registers.Length) return [0x83, 2];
                var reply = new byte[2 + value * 2]; reply[0] = 3; reply[1] = (byte)(value * 2);
                for (int i = 0; i < value; i++) BinaryPrimitives.WriteUInt16BigEndian(reply.AsSpan(2 + i * 2), registers[address + i]);
                return reply;
            case 0x06:
                if (address >= registers.Length) return [0x86, 2];
                registers[address] = (ushort)value; return pdu;                  // 쓰기는 요청을 그대로 돌려준다
            default: return [(byte)(pdu[0] | 0x80), 1];
        }
    }
    public void Dispose() => listener.Dispose();
}
