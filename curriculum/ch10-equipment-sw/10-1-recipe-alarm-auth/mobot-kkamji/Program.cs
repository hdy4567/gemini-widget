// [깜지] Ch 10-1 레시피·알람·이력·권한 (+ 상부 ⑨ HMI) — 가짜 장비로 보는 통신 끊김 → 알람 → 복구
// 원본: 05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs
//       RefreshSnapshotsAsync(): 조회가 실패해도 마지막 상태와 갱신 시각을 남기고, 모두 새로 받아야 조작을 허용(connected)
//       05-mobot/server/mobot/factory_v1/engine.py  history(): 이력은 추가만 한다
// WPF 대신 콘솔에 한 줄씩 그린다. Hmi 클래스는 화면을 모르므로 그대로 ViewModel 로 옮길 수 있다.
// 시계는 가짜(100ms 틱)라 결과가 항상 같다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
Console.OutputEncoding = System.Text.Encoding.UTF8;

var plc = new FakeEquipment();
var hmi = new Hmi(plc);
Console.WriteLine("   시각 | 화면");
Console.WriteLine("  ------+------------------------------------------------------------");

for (int t = 0; t <= 9_000; t += 100)
{
    plc.Tick(t);
    hmi.Tick(t);
    switch (t)                                   // 작업자가 누르는 버튼
    {
        case 500: Press(t, "작업자: 시작", hmi.Start(Role.Operator)); break;
        case 1_000: Press(t, "작업자: 레시피 변경", hmi.ChangeRecipe(Role.Operator, new("R-02", 3_500))); break;
        case 1_200: Press(t, "엔지니어: 레시피 변경", hmi.ChangeRecipe(Role.Engineer, new("R-02", 3_500))); break;
        case 2_000: plc.CableConnected = false; Console.WriteLine($"  {t,5} | *** 통신 케이블 빠짐 ***"); break;
        case 4_000: Press(t, "작업자: 시작(끊긴 상태)", hmi.Start(Role.Operator)); break;
        case 5_000: plc.CableConnected = true; Console.WriteLine($"  {t,5} | *** 케이블 다시 연결 ***"); break;
        case 6_000: Press(t, "작업자: 재시작", hmi.Start(Role.Operator)); break;
        case 6_500: Press(t, "작업자: 알람 확인", hmi.Alarms.Acknowledge("COMM_LOST", "operator-1", t)); break;
        case 7_000: Press(t, "작업자: 재시작", hmi.Start(Role.Operator)); break;
        case 8_000: Press(t, "작업자: 정지", hmi.Stop()); break;
        case 8_500: Press(t, "엔지니어: 레시피 변경", hmi.ChangeRecipe(Role.Engineer, new("R-02", 3_500))); break;
        case 8_700: Press(t, "엔지니어: 조립 0ms", hmi.ChangeRecipe(Role.Engineer, new("R-03", 0))); break;
    }
    if (hmi.TakeChange() is { } line) Console.WriteLine($"  {t,5} | {line}");
}
static void Press(int t, string who, string result) => Console.WriteLine($"  {t,5} | [{who}] → {result}");

Console.WriteLine("\n알람 이력 (추가만 하고 지우지 않는다)");
foreach (string row in hmi.Alarms.History) Console.WriteLine("  " + row);
Console.WriteLine($"  끊긴 동안 실패한 조회 {hmi.FailedPolls}번 → 알람은 {hmi.Alarms.Raised}건");
// TODO ⑩ (졸업): 통신이 돌아왔을 때 장비를 자동으로 다시 움직이면 왜 안 되나?
// TODO ⑪ (확장): 알람 등급(경고/정지)을 나눠, 경고는 확인하지 않아도 운전할 수 있게 해 본다

enum Role { Operator, Engineer }
sealed record Recipe(string Name, int AssembleMs);

