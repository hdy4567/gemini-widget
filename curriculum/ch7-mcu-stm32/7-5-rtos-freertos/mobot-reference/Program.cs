// [정답] Ch 7-5 RTOS — 05-mobot AGV: 태스크를 나누고, 급한 일이 밀리지 않게
// 원본: 05-mobot/AGV/AgvRouteTest/AgvRouteTest.ino   portENTER_CRITICAL(&motionLock) 로 웹 명령과 주행 루프가 같은 값을 나눠 쓴다
//       ESP32 의 Arduino 는 FreeRTOS 위에서 돈다. AGV 펌웨어는 팀원 담당이었다.
// 진짜 RTOS 대신 1ms 단위 우선순위 스케줄러를 만들어 흉내 낸다. 결과가 항상 같다. 이름은 FreeRTOS 의 것을 따랐다.
// 실행: dotnet run -c Release
Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 큐로 나누기, 그리고 큐가 가득 찰 때 ───────────────────────────
Console.WriteLine("1. 통신 태스크가 5ms 마다 명령 10개를 보내고, 제어 태스크는 하나에 12ms 걸린다 (큐 3칸)");
foreach (int wait in new[] { 0, 100 })
{
    var kernel = new Kernel(inheritance: true); var queue = new MsgQueue(3); int dropped = 0; var done = new List<int>();
    IEnumerable<Op> Comm(RtosTask me) { for (int i = 1; i <= 10; i++) { yield return new Send(queue, i, wait); if (!me.SendOk) dropped++; yield return new Delay(5); } }
    IEnumerable<Op> Control(RtosTask me) { while (true) { yield return new Receive(queue); yield return new Run(12); done.Add(me.Received); } }
    kernel.Create("C", 3, Comm); kernel.Create("M", 2, Control); kernel.RunFor(300);
    Console.WriteLine($"   가득 차면 {(wait == 0 ? "바로 포기   " : "100ms 기다림")} → 처리 [{string.Join(" ", done)}], 버림 {dropped}개");
}

// ── 2. 비상정지는 같은 줄에 세우지 않는다 ────────────────────────────
Console.WriteLine("\n2. 20ms 에 비상정지가 왔을 때, 모터가 멈추기까지");
foreach (bool separate in new[] { false, true })
{
    var kernel = new Kernel(true); var work = new MsgQueue(3); var urgent = new MsgQueue(1); int stopped = -1;
    IEnumerable<Op> Comm(RtosTask me)
    {
        for (int i = 1; i <= 4; i++) yield return new Send(work, i, 0);
        yield return new Delay(20);
        yield return new Send(separate ? urgent : work, 99, 100);
    }
    IEnumerable<Op> Control(RtosTask me) { while (true) { yield return new Receive(work); if (me.Received == 99) stopped = kernel.Now; else yield return new Run(12); } }
    IEnumerable<Op> Safety(RtosTask me) { yield return new Receive(urgent); yield return new Run(1); stopped = kernel.Now; }
    kernel.Create("S", 4, Safety); kernel.Create("C", 3, Comm); kernel.Create("M", 2, Control); kernel.RunFor(200);
    Console.WriteLine($"   {(separate ? "전용 큐 + 가장 높은 우선순위" : "일반 명령과 같은 큐         ")} → {(stopped < 0 ? "멈추지 못함" : $"{stopped - 20}ms 뒤 정지")}");
}

// ── 3. 우선순위 역전 ─────────────────────────────────────────────────
Console.WriteLine("\n3. L(낮음)이 뮤텍스를 쥔 채 H(높음)가 기다리는데, 상관없는 M(중간)이 끼어든다 (한 글자 = 1ms)");
foreach (bool inheritance in new[] { false, true })
{
    var kernel = new Kernel(inheritance); var bus = new Mutex(); int finished = -1;
    IEnumerable<Op> Low(RtosTask me) { yield return new Take(bus); yield return new Run(8); yield return new Give(bus); yield return new Run(2); }
    IEnumerable<Op> Medium(RtosTask me) { yield return new Delay(4); yield return new Run(20); }
    IEnumerable<Op> High(RtosTask me) { yield return new Delay(2); yield return new Take(bus); yield return new Run(3); yield return new Give(bus); finished = kernel.Now; }
    kernel.Create("L", 1, Low); kernel.Create("M", 2, Medium); kernel.Create("H", 3, High); kernel.RunFor(36);
    Console.WriteLine($"   우선순위 상속 {(inheritance ? "있음" : "없음")}: {kernel.Timeline}  H 완료 {finished}ms");
}
Console.WriteLine("\n→ 상속이 있으면 L 이 잠깐 H 의 우선순위를 빌려 빨리 끝내고 놓아 준다. FreeRTOS 의 Mutex 가 그렇고, Binary Semaphore 는 아니다.");
Console.WriteLine("→ 큐가 가득 찼을 때 버릴지 기다릴지는 데이터에 달렸다. 위치 값은 최신 것만, 이동 명령은 하나도 버리면 안 된다.");

