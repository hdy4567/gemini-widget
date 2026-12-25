// [깜지] Ch 9-3 서보 제어 — 05-mobot 벨트·로봇: 목표 위치를 따라가고, 원점을 찾고, 알람에서 돌아오기
// 원본: 05-mobot/firmware/RobotWorkSimulation/RobotWorkSimulation.ino   STEP_PIN 펄스로 벨트를 돌린다(위치를 확인하지 않는 스텝 모터)
//       CiA402 서보 드라이브와 PID 는 포트폴리오에 없다. 모터·드라이브·원점 센서 모두 가짜이고 숫자는 실습용이다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. P → PD → PID ──────────────────────────────────────────────────
Console.WriteLine("1. 10mm 이동, 중력이 계속 아래로 당김 (1ms 제어, 3초)");
Console.WriteLine("   제어           | 오버슈트 | 정착(±0.05) | 남은 오차");
foreach (var (name, pid) in new[]
{
    ("P 만           ", new Pid(40, 0, 0)), ("PD             ", new Pid(40, 0, 6)), ("PID            ", new Pid(40, 60, 8)),
})
{ var r = Servo.Step(pid, 10, 3); Console.WriteLine($"   {name}| {r.Overshoot,6:F2}mm | {(r.SettleMs < 0 ? "안 됨" : r.SettleMs + "ms"),8} | {r.FinalError,7:F3}mm   {r.Graph}"); }

// ── 2. 와인드업 ──────────────────────────────────────────────────────
Console.WriteLine("\n2. 100mm 를 이동하면 토크가 한계(300)에 오래 걸린다");
foreach (bool antiWindup in new[] { false, true })
{ var r = Servo.Step(new Pid(40, 60, 8) { AntiWindup = antiWindup }, 100, 6); Console.WriteLine($"   안티와인드업 {(antiWindup ? "켬" : "끔")} → 오버슈트 {r.Overshoot,5:F1}mm, 정착 {(r.SettleMs < 0 ? "안 됨" : r.SettleMs + "ms")}  {r.Graph}"); }

// ── 3. CiA402 상태 ───────────────────────────────────────────────────
Console.WriteLine("\n3. 서보 켜기 → 알람 → 해제 (컨트롤워드 0x6040, 상태워드 0x6041)");
var drive = new FakeDrive(); var axis = new Cia402(drive);
Console.WriteLine($"   켜기 → {(axis.Enable() ? "성공" : "실패")}: {string.Join(" → ", axis.Trace)}"); axis.Trace.Clear();
drive.OverCurrent = true; drive.Tick();
Console.WriteLine($"   과전류 → {Cia402.Decode(drive.StatusWord)}, 원인이 남은 채 해제 → {(axis.ResetFault() ? "성공" : "거절")}");
drive.OverCurrent = false;
Console.WriteLine($"   원인을 없앤 뒤 해제 → {(axis.ResetFault() ? "성공" : "거절")}, 상태 {Cia402.Decode(drive.StatusWord)} (바로 움직이지 않는다. 사람이 확인하고 다시 켠다)");

// ── 4. 원점 복귀 ─────────────────────────────────────────────────────
Console.WriteLine("\n4. 원점 복귀 (센서가 20.000mm 아래에서 켜짐, 1ms 마다 확인)");
double[] starts = [100.03, 87.41, 63.77, 95.5, 71.19];
foreach (bool twoStep in new[] { false, true })
{
    var zeros = starts.Select(s => Homing.Run(s, twoStep).Zero).ToArray();
    Console.WriteLine($"   {(twoStep ? "빠르게 → 빠짐 → 천천히" : "빠르게 한 번          ")} → 0점이 흩어진 폭 {zeros.Max() - zeros.Min():F3}mm");
}
Console.WriteLine($"   센서 고장 → {Homing.Run(100, true, sensorBroken: true).Status}");
Console.WriteLine("\n→ P 만으로는 중력을 이길 토크를 내려면 오차가 남아 있어야 한다. 그 오차를 적분(I)이 없앤다.");
Console.WriteLine("→ 토크 한계에 걸린 동안 적분을 계속 쌓으면, 목표를 지나고도 그 빚을 갚느라 크게 넘어간다.");
// TODO ⑩ (졸업): 위치가 하루에 0.1mm 씩 밀린다. 소프트웨어(상대 이동 반올림)와 기구(커플링 미끄러짐)를 어떻게 구분하나?
// TODO ⑪ (졸업): 알람이 나자마자 자동으로 해제하고 다시 움직이면 왜 위험한가?

sealed class Pid(double kp, double ki, double kd)
{
    double integral; public bool AntiWindup = true;
    public double Update(double error, double velocity, double dt, double limit)
    {
        // TODO ①: P 와 D 만 먼저 계산한다. D 는 오차의 변화 대신 -속도를 쓴다(목표가 갑자기 바뀔 때 튀지 않게)
        double output = 0; _ = (kp, kd);
        // TODO ②: 적분을 더한다. AntiWindup 이면, 출력이 한계를 넘었고 오차가 그 방향으로 더 미는 동안에는 적분을 쌓지 않는다
        _ = (integral, ki, dt);
        return Math.Clamp(output, -limit, limit);
    }
}