// 장비 쪽: 하트비트가 1초 끊기면 스스로 멈춘다 (화면이 죽어도 안전해야 한다)
sealed class FakeEquipment
{
    public bool CableConnected = true; bool running; int now, lastHeard;
    public void Tick(int t)
    {
        now = t;
        // TODO ①: 운전 중인데 마지막 통신(lastHeard)에서 1초가 지났으면 스스로 멈춘다. 왜 화면이 아니라 장비가 해야 하나?
    }
    public bool Poll() { Send(); return running; }
    public void Set(bool run) { Send(); running = run; }
    void Send() { if (!CableConnected) throw new IOException("응답 없음"); lastHeard = now; }
}

sealed class AlarmBook
{
    sealed class Active { public bool Cleared, Acknowledged; }
    readonly Dictionary<string, Active> active = [];
    readonly List<string> history = [];
    public IReadOnlyList<string> History => history;   // 밖에서는 읽기만
    public int Raised { get; private set; }
    public bool Blocking => active.Count > 0;

    public void Raise(string code, string text, int t)
    {
        // TODO ②: 이미 떠 있으면 새 줄을 만들지 않고 Cleared 만 되돌린다
        // TODO ③: 처음이면 active 에 넣고 Raised 를 올리고 history 에 "발생" 을 추가한다
    }
    public void Clear(string code, int t)              // 원인이 사라짐. 확인 전에는 목록에 남긴다
    {
        // TODO ④: 원인이 사라졌다고 표시하고 "해제" 를 남긴다. 사람이 확인하기 전에는 active 에 둔다 (RemoveIfDone)
    }
    public string Acknowledge(string code, string who, int t)
    {
        // TODO ⑤: 누가 확인했는지 남기고 "확인됨" 을 돌려준다. 확인할 것이 없으면 "확인할 알람 없음"
        return "TODO";
    }
    void RemoveIfDone(string code, Active a) { if (a.Cleared && a.Acknowledged) active.Remove(code); }
}

sealed class Hmi(FakeEquipment plc)
{
    const int PollMs = 200, LostAfter = 3;             // 한 번 실패로 알람을 내지 않는다. 3번 연속이면 끊김
    public AlarmBook Alarms { get; } = new();
    public Recipe Recipe { get; private set; } = new("R-01", 3_000);
    public int FailedPolls { get; private set; }
    bool? running; bool fresh; int lastOk = -1, failures; string shown = "";

    public void Tick(int t)
    {
        if (t % PollMs != 0) return;
        // TODO ⑥: 성공하면 running, fresh, lastOk, failures 를 갱신하고 COMM_LOST 를 해제한다
        // TODO ⑦: IOException 이면 fresh 만 내리고 running 은 그대로 둔다. LostAfter 번 연속 실패하면 COMM_LOST 를 올린다
    }

    public string Start(Role role) 
    {
        // TODO ⑧: 상태를 모르거나 확인 안 된 알람이 있으면 거절한다
        return Command(true, "운전 시작");
    }
    public string Stop() => Command(false, "정지");    // 정지는 권한·알람과 관계없이 항상 시도한다
    string Command(bool run, string done)
    {
        try { plc.Set(run); running = run; return done; }
        catch (IOException) { fresh = false; return "전송 실패: 현장 비상정지를 사용"; }
    }

    public string ChangeRecipe(Role role, Recipe next)
    {
        // TODO ⑨: 권한 → 정지 상태 → 값 범위(500~10000ms) 순서로 검사한다
        Recipe = next; return $"{next.Name} 적용";
    }

    public string? TakeChange()                        // 바뀐 때만 다시 그린다
    {
        string state = running switch { null => "상태 미수신", true => "운전 중", false => "정지" };
        string line = fresh ? $"연결됨 · {state} · {Recipe.Name}" : $"연결 끊김 · 마지막 상태 '{state}' ({lastOk}ms 기준)";
        if (Alarms.Blocking) line += " · 알람";
        return line == shown ? null : shown = line;
    }
}
