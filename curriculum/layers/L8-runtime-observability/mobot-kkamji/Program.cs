// [깜지] 상부 ⑧ 런타임·관측성 — 05-mobot 검사가 가끔 느릴 때, 추측하지 않고 재기
// 원본: 05-mobot/AGV/watch_diagnostics.py                          AGV 의 진단 값을 주기적으로 읽어 한 줄씩 기록한다
//       05-mobot/server/mobot/assembly_vision/csharp_inspector.py   검사 프로세스를 띄워 결과를 받는다
// 검사 시간은 흉내 낸 값이고, JIT·GC·시작 시간은 이 PC 에서 진짜로 잰다. Wireshark·PerfView 는 화면 도구라 여기서 다루지 않는다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)      (NativeAOT 비교: dotnet publish -c Release -p:PublishAot=true. C++ 빌드 도구가 필요하다)
using System.Diagnostics;
using System.Diagnostics.Metrics;
using System.Globalization;
using System.Runtime.CompilerServices;

Console.OutputEncoding = System.Text.Encoding.UTF8;
if (args.Contains("--hello")) return;                                // 시작 시간을 재려고 자식으로 실행된 경우
CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;

// ── 1. 평균은 거짓말을 한다 ──────────────────────────────────────────
Console.WriteLine("1. 검사 1000번의 시간 (택트 제한 50ms)");
var random = new Random(3); var metrics = new LineMetrics(); using var exporter = new Exporter(metrics.Meter);
var samples = Enumerable.Range(0, 1000).Select(i => 18 + random.NextDouble() * 6 + (i % 40 == 39 ? 60 : 0)).ToArray();     // 40번에 한 번 60ms 멈춘다
foreach (double ms in samples) metrics.Record(ms, ms <= 50 ? "ok" : "late");
Console.WriteLine($"   평균 {samples.Average():F1}ms  |  P50 {Stats.Percentile(samples, 50):F1}  P95 {Stats.Percentile(samples, 95):F1}  P99 {Stats.Percentile(samples, 99):F1}  최대 {samples.Max():F1}ms");
Console.WriteLine($"   → 평균만 보면 여유 있어 보이지만 {samples.Count(s => s > 50)}개가 제한을 넘었다");

// ── 2. 밖에서 볼 수 있게 내보내기 ────────────────────────────────────
Console.WriteLine("\n2. Prometheus 가 읽는 글자로 내보내기");
foreach (string line in exporter.Text().Split('\n', StringSplitOptions.RemoveEmptyEntries)) Console.WriteLine("   " + line);

// ── 3. 첫 번째 제품만 느린 이유 ──────────────────────────────────────
Console.WriteLine("\n3. 같은 함수를 부르는 시간 (JIT)");
var clock = Stopwatch.StartNew(); double sink = Work.Inspect(200); double first = clock.Elapsed.TotalMicroseconds;
for (int i = 0; i < 200; i++) sink += Work.Inspect(200);
Thread.Sleep(200); for (int i = 0; i < 200; i++) sink += Work.Inspect(200);
var later = new double[101]; for (int i = 0; i < later.Length; i++) { clock.Restart(); sink += Work.Inspect(200); later[i] = clock.Elapsed.TotalMicroseconds; }
Console.WriteLine($"   첫 번째 {first:F0}us, 데운 뒤 가운데 값 {Stats.Percentile(later, 50):F1}us → 생산 시작 전에 가짜 영상으로 몇 번 돌려 둔다");

// ── 4. GC 가 멈춘 시간 ───────────────────────────────────────────────
Console.WriteLine("\n4. 프레임 300장 처리 중 GC 로 멈춘 시간 (장당 1MB)");
foreach (bool reuse in new[] { false, true })
{
    GC.Collect(); int g2 = GC.CollectionCount(2); var (paused, allocated) = Stats.GcCost(() => Work.Frames(300, reuse));
    Console.WriteLine($"   {(reuse ? "버퍼 재사용" : "매번 새로  ")} → 멈춤 {paused:F1}ms, 할당 {allocated / 1048576.0:F0}MB, 2세대 수거 {GC.CollectionCount(2) - g2}번");
}

