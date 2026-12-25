// [깜지] Ch 2-3 클럭·정밀 주기·상태머신 — 05-mobot 컨베이어 시험 회차를 콘솔 FSM 으로
// 원본: 포트폴리오09/05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs
//       :89   팔레트 배출 → IR1 감지 후 5.80초 이송 → CAM1 정차·QR 배정 → 모의 조립 3초 → IR2 감지 후 1.75초 이송·정차
//       :107~119  ConveyorStepIndex,  :182  "CAM1 QR 3회 실패 · 벨트 정차"
// 원본 WPF 는 서버가 정한 Stage 를 '보여주기'만 한다. 여기서는 그 Stage 를 직접 '결정'하는 쪽을 만든다.
// 하는 법: TODO 를 위에서부터 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.  (빈 상태로도 빌드는 된다)
using System.Diagnostics;

Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 주기 루프 지터 측정 ───────────────────────────────────────────
Console.WriteLine("1. 10ms 주기 루프 지터 (100틱)");
// TODO ①: Jitter 를 세 번 부른다 — Task.Delay(10) / PeriodicTimer(10ms).WaitForNextTickAsync / Stopwatch 바쁜대기 10ms
//         PeriodicTimer 는 using 으로 감싼다

static async Task Jitter(string name, Func<Task> wait)
{
    var gaps = new List<double>();
    // TODO ②: 100번 wait() 하면서 직전 틱과의 간격(ms)을 gaps 에 쌓는다 (키워드: Stopwatch.GetTimestamp, GetElapsedTime)
    // TODO ③: 평균·최소·최대를 출력한다
    await Task.CompletedTask;
}

// ── 2. 컨베이어 시험 회차 상태머신 (가상 시계, 10ms 틱) ───────────────
Scenario[] scenarios =
[
    new("정상 회차",           Ir1At: 5_800, Ir2Delay: 1_750, QrFails: 0, EStopAt: null),
    new("QR 2번 실패 후 성공", Ir1At: 5_800, Ir2Delay: 1_750, QrFails: 2, EStopAt: null),
    new("QR 3회 실패",         Ir1At: 5_800, Ir2Delay: 1_750, QrFails: 3, EStopAt: null),
    new("IR1 미감지",          Ir1At: null,  Ir2Delay: 1_750, QrFails: 0, EStopAt: null),
    new("조립 중 비상정지",    Ir1At: 5_800, Ir2Delay: 1_750, QrFails: 0, EStopAt: 7_500),
];
// TODO ④: 시나리오마다 FSM 을 만들고, t 를 0 부터 10ms 씩 올리며 Finished 가 될 때까지 Tick(t) 한다 (안전장치: 30초 상한)
// TODO ⑤: 최종 단계, 멈춘 단계, Log 를 출력한다

enum Stage { Idle, Dispensing, ToAssembly, WaitFeedQr, Assembling, ToPickup, PickingUp, Closed, Paused, Alarm }

sealed record Scenario(string Name, int? Ir1At, int Ir2Delay, int QrFails, int? EStopAt);

sealed class ConveyorFsm(Scenario sc)
{
    const int DispenseMs = 500, Ir1TimeoutMs = 8_000, QrReadMs = 400, MaxQrAttempts = 3,
              AssembleMs = 3_000, Ir2TimeoutMs = 4_000, AgvAcceptMs = 600;

    public Stage Stage { get; private set; } = Stage.Idle;
    public Stage? StoppedAt { get; private set; }
    public List<string> Log { get; } = [];
    public bool Finished => Stage is Stage.Closed or Stage.Alarm or Stage.Paused;

    int now, enteredAt, qrAttempt;
    int Elapsed => now - enteredAt;

    public void Tick(int nowMs)
    {
        now = nowMs;

        // TODO ⑥: 비상정지를 '가장 먼저' 본다. EStopAt 이 지났으면 Stop(Paused, ...) 하고 return
        //         왜 switch 안이 아니라 여기인가? → 주석으로 답한다

        switch (Stage)
        {
            // TODO ⑦: 단계마다 [완료 조건이면 Go(다음)] / [제한 시간 넘으면 Stop(Alarm)] 을 쓴다
            //   Idle        → 바로 Dispensing
            //   Dispensing  → DispenseMs 지나면 ToAssembly
            //   ToAssembly  → IR1 ON 이면 WaitFeedQr, Ir1TimeoutMs 넘으면 Alarm
            //   WaitFeedQr  → QrReadMs 마다 1회 판독. 성공이면 Assembling, 3회 실패면 Alarm, 그 외엔 Log 에 실패만 기록
            //   Assembling  → AssembleMs 지나면 ToPickup
            //   ToPickup    → Ir2Delay 지나면 PickingUp, Ir2TimeoutMs 넘으면 Alarm
            //   PickingUp   → AgvAcceptMs 지나면 Closed
            // 금지: Thread.Sleep / await 로 기다리기 (그동안 비상정지를 못 본다)
            default: break;
        }
    }

    void Go(Stage next, string why)
    {
        // TODO ⑧: "[  시각ms] 현재 → 다음 이유" 를 Log 에 남기고, 단계와 진입 시각을 바꾼다
    }

    void Stop(Stage next, string why)
    {
        // TODO ⑨: 멈춘 단계를 StoppedAt 에 남기고 Go 한다. 이걸 왜 남겨야 하는지 주석으로 답한다
    }
}

// TODO ⑩ (확장): Paused 에서 RESUME 하면 StoppedAt 단계부터 다시 시작하는 시나리오를 하나 추가해 본다
