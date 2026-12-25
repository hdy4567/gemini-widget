// [정답] Ch 8-1 카메라 인터페이스·트리거 — 05-mobot 비전: SDK 를 붙이기 전에 가짜 카메라부터
// 원본: 05-mobot/server/mobot/factory_v1/vision.py   cv2.VideoCapture(index, ...) 로 웹캠을 연다
//       원본은 웹캠이라 산업용 카메라 SDK 나 하드웨어 트리거는 쓰지 않았다. 여기 카메라는 모두 가짜다.
// ICamera 뒤에 두면 나중에 실제 SDK 를 '같은 인터페이스의 다른 구현'으로 끼울 수 있다.
// 실행: dotnet run -c Release
using System.Threading.Channels;

Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 카메라를 고르기 전에 하는 계산 ────────────────────────────────
Console.WriteLine("1. 광학 계산 (시야 100mm, 가로 2000px, 물체 속도 200mm/s)");
double mmPerPixel = Optics.MmPerPixel(100, 2000);
Console.WriteLine($"   분해능 {mmPerPixel:F3} mm/px");
Console.WriteLine($"   1ms 노출이면 {Optics.BlurPixels(200, 1000, mmPerPixel):F1}px 번짐, 0.5px 이하로 하려면 {Optics.MaxExposureUs(200, 0.5, mmPerPixel):F0}us 이하");
Console.WriteLine($"   2448×2048 흑백 8비트를 실효 115MB/s(GigE)로 보내면 초당 최대 {Optics.MaxFps(2448, 2048, 1, 115e6):F1}장");

// ── 2. 소프트웨어 트리거로 한 장씩: 노출과 게인 ──────────────────────
Console.WriteLine("\n2. 노출·게인을 바꿔 촬영 (요청 값과 실제 적용 값이 다를 수 있다)");
using (ICamera camera = new FakeCamera())
{
    var grabber = new Grabber(camera, timeoutMs: 100);
    foreach (var (exposure, gain) in new[] { (123.0, 1.0), (1000.0, 1.0), (123.0, 8.0), (99_999.0, 1.0) })
    {
        var actual = camera.Configure(exposure, gain);
        var frame = await grabber.CaptureAsync();
        var (mean, noise, saturated) = Stats(frame!);
        Console.WriteLine($"   요청 {exposure,6:F0}us ×{gain} → 적용 {actual.ExposureUs,5:F0}us ×{actual.Gain} | 평균 밝기 {mean,5:F1}, 잡음 {noise,4:F1}, 하얗게 날아간 픽셀 {saturated,3:P0}");
    }
}

// ── 3. 일부러 고장 내기 ───────────────────────────────────────────────
Console.WriteLine("\n3. 고장 주입 (제한 시간 100ms, 다시 찍기 최대 2번)");
foreach (var (name, faults) in new (string, Fault[])[]
{
    ("정상", []),
    ("패킷 유실 1번", [Fault.LostPacket]),
    ("응답이 115ms 걸림", [Fault.Late]),
    ("계속 유실", [Fault.LostPacket, Fault.LostPacket, Fault.LostPacket]),
    ("케이블 빠짐", [Fault.Unplugged]),
})
{
    using ICamera camera = new FakeCamera(faults);
    camera.Configure(500, 1);
    var grabber = new Grabber(camera, timeoutMs: 100);
    var frame = await grabber.CaptureAsync();
    Console.WriteLine($"   {name}: {(frame is null ? "실패 → 알람, 이 제품은 판정하지 않는다" : $"{frame.Id}번 프레임 사용")} | {string.Join(" → ", grabber.Log)}");
}
Console.WriteLine("\n→ 패킷이 빠진 영상도 '영상'으로 도착한다. 확인하지 않으면 검은 줄을 불량으로 판정한다.");
Console.WriteLine("→ 게인은 밝기와 잡음을 함께 키운다. 노출은 번짐을, 조명은 비용과 열을 대가로 낸다.");

static (double Mean, double Noise, double Saturated) Stats(Frame f)
{
    double mean = f.Pixels.Average(p => (double)p);
    // 같은 밝기여야 하는 첫 줄의 표준편차를 잡음으로 본다
    var row = f.Pixels.Take(f.Width).Select(p => (double)p).ToArray(); double m = row.Average();
    return (mean, Math.Sqrt(row.Average(p => (p - m) * (p - m))), f.Pixels.Count(p => p == 255) / (double)f.Pixels.Length);
}

