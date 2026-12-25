// [정답] Ch 1-3·1-4 비관리·제로카피 — 05-mobot 카메라 프레임 묶음을 '복사' vs '빌려 보기'로 자르기
// 원본: 포트폴리오09/05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardInspection.cs:225 (DecodeInspectionPhoto)
//       using var stream = new MemoryStream(bytes, writable: false);   ← 배열 전체를 받는 형태
//       04-moblekurly 의 CctvReceiver.cpp 도 수신 버퍼에서 패킷을 잘라 쓰는 같은 문제를 푼다.
// 상황: 서버가 cam1·cam3·cam4 프레임을 한 응답에 묶어 보낸다고 가정
//       [카메라 번호 1B][길이 4B, 리틀엔디언][JPEG 바이트 …] × 3
// 실행: dotnet run -c Release
using System.Buffers.Binary;
using System.Diagnostics;

Console.OutputEncoding = System.Text.Encoding.UTF8;

byte[] bundle = BuildBundle([1, 3, 4], frameBytes: 100 * 1024);
const int Rounds = 2_000;

Console.WriteLine($"묶음 {bundle.Length / 1024}KB 를 {Rounds:N0}번 잘라 3장씩 꺼냄\n");
Console.WriteLine("방식                         | 이 스레드 할당 | 시간");
Console.WriteLine("-----------------------------+----------------+------");

Measure("① byte[] 복사 (소유)", () => { long s = 0; foreach (var f in SplitByCopy(bundle)) s += f.Jpeg[^1]; return s; });
Measure("② Span 슬라이스 (빌려 보기)", () => { long s = 0; SplitBySpan(bundle, (cam, jpeg) => s += jpeg[^1]); return s; });
Measure("③ MemoryStream(버퍼,오프셋,길이)", () =>
{
    long s = 0;
    SplitByOffset(bundle, (cam, offset, length) =>
    {
        // 디코더가 Stream 을 원할 때: 배열을 복사하지 않고 구간만 감싼다
        using var stream = new MemoryStream(bundle, offset, length, writable: false);
        stream.Seek(-1, SeekOrigin.End);
        s += stream.ReadByte();
    });
    return s;
});

// ── Span 은 await 를 못 건넌다 → 비동기 경계에서는 Memory<T> ─────────
ReadOnlyMemory<byte> firstFrame = bundle.AsMemory(5, BinaryPrimitives.ReadInt32LittleEndian(bundle.AsSpan(1, 4)));
Console.WriteLine($"\nMemory<T> 로 await 건너기: 체크섬 {await ChecksumAsync(firstFrame)}");
Console.WriteLine("→ ①은 프레임마다 새 배열(=LOH)을 '소유'한다. ②③은 원본 버퍼를 빌려 볼 뿐이라 할당이 없다.");
Console.WriteLine("→ 대신 빌린 쪽은 원본 버퍼의 수명을 넘어서 쓰면 안 된다(다음 수신이 덮어씀).");

static async Task<long> ChecksumAsync(ReadOnlyMemory<byte> jpeg)
{
    // ReadOnlySpan<byte> span = jpeg.Span; await Task.Yield(); span[0]  ← CS4007 오류: Span 은 스택에만 사는 ref struct
    await Task.Yield();                 // 이 지점에서 지역 변수가 힙(상태머신 객체)으로 옮겨진다
    long sum = 0;
    foreach (var b in jpeg.Span[..16]) sum += b;   // await 이 끝난 뒤 필요할 때만 Span 으로 꺼내 쓴다
    return sum;
}

static void Measure(string name, Func<long> body)
{
    body();   // JIT 워밍업
    long before = GC.GetAllocatedBytesForCurrentThread();
    var sw = Stopwatch.StartNew();
    long check = 0;
    for (int i = 0; i < Rounds; i++) check += body();
    sw.Stop();
    long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
    Console.WriteLine($"{name,-28} | {bytes / 1024.0 / 1024,10:N1} MB | {sw.ElapsedMilliseconds,4} ms (chk {check % 1000})");
}

// ① 프레임마다 새 배열로 복사해서 '소유'
static List<(byte Cam, byte[] Jpeg)> SplitByCopy(byte[] buf)
{
    var frames = new List<(byte, byte[])>();
    int pos = 0;
    while (pos < buf.Length)
    {
        byte cam = buf[pos];
        int len = BitConverter.ToInt32(buf, pos + 1);
        frames.Add((cam, buf.Skip(pos + 5).Take(len).ToArray()));   // 흔히 보는 복사 코드
        pos += 5 + len;
    }
    return frames;
}

// ② 같은 메모리를 가리키는 '창문'만 만들어 넘김
static void SplitBySpan(ReadOnlySpan<byte> buf, FrameHandler onFrame)
{
    while (!buf.IsEmpty)
    {
        byte cam = buf[0];
        int len = BinaryPrimitives.ReadInt32LittleEndian(buf.Slice(1, 4));   // 엔디언을 명시해서 읽음 (Ch 4-2)
        onFrame(cam, buf.Slice(5, len));
        buf = buf[(5 + len)..];
    }
}

// ③ 오프셋·길이만 계산해서 넘김 (Stream API 와 붙일 때)
static void SplitByOffset(byte[] buf, Action<byte, int, int> onFrame)
{
    int pos = 0;
    while (pos < buf.Length)
    {
        int len = BinaryPrimitives.ReadInt32LittleEndian(buf.AsSpan(pos + 1, 4));
        onFrame(buf[pos], pos + 5, len);
        pos += 5 + len;
    }
}

static byte[] BuildBundle(byte[] cams, int frameBytes)
{
    var buf = new byte[cams.Length * (5 + frameBytes)];
    var span = buf.AsSpan();
    foreach (var cam in cams)
    {
        span[0] = cam;
        BinaryPrimitives.WriteInt32LittleEndian(span.Slice(1, 4), frameBytes);
        var jpeg = span.Slice(5, frameBytes);
        jpeg[0] = 0xFF; jpeg[1] = 0xD8; jpeg[^2] = 0xFF; jpeg[^1] = 0xD9;   // SOI … EOI
        span = span[(5 + frameBytes)..];
    }
    return buf;
}

delegate void FrameHandler(byte cam, ReadOnlySpan<byte> jpeg);   // Span 은 Action<T> 의 T 가 될 수 없어서 전용 대리자
