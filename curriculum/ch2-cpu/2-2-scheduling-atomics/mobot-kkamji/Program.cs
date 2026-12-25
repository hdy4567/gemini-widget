// [깜지] Ch 2-1·2-2 비트·스레드·원자성 — 05-mobot 공유 플래그·카운터로 경쟁 상태 재현
// 원본: 포트폴리오09/05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs
//       :299  if(refreshing || polling is null)return; ... refreshing=true;
//       :483  if(index==0)qrFrameCount++;
//       :469  await Task.WhenAll(cameras.Select(FetchCameraAsync));
// 먼저 생각: 원본 WPF 에서는 이 코드가 왜 안 깨질까? (힌트: 어느 스레드에서 도는가)
// 내 답:
// 하는 법: TODO 를 위에서부터 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.  (빈 상태로도 빌드는 된다)
using System.Diagnostics;

Console.OutputEncoding = System.Text.Encoding.UTF8;

const int Cameras = 3;
const int FramesPerCamera = 1_000_000;

// ── A. qrFrameCount++ 를 카메라 스레드 3개가 동시에 ─────────────────
Console.WriteLine($"A. 기대값 {Cameras * FramesPerCamera:N0}");
int plain = 0, atomic = 0, locked = 0;
var gate = new object();
// TODO ①: Count 를 세 번 부른다 — 그냥 ++ / Interlocked.Increment / lock 안에서 ++

void Count(string name, Action increment, Func<int> read)
{
    var sw = Stopwatch.StartNew();
    // TODO ②: Thread 를 Cameras 개 만들어 각자 FramesPerCamera 번 increment() 를 부르게 한다
    // TODO ③: 모두 Start → 모두 Join
    // TODO ④: 최종 값, 잃어버린 수, ms 를 출력한다
}

// ── B. refreshing 게이트: '한 번에 하나만 새로고침' 이 지켜지나 ─────────
bool refreshing = false;
int refreshingFlag = 0;   // 0=비어 있음, 1=사용 중
// TODO ⑤: Gate("bool 확인→설정", ...) — 원본처럼 if(refreshing) return false; 다음 줄에서 refreshing=true
//         (두 줄 사이에 Thread.SpinWait(50) 을 넣어 틈을 벌린다)
// TODO ⑥: Gate("CompareExchange", ...) — 0 이면 1 로 바꾸는 것을 '한 번에' 하는 연산으로 들어가기
//         나올 때는 Volatile.Write 로 0

static void Gate(string name, Func<bool> tryEnter, Action exit)
{
    int inside = 0, maxInside = 0, overlaps = 0;
    var threads = Enumerable.Range(0, 4).Select(_ => new Thread(() =>
    {
        for (int i = 0; i < 20_000; i++)
        {
            if (!tryEnter()) continue;
            int now = Interlocked.Increment(ref inside);
            if (now > 1) Interlocked.Increment(ref overlaps);
            int seen;
            while ((seen = Volatile.Read(ref maxInside)) < now && Interlocked.CompareExchange(ref maxInside, now, seen) != seen) { }
            Thread.SpinWait(20);
            Interlocked.Decrement(ref inside);
            exit();
        }
    })).ToArray();
    foreach (var t in threads) t.Start();
    foreach (var t in threads) t.Join();
    Console.WriteLine($"{name,-17} | 최대 동시 {maxInside} | 겹침 {overlaps:N0}");
}

// ── C. 비트 플래그 (2-1): 카메라 준비 상태를 int 하나에 ─────────────
int readyBits = 0;
// TODO ⑦: Parallel.For 로 카메라마다 자기 비트(1 << cam)를 readyBits 에 켠다. |= 대신 원자 버전을 쓴다
// TODO ⑧: readyBits 를 2진수로 출력하고, 모든 비트가 켜졌는지 비교식으로 출력한다

// TODO ⑨ (실험): ProcessorAffinity = 1 로 코어 하나에 고정하고 A 를 다시 돌리면 '그냥 ++' 결과가 어떻게 바뀌나?
// TODO ⑩ (졸업): 두 스레드가 서로의 lock 을 기다리는 데드락을 어떻게 찾아낼지 여기 적는다