// ── 5. 프로그램이 켜지는 시간 ────────────────────────────────────────
var starts = Enumerable.Range(0, 5).Select(_ => Start.Measure()).Order().ToArray();
Console.WriteLine($"\n5. 켜졌다 꺼지는 시간 (5번 중 가운데) {starts[2]:F0}ms{(sink == 0 ? " " : "")}");
Console.WriteLine("\n→ 현장에서 느려졌다고 하면: 언제부터·얼마나(P99) → CPU·메모리·디스크 중 무엇이 찼나 → 그다음에 코드를 본다.");
// TODO ⑤ (졸업): 현장 PC 에서 느려졌을 때 무엇부터 재나? 프로그램을 멈추지 않고 볼 수 있는 것은? (키워드: dotnet-counters, dotnet-trace)
// TODO ⑥ (졸업): NativeAOT 로 바꾸면 3번과 5번은 어떻게 달라지나? 대신 무엇을 못 쓰나?

static class Stats
{
    /// 작은 것부터 줄 세웠을 때 p% 번째 값
    public static double Percentile(double[] values, double p)
    {
        // TODO ①: 정렬한 복사본에서 올림(p ÷ 100 × 개수) 번째(1부터) 값을 돌려준다. 원본을 정렬해 버리면 무엇이 문제인가?
        return 0;
    }
    public static (double PausedMs, long Allocated) GcCost(Action work)
    {
        // TODO ②: work 앞뒤로 GC 가 멈춘 총 시간과 할당한 바이트의 차이를 구한다  (키워드: GC.GetTotalPauseDuration, GC.GetTotalAllocatedBytes)
        work(); return (0, 0);
    }
}

/// 앱은 재기만 한다. 어디로 보낼지는 모른다
sealed class LineMetrics
{
    public readonly Meter Meter = new("factory.line"); readonly Counter<long> count; readonly Histogram<double> duration;
    public LineMetrics() { count = Meter.CreateCounter<long>("inspections_total"); duration = Meter.CreateHistogram<double>("inspection_duration_ms"); }
    public void Record(double ms, string result)
    {
        // TODO ③: 개수는 result 꼬리표를 붙여 1 올리고, 시간은 히스토그램에 기록한다. 제품 번호를 꼬리표로 붙이면 왜 안 되나?
        _ = (count, duration);
    }
}

/// 재는 쪽과 따로 떨어져 듣는다. OpenTelemetry 가 하는 일의 축소판
sealed class Exporter : IDisposable
{
    static readonly double[] Limits = [20, 50, 100];
    readonly MeterListener listener = new(); readonly SortedDictionary<string, long> counts = []; readonly long[] buckets = new long[4]; double sum; readonly Lock gate = new();
    public Exporter(Meter meter)
    {
        listener.InstrumentPublished = (instrument, l) => { if (instrument.Meter == meter) l.EnableMeasurementEvents(instrument); };
        listener.SetMeasurementEventCallback<long>((instrument, value, tags, _) => { lock (gate) { string key = $"{instrument.Name}{{{string.Join(",", tags.ToArray().Select(t => $"{t.Key}=\"{t.Value}\""))}}}"; counts[key] = counts.GetValueOrDefault(key) + value; } });
        listener.SetMeasurementEventCallback<double>((_, value, _, _) => { lock (gate) { sum += value; int i = Array.FindIndex(Limits, l => value <= l); buckets[i < 0 ? 3 : i]++; } });
        listener.Start();
    }
    public string Text()
    {
        var text = new System.Text.StringBuilder();
        lock (gate)
        {
            foreach (var (key, value) in counts) text.Append($"{key} {value}\n");
            // TODO ④: 히스토그램 칸은 '그 값 이하의 누적 개수'다. le="20", "50", "100", "+Inf" 순서로 누적해서 쓰고, _sum 과 _count 도 쓴다
            _ = sum;
        }
        return text.ToString();
    }
    public void Dispose() => listener.Dispose();
}

static class Work
{
    [MethodImpl(MethodImplOptions.NoInlining)]
    public static double Inspect(int n) { double s = 0; for (int i = 1; i < n; i++) s += Math.Sqrt(i) * Math.Sin(i); return s; }
    public static void Frames(int count, bool reuse)
    {
        byte[]? kept = reuse ? new byte[1 << 20] : null; int sum = 0;
        for (int i = 0; i < count; i++) { var frame = kept ?? new byte[1 << 20]; frame[i] = 1; sum += frame[i]; }
        GC.KeepAlive(sum);
    }
}

static class Start
{
    public static double Measure()
    {
        var info = new ProcessStartInfo(Environment.ProcessPath!) { UseShellExecute = false };
        if (Path.GetFileNameWithoutExtension(info.FileName) == "dotnet") info.ArgumentList.Add(Environment.GetCommandLineArgs()[0]);
        info.ArgumentList.Add("--hello"); var clock = Stopwatch.StartNew();
        using var child = Process.Start(info)!; child.WaitForExit(); return clock.Elapsed.TotalMilliseconds;
    }
}
