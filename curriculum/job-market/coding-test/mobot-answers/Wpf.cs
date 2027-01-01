// W1~W4, W10: 화면 없이 확인할 수 있는 WPF 코드
using System.Collections;
using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Windows.Input;

class ViewModelBase : INotifyPropertyChanged
{
    public event PropertyChangedEventHandler PropertyChanged;
    protected void Raise([CallerMemberName] string name = null)
        => PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));
}
class MotorViewModel : ViewModelBase
{
    double temp;
    public double Temp
    {
        get => temp;
        set
        {
            if (temp == value) return;
            temp = value;
            Raise();
            Raise(nameof(State));
        }
    }
    public string State => Temp >= 80 ? "ERROR" : "OK";
}
class RelayCommand : ICommand
{
    readonly Action run; readonly Func<bool> can;
    public RelayCommand(Action run, Func<bool> can = null) { this.run = run; this.can = can; }
    public event EventHandler CanExecuteChanged;
    public bool CanExecute(object p) => can == null || can();
    public void Execute(object p) => run();
    public void Refresh() => CanExecuteChanged?.Invoke(this, EventArgs.Empty);
}
class Poller
{
    public int n; public List<string> log = new List<string>();
    async Task<double> ReadAsync(CancellationToken t) { await Task.Delay(5, t); n++; if (n == 2) throw new InvalidOperationException("끊김"); return n; }
    public async Task PollAsync(CancellationToken token)
    {
        try
        {
            while (true)
            {
                try { log.Add("값 " + await ReadAsync(token)); }
                catch (Exception ex) when (!(ex is OperationCanceledException)) { log.Add("오류"); }
                await Task.Delay(20, token);
            }
        }
        catch (OperationCanceledException) { log.Add("정상 종료"); }
    }
}
class SpeedViewModel : INotifyDataErrorInfo
{
    string error; int speed;
    public event EventHandler<DataErrorsChangedEventArgs> ErrorsChanged;
    public bool HasErrors => error != null;
    public IEnumerable GetErrors(string name) => error == null ? new string[0] : new[] { error };
    public int Speed
    {
        get => speed;
        set
        {
            speed = value;
            error = value < 0 || value > 100 ? "0~100만 입력하세요" : null;
            ErrorsChanged?.Invoke(this, new DataErrorsChangedEventArgs(nameof(Speed)));
        }
    }
}
static class Wpf
{
    public static void AddLog(ObservableCollection<string> logs, string s, int max)
    {
        logs.Insert(0, s);
        while (logs.Count > max) logs.RemoveAt(logs.Count - 1);
    }
}
