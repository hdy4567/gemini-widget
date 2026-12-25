// [정답] Ch 4-3 구조체 배치 — 05-mobot AGV: 고정 길이 바이트를 구조체로 바로 읽기
// 원본: 05-mobot/AGV/AgvRouteTest/AgvRouteTest.ino   sendMotor(): packet[] = {motor, direction, speed, '\r', '\n'} 5바이트 고정
//       위치 기록 파일 형식은 실습용으로 만든 것이다.
// 실행: dotnet run -c Release
using System.Diagnostics;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;

Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 5바이트 패킷을 구조체로 ───────────────────────────────────────
Console.WriteLine("1. 모터 패킷");
byte[] packet = [0x03, 0x01, 0x46, 0x0D, 0x0A];
var motor = MemoryMarshal.Read<MotorPacket>(Pad(packet, Unsafe.SizeOf<MotorPacket>()));
Console.WriteLine($"   03 01 46 0D 0A → 모터 {motor.Motor}, 방향 {motor.Direction}, 속도 {motor.Speed}, 줄 끝 0x{motor.End:X4} (구조체 {Unsafe.SizeOf<MotorPacket>()}바이트)");

// ── 2. 같은 칸, 다른 크기 ────────────────────────────────────────────
Console.WriteLine("\n2. 위치 기록 한 건: 종류 1 + 시각 8 + 구역 2 + 위치 4 = 15바이트");
Console.WriteLine($"   기본 정렬        {Unsafe.SizeOf<LogDefault>()}바이트 (시각의 시작 {Marshal.OffsetOf<LogDefault>("Time")})");
Console.WriteLine($"   Pack = 1         {Unsafe.SizeOf<LogPacked>()}바이트 (시각의 시작 {Marshal.OffsetOf<LogPacked>("Time")})");
Console.WriteLine($"   큰 칸부터 배치   {Unsafe.SizeOf<LogOrdered>()}바이트 (정렬을 지키면서 빈칸만 줄임)");

// ── 3. 파일 전체를 복사 없이 읽기 ────────────────────────────────────
const int N = 200_000;
var bytes = new byte[N * 15];
for (int i = 0; i < N; i++)                                 // 다른 프로그램이 15바이트씩 써 둔 파일이라고 생각한다
{
    var at = bytes.AsSpan(i * 15); at[0] = (byte)(i % 3);
    BitConverter.TryWriteBytes(at[1..], (long)i * 100); BitConverter.TryWriteBytes(at[9..], (short)(i % 7)); BitConverter.TryWriteBytes(at[11..], i * 0.5f);
}
Console.WriteLine($"\n3. {N:N0}건에서 가장 큰 위치 찾기");
Measure("한 칸씩 객체로 변환", () => Reader.MaxByObjects(bytes));
Measure("구조체로 바로 보기  ", () => Reader.MaxByCast(bytes));

// ── 4. Pack 을 안 맞추면 ─────────────────────────────────────────────
Console.WriteLine("\n4. Pack = 1 로 쓴 바이트를 기본 정렬 구조체로 읽으면 (3번째 기록)");
var good = MemoryMarshal.Cast<byte, LogPacked>(bytes); var bad = MemoryMarshal.Cast<byte, LogDefault>(bytes);
Console.WriteLine($"   맞는 배치  → {good.Length:N0}건, 종류 {good[2].Kind}, 시각 {good[2].Time}, 위치 {good[2].Position}");
Console.WriteLine($"   틀린 배치  → {bad.Length:N0}건, 종류 {bad[2].Kind}, 시각 {bad[2].Time}   ← 예외 없이 틀린 값");
Console.WriteLine($"   길이가 15의 배수가 아닌 파일 → {(Reader.IsWhole(bytes.AsSpan(..^4)) ? "그냥 읽음" : "거절 (마지막 기록이 잘렸다)")}");
Console.WriteLine("\n→ 빈칸(패딩)은 CPU 가 8바이트 값을 8의 배수 주소에서 읽게 하려고 생긴다.");
Console.WriteLine("→ 바로 보기는 같은 엔디언일 때만 된다. 빅 엔디언 장비라면 칸마다 뒤집어야 한다(4-2).");

static byte[] Pad(byte[] source, int size) { var p = new byte[Math.Max(size, source.Length)]; source.CopyTo(p, 0); return p; }
static void Measure(string name, Func<float> work)
{
    for (int i = 0; i < 5; i++) work();
    long before = GC.GetAllocatedBytesForCurrentThread(); var clock = Stopwatch.StartNew(); float max = work();
    Console.WriteLine($"   {name} 최대 {max,9:N1} | {clock.Elapsed.TotalMilliseconds,5:F1} ms, 할당 {(GC.GetAllocatedBytesForCurrentThread() - before) / 1024.0,7:N0}KB");
}

#pragma warning disable CS0649   // 바이트에서 바로 읽어 오므로 C# 코드에는 대입이 없다
[StructLayout(LayoutKind.Sequential, Pack = 1)]
struct MotorPacket { public byte Motor, Direction, Speed; public ushort End; }

struct LogDefault { public byte Kind; public long Time; public short Zone; public float Position; }
[StructLayout(LayoutKind.Sequential, Pack = 1)]
struct LogPacked { public byte Kind; public long Time; public short Zone; public float Position; }
struct LogOrdered { public long Time; public float Position; public short Zone; public byte Kind; }

sealed record LogObject(byte Kind, long Time, short Zone, float Position);

static class Reader
{
    public static bool IsWhole(ReadOnlySpan<byte> bytes)
    {
        return bytes.Length % Unsafe.SizeOf<LogPacked>() == 0;
    }
    public static float MaxByObjects(byte[] bytes)
    {
        float max = 0;
        for (int at = 0; at + 15 <= bytes.Length; at += 15)
        {
            var log = new LogObject(bytes[at], BitConverter.ToInt64(bytes, at + 1), BitConverter.ToInt16(bytes, at + 9), BitConverter.ToSingle(bytes, at + 11));
            max = Math.Max(max, log.Position);
        }
        return max;
    }
    public static float MaxByCast(byte[] bytes)
    {
        float max = 0;
        foreach (ref readonly var log in MemoryMarshal.Cast<byte, LogPacked>(bytes)) max = Math.Max(max, log.Position);
        return max;
    }
}
