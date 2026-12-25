// [정답] Ch 1-2 GC 힙 & 세대 — 05-mobot 카메라 3대 프레임 수신으로 실습
// 원본: 포트폴리오09/05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs:427~502 (FramesAsync)
//       cam1·cam3·cam4 에서 매 15ms 마다 JPEG byte[] 를 받아 Decode(frame.Bytes) 한다.
//       JPEG 1장 ≈ 100KB → 85KB(LOH 경계)를 넘으므로 받을 때마다 '큰 객체 힙'에 새 배열이 생긴다.
// 실행: dotnet run -c Release
using System.Buffers;
using System.Diagnostics;

Console.OutputEncoding = System.Text.Encoding.UTF8;

const int FrameBytes = 100 * 1024;           // JPEG 한 장 크기
string[] cameras = ["cam1", "cam3", "cam4"]; // CAM2 는 이 라인에서 안 씀 (원본 주석과 같음)
const int Ticks = 4_000;                     // 15ms × 4000 ≈ 1분 동안 스트리밍한 양

Console.WriteLine($"카메라 {cameras.Length}대 × {Ticks:N0}프레임 × {FrameBytes / 1024}KB (≈ 1분 스트리밍)\n");
Console.WriteLine("방식                     | Gen0 | Gen1 | Gen2 | 총 할당     | 시간");
Console.WriteLine("-------------------------+------+------+------+-------------+-------");

Run("① 매번 new byte[] (원본)", NewArrayEachFrame);
Run("② ArrayPool 빌려 쓰고 반납", PooledFrame);
Run("③ 작은 객체 대량 (비교용)", SmallObjects);

Console.WriteLine("\n→ ①은 LOH 할당이 Gen2 수거를 계속 부른다. Gen2 는 전체 힙을 훑으므로 UI 가 순간 멈출 수 있다.");
Console.WriteLine("→ ②는 같은 배열을 돌려 써서 할당이 거의 0. 대신 Return 을 빼먹으면 풀이 비고, 반납 뒤에 또 쓰면 남의 프레임을 덮어쓴다.");

void Run(string name, Func<long> body)
{
    GC.Collect(); GC.WaitForPendingFinalizers(); GC.Collect();
    int g0 = GC.CollectionCount(0), g1 = GC.CollectionCount(1), g2 = GC.CollectionCount(2);
    long allocated = GC.GetTotalAllocatedBytes(precise: true);
    var sw = Stopwatch.StartNew();

    long checksum = body();

    sw.Stop();
    allocated = GC.GetTotalAllocatedBytes(precise: true) - allocated;
    Console.WriteLine($"{name,-24} | {GC.CollectionCount(0) - g0,4} | {GC.CollectionCount(1) - g1,4} | {GC.CollectionCount(2) - g2,4} | {allocated / 1024.0 / 1024,8:N1} MB | {sw.ElapsedMilliseconds,4} ms  (chk {checksum % 1000})");
}

// ① 원본 방식: LiveFrameAsync 가 응답마다 새 byte[] 를 돌려준다
long NewArrayEachFrame()
{
    var latest = new byte[cameras.Length][];   // 화면에 걸려 있는 마지막 프레임(Cam1/Cam3/Cam4 속성 역할)
    long checksum = 0;
    for (int t = 0; t < Ticks; t++)
        for (int c = 0; c < cameras.Length; c++)
        {
            var bytes = new byte[FrameBytes];  // ← 여기서 매번 LOH 할당
            FakeReceive(bytes, t, c);
            checksum += FakeDecode(bytes);
            latest[c] = bytes;                 // 이전 프레임은 이제 가비지
        }
    return checksum;
}

// ② 풀 방식: 수신 버퍼를 빌리고, 디코드가 끝나면 반납
long PooledFrame()
{
    var pool = ArrayPool<byte>.Shared;
    long checksum = 0;
    for (int t = 0; t < Ticks; t++)
        for (int c = 0; c < cameras.Length; c++)
        {
            byte[] rented = pool.Rent(FrameBytes);   // 128KB 짜리가 나올 수 있다 → 길이는 FrameBytes 로 따로 들고 다님
            try
            {
                var frame = rented.AsSpan(0, FrameBytes);
                FakeReceive(frame, t, c);
                checksum += FakeDecode(frame);       // WPF 라면 여기서 BitmapImage 로 복사 + Freeze 까지 끝낸다
            }
            finally { pool.Return(rented); }         // 예외가 나도 반드시 반납
        }
    return checksum;
}

// ③ 85KB 미만의 작은 객체 — Gen0 에서 금방 치워진다
long SmallObjects()
{
    long checksum = 0;
    for (int i = 0; i < Ticks * cameras.Length * 50; i++)
    {
        var status = new byte[256];   // 상태 문자열·DTO 크기 정도
        status[0] = (byte)i;
        checksum += status[0];
    }
    return checksum;
}

static void FakeReceive(Span<byte> buffer, int tick, int camera)
{
    buffer[0] = 0xFF; buffer[1] = 0xD8;              // JPEG 시작 표식(SOI)
    buffer[2] = (byte)tick; buffer[3] = (byte)camera;
    buffer[^1] = 0xD9;
}

static long FakeDecode(ReadOnlySpan<byte> jpeg) => jpeg[0] + jpeg[2] + jpeg[3] + jpeg[^1];
