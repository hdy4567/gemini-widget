// [정답] 상부 ⑨ 앱 구조 — 05-mobot 관제: MVVM 과 DI 를 직접 만들고, 느린 카메라 한 대를 가두기
// 원본: 05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs   INotifyPropertyChanged 를 직접 구현, 카메라 오류를 카메라마다 나눔
//       05-mobot/WPF/RobotFactory.Admin/ViewModels/ScreenModels.cs         로그인·메인 화면의 ViewModel
// WPF 화면(XAML)은 윈도우에서만 돌아 ViewModel 까지만 만들었다. 이 클래스들은 WPF 프로젝트로 그대로 옮길 수 있다.
// 실행: dotnet run -c Release
using System.Collections.Concurrent;
using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Windows.Input;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 버튼 하나: 실행 중 잠김, 실패, 취소 ───────────────────────────
Console.WriteLine("1. '원점 복귀' 버튼 (WPF 라면 Button 의 Command 에 바인딩)");
foreach (var (name, work, cancel) in new (string, Func<CancellationToken, Task>, bool)[]
{
    ("정상", t => Task.Delay(30, t), false), ("장비 오류", async t => { await Task.Delay(30, t); throw new IOException("응답 없음"); }, false), ("사람이 취소", t => Task.Delay(5000, t), true),
})
{
    var axis = new AxisViewModel(work); var changed = new List<string>(); axis.PropertyChanged += (_, e) => changed.Add($"{e.PropertyName}={(e.PropertyName == nameof(axis.Status) ? axis.Status : "")}");
    var running = axis.Home.ExecuteAsync(); bool locked = !axis.Home.CanExecute(null); axis.Home.Execute(null);     // 실행 중에 또 누른다
    if (cancel) axis.Home.Cancel();
    await running; Console.WriteLine($"   {name}: 실행 중 잠김 {locked}, 실행 횟수 {axis.Runs}, 끝난 뒤 다시 누를 수 있음 {axis.Home.CanExecute(null)}, 알림 [{string.Join(", ", changed)}]");
}

// ── 2. 카메라 4대 중 한 대가 느리면 ──────────────────────────────────
Console.WriteLine("\n2. CAM3 만 500ms 씩 늦음. 1초 동안 카메라별로 갱신된 횟수 (정상은 20ms 마다 한 장)");
string[] names = ["CAM1", "CAM2", "CAM3", "CAM4"];
foreach (var (name, run) in new (string, Func<ICamera[], CameraTile[], CancellationToken, Task>)[] { ("모두 함께 기다림 (WhenAll)", CameraLoops.TogetherAsync), ("카메라마다 따로 + 제한 100ms", (c, t, k) => CameraLoops.SeparateAsync(c, t, 100, k)) })
{
    var cameras = names.Select(n => (ICamera)new FakeCamera(n == "CAM3" ? 500 : 20, ignoresCancel: n == "CAM3")).ToArray(); var tiles = names.Select(n => new CameraTile(n)).ToArray();
    using var stop = new CancellationTokenSource(1000); await run(cameras, tiles, stop.Token);
    Console.WriteLine($"   {name}: {string.Join("  ", tiles.Select(t => $"{t.Name} {t.Frames}장{(t.Status == "정상" ? "" : $"({t.Status})")}"))}, 순서가 뒤바뀐 프레임 {tiles.Sum(t => t.OutOfOrder)}");
}

