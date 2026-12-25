// [정답] Ch 9-2 궤적 생성 — 05-mobot 로봇·벨트: 부드럽게 출발하고 정확히 멈추기
// 원본: 05-mobot/firmware/RobotWorkSimulation/RobotWorkSimulation.ino   STEP_HALF_PERIOD_US 마다 펄스를 뒤집는다(일정 속도, 가감속 없음)
//       05-mobot/devices/mycobot_pi/simple_move.py                    send_coords(target, speed) 로 속도만 정하고 궤적은 로봇이 만든다
// 원본에 없는 가감속을 직접 만든다. 숫자는 실습용이다.
// 실행: dotnet run -c Release
Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 사다리꼴과 삼각형 ─────────────────────────────────────────────
Console.WriteLine("1. 사다리꼴 (최대 50mm/s, 가속 100mm/s²)");
foreach (double distance in new[] { 100.0, 10.0 })
{
    var p = Profile.Trapezoid(distance, 50, 100);
    Console.WriteLine($"   {distance,3}mm → 총 {p.Duration:F3}s, 도달 속도 {p.PeakVelocity:F1}mm/s, 끝 위치 {p.At(p.Duration).Position:F3}mm {(p.PeakVelocity < 50 - 1e-9 ? "(삼각형: 최대 속도에 못 미침)" : "")}");
}
Console.WriteLine("   검산 값: 100mm 는 2.5s, 10mm 는 31.6mm/s 와 0.632s");

// ── 2. S커브: 가속도를 갑자기 바꾸지 않기 ────────────────────────────
Console.WriteLine("\n2. 100mm 이동의 속도와 가속도 (저크 제한 500mm/s³)");
var trapezoid = Profile.Trapezoid(100, 50, 100); var smooth = Profile.SCurve(100, 50, 100, 500);
foreach (var (name, p) in new[] { ("사다리꼴", trapezoid), ("S커브  ", smooth) })
{
    Console.WriteLine($"   {name} {p.Duration:F2}s, 끝 위치 {p.At(p.Duration).Position:F3}mm, 1ms 사이 가속도 변화 최대 {MaxStep(p):F1}mm/s²");
    Console.WriteLine($"      속도   {Spark(p, s => s.Velocity, 0, 50)}\n      가속도 {Spark(p, s => s.Acceleration, -100, 100)}");
}

// ── 3. 두 축 직선 보간 ───────────────────────────────────────────────
Console.WriteLine("\n3. (10, 20) → (70, 100) 직선 이동 (거리 100mm)");
var line = new Line2((10, 20), (70, 100), 50, 100); double off = 0;
for (int i = 0; i <= 20; i++) { var (x, y) = line.At(line.Duration * i / 20); off = Math.Max(off, Math.Abs((x - 10) * 80 - (y - 20) * 60) / 100); }
var mid = line.At(line.Duration / 2); var end = line.At(line.Duration);
Console.WriteLine($"   중간 ({mid.X:F1}, {mid.Y:F1}), 끝 ({end.X:F1}, {end.Y:F1}), 직선에서 벗어난 최대 거리 {off:F6}mm");

// ── 4. mm → 펄스: 반올림을 쌓지 않기 ─────────────────────────────────
Console.WriteLine("\n4. 0.0333mm 씩 3000번 이동 (1000펄스/mm, 정답 99,900펄스)");
var (relative, absolute) = Pulses.Move(0.0333, 3000, 1000);
Console.WriteLine($"   매번 이동량을 반올림 {relative:N0}펄스 → 오차 {(relative - 99_900) / 1000.0:F2}mm");
Console.WriteLine($"   목표 위치를 반올림   {absolute:N0}펄스 → 오차 {(absolute - 99_900) / 1000.0:F2}mm");

// ── 5. 명령이 끝난 것과 도착한 것 ────────────────────────────────────
Console.WriteLine("\n5. 이동 명령이 끝난 순간 축은 0.4mm 뒤에 있고, 떨면서 따라온다 (허용 0.01mm, 20ms 유지)");
Console.WriteLine($"   명령 끝 0ms → 인포지션 {InPosition.SettleMs(t => 0.4 * Math.Exp(-t / 30.0) * Math.Cos(t / 8.0), 0.01, 20)}ms 뒤. 촬영은 이때부터");
Console.WriteLine("\n→ 가속도가 갑자기 바뀌면 기계가 '툭' 치는 힘을 받아 흔들린다. S커브는 조금 느린 대신 안정화 시간이 줄어든다.");

static double MaxStep(Profile p) { double max = 0; for (double t = 0; t < p.Duration; t += 0.001) max = Math.Max(max, Math.Abs(p.At(t + 0.001).Acceleration - p.At(t).Acceleration)); return max; }
static string Spark(Profile p, Func<Sample, double> pick, double low, double high)
    => string.Concat(Enumerable.Range(0, 50).Select(i => "▁▂▃▄▅▆▇█"[(int)Math.Round(Math.Clamp((pick(p.At(p.Duration * (i + 0.5) / 50)) - low) / (high - low), 0, 1) * 7)]));

