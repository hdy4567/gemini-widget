// [깜지] 상부 ⑤ AI 추론 — 05-mobot 검사: ONNX 모델을 C# 에서 부르고, 없으면 물러설 곳 만들기
// 원본: 05-mobot/server/mobot/assembly_vision/inspection.py   OnnxDetector: 입력·출력 모양을 먼저 확인하고 providers=["CPUExecutionProvider"] 로 연다
//       원본의 best.onnx(부품 8종 검출)는 팀원이 학습했고 여기에 없다. 대신 긁힘을 찾는 작은 모델을 코드로 만든다.
// 모델: 3×3 라플라시안 합성곱 → 절댓값 → 가장 큰 값. 학습한 모델이 아니다. 실행은 진짜 ONNX Runtime 이 한다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
using System.Diagnostics;
using System.Text;
using Microsoft.ML.OnnxRuntime;

Console.OutputEncoding = Encoding.UTF8;
byte[] model = TinyModel.Build();
Console.WriteLine($"모델 {model.Length}바이트를 메모리에서 바로 연다\n");

// ── 1. 장치 고르기: 있으면 GPU, 없으면 CPU ───────────────────────────
Console.WriteLine("1. 실행 장치");
using var detector = new Detector(model, preferGpu: true);
Console.WriteLine($"   {detector.Device}\n   입력 {detector.InputShape}, 이 패키지가 지원하는 장치 {string.Join(", ", OrtEnv.Instance().GetAvailableProviders())}");

// ── 2. 추론 결과 확인 ────────────────────────────────────────────────
Console.WriteLine("\n2. 64×64 표면 영상 4장 (긁힘 기준 0.5)");
var images = new[] { ("깨끗함", Surface(0)), ("옅은 긁힘", Surface(0.15f)), ("뚜렷한 긁힘", Surface(0.6f)), ("밝기만 다름", Surface(0, bright: 0.3f)) };
foreach (var (name, image) in images)
{ float score = detector.Score([image])[0]; Console.WriteLine($"   {name} → 점수 {score:F3} {(score > 0.5 ? "NG" : "OK")}, 직접 계산과 차이 {Math.Abs(score - ByHand(image)):F6}"); }

// ── 3. 한 장씩 vs 묶어서 ─────────────────────────────────────────────
Console.WriteLine("\n3. 128장 처리");
var many = Enumerable.Range(0, 128).Select(i => Surface(i % 2 * 0.6f)).ToArray(); detector.Score(many); detector.Score([many[0]]);
var clock = Stopwatch.StartNew(); var one = many.Select(m => detector.Score([m])[0]).ToArray(); double single = clock.Elapsed.TotalMilliseconds;
clock.Restart(); var together = detector.Score(many); double batch = clock.Elapsed.TotalMilliseconds;
Console.WriteLine($"   한 장씩 {single:F1}ms, 한꺼번에 {batch:F1}ms, 결과 같음 {one.SequenceEqual(together)}");
Console.WriteLine($"   대신 묶으면 첫 장은 {many.Length}장이 모일 때까지 기다린다 → 한 개씩 지나가는 검사에는 한 장씩");

// ── 4. 잘못된 입력 ───────────────────────────────────────────────────
Console.WriteLine("\n4. 크기가 다른 영상");
try { detector.Score([new float[32 * 32]]); Console.WriteLine("   그냥 통과 (위험)"); } catch (ArgumentException e) { Console.WriteLine($"   {e.Message}"); }
Console.WriteLine("\n→ 장치를 못 열면 CPU 로 물러서되, 반드시 기록한다. 조용히 느려지면 택트 타임을 놓친 이유를 찾지 못한다.");
// TODO ⑥ (졸업): GPU 드라이버가 없으면 어떻게 되나? CPU 로 바꿨을 때 결과 값이 완전히 같을까?
// TODO ⑦ (졸업): 표로 정리한다: ONNX Runtime 이 쓰는 SIMD(2-1), GPU 복사(6-1), 스레드(2-2)는 각각 어디에 해당하나?

static float[] Surface(float scratch, float bright = 0)
{
    var p = new float[Detector.Size * Detector.Size];
    for (int y = 0; y < Detector.Size; y++) for (int x = 0; x < Detector.Size; x++) p[y * Detector.Size + x] = 0.4f + bright + 0.002f * x + (y == 30 && x is > 10 and < 50 ? scratch : 0);
    return p;
}
static float ByHand(float[] p)
{
    int n = Detector.Size; float max = 0;
    for (int y = 1; y < n - 1; y++) for (int x = 1; x < n - 1; x++)
        max = Math.Max(max, Math.Abs(4 * p[y * n + x] - p[y * n + x - 1] - p[y * n + x + 1] - p[(y - 1) * n + x] - p[(y + 1) * n + x]));
    return max;
}

