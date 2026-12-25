// [정답] Ch 2-3 클럭·정밀 주기·상태머신 — 05-mobot 컨베이어 시험 회차를 콘솔 FSM 으로
// 원본: 포트폴리오09/05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs
//       :89   팔레트 배출 → IR1 감지 후 5.80초 이송 → CAM1 정차·QR 배정 → 모의 조립 3초 → IR2 감지 후 1.75초 이송·정차
//       :107~119  ConveyorStepIndex (Plant.Stage 문자열 → 단계 번호)
//       :182  "CAM1 QR 3회 실패 · 벨트 정차 · 재판독이 필요합니다."
// 원본 WPF 는 서버가 정한 Stage 를 '보여주기'만 한다. 여기서는 그 Stage 를 직접 '결정'하는 쪽(장비 PC)을 만든다.
// 실행: dotnet run -c Release
using System.Diagnostics;

Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 주기 루프 지터 측정 ───────────────────────────────────────────
Console.WriteLine("1. 10ms 주기 루프 지터 (100틱)");
await Jitter("Task.Delay(10)", async () => await Task.Delay(10));
using (var timer = new PeriodicTimer(TimeSpan.FromMilliseconds(10)))
    await Jitter("PeriodicTimer", async () => await timer.WaitForNextTickAsync());
await Jitter("Stopwatch 바쁜대기", () => { var s = Stopwatch.GetTimestamp(); while (Stopwatch.GetElapsedTime(s).TotalMilliseconds < 10) { } return Task.CompletedTask; });
Console.WriteLine("→ Task.Delay 는 OS 타이머 해상도(약 15.6ms)에 묶이고, 바쁜대기는 정확하지만 코어 하나를 100% 태운다.\n");

static async Task Jitter(string name, Func<Task> wait)
{
    var gaps = new List<double>();
    long last = Stopwatch.GetTimestamp();
    for (int i = 0; i < 100; i++)
    {
        await wait();
        long now = Stopwatch.GetTimestamp();
        gaps.Add(Stopwatch.GetElapsedTime(last, now).TotalMilliseconds);
        last = now;
    }
    Console.WriteLine($"  {name,-18} 평균 {gaps.Average(),5:F2} ms  최소 {gaps.Min(),5:F2}  최대 {gaps.Max(),5:F2}");
}

// ── 2. 컨베이어 시험 회차 상태머신 (가상 시계, 10ms 틱) ───────────────
Console.WriteLine("2. 컨베이어 시험 회차 시나리오");
Scenario[] scenarios =
[
    new("정상 회차",           Ir1At: 5_800, Ir2Delay: 1_750, QrFails: 0, EStopAt: null),
    new("QR 2번 실패 후 성공", Ir1At: 5_800, Ir2Delay: 1_750, QrFails: 2, EStopAt: null),
    new("QR 3회 실패",         Ir1At: 5_800, Ir2Delay: 1_750, QrFails: 3, EStopAt: null),
    new("IR1 미감지",          Ir1At: null,  Ir2Delay: 1_750, QrFails: 0, EStopAt: null),
    new("조립 중 비상정지",    Ir1At: 5_800, Ir2Delay: 1_750, QrFails: 0, EStopAt: 7_500),
];
foreach (var sc in scenarios)
{
    var fsm = new ConveyorFsm(sc);
    for (int t = 0; t <= 30_000 && !fsm.Finished; t += 10) fsm.Tick(t);
    Console.WriteLine($"\n[{sc.Name}] → 최종 {fsm.Stage}{(fsm.StoppedAt is { } at ? $" (멈춘 단계: {at})" : "")}");
    foreach (var line in fsm.Log) Console.WriteLine("  " + line);
}

enum Stage { Idle, Dispensing, ToAssembly, WaitFeedQr, Assembling, ToPickup, PickingUp, Closed, Paused, Alarm }

sealed record Scenario(string Name, int? Ir1At, int Ir2Delay, int QrFails, int? EStopAt);

sealed class ConveyorFsm(Scenario sc)
{
    // 제한 시간: 정상 이송 시간보다 넉넉하게 (원본 문구의 5.80초·1.75초 기준)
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

        // 매 틱 '가장 먼저' 비상정지를 본다. 단계 안에서 Sleep 하면 이 줄에 도달하지 못한다.
        if (sc.EStopAt is int estop && now >= estop) { Stop(Stage.Paused, "비상정지 입력 → 벨트·로봇 즉시 정지"); return; }

        switch (Stage)
        {
            case Stage.Idle:
                Go(Stage.Dispensing, "START 명령");
                break;
            case Stage.Dispensing:
                if (Elapsed >= DispenseMs) Go(Stage.ToAssembly, "팔레트 배출 완료 → 벨트 구동");
                break;
            case Stage.ToAssembly:
                if (sc.Ir1At is int ir1 && now >= ir1) Go(Stage.WaitFeedQr, "IR1 ON → CAM1 앞 정차");
                else if (Elapsed >= Ir1TimeoutMs) Stop(Stage.Alarm, "IR1 미감지 타임아웃 · 벨트 정차");
                break;
            case Stage.WaitFeedQr:
                if (Elapsed < QrReadMs * (qrAttempt + 1)) break;            // 이번 판독이 아직 안 끝남
                qrAttempt++;
                if (qrAttempt > sc.QrFails) Go(Stage.Assembling, $"QR 판독 성공({qrAttempt}회차) · DB 배정");
                else if (qrAttempt >= MaxQrAttempts) Stop(Stage.Alarm, $"QR {MaxQrAttempts}회 실패 · 재판독 필요");
                else Log.Add($"[{now,6}ms] QR 판독 실패 {qrAttempt}/{MaxQrAttempts} · 재시도");
                break;
            case Stage.Assembling:
                if (Elapsed >= AssembleMs) Go(Stage.ToPickup, "모의 조립 3초 완료 → IR2 로 이송");
                break;
            case Stage.ToPickup:
                if (Elapsed >= sc.Ir2Delay) Go(Stage.PickingUp, "IR2 ON → 정차 · AGV 인수 대기");
                else if (Elapsed >= Ir2TimeoutMs) Stop(Stage.Alarm, "IR2 미감지 타임아웃");
                break;
            case Stage.PickingUp:
                if (Elapsed >= AgvAcceptMs) Go(Stage.Closed, "AGV 명령 접수 → 회차 종료");
                break;
        }
    }

    void Go(Stage next, string why)
    {
        Log.Add($"[{now,6}ms] {Stage,-10} → {next,-10} {why}");
        Stage = next; enteredAt = now;
    }

    void Stop(Stage next, string why)
    {
        StoppedAt = Stage;   // 어디서 멈췄는지 남겨야 복구(RECOVERY) 때 그 단계부터 다시 확인할 수 있다
        Go(next, why);
    }
}
