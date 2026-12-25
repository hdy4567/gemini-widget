// [정답] Ch 7-3 DMA 순환 버퍼 — CPU 가 바쁜 동안에도 UART 바이트를 놓치지 않기
// 원본: 05-mobot/devices/line_pi/serial_link.py   115200bps 직렬 수신. 운영체제가 버퍼링해 준다.
//       운영체제가 없는 MCU 에서는 DMA 가 그 일을 한다. 포트폴리오 펌웨어에는 DMA 코드가 없다.
// 보드 없이 1ms 단위로 흉내 낸다. 115200bps 는 1ms 에 약 11.5바이트이므로 12바이트로 계산한다.
// 실행: dotnet run -c Release
Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 처리가 가끔 늦어질 때 ─────────────────────────────────────────
Console.WriteLine("1. 1ms 마다 12바이트씩 200ms 동안 받기");
Console.WriteLine("   방식                          | 받음      | 놓침 | 넘침 감지");
foreach (var (name, size, pause) in new[]
{
    ("버퍼 256, 메인이 2ms 마다 확인", 256, 2),
    ("버퍼 256, 가끔 15ms 멈춤", 256, 15),
    ("버퍼 256, 가끔 30ms 멈춤", 256, 30),
    ("버퍼 512, 가끔 30ms 멈춤", 512, 30),
})
{
    var (got, lost, detected) = Line.Run(size, pause);
    Console.WriteLine($"   {name,-24} | {got,4}/2400 | {lost,4} | {(detected ? "예" : "아니요")}");
}
Console.WriteLine($"   필요한 크기 = 1ms 당 바이트 × 최대 멈춤 → 12 × 30 = {12 * 30}바이트보다 커야 한다");

// ── 2. 버퍼 끝에서 접히는 데이터 ─────────────────────────────────────
Console.WriteLine("\n2. 8칸 버퍼에 5글자씩 3번 (끝에서 앞으로 돌아간다)");
var ring = new DmaRing(8);
foreach (string text in new[] { "HELLO", "WORLD", "AGAIN" })
{
    ring.HardwareWrite(System.Text.Encoding.ASCII.GetBytes(text));
    Console.WriteLine($"   DMA 위치 {ring.WritePosition}, 읽은 것 \"{System.Text.Encoding.ASCII.GetString(ring.ReadNew())}\"");
}

// ── 3. 캐시가 있는 칩에서 ────────────────────────────────────────────
Console.WriteLine("\n3. DMA 는 메모리에 직접 쓰고, CPU 는 캐시를 본다 (캐시 줄 32바이트)");
var memory = new CachedMemory(64);
_ = memory.CpuRead(0);                                              // CPU 가 전에 이 버퍼를 읽은 적이 있다
memory.DmaWrite(0, 99);
Console.WriteLine($"   그냥 읽으면            {memory.CpuRead(0)}  ← 옛 값");
memory.Invalidate(0, 1);
Console.WriteLine($"   무효화한 뒤 읽으면     {memory.CpuRead(0)}");
memory.CpuWrite(40, 7); memory.DmaWrite(33, 55); memory.Invalidate(33, 1);
Console.WriteLine($"   같은 줄에 있던 내 변수  {memory.CpuRead(40)}  (7 을 써 두었는데 {(memory.CpuRead(40) == 7 ? "그대로" : "사라졌다 → DMA 버퍼는 캐시 줄 단위로 따로 둔다")})");
Console.WriteLine("\n→ DMA 가 절반(Half)과 끝(Full)에서 인터럽트를 주면, CPU 는 DMA 가 쓰지 않는 절반을 처리한다.");
Console.WriteLine("→ 넘친 것을 '모르는 것'이 가장 나쁘다. 놓쳤으면 프레임을 버리고 다시 맞춘다(5-1).");

static class Line
{
    /// 0~199ms 동안 받는다. 50ms 마다 한 번씩 메인 루프가 pause 만큼 멈춘다
    public static (int Got, int Lost, bool Detected) Run(int size, int pause)
    {
        var ring = new DmaRing(size); int sent = 0, got = 0, busyUntil = 0;
        for (int t = 0; t < 200 + pause; t++)
        {
            if (t < 200) { var bytes = new byte[12]; for (int i = 0; i < 12; i++) bytes[i] = (byte)(sent++ % 251); ring.HardwareWrite(bytes); }
            if (t < busyUntil || t % 2 != 0) continue;
            if (t % 50 == 48) { busyUntil = t + pause; continue; }
            got += ring.ReadNew().Length;
        }
        got += ring.ReadNew().Length;
        return (got, ring.Lost, ring.Lost > 0);
    }
}

/// DMA 가 채우는 순환 버퍼. 하드웨어는 '남은 개수'(NDTR)만 알려 준다
sealed class DmaRing(int capacity)
{
    readonly int size = capacity;
    readonly byte[] buffer = new byte[capacity]; long written, consumed;
    int remaining = capacity;                                          // NDTR 레지스터: size 에서 1 까지 줄고 다시 size
    public int Lost { get; private set; }
    public int WritePosition => (size - remaining) % size;
    public void HardwareWrite(byte[] bytes)                        // CPU 를 거치지 않는다
    {
        foreach (byte b in bytes) { buffer[size - remaining] = b; remaining = remaining == 1 ? size : remaining - 1; written++; }
    }
    /// 아직 안 읽은 바이트를 순서대로 돌려준다
    public byte[] ReadNew()
    {
        long unread = written - consumed;                          // 실제 칩에서는 Half/Full 인터럽트 횟수로 바퀴 수를 센다
        if (unread > size) { Lost += (int)(unread - size); consumed = written - size; unread = size; }
        var result = new byte[unread]; int start = (int)(consumed % size), first = Math.Min((int)unread, size - start);
        buffer.AsSpan(start, first).CopyTo(result);
        buffer.AsSpan(0, (int)unread - first).CopyTo(result.AsSpan(first));
        consumed = written;
        return result;
    }
}

/// 메모리 앞에 캐시가 있는 CPU. 줄 단위로 가져온다
sealed class CachedMemory(int size)
{
    const int LineSize = 32;
    readonly byte[] memory = new byte[size]; readonly Dictionary<int, byte[]> cache = [];
    byte[] LineOf(int address)
    {
        int line = address / LineSize;
        if (!cache.TryGetValue(line, out var copy)) cache[line] = copy = memory.AsSpan(line * LineSize, LineSize).ToArray();
        return copy;
    }
    public byte CpuRead(int address) => LineOf(address)[address % LineSize];
    public void CpuWrite(int address, byte value) => LineOf(address)[address % LineSize] = value;       // 아직 메모리에는 안 내려갔다
    public void DmaWrite(int address, byte value) => memory[address] = value;                            // 캐시는 모른다
    public void Invalidate(int address, int length)
    {
        for (int line = address / LineSize; line <= (address + length - 1) / LineSize; line++) cache.Remove(line);
    }
}
