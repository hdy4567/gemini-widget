// [정답] Ch 7-2 타이머·디바운스·워치독 — 05-mobot AGV: 하트비트가 끊기면 스스로 멈추는 펌웨어
// 원본: 05-mobot/AGV/AgvRouteTest/ControlSession.h   connected(): (uint32_t)(now - lastHeartbeat_) >= timeoutMs_ → revoke()
//       04-moblekurly/MobleKurly_Arduino.ino         RELEASE_DEBOUNCE_MS, updateEmergencyButton()
// AGV 펌웨어는 팀원 담당이었다. 보드 없이 1ms 틱을 흉내 내 C# 으로 돌린다. STM32 라면 Tick() 이 TIM 인터럽트가 세운 플래그로 불린다.
// 실행: dotnet run -c Release
Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 49.7일 문제: 32비트 ms 시계가 0 으로 돌아갈 때 ─────────────────
Console.WriteLine("1. 시계 되돌아감: 마지막 하트비트에서 겨우 10ms 지났다. 끊긴 것인가? (제한 1000ms)");
uint last = uint.MaxValue - 4, now = unchecked(last + 10);
Console.WriteLine($"   last={last}, now={now}");
Console.WriteLine($"   now >= last + 1000  → {now >= unchecked(last + 1000)}   (제한 시각도 되돌아가 이번에는 우연히 맞음)");
uint before = uint.MaxValue - 500, soon = before + 10;
Console.WriteLine($"   시계가 돌기 직전 now={soon}: now >= last + 1000 → {soon >= unchecked(before + 1000)}  ← 10ms 만에 끊겼다고 오판");
Console.WriteLine($"   now - last >= 1000  → {unchecked(now - last) >= 1000}, {unchecked(soon - before) >= 1000}   (두 경우 모두 맞음)");

// ── 2. 하트비트 워치독 ───────────────────────────────────────────────
Console.WriteLine("\n2. 워치독 (하트비트 200ms 주기, 제한 1000ms, 3000ms 에 PC 가 죽음)");
Run("정상 펌웨어", blockAt: null);
Run("2900ms 에 delay(1500) 을 부르는 펌웨어", blockAt: 2_900);

static void Run(string name, uint? blockAt)
{
    const uint start = uint.MaxValue - 1_500;             // 일부러 시계가 도중에 0 으로 돌아가게 한다
    var firmware = new Firmware(1_000);
    firmware.Heartbeat(start); firmware.Start(start);
    uint? stoppedAt = null;
    for (uint t = 0; t <= 6_000 && stoppedAt is null; t++)
    {
        if (t % 200 == 0 && t < 3_000) firmware.Heartbeat(unchecked(start + t));
        if (blockAt is { } b && t > b && t < b + 1_500) continue;   // delay() 동안에는 loop 가 돌지 않는다
        firmware.Tick(unchecked(start + t));
        if (!firmware.MotorOn) stoppedAt = t;
    }
    Console.WriteLine($"   {name}: 마지막 하트비트 2800ms → 모터 정지 {stoppedAt}ms (끊긴 뒤 {stoppedAt - 2_800}ms)");
}

// ── 3. 버튼 디바운스 ─────────────────────────────────────────────────
Console.WriteLine("\n3. 버튼을 한 번 눌렀다 뗌 (누를 때와 뗄 때 접점이 5ms 정도 떨림)");
bool Raw(int t) => t switch { >= 100 and < 106 => t % 2 == 0, >= 106 and < 300 => true, >= 300 and < 306 => t % 2 == 1, _ => false };
int rawPresses = 0; bool previous = false;
var button = new Debounce(30); int presses = 0;
for (int t = 0; t < 500; t++)
{
    if (Raw(t) && !previous) rawPresses++;
    previous = Raw(t);
    if (button.Update(Raw(t), (uint)t)) { presses++; Console.WriteLine($"   {t}ms 눌림 확정"); }
}
Console.WriteLine($"   그대로 세면 {rawPresses}번, 디바운스하면 {presses}번");
Console.WriteLine("\n→ 워치독은 loop 가 살아 있어야 동작한다. loop 자체가 멈추는 경우는 MCU 의 하드웨어 워치독(IWDG)이 맡는다.");
Console.WriteLine("→ 비상정지는 디바운스를 기다리지 않는다. 누르는 순간 멈추고, 풀 때만 30ms 를 확인한다(원본도 이 방식).");

sealed class Firmware(uint timeoutMs)
{
    uint lastHeartbeat; bool open;
    public bool MotorOn { get; private set; }
    public void Heartbeat(uint now) { lastHeartbeat = now; open = true; }   // 실제로는 수신 인터럽트. 시각만 적고 바로 나온다
    public void Start(uint now) { if (open && !Expired(now)) MotorOn = true; }
    public void Tick(uint now)                                             // 1ms 마다. 절대 기다리지 않는다
    {
        if (open && Expired(now)) { open = false; MotorOn = false; }        // 하트비트가 다시 와도 모터는 저절로 켜지지 않는다
    }
    bool Expired(uint now) => unchecked(now - lastHeartbeat) >= timeoutMs;  // 부호 없는 뺄셈은 되돌아가도 '지난 시간'이 맞다
}

sealed class Debounce(uint stableMs)
{
    bool candidate, stable; uint changedAt;
    public bool Update(bool raw, uint now)                                  // 눌림이 확정되는 순간에만 true
    {
        if (raw != candidate) { candidate = raw; changedAt = now; }         // 값이 흔들리면 시간을 다시 잰다
        if (candidate == stable || unchecked(now - changedAt) < stableMs) return false;
        stable = candidate;
        return stable;
    }
}