// ── 3. Generic Host: 조립은 한곳에서 ─────────────────────────────────
Console.WriteLine("\n3. 설정 파일 + DI + 백그라운드 서비스");
var log = new ConcurrentQueue<string>(); var builder = Host.CreateApplicationBuilder();
builder.Logging.ClearProviders();
builder.Services.Configure<LineOptions>(builder.Configuration.GetSection("Line"));
builder.Services.AddSingleton(log);
Composition.Register(builder.Services);
using (var host = builder.Build())
{
    var line = host.Services.GetService<LineViewModel>(); if (line is null) Console.WriteLine("   LineViewModel 이 등록되지 않음");
    else
    {
        int drawn = 0; line.PropertyChanged += (_, e) => { if (e.PropertyName == nameof(line.Speed)) drawn++; };
        await host.StartAsync(); await Task.Delay(520); await host.StopAsync();
        Console.WriteLine($"   설정: 카메라 {line.CameraCount}대, 화면 갱신 {line.RefreshMs}ms 마다");
        Console.WriteLine($"   장비가 보낸 값이 화면보다 훨씬 많은가? {line.Received > drawn * 5}, 화면 갱신은 11번 이하인가? {drawn <= 11}, 마지막 값까지 반영? {line.Speed == line.Received}");
        Console.WriteLine($"   종료 순서: {string.Join(" → ", log)}");
    }
}
Console.WriteLine("\n→ 화면은 ICamera·IPlc 같은 인터페이스만 안다. 그래서 위 시험을 장비 없이 돌릴 수 있었다.");
Console.WriteLine("→ 취소를 무시하는 카메라도 있다. 제한 시간이 지나면 기다리기를 그만두고, 늦게 온 프레임은 번호로 버린다.");

abstract class ObservableObject : INotifyPropertyChanged
{
    public event PropertyChangedEventHandler? PropertyChanged;
    protected void Raise(string name) => PropertyChanged?.Invoke(this, new(name));
    /// 값이 달라졌을 때만 바꾸고 알린다
    protected bool Set<T>(ref T field, T value, [CallerMemberName] string name = "")
    {
        if (EqualityComparer<T>.Default.Equals(field, value)) return false;
        field = value; Raise(name);
        return true;
    }
}

sealed class AsyncRelayCommand(Func<CancellationToken, Task> work, Action<Exception> onError) : ICommand
{
    CancellationTokenSource? running;
    public event EventHandler? CanExecuteChanged;
    public bool CanExecute(object? parameter) => running is null;
    public async void Execute(object? parameter) => await ExecuteAsync();              // async void 는 여기(이벤트에서 불리는 곳)에만
    public async Task ExecuteAsync()
    {
        if (running is not null) return;
        running = new(); CanExecuteChanged?.Invoke(this, EventArgs.Empty);
        try { await work(running.Token); }
        catch (Exception e) { onError(e); }
        finally { running.Dispose(); running = null; CanExecuteChanged?.Invoke(this, EventArgs.Empty); }
    }
    public void Cancel() => running?.Cancel();
}

sealed class AxisViewModel : ObservableObject
{
    string status = "대기"; public string Status { get => status; private set => Set(ref status, value); }
    public int Runs { get; private set; } public AsyncRelayCommand Home { get; }
    public AxisViewModel(Func<CancellationToken, Task> move) =>
        Home = new(async t => { Runs++; Status = "이동 중"; await move(t); Status = "원점 완료"; }, e => Status = e is OperationCanceledException ? "취소됨" : $"오류: {e.Message}");
}

interface ICamera { Task<int> CaptureAsync(CancellationToken token); }               // 프레임 번호를 돌려준다
sealed class FakeCamera(int delayMs, bool ignoresCancel) : ICamera
{
    int number;
    public async Task<int> CaptureAsync(CancellationToken token) { int mine = Interlocked.Increment(ref number); await Task.Delay(delayMs, ignoresCancel ? default : token); return mine; }
}
sealed class CameraTile(string name) : ObservableObject
{
    string status = "정상"; int last; public string Name => name; public int Frames, OutOfOrder;
    public string Status { get => status; set => Set(ref status, value); }
    public void Show(int frame) { if (frame <= last) { OutOfOrder++; return; } last = frame; Frames++; Status = "정상"; }
}

