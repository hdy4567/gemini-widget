// [정답] Ch 2-1·2-2 비트·스레드·원자성 — 05-mobot 공유 플래그·카운터로 경쟁 상태 재현
// 원본: 포트폴리오09/05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs
//       :299  if(refreshing || polling is null)return; ... refreshing=true;   ← '확인 후 설정' 2단계
//       :483  if(index==0)qrFrameCount++;                                    ← 읽기-더하기-쓰기 3단계
//       :469  await Task.WhenAll(cameras.Select(FetchCameraAsync));           ← 카메라 3대 동시 수신
// 원본이 안전한 이유: WPF 에서는 DispatcherTimer 와 await 뒤 이어지는 코드가 모두 UI 스레드 '한 줄'로 돈다.
// 이 실습은 그 코드를 스레드 풀(여러 코어)로 옮기면 무엇이 깨지는지 보여준다.
// 실행: dotnet run -c Release
using System.Diagnostics;

Console.OutputEncoding = System.Text.Encoding.UTF8;

const int Cameras = 3;            // cam1·cam3·cam4
const int FramesPerCamera = 1_000_000;

// ── A. qrFrameCount++ 를 카메라 스레드 3개가 동시에 ─────────────────
Console.WriteLine($"A. 카메라 {Cameras}대 × {FramesPerCamera:N0}프레임 → 기대값 {Cameras * FramesPerCamera:N0}");
Console.WriteLine("방식           | 최종 값      | 잃어버린 수 | 시간");
Console.WriteLine("---------------+--------------+-------------+------");

int plain = 0, atomic = 0, locked = 0;
var gate = new object();
Count("그냥 ++", () => plain++, () => plain);
Count("Interlocked", () => Interlocked.Increment(ref atomic), () => atomic);
Count("lock", () => { lock (gate) locked++; }, () => locked);

void Count(string name, Action increment, Func<int> read)
{
    var sw = Stopwatch.StartNew();
    var threads = Enumerable.Range(0, Cameras).Select(_ => new Thread(() =>
    {
        for (int i = 0; i < FramesPerCamera; i++) increment();
    })).ToArray();
    foreach (var t in threads) t.Start();
    foreach (var t in threads) t.Join();
    int value = read();
    Console.WriteLine($"{name,-14} | {value,12:N0} | {Cameras * FramesPerCamera - value,11:N0} | {sw.ElapsedMilliseconds,4} ms");
}

// ── B. refreshing 게이트: '한 번에 하나만 새로고침' 이 지켜지나 ─────────
Console.WriteLine("\nB. 타이머 틱 4개 스레드가 동시에 RefreshSnapshotsAsync 에 들어오려 할 때");
Console.WriteLine("게이트            | 동시에 들어간 최대 수 | 겹친 횟수");
Console.WriteLine("------------------+-----------------------+----------");

bool refreshing = false;   // 원본과 같은 bool 플래그
int refreshingFlag = 0;    // 0=비어 있음, 1=사용 중 (Interlocked 용)
Gate("bool 확인→설정", tryEnter: () => { if (refreshing) return false; Thread.SpinWait(50); refreshing = true; return true; },
                        exit: () => refreshing = false);
Gate("CompareExchange", tryEnter: () => Interlocked.CompareExchange(ref refreshingFlag, 1, 0) == 0,
                        exit: () => Volatile.Write(ref refreshingFlag, 0));

static void Gate(string name, Func<bool> tryEnter, Action exit)
{
    int inside = 0, maxInside = 0, overlaps = 0;
    var threads = Enumerable.Range(0, 4).Select(_ => new Thread(() =>
    {
        for (int i = 0; i < 20_000; i++)
        {
            if (!tryEnter()) continue;
            int now = Interlocked.Increment(ref inside);           // 안에 몇 명 있는지 '측정'만 원자적으로
            if (now > 1) Interlocked.Increment(ref overlaps);
            int seen;
            while ((seen = Volatile.Read(ref maxInside)) < now && Interlocked.CompareExchange(ref maxInside, now, seen) != seen) { }
            Thread.SpinWait(20);                                   // 스냅샷 4종 조회하는 척
            Interlocked.Decrement(ref inside);
            exit();
        }
    })).ToArray();
    foreach (var t in threads) t.Start();
    foreach (var t in threads) t.Join();
    Console.WriteLine($"{name,-17} | {maxInside,21} | {overlaps,9:N0}");
}

// ── C. 비트 플래그 (2-1): 카메라 준비 상태를 int 하나에 ─────────────
int readyBits = 0;
Parallel.For(0, Cameras, cam => Interlocked.Or(ref readyBits, 1 << cam));   // |= 도 읽기-쓰기 2단계라 원자 버전 사용
Console.WriteLine($"\nC. 카메라 준비 비트 = 0b{Convert.ToString(readyBits, 2).PadLeft(Cameras, '0')} → 모두 준비? {readyBits == (1 << Cameras) - 1}");
Console.WriteLine($"\n이 PC 논리 코어 {Environment.ProcessorCount}개. 코어 고정 실험: Process.GetCurrentProcess().ProcessorAffinity = 1 로 바꾸고 A를 다시 돌려 본다.");
