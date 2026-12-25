// [깜지] Ch 1-3·1-4 비관리·제로카피 — 05-mobot 카메라 프레임 묶음을 '복사' vs '빌려 보기'로 자르기
// 원본: 포트폴리오09/05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardInspection.cs:225
//       using var stream = new MemoryStream(bytes, writable: false);
// 상황: 한 응답에 프레임 3장이 묶여 온다  [카메라 번호 1B][길이 4B, 리틀엔디언][JPEG …] × 3
// 하는 법: TODO 를 위에서부터 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.  (빈 상태로도 빌드는 된다)
using System.Buffers.Binary;
using System.Diagnostics;

Console.OutputEncoding = System.Text.Encoding.UTF8;

byte[] bundle = BuildBundle([1, 3, 4], frameBytes: 100 * 1024);
const int Rounds = 2_000;

Console.WriteLine("방식                         | 이 스레드 할당 | 시간");
Console.WriteLine("-----------------------------+----------------+------");
Measure("① byte[] 복사 (소유)", () => { long s = 0; foreach (var f in SplitByCopy(bundle)) s += f.Jpeg.Length > 0 ? f.Jpeg[^1] : 0; return s; });
Measure("② Span 슬라이스 (빌려 보기)", () => { long s = 0; SplitBySpan(bundle, (cam, jpeg) => s += jpeg[^1]); return s; });
// TODO ①: ③ 방식 측정 줄을 추가한다. SplitByOffset 이 준 (offset, length) 로
//         배열을 복사하지 않고 구간만 감싸는 MemoryStream 을 만들어 마지막 바이트를 읽는다

// TODO ②: bundle 의 첫 프레임을 ReadOnlyMemory<byte> 로 잘라 ChecksumAsync 에 넘기고 결과를 출력한다

static async Task<long> ChecksumAsync(ReadOnlyMemory<byte> jpeg)
{
    // TODO ③: 먼저 Span 을 꺼낸 다음 await 하고 Span 을 쓰는 코드를 써 보고, 어떤 오류가 나는지 확인 후 주석 처리
    // TODO ④: await Task.Yield() 뒤에 jpeg.Span 의 앞 16바이트 합을 돌려준다
    await Task.Yield();
    return 0;
}

static void Measure(string name, Func<long> body)
{
    body();   // 워밍업
    long before = GC.GetAllocatedBytesForCurrentThread();
    var sw = Stopwatch.StartNew();
    long check = 0;
    for (int i = 0; i < Rounds; i++) check += body();
    sw.Stop();
    long bytes = GC.GetAllocatedBytesForCurrentThread() - before;
    Console.WriteLine($"{name,-28} | {bytes / 1024.0 / 1024,10:N1} MB | {sw.ElapsedMilliseconds,4} ms");
}

static List<(byte Cam, byte[] Jpeg)> SplitByCopy(byte[] buf)
{
    var frames = new List<(byte, byte[])>();
    // TODO ⑤: pos 를 0 부터 옮기며 [번호][길이][본문] 을 읽고, 본문은 새 배열로 '복사'해서 frames 에 담는다
    //         (흔한 코드: Skip/Take/ToArray 또는 Array.Copy)
    return frames;
}

static void SplitBySpan(ReadOnlySpan<byte> buf, FrameHandler onFrame)
{
    // TODO ⑥: buf 가 빌 때까지
    //         - 길이는 엔디언을 명시해서 읽고 (키워드: BinaryPrimitives)
    //         - 본문은 Slice 로 '창문'만 만들어 onFrame 에 넘기고
    //         - buf 를 다음 프레임 위치로 다시 자른다
}

static void SplitByOffset(byte[] buf, Action<byte, int, int> onFrame)
{
    // TODO ⑦: SplitBySpan 과 같은 순회지만, 본문 대신 (번호, 시작 위치, 길이) 숫자만 넘긴다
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
        jpeg[0] = 0xFF; jpeg[1] = 0xD8; jpeg[^2] = 0xFF; jpeg[^1] = 0xD9;
        span = span[(5 + frameBytes)..];
    }
    return buf;
}

delegate void FrameHandler(byte cam, ReadOnlySpan<byte> jpeg);   // 왜 Action<byte, ReadOnlySpan<byte>> 를 못 쓰는지 찾아볼 것

// TODO ⑧ (졸업): "Span<T> 는 왜 힙에 저장할 수 없지?" 에 대한 내 답을 여기 적는다