static class Optics
{
    public static double MmPerPixel(double fieldMm, int pixels) => fieldMm / pixels;
    public static double BlurPixels(double mmPerSecond, double exposureUs, double mmPerPixel) => mmPerSecond * exposureUs / 1e6 / mmPerPixel;
    public static double MaxExposureUs(double mmPerSecond, double blurPixels, double mmPerPixel) => blurPixels * mmPerPixel / mmPerSecond * 1e6;
    public static double MaxFps(int width, int height, int bytesPerPixel, double bytesPerSecond) => bytesPerSecond / ((double)width * height * bytesPerPixel);
}

sealed record Frame(int Id, int Width, int Height, byte[] Pixels, int MissingPackets);
enum Fault { LostPacket, Late, Unplugged }

interface ICamera : IDisposable
{
    (double ExposureUs, double Gain) Configure(double exposureUs, double gain);   // 실제로 적용된 값을 돌려준다
    void SoftwareTrigger();
    event Action<Frame>? FrameArrived;      // 카메라 스레드에서 불린다. 여기서 오래 일하면 다음 프레임을 놓친다
    event Action? Disconnected;
}

/// 촬영 한 번을 책임진다: 트리거 → 기다림 → 검사 → 필요하면 다시
sealed class Grabber
{
    readonly ICamera camera; readonly int timeoutMs; int expected; volatile bool connected = true;
    readonly Channel<Frame> arrived = Channel.CreateBounded<Frame>(new BoundedChannelOptions(4) { FullMode = BoundedChannelFullMode.DropOldest });
    public List<string> Log = [];

    public Grabber(ICamera camera, int timeoutMs)
    {
        this.camera = camera; this.timeoutMs = timeoutMs;
        camera.FrameArrived += frame => arrived.Writer.TryWrite(frame);
        camera.Disconnected += () => { connected = false; arrived.Writer.TryComplete(); };
    }

    public async Task<Frame?> CaptureAsync()
    {
        for (int attempt = 0; attempt < 3; attempt++)
        {
            if (!connected) { Log.Add("연결 끊김"); return null; }
            expected++;
            camera.SoftwareTrigger();
            using var limit = new CancellationTokenSource(timeoutMs);
            try
            {
                Frame frame;
                do
                {
                    frame = await arrived.Reader.ReadAsync(limit.Token);
                    if (frame.Id < expected) Log.Add($"{frame.Id}번은 늦게 온 옛 프레임이라 버림");
                } while (frame.Id < expected);
                if (frame.MissingPackets == 0) return frame;
                Log.Add($"{frame.Id}번 패킷 {frame.MissingPackets}개 유실");
            }
            catch (OperationCanceledException) { Log.Add($"{expected}번 시간 초과"); }
            catch (ChannelClosedException) { }        // 끊긴 것. 반복문 처음에서 처리한다
        }
        return null;
    }
}

/// 실제 카메라 대신 쓰는 구현. 밝기 = 장면 × 노출 × 게인, 잡음도 게인만큼 커진다
sealed class FakeCamera(params Fault[] faults) : ICamera
{
    const int Width = 64, Height = 64, PacketBytes = 512;
    readonly Queue<Fault> script = new(faults); readonly Random random = new(1);
    double exposure = 100, gain = 1; int id; volatile bool open = true;
    public event Action<Frame>? FrameArrived;
    public event Action? Disconnected;

    public (double, double) Configure(double exposureUs, double newGain)
    {
        exposure = Math.Round(Math.Clamp(exposureUs, 20, 10_000) / 10) * 10;
        gain = Math.Clamp(newGain, 1, 16);
        return (exposure, gain);
    }

    public void SoftwareTrigger()
    {
        int frameId = ++id; Fault? fault = script.TryDequeue(out var f) ? f : null;
        _ = Task.Run(async () =>
        {
            if (fault == Fault.Unplugged) { open = false; Disconnected?.Invoke(); return; }
            await Task.Delay(fault == Fault.Late ? 115 : 30);
            var pixels = new byte[Width * Height];
            for (int i = 0; i < pixels.Length; i++)
            {
                double scene = 0.02 + 0.10 * (i / Width) / Height;                         // 아래로 갈수록 밝은 장면
                double noise = (random.NextDouble() + random.NextDouble() - 1) * 3 * gain;
                pixels[i] = (byte)Math.Clamp(scene * exposure * gain + 4 * gain + noise, 0, 255);
            }
            int missing = fault == Fault.LostPacket ? 2 : 0;
            pixels.AsSpan(pixels.Length / 2, missing * PacketBytes).Clear();                // 빠진 패킷은 검은 줄로 남는다
            if (open) FrameArrived?.Invoke(new(frameId, Width, Height, pixels, missing));
        });
    }
    public void Dispose() => open = false;
}
