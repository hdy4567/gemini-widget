// A17~A20, V9~V12, 21~27번: 추가 유형
using System.Text;

class Node { public int Val; public Node Next; }
class MinHeap
{
    readonly List<(int pri, string job)> a = new List<(int pri, string job)>();
    public int Count => a.Count;
    public void Push(int pri, string job)
    {
        a.Add((pri, job));
        int i = a.Count - 1;
        while (i > 0 && a[(i - 1) / 2].pri > a[i].pri)
        {
            var t = a[i]; a[i] = a[(i - 1) / 2]; a[(i - 1) / 2] = t;
            i = (i - 1) / 2;
        }
    }
    public string Pop()
    {
        string top = a[0].job;
        a[0] = a[a.Count - 1];
        a.RemoveAt(a.Count - 1);
        int i = 0;
        while (true)
        {
            int l = i * 2 + 1, r = l + 1, m = i;
            if (l < a.Count && a[l].pri < a[m].pri) m = l;
            if (r < a.Count && a[r].pri < a[m].pri) m = r;
            if (m == i) break;
            var t = a[i]; a[i] = a[m]; a[m] = t;
            i = m;
        }
        return top;
    }
}

static class Extra
{
    public static ushort A17(byte[] data)
    {
        ushort crc = 0xFFFF;
        foreach (byte b in data)
        {
            crc ^= b;
            for (int i = 0; i < 8; i++)
                crc = (ushort)((crc & 1) != 0 ? (crc >> 1) ^ 0xA001 : crc >> 1);
        }
        return crc;
    }
    public static int A18Ones(int v) { int n = 0; while (v != 0) { v &= v - 1; n++; } return n; }
    public static int A18Field(int v, int start, int len) => (v >> start) & ((1 << len) - 1);
    public static List<string> A19(string line)
    {
        var res = new List<string>(); var sb = new StringBuilder(); bool q = false;
        for (int i = 0; i < line.Length; i++)
        {
            char c = line[i];
            if (c == '"')
            {
                if (q && i + 1 < line.Length && line[i + 1] == '"') { sb.Append('"'); i++; }
                else q = !q;
            }
            else if (c == ',' && !q) { res.Add(sb.ToString()); sb.Clear(); }
            else sb.Append(c);
        }
        res.Add(sb.ToString());
        return res;
    }
    public static int[,] V9(int[,] img, int[,] k)
    {
        int h = img.GetLength(0), w = img.GetLength(1), n = k.GetLength(0), m = k.GetLength(1);
        var r = new int[h - n + 1, w - m + 1];
        for (int y = 0; y <= h - n; y++)
            for (int x = 0; x <= w - m; x++)
                for (int i = 0; i < n; i++)
                    for (int j = 0; j < m; j++)
                        r[y, x] += img[y + i, x + j] * k[i, j];
        return r;
    }
    public static double IoU(double[] a, double[] b)
    {
        double w = Math.Max(0, Math.Min(a[2], b[2]) - Math.Max(a[0], b[0]));
        double h = Math.Max(0, Math.Min(a[3], b[3]) - Math.Max(a[1], b[1]));
        double inter = w * h;
        double union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter;
        return union == 0 ? 0 : inter / union;
    }
    public static List<double[]> V10(List<double[]> boxes, double limit)
    {
        var keep = new List<double[]>();
        foreach (var b in boxes.OrderByDescending(b => b[4]))
            if (keep.All(k => IoU(k, b) <= limit)) keep.Add(b);
        return keep;
    }
    public static double V11(double[,] img, double y, double x)
    {
        int h = img.GetLength(0), w = img.GetLength(1);
        int y0 = (int)y, x0 = (int)x;
        int y1 = Math.Min(y0 + 1, h - 1), x1 = Math.Min(x0 + 1, w - 1);
        double dy = y - y0, dx = x - x0;
        double top = img[y0, x0] * (1 - dx) + img[y0, x1] * dx;
        double bottom = img[y1, x0] * (1 - dx) + img[y1, x1] * dx;
        return top * (1 - dy) + bottom * dy;
    }
    public static (double a, double b) V12(double[] x, double[] y)
    {
        double mx = x.Average(), my = y.Average(), sxy = 0, sxx = 0;
        for (int i = 0; i < x.Length; i++) { sxy += (x[i] - mx) * (y[i] - my); sxx += (x[i] - mx) * (x[i] - mx); }
        if (sxx == 0) throw new ArgumentException("세로 직선");
        double a = sxy / sxx;
        return (a, my - a * mx);
    }
    public static string N21(string cmd, int h, int w)
    {
        int[] dy = { -1, 0, 1, 0 }, dx = { 0, 1, 0, -1 };
        int y = 0, x = 0, d = 1;
        foreach (char c in cmd)
        {
            if (c == 'R') d = (d + 1) % 4;
            else if (c == 'L') d = (d + 3) % 4;
            else
            {
                int ny = y + dy[d], nx = x + dx[d];
                if (ny < 0 || ny >= h || nx < 0 || nx >= w) continue;
                y = ny; x = nx;
            }
        }
        return $"({y},{x}) {"NESW"[d]}";
    }
    public static int[] N22(int[] a, int k)
    {
        int n = a.Length; if (n == 0) return a;
        k = ((k % n) + n) % n;
        var r = new int[n];
        for (int i = 0; i < n; i++) r[(i + k) % n] = a[i];
        return r;
    }
    public static Node N23(Node head)
    {
        Node prev = null;
        while (head != null) { var next = head.Next; head.Next = prev; prev = head; head = next; }
        return prev;
    }
    public static void N24(int[] a, int lo, int hi)
    {
        if (lo >= hi) return;
        int p = a[lo + (hi - lo) / 2], i = lo, j = hi;
        while (i <= j)
        {
            while (a[i] < p) i++;
            while (a[j] > p) j--;
            if (i <= j) { int t = a[i]; a[i] = a[j]; a[j] = t; i++; j--; }
        }
        N24(a, lo, j);
        N24(a, i, hi);
    }
    public static int N25(int n, int[][] links)
    {
        var parent = Enumerable.Range(0, n).ToArray();
        int Find(int v) { while (parent[v] != v) v = parent[v] = parent[parent[v]]; return v; }
        int count = n;
        foreach (var e in links)
        {
            int a = Find(e[0]), b = Find(e[1]);
            if (a == b) continue;
            parent[a] = b; count--;
        }
        return count;
    }

    public static double A20(double dist, double vmax, double acc)
    {
        if (dist >= vmax * vmax / acc) return dist / vmax + vmax / acc;   // 최고 속도에 도달
        return 2 * Math.Sqrt(dist / acc);                                 // 도달 전에 감속
    }

    public static int N27(int[] a)
    {
        int cur = a[0], best = a[0];
        for (int i = 1; i < a.Length; i++)
        {
            cur = Math.Max(a[i], cur + a[i]);
            best = Math.Max(best, cur);
        }
        return best;
    }
}
