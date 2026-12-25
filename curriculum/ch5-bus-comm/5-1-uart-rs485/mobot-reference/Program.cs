// [정답] Ch 5-1 직렬 프레임 — 05-mobot AGV: 바이트 흐름에서 명령 하나를 정확히 잘라 내기
// 원본: 05-mobot/AGV/AgvRouteTest/AgvRouteTest.ino   sendMotor(): {motor, direction, speed, '\r', '\n'}
//       이 모터 패킷에는 길이도 검사값도 없다. 여기서는 STX·길이·CRC·ETX 를 붙인 규약으로 바꿔 본다.
// 실제 직렬 포트 대신 바이트 배열을 조각내어 넣는다.
// 실행: dotnet run -c Release
Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 프레임 만들기 ─────────────────────────────────────────────────
Console.WriteLine("1. 프레임 = STX(02) 길이 데이터 CRC16(하위 먼저) ETX(03)");
byte[] forward = Frame.Build([3, 1, 70]), stop = Frame.Build([3, 1, 0]), tricky = Frame.Build([2, 3, 2]);
Console.WriteLine($"   모터 3, 정방향, 속도 70 → {Hex(forward)}");
Console.WriteLine($"   CRC-16/MODBUS 검산: \"123456789\" → 0x{Frame.Crc("123456789"u8):X4} (알려진 값 0x4B37)");

// ── 2. 조각나고 붙어서 와도 ──────────────────────────────────────────
Console.WriteLine("\n2. 여러 가지로 도착하게 해 보기");
Feed("한 번에 3개가 붙어서", [.. forward, .. stop, .. tricky], int.MaxValue);
Feed("1바이트씩", [.. forward, .. stop, .. tricky], 1);
Feed("앞에 잡음 3바이트", [0xFF, 0x00, 0x7E, .. forward], 4);
Feed("데이터 안에 STX·ETX 값", tricky, 2);

// ── 3. 망가진 프레임 ─────────────────────────────────────────────────
Console.WriteLine("\n3. 망가진 프레임 뒤에 정상 프레임이 이어질 때 (정상은 반드시 살아야 한다)");
byte[] flipped = [.. forward]; flipped[4] ^= 0x10;
Feed("한 비트 뒤집힘", [.. flipped, .. stop], 5);
Feed("ETX 대신 다른 값", [.. forward[..^1], 0x55, .. stop], 5);
Feed("중간 2바이트 유실", [.. forward[..3], .. forward[5..], .. stop], 5);
Feed("길이가 터무니없이 큼", [0x02, 0xF0, .. stop], 5);

// ── 4. 오다가 멈춤 ───────────────────────────────────────────────────
Console.WriteLine("\n4. 프레임이 절반만 오고 멈춤");
var parser = new Parser(); parser.Push(forward[..4], 0);
Console.WriteLine($"   10ms 뒤 대기 중 {parser.Waiting}바이트 → {(parser.CheckTimeout(10) ? "버림" : "더 기다림")}");
Console.WriteLine($"   60ms 뒤 → {(parser.CheckTimeout(60) ? "버림" : "더 기다림")}, 대기 중 {parser.Waiting}바이트");
Console.WriteLine($"   그다음 온 정상 프레임 → {parser.Push(stop, 100).Count}개 받음");
Console.WriteLine("\n→ 틀린 프레임을 만나면 통째로 버리지 말고 한 바이트만 건너뛰고 다시 STX 를 찾는다. 그 안에 다음 정상 프레임이 들어 있을 수 있다.");

static string Hex(byte[] b) => BitConverter.ToString(b).Replace('-', ' ');
static void Feed(string name, byte[] stream, int chunk)
{
    var parser = new Parser(); var frames = new List<byte[]>();
    foreach (var piece in stream.Chunk(Math.Min(chunk, stream.Length))) frames.AddRange(parser.Push(piece, 0));
    Console.WriteLine($"   {name}: {frames.Count}개 [{string.Join(" | ", frames.Select(f => string.Join(",", f)))}] 버린 바이트 {parser.Dropped}");
}

static class Frame
{
    public const byte Stx = 0x02, Etx = 0x03; public const int MaxData = 32, Overhead = 5;      // STX 길이 CRC2 ETX
    public static ushort Crc(ReadOnlySpan<byte> data)
    {
        ushort crc = 0xFFFF;
        foreach (byte b in data) { crc ^= b; for (int i = 0; i < 8; i++) crc = (crc & 1) != 0 ? (ushort)((crc >> 1) ^ 0xA001) : (ushort)(crc >> 1); }
        return crc;
    }
    public static byte[] Build(byte[] data)
    {
        byte[] body = [(byte)data.Length, .. data]; ushort crc = Crc(body);
        return [Stx, .. body, (byte)crc, (byte)(crc >> 8), Etx];
    }
}

sealed class Parser
{
    const int TimeoutMs = 50;
    readonly List<byte> buffer = []; long lastByteAt;
    public int Dropped { get; private set; }
    public int Waiting => buffer.Count;

    /// 새로 온 바이트를 넣고, 완성된 프레임의 데이터만 돌려준다
    public List<byte[]> Push(ReadOnlySpan<byte> bytes, long now)
    {
        var frames = new List<byte[]>();
        buffer.AddRange(bytes); lastByteAt = now;
        while (buffer.Count > 0)
        {
            if (buffer[0] != Frame.Stx) { Skip(); continue; }
            if (buffer.Count < 2) break;
            int length = buffer[1];
            if (length > Frame.MaxData) { Skip(); continue; }
            int total = length + Frame.Overhead;
            if (buffer.Count < total) break;
            var all = buffer.GetRange(0, total).ToArray();
            ushort crc = (ushort)(all[total - 3] | all[total - 2] << 8);
            if (all[^1] != Frame.Etx || crc != Frame.Crc(all.AsSpan(1, 1 + length))) { Skip(); continue; }
            frames.Add(all[2..(2 + length)]);
            buffer.RemoveRange(0, total);
        }
        return frames;
    }
    /// 프레임 중간에 오래 조용하면 버린다
    public bool CheckTimeout(long now)
    {
        if (buffer.Count > 0 && now - lastByteAt >= TimeoutMs) { Dropped += buffer.Count; buffer.Clear(); return true; }
        return false;
    }
    void Skip() { buffer.RemoveAt(0); Dropped++; }
}
