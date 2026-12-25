// [깜지] Ch 7-1 레지스터 직접 제어 — 보드 없이, 주소에 숫자를 쓰면 LED 가 켜지는 원리
// 원본: 05-mobot/firmware/RobotWorkSimulation/RobotWorkSimulation.ino   digitalWrite(STEP_PIN, HIGH)
//       원본은 Arduino 함수를 쓴다. 그 함수가 안에서 하는 일이 이 실습이다. STM32 는 포트폴리오에 없다.
// 가짜 버스에 STM32F4 의 실제 주소를 그대로 썼다. 진짜 보드에서는 확인하지 않았다. 같은 일을 하는 C 코드는 파일 끝에 있다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. LED 켜기: 클럭 → 출력 모드 → 1 쓰기 ───────────────────────────
Console.WriteLine("1. PA5 의 LED 켜기");
foreach (bool clock in new[] { false, true })
{
    var bus = new Bus(); var led = new Gpio(bus, 5);
    if (clock) led.EnableClock();
    led.SetOutput(); led.On();
    Console.WriteLine($"   클럭 {(clock ? "켬   " : "안 켬")} → MODER=0x{bus.Read(Reg.GPIOA_MODER):X8}, LED {(bus.PinHigh(5) ? "켜짐" : "꺼짐")}");
}
Console.WriteLine($"   버스가 본 쓰기 순서: {string.Join(" → ", Blink().Log)}");

// ── 2. 다른 핀을 건드리지 않기 ───────────────────────────────────────
Console.WriteLine("\n2. PA13·PA14 는 디버거(SWD) 핀이다. MODER 초기값 0xA8000000 이 유지돼야 한다");
var safe = new Bus(); var pin = new Gpio(safe, 5); pin.EnableClock(); pin.SetOutput();
Console.WriteLine($"   해당 2비트만 바꿈 → 0x{safe.Read(Reg.GPIOA_MODER):X8} {(safe.Read(Reg.GPIOA_MODER) >> 26 == 0b101010 ? "디버거 살아 있음" : "디버거 끊김")}");
safe.Write(Reg.GPIOA_MODER, 1u << 10);
Console.WriteLine($"   통째로 1<<10 을 씀 → 0x{safe.Read(Reg.GPIOA_MODER):X8} {(safe.Read(Reg.GPIOA_MODER) >> 26 == 0b101010 ? "디버거 살아 있음" : "디버거 끊김")}");

// ── 3. 읽고-고치고-쓰기 사이에 인터럽트가 끼면 ───────────────────────
Console.WriteLine("\n3. 메인은 PA5(LED)를 켜고, 그 순간 인터럽트가 PA6(모터 정지)을 켠다");
foreach (bool atomic in new[] { false, true })
{
    var bus = new Bus(); var led = new Gpio(bus, 5); var motorStop = new Gpio(bus, 6);
    led.EnableClock(); led.SetOutput(); motorStop.SetOutput();
    bus.Interrupt = motorStop.On;                                  // 다음 '읽기' 직후에 한 번 끼어든다
    if (atomic) led.On(); else led.OnByReadModifyWrite();
    bus.RunPendingInterrupt();
    Console.WriteLine($"   {(atomic ? "BSRR 에 한 번 쓰기   " : "ODR 읽고 고쳐 쓰기  ")} → LED {(bus.PinHigh(5) ? "켜짐" : "꺼짐")}, 모터 정지 신호 {(bus.PinHigh(6) ? "켜짐" : "사라짐!")}");
}
Console.WriteLine("\n→ 주변장치 클럭을 안 켜면 쓰기가 조용히 버려진다. 오류가 안 나서 가장 오래 헤매는 실수다.");
Console.WriteLine("→ BSRR 은 1 을 쓴 핀만 바꾸고 읽을 필요가 없다. 그래서 중간에 끼어들 틈이 없다.");
// TODO ⑤ (졸업): volatile 을 빼면 컴파일러가 while (!(REG & FLAG)); 를 어떻게 바꿀 수 있나?
// TODO ⑥ (졸업): HAL_GPIO_TogglePin 은 켜기와 끄기 중 무엇을 할지 어떻게 정하나? 3번 문제는 없는가?

