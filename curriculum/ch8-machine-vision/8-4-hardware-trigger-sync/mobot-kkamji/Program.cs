// [깜지] Ch 8-4 트리거 동기화 — 05-mobot 라인: PLC 와 비전이 신호를 주고받는 순서
// 원본: 05-mobot 의 검사는 HTTP 요청으로 시작한다(DashboardInspection.cs). 디지털 I/O 핸드셰이크는 원본에 없다.
//       제품 번호로 결과를 짝짓는 생각은 원본의 cycle_id, inspection_id 와 같다.
// PLC 와 비전을 1ms 마다 한 번씩 도는 상태머신 2개로 흉내 낸다. 그래서 결과가 항상 같다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 정상 순서: 신호가 바뀐 순간을 기록한다 ────────────────────────
Console.WriteLine("1. 제품 2개의 신호 순서 (촬영 5 + 전송 8 + 검사 20ms)");
var normal = Simulation.Run([20, 20], [true, false], trace: true);
Print(normal);

// ── 2. 시간 예산: 평균이 아니라 최댓값 ───────────────────────────────
Console.WriteLine("\n2. 검사 시간이 들쭉날쭉할 때 (제품 간격 60ms)");
int[] uneven = [20, 22, 19, 21, 44, 20, 23, 20];
var budget = Simulation.Run(uneven, Enumerable.Repeat(true, uneven.Length).ToArray());
Console.WriteLine($"   한 개 처리: 평균 {budget.CycleMs.DefaultIfEmpty().Average():F1}ms, 최대 {budget.CycleMs.DefaultIfEmpty().Max()}ms → 간격 60ms 에서 {(budget.CycleMs.DefaultIfEmpty().Max() < 60 ? "통과" : "밀림")}, 간격 50ms 라면 {(budget.CycleMs.DefaultIfEmpty().Max() < 50 ? "통과" : "밀림 (평균만 보면 통과로 착각)")}");

// ── 3. 검사가 제한 시간 안에 안 끝남 ─────────────────────────────────
Console.WriteLine("\n3. 2번 제품 검사가 300ms 걸림 (PLC 제한 80ms)");
Print(Simulation.Run([20, 300, 20], [true, true, true]));

// ── 4. 결과보다 Done 을 먼저 켜면 ────────────────────────────────────
Console.WriteLine("\n4. 비전이 Done 을 먼저 켜고 결과를 1ms 뒤에 쓰는 버그 (실제: 1번 OK, 2번 NG, 3번 OK)");
Console.WriteLine("  제품 번호를 확인하지 않는 PLC"); Print(Simulation.Run([20, 20, 20], [true, false, true], doneFirst: true, checkId: false));
Console.WriteLine("  제품 번호를 확인하는 PLC"); Print(Simulation.Run([20, 20, 20], [true, false, true], doneFirst: true, checkId: true));
Console.WriteLine("\n→ 결과를 모두 쓴 다음 Done 을 켠다. PLC 는 결과에 붙은 제품 번호까지 확인한다. 둘 다 해야 안전하다.");
Console.WriteLine("→ 시간 초과한 제품은 합격도 불량도 아니다. 배출해서 다시 검사한다.");
// TODO ⑦ (졸업): 판정 결과가 다른 제품에 붙는 사고를 막는 장치 두 가지는? 4번 결과로 답한다
// TODO ⑧ (졸업): 컨베이어가 움직이는 중에 찍는다면 PC 소프트웨어 트리거 대신 센서·엔코더를 카메라에 직접 연결하는 이유는?

static void Print(Result r) { foreach (var line in r.Log) Console.WriteLine("   " + line); }

/// 전선 한 가닥씩에 해당하는 신호와, 함께 넘기는 값
sealed class Io { public bool Ready, Trigger, Busy, Done, Ok; public int PartId, ResultId; }
sealed record Result(List<string> Log, List<int> CycleMs);

static class Simulation
{
    public static Result Run(int[] inspectMs, bool[] good, bool trace = false, bool doneFirst = false, bool checkId = true)
    {
        var io = new Io(); var result = new Result([], []);
        var vision = new Vision(io, inspectMs, good, doneFirst); var plc = new Plc(io, inspectMs.Length, checkId, result);
        string before = "";
        for (int t = 0; t < 2_000 && !plc.Finished; t++)
        {
            vision.Step(t); plc.Step(t);
            string now = $"Ready={B(io.Ready)} Trigger={B(io.Trigger)} Busy={B(io.Busy)} Done={B(io.Done)}";
            if (trace && now != before) result.Log.Add($"{t,3}ms {now}{(io.Done ? $" 결과={io.ResultId}번 {(io.Ok ? "OK" : "NG")}" : "")}");
            before = now;
        }
        if (!plc.Finished) result.Log.Add("(PLC 가 끝까지 돌지 않았다)");
        return result;
        static int B(bool on) => on ? 1 : 0;
    }
}

sealed class Vision(Io io, int[] inspectMs, bool[] good, bool doneFirst)
{
    enum State { Idle, Inspecting, LateResult, WaitTriggerOff }
    const int CaptureMs = 5, TransferMs = 8;
    State state; int part, until;

    public void Step(int t)
    {
        switch (state)
        {
            case State.Idle:
                // TODO ①: Ready 를 켜고, Trigger 가 켜지면 제품 번호를 읽어 둔다. Ready 끄기 → Busy 켜기 → 끝날 시각(until) 정하기 → Inspecting
                break;
            case State.Inspecting:
                if (t < until) break;
                if (doneFirst) { io.Done = true; state = State.LateResult; break; }     // 4번에서 쓰는 일부러 만든 버그
                // TODO ②: 제품 번호와 결과를 먼저 쓰고, 그다음 Done 을 켜고 Busy 를 끈다 → WaitTriggerOff
                break;
            case State.LateResult:
                WriteResult(); io.Busy = false; state = State.WaitTriggerOff;
                break;
            case State.WaitTriggerOff:
                // TODO ③: Trigger 가 꺼진 것을 본 뒤에만 Done 을 끄고 Idle 로 돌아간다
                break;
        }
    }
    void WriteResult() { io.ResultId = part; io.Ok = good[part - 1]; }
}

sealed class Plc(Io io, int parts, bool checkId, Result result)
{
    enum State { WaitReady, WaitDone, WaitDoneOff }
    const int LimitMs = 80;
    State state; int part = 1, since;
    public bool Finished => part > parts;

    public void Step(int t)
    {
        if (Finished) return;
        switch (state)
        {
            case State.WaitReady:
                // TODO ④: Ready 이고 Done 이 꺼져 있으면 제품 번호를 먼저 쓰고 Trigger 를 켠다. 시작 시각을 since 에 적는다 → WaitDone
                break;
            case State.WaitDone:
                // TODO ⑤: LimitMs 를 넘기면 "시간 초과"로 적고 이 제품은 재검사로 보낸다. Trigger 를 끄고 WaitDoneOff 로
                if (!io.Done) break;
                // TODO ⑥: checkId 가 켜져 있고 ResultId 가 내 제품 번호와 다르면 그 결과를 쓰지 않는다 (다음 1ms 에 다시 본다)
                result.CycleMs.Add(t - since);
                Finish($"{part}번 → {(io.Ok ? "OK 통과" : "NG 배출")} ({t - since}ms)");
                break;
            case State.WaitDoneOff:
                if (io.Done || io.Busy) break;
                part++; state = State.WaitReady;
                break;
        }
    }
    void Finish(string text) { result.Log.Add(text); io.Trigger = false; state = State.WaitDoneOff; }
}
