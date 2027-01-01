// A1~A16: 장비 데이터
using System.Collections.Concurrent;
using System.Globalization;

class TagParser
{
    const string S = "<start>", E = "<end>";
    string buf = "";
    public List<string> Feed(string chunk)
    {
        var result = new List<string>();
        buf += chunk;
        while (true)
        {
            int e = buf.IndexOf(E, StringComparison.Ordinal);
            if (e < 0) break;
            string head = buf.Substring(0, e);
            int s = head.LastIndexOf(S, StringComparison.Ordinal);
            if (s >= 0) result.Add(head.Substring(s + S.Length));
            buf = buf.Substring(e + E.Length);
        }
        return result;
    }
}
class LenParser
{
    readonly List<byte> buf = new List<byte>();
    public List<byte[]> Feed(byte[] chunk)
    {
        var result = new List<byte[]>();
        buf.AddRange(chunk);
        while (buf.Count >= 1 && buf.Count >= 1 + buf[0])
        {
            int len = buf[0];
            result.Add(buf.GetRange(1, len).ToArray());
            buf.RemoveRange(0, 1 + len);
        }
        return result;
    }
}
class RingBuffer<T>
{
    readonly T[] a; int head, count;
    public RingBuffer(int size) { a = new T[size]; }
    public int Count => count;
    public void Push(T v)
    {
        a[(head + count) % a.Length] = v;
        if (count == a.Length) head = (head + 1) % a.Length;
        else count++;
    }
    public T Pop()
    {
        if (count == 0) throw new InvalidOperationException("비어 있음");
        T v = a[head];
        head = (head + 1) % a.Length;
        count--;
        return v;
    }
}
sealed class Logger { static readonly Lazy<Logger> one = new Lazy<Logger>(() => new Logger()); public static Logger Instance => one.Value; private Logger() { } }
class Sensor { public event Action<double> Changed; double v; public double Value { get => v; set { if (v == value) return; v = value; Changed?.Invoke(v); } } }

static class Equipment
{
    public static bool A3(string hex)
    {
        byte[] b;
        try { b = hex.Split(' ').Select(x => Convert.ToByte(x, 16)).ToArray(); }
        catch (Exception ex) when (ex is FormatException || ex is OverflowException || ex is ArgumentException) { return false; }
        if (b.Length < 2) return false;
        byte x2 = 0;
        for (int i = 0; i < b.Length - 1; i++) x2 ^= b[i];
        return x2 == b[b.Length - 1];
    }
    public static double? A4(string msg, string key)
    {
        foreach (var part in msg.Split(';'))
        {
            int i = part.IndexOf('=');
            if (i <= 0) continue;
            if (part.Substring(0, i).Trim() != key) continue;
            if (double.TryParse(part.Substring(i + 1), NumberStyles.Float, CultureInfo.InvariantCulture, out var v)) return v;
        }
        return null;
    }
    public static int Big(byte[] b) => (b[0] << 8) | b[1];
    public static int Little(byte[] b) => b[0] | (b[1] << 8);
    public static Dictionary<string, int> A6(string[] rows)
    {
        var last = new Dictionary<string, (int time, int value)>(StringComparer.OrdinalIgnoreCase);
        foreach (var r in rows)
        {
            var p = r.Split(',');
            if (p.Length != 3) continue;
            string id = p[0].Trim();
            if (id == "" || !int.TryParse(p[1], out var t) || !int.TryParse(p[2], out var v)) continue;
            if (!last.TryGetValue(id, out var old) || t >= old.time) last[id] = (t, v);
        }
        return last.ToDictionary(k => k.Key, k => k.Value.value);
    }
    public static double A7(double?[] data, double min, double max)
    {
        double sum = 0; int n = 0;
        foreach (var d in data)
        {
            if (d == null || double.IsNaN(d.Value)) continue;
            if (d < min || d > max) continue;
            sum += d.Value; n++;
        }
        return n == 0 ? 0 : sum / n;
    }
    public static List<double> A8(double[] a, int n)
    {
        var q = new Queue<double>(); double sum = 0; var res = new List<double>();
        foreach (var x in a)
        {
            q.Enqueue(x); sum += x;
            if (q.Count > n) sum -= q.Dequeue();
            res.Add(sum / q.Count);
        }
        return res;
    }
    public static List<int> A9(int[] temp, int limit, int need)
    {
        var alarms = new List<int>(); int run = 0;
        for (int i = 0; i < temp.Length; i++)
        {
            run = temp[i] >= limit ? run + 1 : 0;
            if (run == need) alarms.Add(i);
        }
        return alarms;
    }
    public static List<bool> A10(int[] temp)
    {
        const int On = 80, Off = 75;
        bool alarm = false; var res = new List<bool>();
        foreach (var t in temp)
        {
            if (!alarm && t >= On) alarm = true;
            else if (alarm && t <= Off) alarm = false;
            res.Add(alarm);
        }
        return res;
    }
    public static List<string> A11(int code)
    {
        string[] names = { "DOOR", "TEMP", "MOTOR", "AIR" };
        var on = new List<string>();
        for (int i = 0; i < names.Length; i++)
            if ((code & (1 << i)) != 0) on.Add(names[i]);
        return on;
    }
    public static string A12(string[] states)
    {
        string[] order = { "EMERGENCY", "ERROR", "WARNING", "RUN", "IDLE" };
        foreach (var o in order)
            if (states.Contains(o)) return o;
        return "UNKNOWN";
    }
    public static async Task<bool> A13(Func<Task<bool>> send, int max, int timeoutMs)
    {
        for (int i = 0; i < max; i++)
        {
            var job = send();
            if (await Task.WhenAny(job, Task.Delay(timeoutMs)) == job && await job) return true;
        }
        return false;
    }
    public static int A15()
    {
        var q = new BlockingCollection<int>(100);
        int sum = 0;
        var consumer = Task.Run(() => { foreach (var x in q.GetConsumingEnumerable()) sum += x; });
        for (int i = 1; i <= 5; i++) q.Add(i);
        q.CompleteAdding();
        consumer.Wait();
        return sum;
    }
}
