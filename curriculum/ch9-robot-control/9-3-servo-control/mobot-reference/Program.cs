// [정답] Ch 9-3 서보 제어 — 05-mobot 벨트·로봇: 목표 위치를 따라가고, 원점을 찾고, 알람에서 돌아오기
// 원본: 05-mobot/firmware/RobotWorkSimulation/RobotWorkSimulation.ino   STEP_PIN 펄스로 벨트를 돌린다(위치를 확인하지 않는 스텝 모터)
//       CiA402 서보 드라이브와 PID 는 포트폴리오에 없다. 모터·드라이브·원점 센서 모두 가짜이고 숫자는 실습용이다.
// 실행: dotnet run -c Release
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

sealed class Pid(double kp, double ki, double kd)
{
    double integral; public bool AntiWindup = true;
    public double Update(double error, double velocity, double dt, double limit)
    {
        double output = kp * error - kd * velocity;
        double next = integral + error * dt, total = output + ki * next;
        bool pushing = Math.Abs(total) > limit && Math.Sign(total) == Math.Sign(error);
        if (!AntiWindup || !pushing) integral = next;
        output += ki * integral;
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
            double acceleration = (torque - Friction * velocity - Gravity) / Mass;
            velocity += acceleration * dt;
            position += velocity * dt;
            peak = Math.Max(peak, position);
            if (Math.Abs(target - position) > 0.05) settled = -1; else if (settled < 0) settled = i;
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
        return (status & 0x4F) switch { 0x40 => DriveState.SwitchOnDisabled, 0x08 => DriveState.Fault, _ =>
            (status & 0x6F) switch { 0x21 => DriveState.ReadyToSwitchOn, 0x23 => DriveState.SwitchedOn, 0x27 => DriveState.OperationEnabled, _ => DriveState.Unknown } };
    }
    public bool Enable()
    {
        Trace.Add(Decode(drive.StatusWord).ToString());
        foreach (var (control, expected) in new (ushort, DriveState)[] { (0x06, DriveState.ReadyToSwitchOn), (0x07, DriveState.SwitchedOn), (0x0F, DriveState.OperationEnabled) })
        {
            drive.ControlWord = control; drive.Tick();
            var now = Decode(drive.StatusWord); Trace.Add(now.ToString());
            if (now != expected) return false;
        }
        return true;
    }
    public bool ResetFault()
    {
        drive.ControlWord = 0; drive.Tick();
        drive.ControlWord = 0x80; drive.Tick();
        return Decode(drive.StatusWord) != DriveState.Fault;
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
                case Phase.BackOff:
                    position += Fast;
                    if (position > SensorEdge + 1) phase = Phase.SlowApproach;
                    break;
                case Phase.SlowApproach:
                    if (sensor) return ("완료", position);
                    position -= Slow; break;
            }
        }
        return ("시간 초과 → 알람", double.NaN);
    }
}