abstract record Op;
sealed record Run(int Ms) : Op;                                    // CPU 를 쓰는 일
sealed record Delay(int Ms) : Op;                                  // vTaskDelay
sealed record Send(MsgQueue Queue, int Item, int WaitMs) : Op;     // xQueueSend
sealed record Receive(MsgQueue Queue) : Op;                        // xQueueReceive(portMAX_DELAY)
sealed record Take(Mutex Mutex) : Op;                              // xSemaphoreTake
sealed record Give(Mutex Mutex) : Op;                              // xSemaphoreGive

sealed class MsgQueue(int capacity)
{
    public readonly Queue<int> Items = new(); public bool Full => Items.Count >= capacity;
    public readonly List<RtosTask> Receivers = []; public readonly List<(RtosTask Task, int Item)> Senders = [];
}
sealed class Mutex { public RtosTask? Owner; public readonly List<RtosTask> Waiters = []; }

sealed class RtosTask(string name, int priority)
{
    public string Name => name; public int BasePriority { get; } = priority; public int Priority = priority;
    public IEnumerator<Op> Body = null!; public bool Ready = true, Finished, SendOk; public int Received, Left, WakeAt = int.MaxValue;
}

sealed class Kernel(bool inheritance)
{
    readonly List<RtosTask> tasks = []; readonly System.Text.StringBuilder timeline = new();
    public int Now { get; private set; }
    public string Timeline => timeline.ToString();
    public void Create(string name, int priority, Func<RtosTask, IEnumerable<Op>> body) { var t = new RtosTask(name, priority); t.Body = body(t).GetEnumerator(); tasks.Add(t); }

    RtosTask? Pick()
    {
        return tasks.Where(t => t.Ready && !t.Finished).MaxBy(t => t.Priority);
    }
    public void RunFor(int ms)
    {
        while (Now < ms)
        {
            foreach (var t in tasks.Where(t => !t.Ready && t.WakeAt <= Now)) Wake(t);
            var task = Pick();
            if (task is null) { timeline.Append('.'); Now++; continue; }                    // 할 일이 없다(idle)
            if (task.Left > 0) { task.Left--; timeline.Append(task.Name); Now++; continue; }  // 1ms 실행. 다음 1ms 에 다시 고른다 = 선점
            if (!task.Body.MoveNext()) { task.Finished = true; continue; }
            Execute(task, task.Body.Current);
        }
    }
    void Execute(RtosTask me, Op op)
    {
        switch (op)
        {
            case Run r: me.Left = r.Ms; break;
            case Delay d: Block(me, d.Ms); break;
            case Send s:
                if (s.Queue.Receivers.Count > 0) { var r = s.Queue.Receivers[0]; s.Queue.Receivers.RemoveAt(0); r.Received = s.Item; Wake(r); me.SendOk = true; }
                else if (!s.Queue.Full) { s.Queue.Items.Enqueue(s.Item); me.SendOk = true; }
                else { me.SendOk = false; if (s.WaitMs > 0) { s.Queue.Senders.Add((me, s.Item)); Block(me, s.WaitMs); } }
                break;
            case Receive r:
                if (r.Queue.Items.TryDequeue(out int item))
                {
                    me.Received = item;
                    r.Queue.Senders.RemoveAll(w => w.Task.Ready);                            // 기다리다 시간이 지난 쪽은 뺀다
                    if (r.Queue.Senders.Count > 0) { var (sender, waiting) = r.Queue.Senders[0]; r.Queue.Senders.RemoveAt(0); r.Queue.Items.Enqueue(waiting); sender.SendOk = true; Wake(sender); }
                }
                else { r.Queue.Receivers.Add(me); Block(me, int.MaxValue); }
                break;
            case Take t:
                if (t.Mutex.Owner is null) { t.Mutex.Owner = me; break; }
                t.Mutex.Waiters.Add(me); Block(me, int.MaxValue);
                if (inheritance && t.Mutex.Owner.Priority < me.Priority) t.Mutex.Owner.Priority = me.Priority;
                break;
            case Give g:
                me.Priority = me.BasePriority;
                var next = g.Mutex.Waiters.MaxBy(w => w.Priority);
                g.Mutex.Owner = next;
                if (next is not null) { g.Mutex.Waiters.Remove(next); Wake(next); }
                break;
        }
    }
    void Block(RtosTask t, int ms) { t.Ready = false; t.WakeAt = ms == int.MaxValue ? ms : Now + ms; }
    static void Wake(RtosTask t) { t.Ready = true; t.WakeAt = int.MaxValue; }
}