static class Servo
{
    /// 토크 → 가속도 → 속도 → 위치. 질량 1, 마찰 2, 중력 20, 토크 한계 300
    public static (double Overshoot, int SettleMs, double FinalError, string Graph) Step(Pid pid, double target, double seconds)
    {
        const double dt = 0.001, Mass = 1, Friction = 2, Gravity = 20, Limit = 300;
        double position = 0, velocity = 0, peak = 0; int settled = -1; var samples = new List<double>(); int steps = (int)(seconds / dt);
        for (int i = 0; i < steps; i++)
        {
            double torque = pid.Update(target - position, velocity, dt, Limit);
            // TODO ③: 가속도 = (토크 - 마찰 × 속도 - 중력) ÷ 질량. 속도를 먼저 갱신하고, 새 속도로 위치를 갱신한다
            _ = (torque, Mass, Friction, Gravity);
            peak = Math.Max(peak, position);
            // TODO ④: 오차가 ±0.05 안에 들어온 시각을 settled 에 적고, 벗어나면 -1 로 되돌린다
            if (i % (steps / 40) == 0) samples.Add(position / target);
        }
        return (Math.Max(0, peak - target), settled, target - position, string.Concat(samples.Select(s => "▁▂▃▄▅▆▇█"[(int)Math.Clamp(s * 5, 0, 7)])));
    }
}

enum DriveState { SwitchOnDisabled, ReadyToSwitchOn, SwitchedOn, OperationEnabled, Fault, Unknown }

sealed class Cia402(FakeDrive drive)
{
    public readonly List<string> Trace = [];
    public static DriveState Decode(ushort status)
    {
        // TODO ⑤: 상태워드에서 필요한 비트만 남겨 비교한다. 0x4F 로 가리면 0x40 = SwitchOnDisabled, 0x08 = Fault. 0x6F 로 가리면 0x21·0x23·0x27
        return DriveState.Unknown;
    }
    public bool Enable()
    {
        Trace.Add(Decode(drive.StatusWord).ToString());
        // TODO ⑥: 0x06 → 0x07 → 0x0F 를 차례로 쓴다. 단계마다 상태워드가 기대한 상태가 됐는지 확인하고, 아니면 멈추고 false. 한꺼번에 0x0F 를 쓰면?
        return false;
    }
    public bool ResetFault()
    {
        // TODO ⑦: 컨트롤워드 비트 7을 0 → 1 로 바꾼다(올라가는 순간만 인정된다). Fault 에서 벗어났는지 돌려준다
        return false;
    }
}

/// 가짜 서보 드라이브. 고치지 않는다
sealed class FakeDrive
{
    DriveState state = DriveState.SwitchOnDisabled; ushort before;
    public ushort ControlWord; public bool OverCurrent;
    public ushort StatusWord => state switch { DriveState.SwitchOnDisabled => 0x0240, DriveState.ReadyToSwitchOn => 0x0221, DriveState.SwitchedOn => 0x0233 & ~0x10, DriveState.OperationEnabled => 0x0237, _ => 0x0208 };
    public void Tick()
    {
        int command = ControlWord & 0x0F; bool resetEdge = (ControlWord & 0x80) != 0 && (before & 0x80) == 0; before = ControlWord;
        if (OverCurrent) { state = DriveState.Fault; return; }
        state = state switch
        {
            DriveState.Fault when resetEdge => DriveState.SwitchOnDisabled,
            DriveState.SwitchOnDisabled when command == 0x06 => DriveState.ReadyToSwitchOn,
            DriveState.ReadyToSwitchOn when command == 0x07 => DriveState.SwitchedOn,
            DriveState.SwitchedOn when command == 0x0F => DriveState.OperationEnabled,
            _ => state,
        };
    }
}

static class Homing
{
    enum Phase { FastApproach, BackOff, SlowApproach, Done }
    /// Zero = 0점으로 정한 순간의 실제 위치. 항상 같은 곳이어야 한다
    public static (string Status, double Zero) Run(double start, bool twoStep, bool sensorBroken = false)
    {
        const double SensorEdge = 20, Fast = 0.2, Slow = 0.002, LowerLimit = 0;     // 1ms 에 움직이는 거리(mm)
        double position = start; var phase = Phase.FastApproach;
        for (int t = 0; t < 60_000; t++)
        {
            bool sensor = !sensorBroken && position < SensorEdge;
            if (position <= LowerLimit) return ("리밋까지 갔는데 센서를 못 봄 → 정지 + 알람", double.NaN);
            switch (phase)
            {
                case Phase.FastApproach:
                    if (!sensor) { position -= Fast; break; }
                    if (!twoStep) return ("완료", position);
                    phase = Phase.BackOff; break;
                // TODO ⑧: BackOff: 센서가 꺼지고 1mm 더 갈 때까지 뒤로(+) 빠진 뒤 SlowApproach 로
                // TODO ⑨: SlowApproach: 센서가 켜질 때까지 Slow 로 다가가고, 켜지면 그 위치를 0점으로 돌려준다
                default: return ("아직 안 만듦", position);
            }
        }
        return ("시간 초과 → 알람", double.NaN);
    }
}
