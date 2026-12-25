// [정답] Ch 7-4 PC ↔ MCU 규약 — 05-mobot 라인: 같은 프레임을 양쪽에서, 그리고 CAN 의 충돌 처리
// 원본: 05-mobot/devices/line_pi/serial_link.py                     "V1 SYNC {sid}" 로 연결을 맞춘 뒤 명령을 보낸다
//       05-mobot/firmware/RobotWorkSimulation/RobotWorkSimulation.ino   UNO 쪽에서 명령을 받아 벨트를 움직인다
// MCU 쪽은 배열 크기가 고정된 C 스타일로 쓴다(새 메모리를 잡지 않음). 실제 보드에서는 확인하지 않았다.
// 실행: dotnet run -c Release
Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 정상 대화와 거절 ──────────────────────────────────────────────
Console.WriteLine("1. 프레임 = STX 길이 [순번 명령 값] CRC2 ETX");
var mcu = new Mcu(); var pc = new Pc(mcu);
Console.WriteLine($"   속도 70 설정  → {pc.Command(Cmd.SetSpeed, 70)}");
Console.WriteLine($"   상태 읽기     → {pc.Command(Cmd.ReadSpeed, 0)}");
Console.WriteLine($"   속도 200 설정 → {pc.Command(Cmd.SetSpeed, 200)}");
Console.WriteLine($"   없는 명령 99  → {pc.Command((Cmd)99, 0)}");

// ── 2. 선로 문제 ─────────────────────────────────────────────────────
Console.WriteLine("\n2. '앞으로 10mm' 명령을 보내는데 선로가 나쁘면 (올바른 결과: 정확히 10mm)");
foreach (var (name, fault) in new[] { ("이상 없음", Fault.None), ("명령이 깨짐", Fault.CorruptRequest), ("응답이 사라짐", Fault.LostReply) })
{
    var board = new Mcu(); var link = new Pc(board) { NextFault = fault };
    string answer = link.Command(Cmd.Move10, 0);
    Console.WriteLine($"   {name} → {answer}, {link.Attempts}번 보냄, 실제 이동 {board.Position}mm");
}

// ── 3. CAN: 동시에 말해도 부서지지 않는다 ────────────────────────────
Console.WriteLine("\n3. CAN 에서 세 장치가 동시에 보내기 시작 (0 이 1 을 이긴다)");
int[] ids = [0x2A5, 0x080, 0x0A1];
Console.WriteLine($"   ID {string.Join(", ", ids.Select(i => $"0x{i:X3}"))} → 이긴 것 0x{Can.Arbitrate(ids, out var lostAt):X3}");
foreach (int id in ids.Where(lostAt.ContainsKey)) Console.WriteLine($"   0x{id:X3} 은 {lostAt[id]}번째 비트에서 물러나 다음 차례를 기다린다");
Console.WriteLine("\n→ 깨진 프레임에는 답하지 않는다. 누구에게 온 것인지도 믿을 수 없기 때문이다. 다시 보내는 것은 PC 의 책임이다.");
Console.WriteLine("→ 다시 보낼 때는 같은 순번을 쓴다. MCU 는 같은 순번이면 실행하지 않고 지난 답만 다시 준다.");

enum Cmd : byte { SetSpeed = 1, ReadSpeed = 2, Move10 = 3 }
enum Fault { None, CorruptRequest, LostReply }

static class Wire
{
    public static ushort Crc(ReadOnlySpan<byte> data)
    {
        ushort crc = 0xFFFF;
        foreach (byte b in data) { crc ^= b; for (int i = 0; i < 8; i++) crc = (crc & 1) != 0 ? (ushort)((crc >> 1) ^ 0xA001) : (ushort)(crc >> 1); }
        return crc;
    }
    public static byte[] Build(params byte[] data)
    { byte[] body = [(byte)data.Length, .. data]; ushort crc = Crc(body); return [2, .. body, (byte)crc, (byte)(crc >> 8), 3]; }
}

