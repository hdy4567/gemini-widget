// [정답] Ch 3-1 프로세스·핸들 — 05-mobot 검사기: 외부 프로그램을 띄우고, 끝까지 책임지기
// 원본: 05-mobot/server/mobot/assembly_vision/csharp_inspector.py   RobotCamera.exe 를 실행해 검사 결과를 받는다
//       05-mobot/scripts/check_repository.py                       subprocess.run(..., check=True)
// 실행 파일이 따로 없어도 되게, 이 프로그램이 자기 자신을 '검사기' 역할로 다시 띄운다.
// 실행: dotnet run -c Release
using System.Diagnostics;

Console.OutputEncoding = System.Text.Encoding.UTF8;
if (args is ["inspector", var mode]) return Inspector(mode);

// ── 1. 실행 → 출력 읽기 → 종료 코드 ──────────────────────────────────
Console.WriteLine("1. 검사기 실행 (제한 3초)");
foreach (string m in new[] { "ok", "fail", "noisy", "hang" })
{
    var clock = Stopwatch.StartNew();
    var r = await Runner.RunAsync(m, TimeSpan.FromSeconds(m == "hang" ? 1 : 3));
    Console.WriteLine($"   {m,-5} → {r.Status}, 종료 코드 {r.ExitCode?.ToString() ?? "없음"}, 출력 {r.Output.Length}자{(r.Output.Length is > 0 and < 60 ? $" \"{r.Output.Trim()}\"" : "")}, 오류 출력 {r.Error.Length}자{(m == "hang" ? $", {clock.ElapsedMilliseconds / 100 / 10.0:F1}초 만에 정리" : "")}");
}
var missing = await Runner.RunAsync("ok", TimeSpan.FromSeconds(3), "없는프로그램.exe");
Console.WriteLine($"   없는 파일 → {missing.Status}");

// ── 2. 닫지 않은 핸들 ────────────────────────────────────────────────
Console.WriteLine("\n2. 파일 200번 열기 (열린 핸들 수)");
string path = Path.GetTempFileName(); var leaked = new List<FileStream>();
int start = Handles.Count();
Handles.OpenLeaky(path, 200, leaked); int leaky = Handles.Count();
foreach (var f in leaked) f.Dispose();
int cleaned = Handles.Count(); Handles.OpenProperly(path, 200); int proper = Handles.Count();
Console.WriteLine($"   닫지 않음: {leaky - start:+0;-0;0}개  |  Dispose 뒤: {cleaned - start:+0;-0;0}개  |  using 사용: {proper - cleaned:+0;-0;0}개");
File.Delete(path);
Console.WriteLine("\n→ 출력을 읽지 않고 종료만 기다리면, 파이프가 가득 찬 자식과 서로 기다리며 멈춘다(noisy 가 그 경우).");
Console.WriteLine("→ 제한 시간이 지나면 자식까지 끝낸다. 안 그러면 카메라를 붙잡은 프로세스가 남아 다음 실행이 실패한다.");
return 0;

/// 검사기 역할. 자식 프로세스에서만 실행된다
static int Inspector(string mode)
{
    switch (mode)
    {
        case "ok": Console.Write("{\"verdict\":\"PASS\"}"); return 0;
        case "fail": Console.Error.Write("camera not found"); return 3;
        case "noisy": for (int i = 0; i < 20_000; i++) { Console.Write("0123456789"); Console.Error.Write("0123456789"); } return 0;   // 파이프 크기를 넘긴다
        default: Thread.Sleep(20_000); return 0;                                                                                        // 멈춘 검사기
    }
}

sealed record RunResult(string Status, int? ExitCode, string Output, string Error);

static class Runner
{
    public static async Task<RunResult> RunAsync(string mode, TimeSpan limit, string? program = null)
    {
        var info = new ProcessStartInfo(program ?? Environment.ProcessPath!)
        { RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false, CreateNoWindow = true };
        // dotnet 으로 dll 을 실행한 경우에도 자기 자신을 다시 띄울 수 있게 한다
        if (program is null && Path.GetFileNameWithoutExtension(info.FileName) == "dotnet") info.ArgumentList.Add(Environment.GetCommandLineArgs()[0]);
        info.ArgumentList.Add("inspector"); info.ArgumentList.Add(mode);
        using var process = new Process { StartInfo = info };
        try { process.Start(); }
        catch (System.ComponentModel.Win32Exception) { return new("실행 실패", null, "", ""); }
        Task<string> output = process.StandardOutput.ReadToEndAsync(), error = process.StandardError.ReadToEndAsync();
        using var timer = new CancellationTokenSource(limit); bool killed = false;
        try { await process.WaitForExitAsync(timer.Token); }
        catch (OperationCanceledException) { process.Kill(entireProcessTree: true); await process.WaitForExitAsync(); killed = true; }
        return new(killed ? "시간 초과" : process.ExitCode == 0 ? "정상" : "실패", killed ? null : process.ExitCode, await output, await error);
    }
}

static class Handles
{
    // 리눅스는 /proc/self/fd 의 개수, 윈도우는 작업 관리자의 '핸들' 열과 같은 값
    public static int Count()
    {
        if (OperatingSystem.IsLinux()) return Directory.GetFiles("/proc/self/fd").Length;
        using var me = Process.GetCurrentProcess(); return me.HandleCount;
    }
    public static void OpenLeaky(string path, int times, List<FileStream> kept)
    { for (int i = 0; i < times; i++) kept.Add(new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite)); }
    public static void OpenProperly(string path, int times)
    {
        for (int i = 0; i < times; i++) { using var file = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite); }
    }
}
