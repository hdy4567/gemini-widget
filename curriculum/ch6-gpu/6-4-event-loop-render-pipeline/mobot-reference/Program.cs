// [정답] Ch 6-4 화면이 그려지기까지 — 05-mobot 관제: 버튼을 눌렀는데 화면이 멈추는 이유
// 원본: 05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs   카메라·상태 갱신을 UI 스레드 밖에서 받아 넘긴다
// WPF 는 윈도우에서만 돌아 UI 스레드의 순서만 콘솔로 옮겼다. 시간은 가짜 시계(16ms = 한 프레임)라 결과가 항상 같다.
// 실행: dotnet run -c Release
Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 버튼 하나를 누르면 ────────────────────────────────────────────
Console.WriteLine("1. 클릭 → 속성 변경 → 다음 프레임에 한꺼번에 그리기");
var ui = new Ui(log: true); var label = ui.Add("상태", "대기");
ui.Post("클릭", () => { label.SetText("운전 중"); label.SetText("운전 중!"); label.SetColor("초록"); });
ui.RunFrames(2);

// ── 2. 무엇을 바꿨나에 따라 다시 하는 일이 다르다 ────────────────────
Console.WriteLine("\n2. 바꾼 것에 따른 비용");
foreach (var (what, change) in new (string, Action<Label>)[]
{
    ("색만 바꿈", l => l.SetColor("빨강")),
    ("글자를 바꿈 (길이 같음)", l => l.SetText("정지")),
    ("글자를 100번 바꿈", l => { for (int i = 0; i < 100; i++) l.SetText($"{i}개"); }),
})
{
    var u = new Ui(log: false); var l = u.Add("상태", "대기"); u.RunFrames(1); u.ResetCounts();
    u.Post("변경", () => change(l)); u.RunFrames(3);
    Console.WriteLine($"   {what} → 측정·배치 {u.Layouts}번, 그리기 {u.Renders}번");
}

// ── 3. UI 스레드를 1초 막으면 ────────────────────────────────────────
Console.WriteLine("\n3. 버튼 핸들러에서 장비 응답을 1초 기다리면 (그 사이 100ms 마다 클릭 5번)");
foreach (bool blocking in new[] { true, false })
{
    var u = new Ui(log: false); var l = u.Add("상태", "대기"); u.RunFrames(1);
    u.Post("장비 요청", () =>
    {
        if (blocking) { u.Block(1000); l.SetText("완료"); }
        else u.After(1000, "장비 응답", () => l.SetText("완료"));                 // await 한 것과 같다: 나중에 이어서 할 일로 등록
    });
    for (int i = 1; i <= 5; i++) u.After(i * 100, "클릭", () => l.SetColor("초록"));
    u.RunUntil(1200);
    Console.WriteLine($"   {(blocking ? "그냥 기다림" : "await      ")} → 가장 긴 멈춤 {u.LongestFrame,4}ms, 클릭이 처리되기까지 최대 {u.WorstDelay,4}ms, 마지막 글자 \"{l.Text}\"");
}

// ── 4. 다른 스레드에서 컨트롤을 만지면 ───────────────────────────────
Console.WriteLine("\n4. 통신 스레드가 화면을 직접 바꾸면");
string outcome = "막지 못함 (언젠가 이상하게 깨진다)"; var victim = new Ui(false).Add("상태", "대기");
var worker = new Thread(() => { try { victim.SetText("수신"); } catch (InvalidOperationException e) { outcome = $"{e.GetType().Name}: {e.Message}"; } });
worker.Start(); worker.Join();
Console.WriteLine($"   {outcome}");
Console.WriteLine("\n→ 속성을 바꾼다고 바로 그려지지 않는다. '다시 그려야 함' 표시만 남고, 다음 프레임에 한 번 처리된다.");
Console.WriteLine("→ 화면이 '응답 없음'이 되는 것은 GPU 가 느려서가 아니라, 이 순서의 첫 단계(할 일 큐)가 막혀서다.");

sealed class Ui(bool log)
{
    const int FrameMs = 16;
    readonly Queue<(string Name, int At, Action Work)> queue = new(); readonly PriorityQueue<(string Name, int At, Action Work), int> later = new();
    readonly List<Label> labels = []; readonly Thread owner = Thread.CurrentThread;
    public int Now { get; private set; }
    public int Layouts, Renders, LongestFrame, WorstDelay; int lastPresented;
    public void ResetCounts() => Layouts = Renders = 0;
    public Label Add(string name, string text) { var l = new Label(this, name, text); labels.Add(l); return l; }
    public void Post(string name, Action work) => queue.Enqueue((name, Now, work));
    public void After(int ms, string name, Action work) => later.Enqueue((name, Now + ms, work), Now + ms);
    public void Block(int ms) => Now += ms;                                 // Thread.Sleep 이나 .Result 와 같다
    public void Log(string text) { if (log) Console.WriteLine($"   {Now,3}ms {text}"); }

    public void VerifyAccess()
    {
        if (Thread.CurrentThread != owner) throw new InvalidOperationException("다른 스레드가 이 컨트롤을 소유하고 있습니다. Dispatcher 로 넘기세요.");
    }
    public void RunFrames(int count) { for (int i = 0; i < count; i++) Frame(); }
    public void RunUntil(int ms) { while (Now < ms) Frame(); }

    void Frame()
    {
        while (later.TryPeek(out var item, out int due) && due <= Now) { later.Dequeue(); queue.Enqueue(item); }
        while (queue.TryDequeue(out var item))
        {
            WorstDelay = Math.Max(WorstDelay, Now - item.At);
            Log($"입력: {item.Name}"); item.Work();
        }
        foreach (var l in labels.Where(l => l.LayoutDirty)) { l.Measure(); l.LayoutDirty = false; Layouts++; Log($"측정·배치: {l.Name} 너비 {l.Width}"); }
        foreach (var l in labels.Where(l => l.RenderDirty)) { l.RenderDirty = false; Renders++; Log($"그리기: {l.Name} \"{l.Text}\" {l.Color}"); }
        LongestFrame = Math.Max(LongestFrame, Now - lastPresented); lastPresented = Now;
        Log("합성: 화면에 표시");
        Now = (Now / FrameMs + 1) * FrameMs;                                // 다음 화면 주사까지 쉰다
    }
}

sealed class Label(Ui ui, string name, string text)
{
    public string Name => name; public string Text { get; private set; } = text; public string Color { get; private set; } = "회색";
    public int Width { get; private set; }
    public bool LayoutDirty = true, RenderDirty = true;
    public void SetText(string value)
    {
        ui.VerifyAccess(); if (Text == value) return; Text = value;
        LayoutDirty = RenderDirty = true;
    }
    public void SetColor(string value)
    {
        ui.VerifyAccess(); if (Color == value) return; Color = value;
        RenderDirty = true;
    }
    public void Measure() => Width = Text.Sum(c => c > 127 ? 16 : 8);       // 한글 16, 나머지 8픽셀이라고 치자
}