sealed class Pc(Mcu mcu)
{
    byte sequence; public Fault NextFault; public int Attempts;
    public string Command(Cmd command, byte value)
    {
        sequence++;
        for (Attempts = 1; Attempts <= 3; Attempts++)
        {
            byte[] frame = Wire.Build(sequence, (byte)command, value);
            byte[]? reply = Exchange(frame);
            if (reply is null) continue;                            // 응답 없음 = 제한 시간이 지난 것
            if (reply[0] != sequence) continue;
            return reply[1] == 0 ? $"성공({reply[2]})" : $"거절({reply[1] switch { 1 => "없는 명령", 2 => "범위 밖", _ => "?" }})";
        }
        Attempts--; return "응답 없음";
    }
    byte[]? Exchange(byte[] frame)
    {
        var fault = NextFault; NextFault = Fault.None;
        if (fault == Fault.CorruptRequest && frame.Length > 4) { frame = [.. frame]; frame[4] ^= 0x40; }
        byte[]? raw = null;
        foreach (byte b in frame) raw = mcu.OnByte(b) ?? raw;       // 인터럽트로 한 바이트씩 들어간다
        if (raw is null || fault == Fault.LostReply) return null;
        return Wire.Crc(raw.AsSpan(1, raw[1] + 1)) == (raw[^3] | raw[^2] << 8) ? raw[2..^3] : null;
    }
}

/// 보드 쪽. 한 바이트마다 불리고, 프레임이 완성되면 답을 돌려준다
sealed class Mcu
{
    enum State { WaitStx, Length, Data, CrcLow, CrcHigh, Etx }
    readonly byte[] data = new byte[8]; State state; int length, count; ushort received;
    byte speed, lastSequence; byte[]? lastReply;
    public int Position { get; private set; }

    public byte[]? OnByte(byte b)
    {
        switch (state)
        {
            case State.WaitStx: if (b == 2) state = State.Length; break;
            case State.Length: length = b; count = 0; state = b is >= 1 and <= 8 ? State.Data : State.WaitStx; break;
            case State.Data: data[count++] = b; if (count == length) state = State.CrcLow; break;
            case State.CrcLow: received = b; state = State.CrcHigh; break;
            case State.CrcHigh: received |= (ushort)(b << 8); state = State.Etx; break;
            case State.Etx:
                state = State.WaitStx;
                Span<byte> covered = stackalloc byte[1 + length]; covered[0] = (byte)length; data.AsSpan(0, length).CopyTo(covered[1..]);
                if (b != 3 || length != 3 || received != Wire.Crc(covered)) return null;       // 깨졌으면 조용히 버린다
                return Execute(data[0], (Cmd)data[1], data[2]);
        }
        return null;
    }
    byte[] Execute(byte sequence, Cmd command, byte value)
    {
        if (lastReply is not null && sequence == lastSequence) return lastReply;
        byte result = 0, answer = 0;
        switch (command)
        {
            case Cmd.SetSpeed:
                if (value > 100) result = 2; else answer = speed = value;
                break;
            case Cmd.ReadSpeed: answer = speed; break;
            case Cmd.Move10: Position += 10; answer = (byte)Position; break;
            default: result = 1; break;
        }
        lastSequence = sequence;
        return lastReply = Wire.Build(sequence, result, answer);
    }
}

static class Can
{
    /// 11비트 ID 를 높은 비트부터 동시에 내보낸다. 선로는 한 명이라도 0 을 내면 0 이 된다
    public static int Arbitrate(int[] ids, out Dictionary<int, int> lostAt)
    {
        lostAt = []; var alive = ids.ToList();
        for (int bit = 10; bit >= 0; bit--)
        {
            int bus = alive.Aggregate(1, (level, id) => level & (id >> bit & 1));
            foreach (int id in alive.Where(id => (id >> bit & 1) != bus).ToArray()) { alive.Remove(id); lostAt[id] = 11 - bit; }
        }
        return alive[0];
    }
}
