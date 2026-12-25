// [정답] Ch 9-1 좌표계·기구학 — 05-mobot 로봇팔: 관절 각도와 손끝 좌표를 서로 바꾸기
// 원본: 05-mobot/devices/mycobot_pi/simple_move.py          get_coords / send_coords 로 좌표만 주고받는다(계산은 로봇 안에서 한다)
//       05-mobot/server/mobot/assembly_vision/calibration.py   마커의 자세를 구해 로봇 기준으로 바꾼다
// 원본의 팔은 6축이다. 여기서는 원리가 보이게 2축 평면 팔(150mm + 150mm)로 줄였다.
// 실행: dotnet run -c Release
Console.OutputEncoding = System.Text.Encoding.UTF8;
var arm = new Arm(150, 150);

// ── 1. 정기구학: 각도 → 좌표 ─────────────────────────────────────────
Console.WriteLine("1. 정기구학 (팔 150 + 150mm)");
foreach (var (a, b) in new[] { (0.0, 0.0), (90.0, 0.0), (0.0, 90.0), (30.0, 60.0) })
{ var (x, y) = arm.Forward(new(a, b)); Console.WriteLine($"   ({a,3}°, {b,3}°) → ({x:F1}, {y:F1})"); }

// ── 2. 역기구학: 좌표 → 각도 (답이 2개) ──────────────────────────────
Console.WriteLine("\n2. 역기구학 (지금 관절 20°, 50°)");
Joints now = new(20, 50);
foreach (var (x, y) in new[] { (200.0, 100.0), (300.0, 0.0), (0.0, 0.0), (250.0, 250.0) })
{
    var answers = arm.Inverse(x, y);
    string text = answers.Length == 0 ? "닿지 않음" : string.Join(" 또는 ", answers.Select(q => $"({q.A:F1}°, {q.B:F1}°)"));
    Console.WriteLine($"   ({x}, {y}) → {text}");
    if (answers.Length > 0)
    {
        double worst = answers.Max(q => { var (fx, fy) = arm.Forward(q); return Math.Sqrt((fx - x) * (fx - x) + (fy - y) * (fy - y)); });
        var pick = arm.Choose(answers, now);
        Console.WriteLine($"        다시 정기구학으로 검산: 오차 {worst:F6}mm, 고른 답 ({pick.A:F1}°, {pick.B:F1}°) 관절이 도는 양 {arm.Travel(now, pick):F0}°");
    }
}
Draw(arm, arm.Inverse(200, 100));

// ── 3. 마커 기준 좌표 → 로봇 기준 좌표 ───────────────────────────────
Console.WriteLine("\n3. 변환행렬");
var markerOnRobot = Frame2.From(200, 50, 90);               // 로봇이 본 마커: 앞으로 200, 옆으로 50, 90° 돌아감
var part = markerOnRobot.Apply(30, 0);
Console.WriteLine($"   마커 앞 30mm 의 부품 → 로봇 기준 ({part.X:F1}, {part.Y:F1})");
var back = markerOnRobot.Inverse().Apply(part.X, part.Y);
Console.WriteLine($"   역행렬로 되돌리면 → 마커 기준 ({back.X:F1}, {back.Y:F1})");
var ab = markerOnRobot.Then(Frame2.From(10, 0, 45)).Apply(1, 0); var ba = Frame2.From(10, 0, 45).Then(markerOnRobot).Apply(1, 0);
Console.WriteLine($"   곱하는 순서를 바꾸면 → ({ab.X:F1}, {ab.Y:F1}) 와 ({ba.X:F1}, {ba.Y:F1}) 로 다르다");
Console.WriteLine("\n→ 팔을 끝까지 편 자세(300mm)에서는 두 답이 하나로 겹친다. 이 근처에서는 조금만 움직여도 관절이 크게 돈다(특이점).");

static void Draw(Arm arm, Joints[] answers)
{
    var grid = Enumerable.Range(0, 9).Select(_ => new string(' ', 34).ToCharArray()).ToArray();
    void Line(double x0, double y0, double x1, double y1, char c)
    { for (int i = 0; i <= 40; i++) { int col = (int)((x0 + (x1 - x0) * i / 40) / 9) + 2, row = 6 - (int)Math.Round((y0 + (y1 - y0) * i / 40) / 25); if (row is >= 0 and < 9 && col is >= 0 and < 34) grid[row][col] = c; } }
    for (int k = 0; k < answers.Length; k++)
    { var elbow = arm.Elbow(answers[k]); var tip = arm.Forward(answers[k]); Line(0, 0, elbow.X, elbow.Y, "ab"[k]); Line(elbow.X, elbow.Y, tip.X, tip.Y, "ab"[k]); }
    Console.WriteLine("   (200, 100) 에 닿는 두 자세: a 와 b");
    foreach (var row in grid) if (row.Any(c => c != ' ')) Console.WriteLine("   " + new string(row).TrimEnd());
}

readonly record struct Joints(double A, double B);

sealed class Arm(double l1, double l2)
{
    const double Rad = Math.PI / 180;
    public (double X, double Y) Elbow(Joints q) => (l1 * Math.Cos(q.A * Rad), l1 * Math.Sin(q.A * Rad));
    public (double X, double Y) Forward(Joints q)
    {
        var (ex, ey) = Elbow(q); double sum = (q.A + q.B) * Rad;
        return (ex + l2 * Math.Cos(sum), ey + l2 * Math.Sin(sum));
    }
    /// 닿지 않으면 빈 배열, 완전히 펴거나 접은 자세면 1개, 보통은 2개
    public Joints[] Inverse(double x, double y)
    {
        double d2 = x * x + y * y;
        if (d2 < 1e-9) return [];                              // 원점: 각도 A 를 정할 수 없다
        double cosB = (d2 - l1 * l1 - l2 * l2) / (2 * l1 * l2);
        if (Math.Abs(cosB) > 1 + 1e-9) return [];
        double b = Math.Acos(Math.Clamp(cosB, -1, 1));
        Joints Solve(double q2) => new((Math.Atan2(y, x) - Math.Atan2(l2 * Math.Sin(q2), l1 + l2 * Math.Cos(q2))) / Rad, q2 / Rad);
        return b < 1e-6 ? [Solve(0)] : [Solve(b), Solve(-b)];
    }
    public double Travel(Joints from, Joints to) => Math.Abs(to.A - from.A) + Math.Abs(to.B - from.B);
    public Joints Choose(Joints[] answers, Joints now)
    {
        return answers.MinBy(q => Travel(now, q));
    }
}

/// 2차원 좌표계: 회전 + 이동. [c -s x; s c y; 0 0 1] 에서 필요한 네 값만 들고 있다
readonly record struct Frame2(double C, double S, double X, double Y)
{
    public static Frame2 From(double x, double y, double degrees) => new(Math.Cos(degrees * Math.PI / 180), Math.Sin(degrees * Math.PI / 180), x, y);
    public (double X, double Y) Apply(double px, double py)
    {
        return (C * px - S * py + X, S * px + C * py + Y);
    }
    public Frame2 Then(Frame2 child)                           // this × child: child 기준의 점을 this 바깥 기준으로
    {
        var origin = Apply(child.X, child.Y);
        return new(C * child.C - S * child.S, S * child.C + C * child.S, origin.X, origin.Y);
    }
    public Frame2 Inverse()
    {
        return new(C, -S, -(C * X + S * Y), -(-S * X + C * Y));
    }
}
