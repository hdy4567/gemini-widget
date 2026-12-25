// [정답] Ch 6-2 GPU 계산 — 05-mobot 검사 전처리: 픽셀 40만 개를 한꺼번에
// 원본: 05-mobot/server/mobot/assembly_vision/inspection.py   640×640 영상을 0~1 float 로 바꿔 모델에 넣는다
//       원본은 numpy(CPU)로 한다. 여기서는 같은 계산을 for 문·SIMD·GPU 커널로 만들어 결과가 같은지 비교한다.
// GPU 가 없으면 ILGPU 의 CPU 장치로 돈다. 그 시간은 GPU 성능이 아니다. 결과가 같은지와 쓰는 순서를 배운다.
// 실행: dotnet run -c Release
using System.Diagnostics;
using System.Numerics;
using ILGPU;
using ILGPU.Runtime;

Console.OutputEncoding = System.Text.Encoding.UTF8;
using var context = Context.CreateDefault();
using var accelerator = context.GetPreferredDevice(preferCPU: false).CreateAccelerator(context);
Console.WriteLine($"장치: {accelerator.Name} ({accelerator.AcceleratorType}){(accelerator.AcceleratorType == AcceleratorType.CPU ? "  ← 실제 GPU 아님, 시간은 참고하지 않는다" : "")}");

// ── 1. 같은 계산 세 가지: 결과 = 픽셀 × 배율 + 더하기 ─────────────────
const float Scale = 1f / 255, Offset = -0.5f;
var pixels = new float[640 * 640 + 3]; for (int i = 0; i < pixels.Length; i++) pixels[i] = i * 31 % 256;
var expected = Cpu.Loop(pixels, Scale, Offset);
Console.WriteLine($"\n1. 픽셀 {pixels.Length:N0}개");
Report("for 문", () => Cpu.Loop(pixels, Scale, Offset));
Report("SIMD", () => Cpu.Simd(pixels, Scale, Offset));
using (var gpu = new GpuNormalizer(accelerator, pixels.Length)) Report("커널", () => gpu.Run(pixels, Scale, Offset));

// ── 2. 이웃을 보는 계산: 가장자리에서 배열 밖을 읽지 않기 ────────────
Console.WriteLine("\n2. 3칸 평균 (이웃을 읽는 커널)");
float[] line = [0, 0, 9, 0, 0, 30];
Console.WriteLine($"   입력 {string.Join(" ", line)}\n   결과 {string.Join(" ", GpuBlur.Run(accelerator, line).Select(v => v.ToString("0.#")))}   (정답 0 3 3 3 10 20)");
Console.WriteLine("\n→ 커널은 '원소 하나를 처리하는 함수'다. 반복문은 장치가 대신 돌리고, 순서는 정해져 있지 않다.");
Console.WriteLine("→ GPU 는 배열 밖을 읽어도 예외를 던지지 않는 것이 보통이다. 인덱스를 직접 안으로 제한한다.");

void Report(string name, Func<float[]> work)
{
    for (int i = 0; i < 20; i++) work();
    var clock = Stopwatch.StartNew(); float[] result = work(); double ms = clock.Elapsed.TotalMilliseconds;
    float worst = result.Length != expected.Length ? float.NaN : result.Zip(expected, (a, b) => Math.Abs(a - b)).Max();
    Console.WriteLine($"   {name,-5} {ms,6:F2} ms, for 문과 가장 큰 차이 {worst:0.#######} → {(worst < 1e-6f ? "일치" : "불일치")}");
}

static class Cpu
{
    public static float[] Loop(float[] x, float scale, float offset)
    { var y = new float[x.Length]; for (int i = 0; i < x.Length; i++) y[i] = x[i] * scale + offset; return y; }
    public static float[] Simd(float[] x, float scale, float offset)
    {
        var y = new float[x.Length];
        int i = 0, width = Vector<float>.Count; var s = new Vector<float>(scale); var o = new Vector<float>(offset);
        for (; i <= x.Length - width; i += width) (new Vector<float>(x, i) * s + o).CopyTo(y, i);
        for (; i < x.Length; i++) y[i] = x[i] * scale + offset;
        return y;
    }
}

/// 커널과 버퍼를 한 번만 만들고 계속 쓴다. 매번 만들면 컴파일·할당 시간이 계산보다 길다
sealed class GpuNormalizer : IDisposable
{
    readonly Accelerator accelerator; readonly MemoryBuffer1D<float, Stride1D.Dense> input, output;
    readonly Action<Index1D, ArrayView<float>, ArrayView<float>, float, float> kernel;

    static void Kernel(Index1D i, ArrayView<float> x, ArrayView<float> y, float scale, float offset)
    {
        y[i] = x[i] * scale + offset;
    }
    public GpuNormalizer(Accelerator accelerator, int length)
    {
        this.accelerator = accelerator;
        input = accelerator.Allocate1D<float>(length); output = accelerator.Allocate1D<float>(length);
        kernel = accelerator.LoadAutoGroupedStreamKernel<Index1D, ArrayView<float>, ArrayView<float>, float, float>(Kernel);
    }
    public float[] Run(float[] x, float scale, float offset)
    {
        input.CopyFromCPU(x);
        kernel((int)input.Length, input.View, output.View, scale, offset);      // 큐에 넣기만 한다. 아직 끝난 것이 아니다
        accelerator.Synchronize();
        return output.GetAsArray1D();
    }
    public void Dispose() { input.Dispose(); output.Dispose(); }
}

static class GpuBlur
{
    static void Kernel(Index1D i, ArrayView<float> x, ArrayView<float> y)
    {
        int left = i > 0 ? i - 1 : 0, last = (int)x.Length - 1, right = i < last ? i + 1 : last;
        y[i] = (x[left] + x[i] + x[right]) / 3;
    }
    public static float[] Run(Accelerator accelerator, float[] x)
    {
        using var input = accelerator.Allocate1D(x); using var output = accelerator.Allocate1D<float>(x.Length);
        var kernel = accelerator.LoadAutoGroupedStreamKernel<Index1D, ArrayView<float>, ArrayView<float>>(Kernel);
        kernel(x.Length, input.View, output.View); accelerator.Synchronize();
        return output.GetAsArray1D();
    }
}
