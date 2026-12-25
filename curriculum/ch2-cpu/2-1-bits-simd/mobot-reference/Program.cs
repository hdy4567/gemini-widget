// [정답] Ch 2-1 비트·SIMD — 05-mobot AGV: 센서 8개를 1바이트에, 픽셀 합계는 한 번에 여러 개
// 원본: 05-mobot/AGV/AgvRouteTest/AgvRouteTest.ino   앞쪽 센서를 비트로 모아 front=0x%02X 로 기록, route 를 << 12 로 묶어 담음
//       SIMD 는 원본에 없다(OpenCV 안에서 쓰인다). 센서 이름과 순서는 실습용이다.
// 실행: dotnet run -c Release
using System.Diagnostics;
using System.Numerics;

Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 상태 8개를 1바이트에 ──────────────────────────────────────────
Console.WriteLine("1. 비트 플래그");
var io = Input.None;
io = Bits.Set(io, Input.DoorClosed); io = Bits.Set(io, Input.PalletAtStop); io = Bits.Set(io, Input.LineCenter);
Console.WriteLine($"   켜기 3개 → 0x{(byte)io:X2} {Convert.ToString((byte)io, 2).PadLeft(8, '0')} ({io})");
io = Bits.Clear(io, Input.DoorClosed);
Console.WriteLine($"   문 열림  → 0x{(byte)io:X2} {Convert.ToString((byte)io, 2).PadLeft(8, '0')}, 켜진 개수 {BitOperations.PopCount((byte)io)}");
Console.WriteLine($"   이동 조건(문 닫힘 + 팔레트) 만족? {Bits.HasAll(io, Input.DoorClosed | Input.PalletAtStop)}");
var previous = Input.PalletAtStop | Input.EStop; var current = Input.PalletAtStop | Input.DoorClosed;
Console.WriteLine($"   이전 {previous} → 지금 {current}: 새로 켜짐 [{Bits.Rising(previous, current)}], 꺼짐 [{Bits.Rising(current, previous)}]");

// ── 2. 배열 합계: 하나씩 vs 여러 개씩 ────────────────────────────────
Console.WriteLine($"\n2. float 합계 (이 CPU 는 한 번에 {Vector<float>.Count}개, 하드웨어 가속 {Vector.IsHardwareAccelerated})");
var data = new float[1_000_003];                                    // 일부러 벡터 폭으로 나누어떨어지지 않게
for (int i = 0; i < data.Length; i++) data[i] = i % 256;            // 픽셀 밝기 0~255
double expected = data.Sum(x => (double)x);
Measure("for 문    ", Sum.Loop); Measure("Vector<T> ", Sum.Simd);
Console.WriteLine($"   정답      {expected:N0}");
Console.WriteLine("\n→ float 는 유효 숫자가 약 7자리다. 누적 합이 커질수록 더하는 작은 값이 반올림되어 오차가 쌓인다.\n→ 여러 칸에 나눠 더하면 칸마다 합이 작아 오차도 작다. 정확한 합이 필요하면 double 이나 정수로 더한다.");
Console.WriteLine("→ 길이가 벡터 폭의 배수가 아니면 남는 원소를 따로 더해야 한다. 빼먹으면 조용히 틀린다.");

void Measure(string name, Func<float[], float> sum)
{
    for (int i = 0; i < 40; i++) sum(data);                          // JIT 최적화가 끝나게 미리 돌린다
    Thread.Sleep(150); for (int i = 0; i < 40; i++) sum(data);
    var clock = Stopwatch.StartNew(); float result = 0;
    for (int i = 0; i < 100; i++) result = sum(data);
    Console.WriteLine($"   {name} {result,11:N0} (정답과 차이 {expected - result,7:N0})  {clock.Elapsed.TotalMilliseconds / 100,6:F3} ms/회");
}

[Flags] enum Input : byte { None = 0, DoorClosed = 1, PalletAtStop = 2, LineLeft = 4, LineCenter = 8, LineRight = 16, ForkUp = 32, Charging = 64, EStop = 128 }

static class Bits
{
    public static Input Set(Input value, Input bit) => value | bit;
    public static Input Clear(Input value, Input bit) => value & ~bit;
    public static bool HasAll(Input value, Input bits) => (value & bits) == bits;
    public static Input Rising(Input before, Input now) => ~before & now;
}

static class Sum
{
    public static float Loop(float[] data) { float s = 0; foreach (float x in data) s += x; return s; }
    public static float Simd(float[] data)
    {
        float sum = 0;
        var total = Vector<float>.Zero; int i = 0, width = Vector<float>.Count;
        for (; i <= data.Length - width; i += width) total += new Vector<float>(data, i);
        sum = Vector.Sum(total);
        for (; i < data.Length; i++) sum += data[i];
        return sum;
    }
}