static class CameraLoops
{
    public static async Task TogetherAsync(ICamera[] cameras, CameraTile[] tiles, CancellationToken stop)
    {
        while (!stop.IsCancellationRequested)
        {
            int[] frames; try { frames = await Task.WhenAll(cameras.Select(c => c.CaptureAsync(stop))); } catch (OperationCanceledException) { return; }
            for (int i = 0; i < tiles.Length; i++) tiles[i].Show(frames[i]);
        }
    }
    public static Task SeparateAsync(ICamera[] cameras, CameraTile[] tiles, int timeoutMs, CancellationToken stop)
    {
        return Task.WhenAll(cameras.Select((c, i) => OneAsync(c, tiles[i], timeoutMs, stop)));
    }
    static async Task OneAsync(ICamera camera, CameraTile tile, int timeoutMs, CancellationToken stop)
    {
        while (!stop.IsCancellationRequested)
        {
            using var limit = CancellationTokenSource.CreateLinkedTokenSource(stop); limit.CancelAfter(timeoutMs);
            var capture = camera.CaptureAsync(limit.Token);
            try { tile.Show(await capture.WaitAsync(limit.Token)); }
            catch (OperationCanceledException) when (!stop.IsCancellationRequested)
            {
                tile.Status = "응답 지연";
                try { await capture.WaitAsync(stop); } catch (OperationCanceledException) { }
            }
            catch (OperationCanceledException) { }
        }
    }
}

sealed class LineOptions { public int CameraTimeoutMs { get; set; } = 100; public int RefreshMs { get; set; } = 50; public string[] Cameras { get; set; } = []; }
interface IPlc { IAsyncEnumerable<int> ReadAsync(CancellationToken token); void Stop(); }
sealed class FakePlc(ConcurrentQueue<string> log) : IPlc
{
    public async IAsyncEnumerable<int> ReadAsync([EnumeratorCancellation] CancellationToken token)
    { for (int n = 0; ;) { for (int i = 0; i < 20; i++) yield return ++n; try { await Task.Delay(10, token); } catch (OperationCanceledException) { yield break; } } }
    public void Stop() => log.Enqueue("장비 정지");
}

/// 화면 쪽. 장비 스레드는 값만 놓고 가고, 화면은 자기 박자로 읽는다
sealed class LineViewModel(Microsoft.Extensions.Options.IOptions<LineOptions> options) : ObservableObject
{
    int latest, speed; public int Received => Volatile.Read(ref latest); public int Speed { get => speed; private set => Set(ref speed, value); }
    public int CameraCount => options.Value.Cameras.Length; public int RefreshMs => options.Value.RefreshMs;
    public void Offer(int value) => Volatile.Write(ref latest, value);       // 장비 스레드에서 불린다. 화면을 건드리지 않는다
    public void Refresh() => Speed = Received;                               // WPF 라면 DispatcherTimer 가 부른다
}

sealed class LineService(IPlc plc, LineViewModel view, ConcurrentQueue<string> log) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stop)
    {
        //  (키워드: await foreach, PeriodicTimer, Task.WhenAll)
        async Task Receive() { await foreach (int value in plc.ReadAsync(stop)) view.Offer(value); }
        async Task Draw()
        {
            using var timer = new PeriodicTimer(TimeSpan.FromMilliseconds(view.RefreshMs));
            try { while (await timer.WaitForNextTickAsync(stop)) view.Refresh(); } catch (OperationCanceledException) { }
        }
        await Task.WhenAll(Receive(), Draw()); view.Refresh();
    }
    public override async Task StopAsync(CancellationToken token)
    {
        log.Enqueue("새 명령 막기"); plc.Stop();
        await base.StopAsync(token); log.Enqueue("통신 끝"); log.Enqueue("기록 저장");
    }
}

static class Composition
{
    /// 어떤 인터페이스에 어떤 구현을 끼울지 정하는 유일한 곳. 실물로 바꿀 때 여기만 고친다
    public static void Register(IServiceCollection services)
    {
        services.AddSingleton<IPlc, FakePlc>();
        services.AddSingleton<LineViewModel>();
        services.AddHostedService<LineService>();
    }
}