readonly record struct Sample(double Position, double Velocity, double Acceleration);
/// 한 구간: 걸리는 시간, 시작 가속도, 저크(가속도의 변화 속도)
readonly record struct Segment(double Time, double StartAcceleration, double Jerk);

sealed class Profile(params Segment[] segments)
{
    public double Duration => segments.Sum(s => s.Time);
    public double PeakVelocity { get; private init; }

    /// 시간 t 의 위치·속도·가속도
    public Sample At(double t)
    {
        double p = 0, v = 0, a = 0;
        foreach (var s in segments)
        {
            double dt = Math.Min(t, s.Time);
            if (dt <= 0 && t <= 0) break;
            p += v * dt + s.StartAcceleration * dt * dt / 2 + s.Jerk * dt * dt * dt / 6;
            v += s.StartAcceleration * dt + s.Jerk * dt * dt / 2;
            a = s.StartAcceleration + s.Jerk * dt;
            t -= dt;
        }
        return new(p, v, a);
    }

    public static Profile Trapezoid(double distance, double maxVelocity, double acceleration)
    {
        double v = Math.Min(maxVelocity, Math.Sqrt(acceleration * distance));
        double ramp = v / acceleration, cruise = (distance - v * v / acceleration) / v;
        return new Profile(new(ramp, acceleration, 0), new(cruise, 0, 0), new(ramp, -acceleration, 0)) { PeakVelocity = v };
    }

    public static Profile SCurve(double distance, double maxVelocity, double maxAcceleration, double jerk)
    {
        // 속도 v 까지 올리는 동안: 저크로 올리기 tj → 일정 가속 ta → 저크로 내리기 tj. 이동 거리는 v × (2tj + ta) / 2
        (double Tj, double Ta, double A) Ramp(double v)
        {
            if (v >= maxAcceleration * maxAcceleration / jerk) { double tj = maxAcceleration / jerk; return (tj, v / maxAcceleration - tj, maxAcceleration); }
            double t = Math.Sqrt(v / jerk); return (t, 0, jerk * t);
        }
        double Need(double v) { var r = Ramp(v); return v * (2 * r.Tj + r.Ta); }      // 가속 + 감속에 드는 거리
        double peak = maxVelocity;
        if (Need(peak) > distance)
        {
            double low = 0, high = maxVelocity;
            for (int i = 0; i < 60; i++) { peak = (low + high) / 2; if (Need(peak) > distance) high = peak; else low = peak; }
        }
        var (j, c, top) = Ramp(peak); double cruise = Math.Max(0, (distance - Need(peak)) / peak);
        return new Profile(
            new(j, 0, jerk), new(c, top, 0), new(j, top, -jerk),                       // 가속 3구간
            new(cruise, 0, 0),
            new(j, 0, -jerk), new(c, -top, 0), new(j, -top, jerk)) { PeakVelocity = peak };   // 감속 3구간
    }
}

sealed class Line2((double X, double Y) from, (double X, double Y) to, double velocity, double acceleration)
{
    readonly double length = Math.Sqrt(Math.Pow(to.X - from.X, 2) + Math.Pow(to.Y - from.Y, 2));
    readonly Profile profile = Profile.Trapezoid(Math.Sqrt(Math.Pow(to.X - from.X, 2) + Math.Pow(to.Y - from.Y, 2)), velocity, acceleration);
    public double Duration => profile.Duration;
    public (double X, double Y) At(double t)
    {
        double ratio = profile.At(t).Position / length;
        return (from.X + (to.X - from.X) * ratio, from.Y + (to.Y - from.Y) * ratio);
    }
}

static class Pulses
{
    public static (long Relative, long Absolute) Move(double stepMm, int times, double pulsesPerMm)
    {
        long relative = 0, absolute = 0;
        for (int i = 1; i <= times; i++)
        {
            relative += (long)Math.Round(stepMm * pulsesPerMm);            // 오차가 매번 쌓인다
            long target = (long)Math.Round(i * stepMm * pulsesPerMm);
            absolute += target - absolute;
        }
        return (relative, absolute);
    }
}

static class InPosition
{
    /// 오차가 허용 범위 안에 holdMs 동안 '계속' 들어와 있으면 도착으로 본다
    public static int SettleMs(Func<int, double> error, double tolerance, int holdMs)
    {
        int inside = 0;
        for (int t = 0; t < 1000; t++)
        {
            inside = Math.Abs(error(t)) <= tolerance ? inside + 1 : 0;
            if (inside >= holdMs) return t;
        }
        return -1;
    }
}
