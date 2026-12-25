// [깜지] Ch 6-1 CPU↔GPU 복사 — 05-mobot 검사: 영상을 GPU 로 올리고 내리는 값
// 원본: 05-mobot/server/mobot/assembly_vision/inspection.py   providers=["CPUExecutionProvider"] 로 CPU 에서만 추론한다
//       GPU 로 옮긴다면 이 복사 시간이 새로 든다. 그 값을 재는 실습이다.
// GPU 가 없으면 ILGPU 의 CPU 장치로 돈다. 그때 나오는 숫자는 GPU 가 아니라 메모리 복사 속도다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
using System.Diagnostics;
using ILGPU;
using ILGPU.Runtime;

Console.OutputEncoding = System.Text.Encoding.UTF8;
using var context = Context.CreateDefault();
using var accelerator = context.GetPreferredDevice(preferCPU: false).CreateAccelerator(context);
bool realGpu = accelerator.AcceleratorType != AcceleratorType.CPU;
Console.WriteLine($"장치: {accelerator.Name} ({accelerator.AcceleratorType}){(realGpu ? "" : "  ← 실제 GPU 아님")}\n");

// ── 1. 크기별 복사 시간 ──────────────────────────────────────────────
Console.WriteLine("1. 올리기·내리기 (계산 없이, 여러 번 중 가운데 값)");
Console.WriteLine("       크기 |  올리기 us |  내리기 us | 올리기 GB/s | 내용");
var measured = new List<(double Bytes, double Us)>();
Transfer.Measure(accelerator, 4096);                            // 첫 번째는 준비 시간이 섞이므로 버린다
foreach (int size in new[] { 1 << 10, 1 << 14, 1 << 18, 640 * 640 * 3 * 4, 1 << 24 })
{
    var (up, down, same) = Transfer.Measure(accelerator, size);
    measured.Add((size, up));
    Console.WriteLine($"   {size / 1024.0,6:N0}KB | {up,10:F1} | {down,10:F1} | {(up > 0 ? size / up / 1000 : 0),11:F1} | {(same ? "같음" : "다름!")}{(size == 640 * 640 * 3 * 4 ? "  (640×640 RGB float, YOLO 입력 한 장)" : "")}");
}

// ── 2. 고정 비용 + 크기에 비례하는 비용 ──────────────────────────────
var (fixedUs, gbPerSecond) = Transfer.Fit(measured[0], measured[^1]);
Console.WriteLine($"\n2. 시간 = 고정 비용 + 크기 ÷ 속도 → 이 장치는 고정 {fixedUs:F1}us, 속도 {gbPerSecond:F1}GB/s");

// ── 3. 언제 GPU 가 이득인가 ──────────────────────────────────────────
Console.WriteLine("\n3. 가정한 GPU 로 계산해 보기 (왕복 고정 20us, 복사 12GB/s, CPU 계산 1바이트에 0.25ns, GPU 계산은 그 1/20)");
foreach (int size in new[] { 1 << 10, 1 << 14, 1 << 18, 1 << 22 })
{
    var (cpu, gpu) = Offload.Estimate(size, overheadUs: 20, copyGBps: 12, cpuNsPerByte: 0.25, speedup: 20);
    Console.WriteLine($"   {size / 1024,5}KB: CPU {cpu,7:F1}us, GPU {gpu,7:F1}us → {(gpu < cpu ? "GPU" : "CPU")}");
}
Console.WriteLine("   (3번은 측정이 아니라 식에 넣은 값이다. 내 장비의 값으로 바꿔 넣어 본다)");
Console.WriteLine("\n→ 작은 데이터는 고정 비용이 계산 시간보다 커서 GPU 가 더 느리다. 작은 것은 모아서 한 번에 보낸다.");
// TODO ⑥ (졸업): 메모리 피닝(페이지 고정)을 하면 왜 복사가 빨라지나? 너무 많이 고정하면 무엇이 나빠지나?
// TODO ⑦ (졸업): 결과를 다시 GPU 가 쓸 거라면, 매번 CPU 로 내리지 않으려면 어떻게 하나?

static class Transfer
{
    public static (double UpUs, double DownUs, bool Same) Measure(Accelerator accelerator, int size)
    {
        var source = new byte[size]; new Random(1).NextBytes(source); var back = new byte[size];
        var ups = new List<double>(); var downs = new List<double>();
        // TODO ①: 장치에 size 바이트 버퍼를 잡는다. using 을 쓴다. 빼먹으면 GPU 메모리는 어떻게 되나?  (키워드: accelerator.Allocate1D<byte>)
        for (int i = 0; i < 15; i++)
        {
            var clock = Stopwatch.StartNew();
            // TODO ②: 올린다(CopyFromCPU). 정말 끝난 시간을 재려면 Synchronize 까지 기다린다
            ups.Add(clock.Elapsed.TotalMicroseconds); clock.Restart();
            // TODO ③: back 으로 내린다(CopyToCPU). 역시 Synchronize 까지 기다린다
            downs.Add(clock.Elapsed.TotalMicroseconds);
        }
        ups.Sort(); downs.Sort();
        return (ups[7], downs[7], source.AsSpan().SequenceEqual(back));
    }

    /// 두 점(작은 크기, 큰 크기)을 지나는 직선으로 고정 비용과 속도를 구한다
    public static (double FixedUs, double GBps) Fit((double Bytes, double Us) small, (double Bytes, double Us) large)
    {
        // TODO ④: 기울기(us/바이트) → 절편(고정 비용) → GB/s 로 바꾼다. 1바이트/us 는 0.001GB/s 다
        return (0, 0);
    }
}

static class Offload
{
    public static (double CpuUs, double GpuUs) Estimate(int bytes, double overheadUs, double copyGBps, double cpuNsPerByte, double speedup)
    {
        double cpu = bytes * cpuNsPerByte / 1000;
        // TODO ⑤: GPU = 고정 비용 + 올리기·내리기(2번) + 계산(cpu ÷ speedup)
        return (cpu, 0);
    }
}
