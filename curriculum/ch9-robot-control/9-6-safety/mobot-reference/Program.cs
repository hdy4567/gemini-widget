// [정답] Ch 9-6 안전 — 05-mobot 로봇: 조종권 인터록, 이동 명령 검사, 좌표 변환
// 원본: 05-mobot/AGV/AgvRouteTest/ControlSession.h             claim(id, now, actuatorsIdle), stopRequested_
//       05-mobot/server/mobot/factory_v1/pose_math.py          rotation(), transform(), coordinates()
// AGV·로봇팔 코드는 팀원 담당이었다. 여기서는 C# 으로 옮기며 원리를 익힌다. 좌표와 제한 값은 실습용이다.
// 실행: dotnet run -c Release
Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 조종권: 움직이는 중에는 새 조종자를 받지 않는다 ────────────────
Console.WriteLine("1. 조종권 (하트비트 제한 1000ms)");
var session = new ControlSession(1000);
Show("0ms    A 가 요청, 장비 멈춰 있음", session.Claim("A", 0, actuatorsIdle: true));
Show("500ms  B 가 요청, A 가 조종 중", session.Claim("B", 500, actuatorsIdle: true));
Show("1600ms B 가 요청, A 는 끊겼지만 아직 움직임", session.Claim("B", 1600, actuatorsIdle: false));
Show("1700ms B 가 요청, 멈췄지만 정지 처리 전", session.Claim("B", 1700, actuatorsIdle: true));
Console.WriteLine($"   1800ms 구동부가 정지 요청을 가져감 → {session.TakeStopRequest(1800)}");
Show("1900ms B 가 요청, 정지 처리 끝", session.Claim("B", 1900, actuatorsIdle: true));
static void Show(string what, bool ok) => Console.WriteLine($"   {(ok ? "허용" : "거절")} | {what}");

// ── 2. 이동 명령 검사: 위험한 것부터 순서대로 ────────────────────────
Console.WriteLine("\n2. 이동 명령 검사 (작업 영역 반경 280mm, 높이 20~300mm, 최대 100mm/s)");
var gate = new SafetyGate();
Pose home = new(150, 0, 200, 180, 0, 0);
(string Name, Pose Target, double Speed, bool EStop)[] moves =
[
    ("정상 이동",              home with { X = 200, Y = 50 }, 80, false),
    ("너무 빠름",              home with { X = 200 }, 250, false),
    ("작업 영역 밖",           home with { X = 250, Y = 200 }, 80, false),
    ("바닥 충돌",              home with { Z = 5 }, 80, false),
    ("좌표가 숫자가 아님",     home with { X = double.NaN }, 80, false),
    ("비상정지 누름",          home, 80, true),
    ("비상정지를 풀기만 함",   home, 80, false),
];
foreach (var m in moves) { gate.SetEStop(m.EStop); Console.WriteLine($"   {m.Name} → {gate.Check(m.Target, m.Speed) ?? "허용"}"); }
Console.WriteLine($"   리셋 버튼 → {(gate.Reset() ? "해제됨" : "거절")}, 다시 이동 → {gate.Check(home, 80) ?? "허용"}");

// ── 3. 좌표 변환: 카메라가 본 부품을 로봇 좌표로 ──────────────────────
Console.WriteLine("\n3. 좌표 변환 (회전 순서 Rz·Ry·Rx)");
Pose cameraOnBase = new(200, 0, 400, 180, 0, 90);        // 로봇 기준 카메라의 위치와 방향 (아래를 봄)
double[] seen = [30, -20, 350];                         // 카메라 기준 부품 위치
var part = Transform.Apply(Transform.From(cameraOnBase), seen);
Console.WriteLine($"   카메라 기준 ({string.Join(", ", seen)}) → 로봇 기준 ({part[0]:F1}, {part[1]:F1}, {part[2]:F1})");
Console.WriteLine($"   회전을 빼먹고 더하기만 하면 ({200 + seen[0]}, {0 + seen[1]}, {400 + seen[2]})  ← 부품이 카메라보다 위에 있다고 나온다");
foreach (var p in new Pose[] { new(100, 50, 30, 10, 20, 30), new(100, 50, 30, 10, 90, 30) })
{
    var again = Transform.ToPose(Transform.From(p));
    double error = Transform.MaxDifference(Transform.From(p), Transform.From(again));
    Console.WriteLine($"   각도 ({p.Rx}, {p.Ry}, {p.Rz}) → 행렬 → 각도 ({again.Rx:F1}, {again.Ry:F1}, {again.Rz:F1}), 행렬 오차 {error:E0}");
}
Console.WriteLine("\n→ Ry 가 90° 면 Rx 와 Rz 가 같은 축이 되어(짐벌락) 각도 값은 달라져도 실제 자세는 같다. 각도끼리 빼서 비교하면 안 된다.");
Console.WriteLine("→ 이 검사는 마지막 방어선이 아니다. 비상정지는 소프트웨어가 죽어도 동작하게 전원·안전 릴레이로 따로 끊어야 한다.");

