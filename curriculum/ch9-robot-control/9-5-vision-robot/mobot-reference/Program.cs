// [정답] Ch 9-5 비전 + 로봇 — 05-mobot 조립: 카메라가 본 픽셀을 로봇이 갈 mm 로
// 원본: 05-mobot/server/mobot/assembly_vision/calibration.py   cv2.solvePnPGeneric 으로 마커의 자세를 구하고, 승인된 calibration_id 와 유효 기간을 확인한다
//       조립·비전은 팀원 담당이었다. 여기서는 평면 위의 아핀 변환으로 줄이고 최소제곱을 직접 푼다. 좌표는 만든 값이다.
// 실행: dotnet run -c Release
Console.OutputEncoding = System.Text.Encoding.UTF8;

// 진짜 관계(실습용 비밀): 0.1mm/px, 2도 돌아감, (150, -80) 만큼 떨어짐. 계산이 이 값을 찾아내야 한다
static (double X, double Y) Truth(double u, double v, double shift = 0)
{ double c = Math.Cos(2 * Math.PI / 180), s = Math.Sin(2 * Math.PI / 180); return (0.1 * (c * u - s * v) + 150 + shift, 0.1 * (s * u + c * v) - 80); }

// ── 1. 캘리브레이션: 픽셀-로봇 좌표 쌍으로 변환 구하기 ───────────────
Console.WriteLine("1. 점 6개로 아핀 변환(6개 값) 구하기");
(double U, double V)[] spots = [(100, 100), (1800, 120), (1750, 1000), (130, 980), (950, 540), (500, 800)];
double[] noise = [0.02, -0.03, 0.01, 0.03, -0.02, 0.01];              // 로봇으로 찍어 잰 값의 작은 오차(mm)
var pairs = spots.Select((p, i) => { var (x, y) = Truth(p.U, p.V); return new Pair(p.U, p.V, x + noise[i], y - noise[i]); }).ToArray();
var affine = Affine.Fit(pairs);
Show("오차 0.03mm 이내로 잰 경우", affine, pairs);
var mistake = pairs.ToArray(); mistake[2] = mistake[2] with { X = mistake[2].X + 3 };      // 한 점을 3mm 잘못 적음
Show("한 점을 3mm 잘못 적은 경우", Affine.Fit(mistake), mistake);
static void Show(string name, Affine a, Pair[] pairs)
{
    var r = a.Residuals(pairs);
    Console.WriteLine($"   {name}: 잔차 평균 {r.Average():F3}mm, 최대 {r.Max():F3}mm ({Array.IndexOf(r, r.Max()) + 1}번 점) → {(r.Max() < 0.1 ? "사용" : "거절, 다시 잰다")}");
}

// ── 2. 부품 집기 ─────────────────────────────────────────────────────
Console.WriteLine("\n2. 부품 중심 픽셀 → 집을 좌표");
foreach (var (u, v) in new[] { (640.0, 480.0), (1500.0, 300.0) })
{ var (x, y) = affine.Apply(u, v); var (tx, ty) = Truth(u, v); Console.WriteLine($"   ({u}, {v})px → ({x:F2}, {y:F2})mm, 진짜 위치와 {Math.Sqrt((x - tx) * (x - tx) + (y - ty) * (y - ty)):F3}mm 차이"); }

// ── 3. 카메라가 조금 움직이면 ────────────────────────────────────────
Console.WriteLine("\n3. 캘리브레이션 뒤에 카메라가 밀렸는지 확인 (고정된 기준 마크 하나를 다시 본다)");
foreach (double shift in new[] { 0.0, 0.8 })
{
    var (rx, ry) = Truth(950, 540); var seen = affine.Apply(950 - shift / 0.1, 540);          // 카메라가 밀리면 같은 마크가 다른 픽셀에 보인다
    double drift = Math.Sqrt((seen.X - rx) * (seen.X - rx) + (seen.Y - ry) * (seen.Y - ry));
    Console.WriteLine($"   카메라 {shift}mm 밀림 → 마크 오차 {drift:F2}mm → {(drift < 0.2 ? "계속" : "작업 중지, 다시 캘리브레이션")}");
}

