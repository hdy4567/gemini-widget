// [깜지] Ch 7-2 타이머·디바운스·워치독 — 05-mobot AGV: 하트비트가 끊기면 스스로 멈추는 펌웨어
// 원본: 05-mobot/AGV/AgvRouteTest/ControlSession.h   connected(): (uint32_t)(now - lastHeartbeat_) >= timeoutMs_ → revoke()
//       04-moblekurly/MobleKurly_Arduino.ino         RELEASE_DEBOUNCE_MS, updateEmergencyButton()
// AGV 펌웨어는 팀원 담당이었다. 보드 없이 1ms 틱을 흉내 내 C# 으로 돌린다. STM32 라면 Tick() 이 TIM 인터럽트가 세운 플래그로 불린다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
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
// TODO ⑤ (졸업): 2번의 두 결과가 600ms 차이 나는 이유는? 펌웨어 loop 에서 delay() 를 쓰면 안 되는 이유와 연결한다
// TODO ⑥ (졸업): 인터럽트(Heartbeat)와 메인 루프(Tick)가 같은 변수를 쓴다. C 라면 무엇을 붙이고, 언제 인터럽트를 막아야 하나?

sealed class Firmware(uint timeoutMs)
{
    uint lastHeartbeat; bool open;
    public bool MotorOn { get; private set; }
    public void Heartbeat(uint now) { lastHeartbeat = now; open = true; }   // 실제로는 수신 인터럽트. 시각만 적고 바로 나온다
    public void Start(uint now) { if (open && !Expired(now)) MotorOn = true; }
    public void Tick(uint now)                                             // 1ms 마다. 절대 기다리지 않는다
    {
        // TODO ②: 연결 중인데 Expired 이면 연결을 닫고 모터를 끈다. 여기서 기다리는 코드를 쓰면 안 된다
    }
    bool Expired(uint now) => false;   // TODO ①: 마지막 하트비트부터 지난 시간이 timeoutMs 이상인지 본다. 1번에서 맞았던 식을 쓴다
}

sealed class Debounce(uint stableMs)
{
    bool candidate = false, stable = false; uint changedAt = 0;
    public bool Update(bool raw, uint now)                                  // 눌림이 확정되는 순간에만 true
    {
        // TODO ③: raw 가 candidate 와 다르면 candidate 를 바꾸고 시각을 다시 적는다
        // TODO ④: candidate 가 stableMs 동안 그대로면 stable 로 확정한다. '눌림'이 확정되는 순간에만 true 를 돌려준다
        return false;
    }
}