sealed class ControlSession(uint timeoutMs)
{
    string? owner; uint lastHeartbeat; bool open, stopRequested;

    bool Connected(uint now)
    {
        if (open && now - lastHeartbeat >= timeoutMs) { open = false; stopRequested = true; }   // 끊기면 정지 요청을 남긴다
        return open;
    }
    public bool Claim(string id, uint now, bool actuatorsIdle)
    {
        bool live = Connected(now);
        if (stopRequested) return false;                  // 앞 조종자가 남긴 정지가 아직 처리되지 않음
        if (live && owner != id) return false;            // 다른 사람이 조종 중
        if (!live && !actuatorsIdle) return false;        // 주인은 없지만 아직 움직이는 중
        (owner, lastHeartbeat, open) = (id, now, true);
        return true;
    }
    public bool TakeStopRequest(uint now) { Connected(now); bool r = stopRequested; stopRequested = false; return r; }
}

readonly record struct Pose(double X, double Y, double Z, double Rx, double Ry, double Rz)
{
    public bool Finite => double.IsFinite(X + Y + Z + Rx + Ry + Rz);
}

sealed class SafetyGate
{
    bool pressed, latched;                                // 한 번 눌리면 풀어도 latched 는 남는다
    public void SetEStop(bool on) { pressed = on; latched |= on; }
    public bool Reset() { if (pressed) return false; latched = false; return true; }
    public string? Check(Pose target, double speed)
    {
        if (pressed) return "거절: 비상정지 눌림";
        if (latched) return "거절: 비상정지 리셋 필요";
        if (!target.Finite || !double.IsFinite(speed)) return "거절: 좌표 오류";   // NaN 은 아래 비교를 모두 빠져나간다
        if (Math.Sqrt(target.X * target.X + target.Y * target.Y) > 280 || target.Z is < 20 or > 300) return "거절: 작업 영역 밖";
        if (speed is <= 0 or > 100) return "거절: 속도 제한";
        return null;
    }
}

static class Transform
{
    public static double[,] From(Pose p)
    {
        var (sx, cx) = Math.SinCos(p.Rx * Math.PI / 180); var (sy, cy) = Math.SinCos(p.Ry * Math.PI / 180); var (sz, cz) = Math.SinCos(p.Rz * Math.PI / 180);
        return new[,]
        {
            { cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx, p.X },
            { sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx, p.Y },
            { -sy,     cy * sx,                cy * cx,                p.Z },
        };
    }
    public static double[] Apply(double[,] m, double[] v) =>
        [.. Enumerable.Range(0, 3).Select(r => m[r, 0] * v[0] + m[r, 1] * v[1] + m[r, 2] * v[2] + m[r, 3])];   // 회전한 다음 이동

    public static Pose ToPose(double[,] m)
    {
        double y = Math.Atan2(-m[2, 0], Math.Sqrt(m[0, 0] * m[0, 0] + m[1, 0] * m[1, 0])), x, z;
        if (Math.Abs(Math.Cos(y)) > 1e-8) (x, z) = (Math.Atan2(m[2, 1], m[2, 2]), Math.Atan2(m[1, 0], m[0, 0]));
        else (x, z) = (Math.Atan2(-m[1, 2], m[1, 1]), 0);   // 짐벌락: Rz 를 0 으로 정하고 나머지를 Rx 에 몰아준다
        return new(m[0, 3], m[1, 3], m[2, 3], x * 180 / Math.PI, y * 180 / Math.PI, z * 180 / Math.PI);
    }
    public static double MaxDifference(double[,] a, double[,] b) => a.Cast<double>().Zip(b.Cast<double>(), (p, q) => Math.Abs(p - q)).Max();
}
