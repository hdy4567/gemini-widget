// [깜지] Ch 2-1 비트·SIMD — 05-mobot AGV: 센서 8개를 1바이트에, 픽셀 합계는 한 번에 여러 개
// 원본: 05-mobot/AGV/AgvRouteTest/AgvRouteTest.ino   앞쪽 센서를 비트로 모아 front=0x%02X 로 기록, route 를 << 12 로 묶어 담음
//       SIMD 는 원본에 없다(OpenCV 안에서 쓰인다). 센서 이름과 순서는 실습용이다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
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
// TODO ⑦ (졸업): Vector.IsHardwareAccelerated 가 false 인 PC 에서는 결과와 속도가 각각 어떻게 되나?
// TODO ⑧ (졸업): 비트 플래그를 여러 스레드가 동시에 Set 하면 어떤 일이 생기나? (힌트: 2-2)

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
    // TODO ①: bit 를 켠다 (다른 비트는 그대로)
    public static Input Set(Input value, Input bit) => value;
    // TODO ②: bit 를 끈다  (키워드: & ~)
    public static Input Clear(Input value, Input bit) => value;
    // TODO ③: bits 가 '모두' 켜져 있는지. != 0 으로 비교하면 왜 틀리나?
    public static bool HasAll(Input value, Input bits) => true;
    // TODO ④: 이전에는 0 이고 지금은 1 인 비트만 남긴다
    public static Input Rising(Input before, Input now) => Input.None;
}

static class Sum
{
    public static float Loop(float[] data) { float s = 0; foreach (float x in data) s += x; return s; }
    public static float Simd(float[] data)
    {
        float sum = 0;
        // TODO ⑤: Vector<float> 하나에 Vector<float>.Count 개씩 더한다  (키워드: new Vector<float>(배열, 위치))
        // TODO ⑥: 벡터 안의 값들을 하나로 합치고(Vector.Sum), 남은 원소를 for 문으로 더한다
        return sum;
    }
}
