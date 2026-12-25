// [정답] Ch 8-4 트리거 동기화 — 05-mobot 라인: PLC 와 비전이 신호를 주고받는 순서
// 원본: 05-mobot 의 검사는 HTTP 요청으로 시작한다(DashboardInspection.cs). 디지털 I/O 핸드셰이크는 원본에 없다.
//       제품 번호로 결과를 짝짓는 생각은 원본의 cycle_id, inspection_id 와 같다.
// PLC 와 비전을 1ms 마다 한 번씩 도는 상태머신 2개로 흉내 낸다. 그래서 결과가 항상 같다.
// 실행: dotnet run -c Release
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
                io.Ready = true;
                if (!io.Trigger) break;
                part = io.PartId; io.Ready = false; io.Busy = true;
                until = t + CaptureMs + TransferMs + inspectMs[part - 1];
                state = State.Inspecting;
                break;
            case State.Inspecting:
                if (t < until) break;
                if (doneFirst) { io.Done = true; state = State.LateResult; break; }     // 4번에서 쓰는 일부러 만든 버그
                WriteResult(); io.Done = true; io.Busy = false;
                state = State.WaitTriggerOff;
                break;
            case State.LateResult:
                WriteResult(); io.Busy = false; state = State.WaitTriggerOff;
                break;
            case State.WaitTriggerOff:
                if (!io.Trigger) { io.Done = false; state = State.Idle; }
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
                if (!io.Ready || io.Done) break;
                io.PartId = part; io.Trigger = true; since = t;
                state = State.WaitDone;
                break;
            case State.WaitDone:
                if (t - since >= LimitMs) { Finish($"{part}번 → {LimitMs}ms 시간 초과, 알람 + 재검사로 배출"); break; }
                if (!io.Done) break;
                if (checkId && io.ResultId != part) { result.Log.Add($"{part}번 → 결과에 {io.ResultId}번이 적혀 있어 무시"); break; }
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
