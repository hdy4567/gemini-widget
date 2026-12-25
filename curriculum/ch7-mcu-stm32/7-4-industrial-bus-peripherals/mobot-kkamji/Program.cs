// [깜지] Ch 7-4 PC ↔ MCU 규약 — 05-mobot 라인: 같은 프레임을 양쪽에서, 그리고 CAN 의 충돌 처리
// 원본: 05-mobot/devices/line_pi/serial_link.py                     "V1 SYNC {sid}" 로 연결을 맞춘 뒤 명령을 보낸다
//       05-mobot/firmware/RobotWorkSimulation/RobotWorkSimulation.ino   UNO 쪽에서 명령을 받아 벨트를 움직인다
// MCU 쪽은 배열 크기가 고정된 C 스타일로 쓴다(새 메모리를 잡지 않음). 실제 보드에서는 확인하지 않았다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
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
// TODO ⑧ (졸업): CAN 과 RS-485 는 충돌을 어떻게 다르게 처리하나? 비상정지 메시지의 CAN ID 는 커야 하나 작아야 하나?
// TODO ⑨ (졸업): MCU 가 재부팅해 지난 순번을 잊으면 어떤 일이 생기나? (힌트: 원본의 SYNC)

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
            // TODO ①: 순번·명령·값으로 프레임을 만든다. 다시 보낼 때 순번을 올리면 '응답이 사라짐'에서 몇 mm 움직이나?
            byte[] frame = [];
            byte[]? reply = Exchange(frame);
            if (reply is null) continue;                            // 응답 없음 = 제한 시간이 지난 것
            // TODO ②: 응답 [순번 결과 값] 의 순번이 내 것과 같을 때만 받아들인다. 결과 0 은 "성공(값)", 아니면 "거절(코드)"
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
            // TODO ③: WaitStx: 2 가 오면 Length 로.  Length: 1~8 이면 길이를 적고 count 를 0 으로 하고 Data 로, 아니면 WaitStx 로
            // TODO ④: Data: data 에 넣고 length 만큼 모이면 CrcLow 로.  CrcLow·CrcHigh: received 에 하위·상위를 모은다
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
        // TODO ⑤: 직전과 같은 순번이면 실행하지 않고 lastReply 를 그대로 돌려준다
        byte result = 0, answer = 0;
        switch (command)
        {
            case Cmd.SetSpeed:
                // TODO ⑥: 100 을 넘으면 result = 2, 아니면 speed 를 바꾸고 answer 에 담는다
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
            // TODO ⑦: 선로 값 = 남은 장치들이 내는 비트의 AND. 1 을 냈는데 선로가 0 이면 그 장치는 물러난다(lostAt 에 몇 번째 비트인지, 1부터)
        }
        return alive[0];
    }
}