sealed class Detector : IDisposable
{
    public const int Size = 64;
    readonly InferenceSession session; public string Device { get; private set; } = "?";
    public string InputShape => string.Join("×", session.InputMetadata["image"].Dimensions.Select(d => d < 0 ? "N" : d.ToString()));
    public Detector(byte[] model, bool preferGpu)
    {
        session = Open(model, preferGpu);
        // TODO ①: 원본처럼 입력 모양을 먼저 확인한다: 이름 "image", 4차원, 마지막 두 값이 Size. 아니면 InvalidDataException  (키워드: InputMetadata, Dimensions)
    }
    InferenceSession Open(byte[] model, bool preferGpu)
    {
        if (preferGpu)
        {
            // TODO ②: SessionOptions 에 CUDA 를 붙여 열어 본다. 이 패키지나 드라이버에 없으면 예외가 난다. 잡아서 이유를 Device 에 남기고 CPU 로 넘어간다  (키워드: AppendExecutionProvider_CUDA)
        }
        if (Device == "?") Device = "CPU";
        using var cpu = new SessionOptions { IntraOpNumThreads = 2 };
        return new InferenceSession(model, cpu);
    }
    public float[] Score(float[][] images)
    {
        // TODO ③: 영상마다 픽셀 수가 Size×Size 인지 확인한다. 아니면 ArgumentException
        // TODO ④: 모든 영상을 배열 하나에 이어 붙여 [N,1,Size,Size] 텐서로 만든다  (키워드: OrtValue.CreateTensorValueFromMemory)
        // TODO ⑤: session.Run 으로 "score" 를 받아 영상마다 하나씩 돌려준다. OrtValue 와 결과는 using 으로 바로 놓아 준다. 왜 GC 에 맡기면 안 되나?
        return new float[images.Length];
    }
    public void Dispose() => session.Dispose();
}

/// ONNX 파일은 Protobuf 다(상부 ⑥). 필요한 칸만 직접 쓴다. 고치지 않는다
static class TinyModel
{
    public static byte[] Build()
    {
        float[] kernel = [0, -1, 0, -1, 4, -1, 0, -1, 0]; var raw = new byte[36]; Buffer.BlockCopy(kernel, 0, raw, 0, 36);
        byte[] weights = [.. Int(1, 1), .. Int(1, 1), .. Int(1, 3), .. Int(1, 3), .. Int(2, 1), .. Text(8, "W"), .. Bytes(9, raw)];
        byte[] graph = [.. Node("Conv", ["image", "W"], "edges"), .. Node("Abs", ["edges"], "strength"), .. Node("GlobalMaxPool", ["strength"], "score"),
            .. Text(2, "scratch"), .. Bytes(5, weights), .. Bytes(11, Value("image", 64)), .. Bytes(12, Value("score", 1))];
        return [.. Int(1, 8), .. Text(2, "curriculum"), .. Bytes(7, graph), .. Bytes(8, [.. Text(1, ""), .. Int(2, 13)])];
    }
    static byte[] Node(string op, string[] inputs, string output) => Bytes(1, [.. inputs.SelectMany(i => Text(1, i)), .. Text(2, output), .. Text(4, op)]);
    static byte[] Value(string name, int size)
    {
        byte[] shape = [.. Bytes(1, Text(2, "N")), .. Bytes(1, Int(1, 1)), .. Bytes(1, Int(1, size)), .. Bytes(1, Int(1, size))];
        return [.. Text(1, name), .. Bytes(2, Bytes(1, [.. Int(1, 1), .. Bytes(2, shape)]))];
    }
    static byte[] Varint(int v) { var b = new List<byte>(); for (; v > 127; v >>= 7) b.Add((byte)(v & 127 | 128)); b.Add((byte)v); return [.. b]; }
    static byte[] Int(int field, int v) => [.. Varint(field << 3), .. Varint(v)];
    static byte[] Bytes(int field, byte[] v) => [.. Varint(field << 3 | 2), .. Varint(v.Length), .. v];
    static byte[] Text(int field, string v) => Bytes(field, Encoding.UTF8.GetBytes(v));
}