// ── 4. 마크 2개로 제품 정렬 ──────────────────────────────────────────
Console.WriteLine("\n4. 제품의 마크 2개로 X·Y·θ 어긋남 고치기 (스테이지 회전 중심은 (0, 0))");
(double X, double Y)[] target = [(100, 50), (200, 50)];
var actual = target.Select(p => Align.Move(p, 1.2, -0.7, 0.5)).ToArray();                    // 0.5도 돌아가고 밀려 있는 제품
var once = Align.Correction(actual, target);
Console.WriteLine($"   보정량 X {once.X:F3}, Y {once.Y:F3}, θ {once.Theta:F3}°");
Console.WriteLine($"   θ 를 돌릴 때 생기는 X·Y 를 무시하면 남는 오차 {Error(actual.Select(p => Align.Move(p, target[0].X - actual[0].X, target[0].Y - actual[0].Y, once.Theta))):F3}mm");
Console.WriteLine($"   제대로 보정하면 남는 오차               {Error(actual.Select(p => Align.Move(p, once.X, once.Y, once.Theta))):F3}mm");
var product = actual; int tries = 0;
while (tries < 5 && Error(product) > 0.02)                                                    // 스테이지가 명령의 95%만 움직인다고 치자
{ var c = Align.Correction(product, target); product = product.Select(p => Align.Move(p, c.X * 0.95, c.Y * 0.95, c.Theta * 0.95)).ToArray(); tries++; Console.WriteLine($"   {tries}번째 촬영·이동 뒤 오차 {Error(product):F3}mm"); }
Console.WriteLine($"   → {(Error(product) <= 0.02 ? "허용 0.02mm 안에 들어옴" : "5번 안에 못 맞춤 → 알람")}");
double Error(IEnumerable<(double X, double Y)> marks) => marks.Zip(target, (a, b) => Math.Sqrt((a.X - b.X) * (a.X - b.X) + (a.Y - b.Y) * (a.Y - b.Y))).Max();
Console.WriteLine("\n→ 잔차는 평균만 보면 안 된다. 한 점의 실수가 평균 속에 숨는다.");
Console.WriteLine("→ 점 3개면 6개 값이 딱 맞아 잔차가 항상 0 이다. 틀려도 모른다. 4개 이상, 넓게 흩어 찍는다.");

readonly record struct Pair(double U, double V, double X, double Y);

/// x = A·u + B·v + C,  y = D·u + E·v + F
sealed record Affine(double A, double B, double C, double D, double E, double F)
{
    public (double X, double Y) Apply(double u, double v)
    {
        return (A * u + B * v + C, D * u + E * v + F);
    }
    public double[] Residuals(Pair[] pairs)
    {
        return pairs.Select(p => { var (x, y) = Apply(p.U, p.V); return Math.Sqrt((x - p.X) * (x - p.X) + (y - p.Y) * (y - p.Y)); }).ToArray();
    }
    public static Affine Fit(Pair[] pairs)
    {
        // 최소제곱: (MᵀM)·계수 = Mᵀ·결과.  M 의 한 줄은 [u v 1]
        var normal = new double[3, 3]; var right = new double[3, 2];
        foreach (var p in pairs)
        {
            double[] row = [p.U, p.V, 1];
            for (int i = 0; i < 3; i++)
            {
                for (int j = 0; j < 3; j++) normal[i, j] += row[i] * row[j];
                right[i, 0] += row[i] * p.X; right[i, 1] += row[i] * p.Y;
            }
        }
        double[,] s = Solve(normal, right);
        return new(s[0, 0], s[1, 0], s[2, 0], s[0, 1], s[1, 1], s[2, 1]);
    }
    /// 가우스 소거법. 가장 큰 값을 기준 줄로 골라(피벗) 오차를 줄인다
    static double[,] Solve(double[,] m, double[,] r)
    {
        int n = 3, w = 2;
        for (int c = 0; c < n; c++)
        {
            int pivot = Enumerable.Range(c, n - c).MaxBy(i => Math.Abs(m[i, c]));
            if (Math.Abs(m[pivot, c]) < 1e-9) return new double[n, w];         // 점들이 한 줄에 있으면 풀 수 없다
            for (int k = 0; k < n; k++) (m[c, k], m[pivot, k]) = (m[pivot, k], m[c, k]);
            for (int k = 0; k < w; k++) (r[c, k], r[pivot, k]) = (r[pivot, k], r[c, k]);
            for (int i = 0; i < n; i++)
            {
                if (i == c) continue;
                double f = m[i, c] / m[c, c];
                for (int k = 0; k < n; k++) m[i, k] -= f * m[c, k];
                for (int k = 0; k < w; k++) r[i, k] -= f * r[c, k];
            }
        }
        for (int i = 0; i < n; i++) for (int k = 0; k < w; k++) r[i, k] /= m[i, i];
        return r;
    }
}

static class Align
{
    /// 회전 중심 (0, 0) 에서 theta 도 돌린 다음 (dx, dy) 옮긴다. 스테이지가 하는 일과 같다
    public static (double X, double Y) Move((double X, double Y) p, double dx, double dy, double theta)
    { double c = Math.Cos(theta * Math.PI / 180), s = Math.Sin(theta * Math.PI / 180); return (c * p.X - s * p.Y + dx, s * p.X + c * p.Y + dy); }

    public static (double X, double Y, double Theta) Correction((double X, double Y)[] seen, (double X, double Y)[] target)
    {
        static double Angle((double X, double Y)[] m) => Math.Atan2(m[1].Y - m[0].Y, m[1].X - m[0].X) * 180 / Math.PI;
        double theta = Angle(target) - Angle(seen);
        var turned = seen.Select(p => Move(p, 0, 0, theta)).ToArray();
        return (target.Average(p => p.X) - turned.Average(p => p.X), target.Average(p => p.Y) - turned.Average(p => p.Y), theta);
    }
}
