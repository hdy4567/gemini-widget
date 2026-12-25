// [깜지] 상부 ⑤-1 실시간 차트 — 05-mobot 관제: 1초에 1000개 오는 값을 화면 폭만큼만 그리기
// 원본: 해당 코드 없음. 05-mobot 의 그래프는 정산 PDF 의 막대그래프뿐이다(settlement_pdf.py). 화면 갱신은 DashboardViewModel.cs 참고.
// 화면 대신 SVG 글자를 만드는 시간으로 '그리는 비용'을 잰다. 완성된 차트는 실행 파일 옆 chart.svg 를 브라우저로 연다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
using System.Diagnostics;
using System.Globalization;
using System.Text;

Console.OutputEncoding = Encoding.UTF8;
CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
const int Rate = 1000, WindowSeconds = 10, Width = 400, Fps = 30;

// ── 1. 줄여 그리기: 순간적으로 튄 값이 살아남나 ──────────────────────
Console.WriteLine($"1. {WindowSeconds}초치 {Rate * WindowSeconds:N0}개를 {Width}칸에 그리기 (4.321초에 1ms 동안 90 으로 튐)");
var all = Enumerable.Range(0, Rate * WindowSeconds).Select(Signal).ToArray();
foreach (var (name, reduce) in new (string, Func<float[], int, List<(int Index, float Value)>>)[]
{
    ("모두 그리기      ", (d, _) => d.Select((v, i) => (i, v)).ToList()),
    ("띄엄띄엄 고르기  ", Reduce.EveryNth), ("칸마다 평균      ", Reduce.Average), ("칸마다 최소·최대 ", Reduce.MinMax),
})
{
    var points = reduce(all, Width);
    Console.WriteLine($"   {name} 점 {points.Count,6:N0}개, 보이는 최댓값 {(points.Count == 0 ? 0 : points.Max(p => p.Value)),5:F1} {(points.Any(p => p.Value > 85) ? "" : "← 튄 값이 사라짐")}");
}

// ── 2. 5초 동안 실시간으로 ───────────────────────────────────────────
Console.WriteLine($"\n2. 초당 {Rate}개, 화면 {Fps}번씩 5초치 갱신 비용");
foreach (bool reduced in new[] { false, true })
{
    var ring = new Ring(Rate * WindowSeconds); int next = 0; for (; next < Rate * WindowSeconds; next++) ring.Add(Signal(next));
    Chart.Draw(Reduce.MinMax(ring.Snapshot(), Width), Width); var clock = Stopwatch.StartNew(); int length = 0;
    for (int frame = 0; frame < 5 * Fps; frame++)
    {
        for (int i = 0; i < Rate / Fps; i++) ring.Add(Signal(next++));                       // 한 프레임 동안 온 값을 모아서 넣는다
        var data = ring.Snapshot();
        length = Chart.Draw(reduced ? Reduce.MinMax(data, Width) : data.Select((v, i) => (i, v)).ToList(), Width).Length;
    }
    double ms = clock.Elapsed.TotalMilliseconds;
    Console.WriteLine($"   {(reduced ? "줄여서" : "모두  ")} → 한 번에 {ms / (5 * Fps),5:F2}ms, 5초 중 {ms / 5000:P1} 사용, 그림 글자 {length / 1024}KB");
}

// ── 3. 받는 쪽이 화면을 직접 부르면 ──────────────────────────────────
Console.WriteLine($"\n3. 화면 스레드에 보내는 일의 수 (5초)");
Console.WriteLine($"   값이 올 때마다 {Rate * 5:N0}번  |  프레임마다 모아서 {Fps * 5}번");
string file = Path.Combine(AppContext.BaseDirectory, "chart.svg"); File.WriteAllText(file, Chart.Draw(Reduce.MinMax(all, Width), Width));
Console.WriteLine($"\n→ 화면 폭이 400칸이면 점을 만 개 찍어도 한 칸에 25개가 겹친다. 칸마다 가장 작은 값과 큰 값만 있으면 모양이 같다.");
Console.WriteLine("→ 평균은 불량의 신호인 '튄 값'을 지운다. 감시 화면에서는 최소·최대를 쓴다.");
// TODO ④ (졸업): UI 스레드를 막지 않고 차트를 갱신하려면 받기·줄이기·그리기를 각각 어느 스레드에서 하나?
// TODO ⑤ (졸업): 확대하면 줄인 점으로는 부족하다. 원본은 어디에 두고 언제 다시 줄이나?

static float Signal(int i) => i % 10_000 == 4321 ? 90 : (float)(50 + 20 * Math.Sin(i / 800.0) + 3 * Math.Sin(i * 0.7));

/// 최근 값만 들고 있는 순환 버퍼. 오래된 값은 저절로 밀려난다
sealed class Ring(int capacity)
{
    readonly float[] items = new float[capacity]; long count;
    public void Add(float value)
    {
        // TODO ①: count 를 용량으로 나눈 나머지 자리에 쓰고 count 를 늘린다
    }
    /// 오래된 것부터 순서대로 복사해 준다
    public float[] Snapshot()
    {
        int n = (int)Math.Min(count, items.Length); var copy = new float[n];
        // TODO ②: 가장 오래된 값의 자리(아직 안 찼으면 0)부터 n 개를 순서대로 옮긴다. 끝에서 접히는 곳을 두 번에 나눠 복사한다 (7-3 과 같다)
        return copy;
    }
}

static class Reduce
{
    public static List<(int, float)> EveryNth(float[] d, int width)
    { var r = new List<(int, float)>(); for (int c = 0; c < width; c++) { int i = (int)((long)c * d.Length / width); r.Add((i, d[i])); } return r; }
    public static List<(int, float)> Average(float[] d, int width)
    { var r = new List<(int, float)>(); for (int c = 0; c < width; c++) { int a = (int)((long)c * d.Length / width), b = (int)((long)(c + 1) * d.Length / width); r.Add((a, d.AsSpan(a, b - a).ToArray().Average())); } return r; }
    public static List<(int Index, float Value)> MinMax(float[] d, int width)
    {
        var result = new List<(int, float)>(width * 2);
        // TODO ③: 칸마다 [시작, 끝) 범위에서 최솟값과 최댓값의 '위치'를 찾는다. 먼저 나온 것부터 넣는다. 순서를 안 지키면 선이 어떻게 보이나?
        return result;
    }
}

static class Chart
{
    public static string Draw(List<(int Index, float Value)> points, int width)
    {
        int last = points.Count == 0 ? 1 : Math.Max(1, points[^1].Index); var text = new StringBuilder($"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 {width} 100\"><rect width=\"100%\" height=\"100%\" fill=\"white\"/><polyline fill=\"none\" stroke=\"steelblue\" points=\"");
        foreach (var (i, v) in points) text.Append($"{(double)i * width / last:F1},{100 - v:F1} ");
        return text.Append("\"/></svg>").ToString();
    }
}
