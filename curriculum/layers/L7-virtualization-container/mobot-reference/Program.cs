// [정답] 상부 ⑦ 프로세스 격리 — 05-mobot 검사기가 메모리를 다 써도 관제는 살아 있게
// 원본: 05-mobot/server/mobot/assembly_vision/csharp_inspector.py   RobotCamera.exe 를 별도 프로세스로 띄운다. 메모리 제한은 걸지 않는다.
// 윈도우는 Job Object, 리눅스는 cgroup(systemd-run)으로 같은 일을 한다. 컨테이너의 --memory 도 cgroup 이다.
// 실행: dotnet run -c Release
using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;

Console.OutputEncoding = System.Text.Encoding.UTF8;
if (args is ["eat", var mb]) { Eater.Run(int.Parse(mb)); return; }
const int LimitMb = 120, WantMb = 240;

// ── 1. 제한 없이 / 제한을 걸고 ───────────────────────────────────────
Console.WriteLine($"1. 메모리를 {WantMb}MB 쓰려는 검사기");
var free = Sandbox.Run(null, $"{WantMb}"); Console.WriteLine($"   제한 없음        → {free.Reached}MB 까지 사용, {free.Ending}");
var held = Sandbox.Run(LimitMb, $"{WantMb}"); Console.WriteLine($"   {LimitMb}MB 로 제한 → {(held.Skipped ? held.Ending : $"{held.Reached}MB 까지 사용, {held.Ending}")}");
Console.WriteLine($"   관제 프로그램은 {(Environment.ProcessId > 0 ? "계속 동작 중" : "")}");

// ── 2. 같은 개념, 다른 이름 ──────────────────────────────────────────
Console.WriteLine("""

2. 대응표
   하려는 일            | 윈도우                              | 리눅스(컨테이너)
   메모리 제한          | Job Object PROCESS_MEMORY           | cgroup memory.max   (docker --memory)
   넘었을 때            | 할당이 실패한다 (프로그램이 처리)    | 커널이 죽인다 (OOM kill, 종료 137)
   CPU 제한             | Job Object CPU rate                 | cgroup cpu.max      (docker --cpus)
   한꺼번에 끝내기      | KILL_ON_JOB_CLOSE                   | cgroup.kill         (docker stop)
   안 보이게 나누기     | (컨테이너의 silo)                   | namespace (pid, net, mount)
""");
Console.WriteLine("→ 격리해도 띄운 쪽이 '왜 죽었나'를 기록하고, 다시 띄울지 멈출지 정해야 한다. 계속 다시 띄우면 불량을 놓친다.");

/// 자식 역할: 10MB 씩 실제로 써 가며 어디까지 갔는지 출력한다
static unsafe class Eater
{
    public static void Run(int mb)
    {
        for (int used = 10; used <= mb; used += 10)
        {
            void* p;
            try { p = NativeMemory.Alloc(10_000_000); } catch (OutOfMemoryException) { Console.WriteLine("할당 실패"); Environment.Exit(7); return; }
            NativeMemory.Fill(p, 10_000_000, 1);                    // 실제로 써야 메모리를 차지한다
            Console.WriteLine(used); Console.Out.Flush();
        }
        Console.WriteLine("끝");
    }
}

sealed record Outcome(int Reached, string Ending, bool Skipped = false);

static class Sandbox
{
    public static Outcome Run(int? limitMb, params string[] eatArguments)
    {
        var info = new ProcessStartInfo(Environment.ProcessPath!) { RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false };
        if (Path.GetFileNameWithoutExtension(info.FileName) == "dotnet") info.ArgumentList.Add(Environment.GetCommandLineArgs()[0]);
        info.ArgumentList.Add("eat"); foreach (string a in eatArguments) info.ArgumentList.Add(a);

        if (limitMb is { } mb && OperatingSystem.IsLinux())
        {
            //  스왑을 0 으로 안 하면 제한을 넘어도 디스크로 밀려나 느려지기만 할 수 있다
            var wrapped = new ProcessStartInfo("systemd-run") { RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false };
            foreach (string a in new[] { "--user", "--scope", "--quiet", "-p", $"MemoryMax={mb}M", "-p", "MemorySwapMax=0", "--", info.FileName }.Concat(info.ArgumentList)) wrapped.ArgumentList.Add(a);
            info = wrapped;
        }
        Process? child;
        try { child = Process.Start(info); } catch (Win32Exception) { return new(0, "systemd-run 이 없어 건너뜀", true); }
        using (child)
        {
            // 윈도우: 시작한 다음 상자에 넣는다. 그 사이에 쓴 메모리도 상자에 들어간 뒤로는 제한에 포함된다
            using var job = limitMb is { } m && OperatingSystem.IsWindows() ? new Job(m, child!) : null;
            var error = child!.StandardError.ReadToEndAsync(); string[] lines = child.StandardOutput.ReadToEnd().Split('\n', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries);
            child.WaitForExit(); int reached = lines.Select(l => int.TryParse(l, out int n) ? n : 0).DefaultIfEmpty().Max();
            if (reached == 0 && child.ExitCode != 0) return new(0, $"이 환경에서는 제한을 걸 수 없어 건너뜀 (종료 {child.ExitCode})", true);
            return new(reached, child.ExitCode switch { 0 => "정상 종료", 7 => "할당 실패를 스스로 처리하고 종료", 137 => "커널이 강제 종료(137)", var code => $"종료 코드 {code}" });
        }
    }
}

/// 윈도우 Job Object: 프로세스를 넣는 상자
sealed class Job : IDisposable
{
    [StructLayout(LayoutKind.Sequential)] struct Basic { public long PerProcessTime, PerJobTime; public uint LimitFlags; public nuint MinWorkingSet, MaxWorkingSet; public uint ActiveProcessLimit; public nuint Affinity; public uint PriorityClass, SchedulingClass; }
    [StructLayout(LayoutKind.Sequential)] struct IoCounters { public ulong A, B, C, D, E, F; }
    [StructLayout(LayoutKind.Sequential)] struct Extended { public Basic Basic; public IoCounters Io; public nuint ProcessMemoryLimit, JobMemoryLimit, PeakProcess, PeakJob; }
    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)] static extern nint CreateJobObject(nint security, string? name);
    [DllImport("kernel32.dll", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)] static extern bool SetInformationJobObject(nint job, int kind, ref Extended info, int size);
    [DllImport("kernel32.dll", SetLastError = true)] [return: MarshalAs(UnmanagedType.Bool)] static extern bool AssignProcessToJobObject(nint job, nint process);
    [DllImport("kernel32.dll")] [return: MarshalAs(UnmanagedType.Bool)] static extern bool CloseHandle(nint handle);
    const uint ProcessMemory = 0x100, KillOnJobClose = 0x2000; const int ExtendedLimitInformation = 9;
    readonly nint handle;
    public Job(int limitMb, Process process)
    {
        handle = CreateJobObject(0, null); if (handle == 0) throw new Win32Exception();
        var info = new Extended { Basic = new() { LimitFlags = ProcessMemory | KillOnJobClose }, ProcessMemoryLimit = (nuint)limitMb * 1024 * 1024 };
        if (!SetInformationJobObject(handle, ExtendedLimitInformation, ref info, Marshal.SizeOf<Extended>())) throw new Win32Exception();
        if (!AssignProcessToJobObject(handle, process.Handle)) throw new Win32Exception();
    }
    public void Dispose() => CloseHandle(handle);                    // KillOnJobClose 이므로 남은 자식도 함께 끝난다
}