static Bus Blink() { var bus = new Bus { Trace = true }; var led = new Gpio(bus, 5); led.EnableClock(); led.SetOutput(); led.On(); led.Off(); return bus; }

static class Reg                                                   // STM32F4 참조 설명서의 주소
{
    public const uint RCC_AHB1ENR = 0x4002_3830, GPIOA_MODER = 0x4002_0000, GPIOA_ODR = 0x4002_0014, GPIOA_BSRR = 0x4002_0018;
    public const uint GPIOAEN = 1u << 0;
}

sealed class Gpio(Bus bus, int pin)
{
    public void EnableClock()
    {
        // TODO ①: RCC_AHB1ENR 에서 GPIOAEN 비트만 켠다. 다른 비트는 그대로 둔다
    }
    public void SetOutput()
    {
        // TODO ②: MODER 에서 이 핀의 2비트를 먼저 지우고 01(출력)을 넣는다. 지우지 않고 OR 만 하면 언제 틀리나?
    }
    public void On()
    {
        // TODO ③: BSRR 의 아래 16비트 중 이 핀 자리에 1 을 쓴다. 읽지 않는다
    }
    public void Off()
    {
        // TODO ④: BSRR 의 위 16비트(핀 + 16)에 1 을 쓰면 꺼진다
    }
    public void OnByReadModifyWrite() => bus.Write(Reg.GPIOA_ODR, bus.Read(Reg.GPIOA_ODR) | 1u << pin);   // 3번에서 비교하는 위험한 방법
}

/// 주소로 장치를 골라 주는 가짜 버스. 고치지 않는다
sealed class Bus
{
    uint clocks, moder = 0xA800_0000, odr;
    public Action? Interrupt; public bool Trace; public readonly List<string> Log = [];
    bool GpioOn => (clocks & Reg.GPIOAEN) != 0;
    public bool PinHigh(int pin) => (moder >> (pin * 2) & 3) == 1 && (odr >> pin & 1) == 1;
    public uint Read(uint address)
    {
        uint value = address switch { Reg.RCC_AHB1ENR => clocks, Reg.GPIOA_MODER => GpioOn ? moder : 0, Reg.GPIOA_ODR => GpioOn ? odr : 0, _ => 0 };
        if (address == Reg.GPIOA_ODR) RunPendingInterrupt();
        return value;
    }
    public void Write(uint address, uint value)
    {
        if (Trace) Log.Add($"{address switch { Reg.RCC_AHB1ENR => "AHB1ENR", Reg.GPIOA_MODER => "MODER", Reg.GPIOA_ODR => "ODR", Reg.GPIOA_BSRR => "BSRR", _ => "?" }}=0x{value:X}");
        if (address == Reg.RCC_AHB1ENR) { clocks = value; return; }
        if (!GpioOn) return;                                       // 클럭이 없으면 주변장치는 쓰기를 못 받는다
        if (address == Reg.GPIOA_MODER) moder = value;
        if (address == Reg.GPIOA_ODR) odr = value & 0xFFFF;
        if (address == Reg.GPIOA_BSRR) odr = odr & ~(value >> 16) | value & 0xFFFF;
    }
    public void RunPendingInterrupt() { var handler = Interrupt; Interrupt = null; handler?.Invoke(); }
}

/* 같은 일을 하는 C 코드 (STM32F4, 이 저장소에서는 빌드·실행하지 않았다)
레지스터:  RCC->AHB1ENR |= RCC_AHB1ENR_GPIOAEN;
           (void)RCC->AHB1ENR;                                     // 클럭이 들어올 때까지 잠깐 기다린다
           GPIOA->MODER = (GPIOA->MODER & ~(3u << 10)) | (1u << 10);
           GPIOA->BSRR  = 1u << 5;                                 // 켜기.  끄기는 1u << 21
HAL:       __HAL_RCC_GPIOA_CLK_ENABLE();
           HAL_GPIO_Init(GPIOA, &init);
           HAL_GPIO_WritePin(GPIOA, GPIO_PIN_5, GPIO_PIN_SET);
*/
