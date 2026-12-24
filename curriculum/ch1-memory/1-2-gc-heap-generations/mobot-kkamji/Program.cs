// [깜지] Ch 1-2 GC 힙 & 세대 — 05-mobot 카메라 3대 프레임 수신으로 실습
// 원본: 포트폴리오09/05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs:427~502 (FramesAsync)
//       cam1·cam3·cam4 에서 매 15ms 마다 JPEG byte[] 를 받아 Decode(frame.Bytes) 한다. JPEG 1장 ≈ 100KB.
// 하는 법: TODO 를 위에서부터 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드는 된다)
using System.Buffers;
using System.Diagnostics;

Console.OutputEncoding = System.Text.Encoding.UTF8;

const int FrameBytes = 100 * 1024;
string[] cameras = ["cam1", "cam3", "cam4"];
const int Ticks = 4_000;   // 15ms × 4000 ≈ 1분

// 먼저 예상부터 적는다: ①②③ 중 Gen2 수거가 가장 많을 것은? 이유는? (85KB 를 떠올릴 것)
// 예상:

Console.WriteLine("방식                     | Gen0 | Gen1 | Gen2 | 총 할당     | 시간");
Console.WriteLine("-------------------------+------+------+------+-------------+-------");
Run("① 매번 new byte[] (원본)", NewArrayEachFrame);
Run("② ArrayPool 빌려 쓰고 반납", PooledFrame);
Run("③ 작은 객체 대량 (비교용)", SmallObjects);

void Run(string name, Func<long> body)
{
    // TODO ①: 측정 전에 GC 를 한 번 깨끗하게 돌린다 (Collect → WaitForPendingFinalizers → Collect)
    // TODO ②: 세대 0/1/2 의 수거 횟수와 지금까지 할당한 총 바이트를 저장한다  (키워드: CollectionCount, GetTotalAllocatedBytes)
    // TODO ③: Stopwatch 를 켜고 body() 를 실행한다
    // TODO ④: 차이값(수거 횟수, 할당 MB, ms)을 표 한 줄로 출력한다
}

long NewArrayEachFrame()
{
    var latest = new byte[cameras.Length][];   // 화면에 걸린 마지막 프레임 (Cam1/Cam3/Cam4 역할)
    long checksum = 0;
    // TODO ⑤: Ticks × 카메라 수 만큼 돌며
    //         - 프레임마다 FrameBytes 크기 새 배열을 만든다   ← 원본 LiveFrameAsync 와 같은 동작
    //         - FakeReceive 로 채우고, FakeDecode 결과를 checksum 에 더하고
    //         - latest[c] 에 넣는다 (이전 프레임은 어떻게 되나?)
    return checksum;
}

long PooledFrame()
{
    var pool = ArrayPool<byte>.Shared;
    long checksum = 0;
    // TODO ⑥: 같은 횟수를 돌며
    //         - pool 에서 FrameBytes 이상 배열을 빌린다 (실제 길이가 더 클 수 있다 → 쓸 길이만큼 Span 으로 자른다)
    //         - 받고, 디코드하고
    //         - 예외가 나도 반드시 반납되게 한다 (키워드: try / finally)
    return checksum;
}

long SmallObjects()
{
    long checksum = 0;
    // TODO ⑦: Ticks × 카메라 수 × 50 번, 256바이트짜리 배열을 만들고 첫 바이트만 써서 checksum 에 더한다
    return checksum;
}

static void FakeReceive(Span<byte> buffer, int tick, int camera)
{
    buffer[0] = 0xFF; buffer[1] = 0xD8;
    buffer[2] = (byte)tick; buffer[3] = (byte)camera;
    buffer[^1] = 0xD9;
}

static long FakeDecode(ReadOnlySpan<byte> jpeg) => jpeg[0] + jpeg[2] + jpeg[3] + jpeg[^1];

// TODO ⑧ (졸업): 결과표를 보고, 키오스크/대시보드가 하루 종일 돌면 메모리가 느는 원인 후보 3개를 여기 적는다
