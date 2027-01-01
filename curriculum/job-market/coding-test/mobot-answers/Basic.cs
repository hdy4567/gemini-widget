// 1~19번: 기본, 탐색, 응용
static class Basic
{
    public static List<string> N1(string[] logs, int n)
    {
        var d = new Dictionary<string, int>();
        foreach (var s in logs)
        {
            var p = s.Split(' ');
            if (p[1] != "NG") continue;
            d.TryGetValue(p[0], out var c);
            d[p[0]] = c + 1;
        }
        return d.Where(k => k.Value >= n).Select(k => k.Key).OrderBy(k => k).ToList();
    }
    public static List<string> N2(string[] ids)
    {
        var seen = new HashSet<string>();
        var run = new List<string>();
        foreach (var id in ids)
            if (seen.Add(id)) run.Add(id);
        return run;
    }
    public static List<int> N3(string[] msgs)
    {
        var ok = new List<int>();
        foreach (var m in msgs)
        {
            var p = m.Split(',');
            if (p.Length != 3) continue;
            if (!int.TryParse(p[0], out var id)) continue;
            if (!int.TryParse(p[1], out var cmd)) continue;
            if (!int.TryParse(p[2], out var sum)) continue;
            if (id + cmd == sum) ok.Add(cmd);
        }
        return ok;
    }
    public static List<string> N4(string[] orders)
    {
        return orders.Select(s => s.Split(' '))
                     .OrderBy(p => p[0], StringComparer.Ordinal)
                     .ThenBy(p => p[1], StringComparer.Ordinal)
                     .Select(p => p[2]).ToList();
    }
    public static bool N5(string[] logs)
    {
        var st = new Stack<string>();
        foreach (var s in logs)
        {
            var p = s.Split(' ');
            if (p[0] == "BEGIN") st.Push(p[1]);
            else if (st.Count == 0 || st.Pop() != p[1]) return false;
        }
        return st.Count == 0;
    }
    public static List<int> N6(int[] frames, int cap)
    {
        var q = new Queue<int>();
        foreach (var f in frames)
        {
            if (q.Count == cap) q.Dequeue();
            q.Enqueue(f);
        }
        return q.ToList();
    }
    public static int N7(string[] colors, int need)
    {
        int run = 0;
        for (int i = 0; i < colors.Length; i++)
        {
            run = (i > 0 && colors[i] == colors[i - 1]) ? run + 1 : 1;
            if (run == need) return i;
        }
        return -1;
    }
    public static int N8(int[] err, int k)
    {
        int sum = 0, best = 0;
        for (int i = 0; i < err.Length; i++)
        {
            sum += err[i];
            if (i >= k) sum -= err[i - k];
            if (i >= k - 1) best = Math.Max(best, sum);
        }
        return best;
    }
    public static int N9(int[] line, int t)
    {
        int l = 0, r = line.Length - 1;
        while (l <= r && line[l] < t) l++;
        while (l <= r && line[r] < t) r--;
        return r - l + 1;
    }
    public static int[] N10(int[] made, int[][] queries)
    {
        var s = new int[made.Length + 1];
        for (int i = 0; i < made.Length; i++) s[i + 1] = s[i] + made[i];
        return queries.Select(q => s[q[1] + 1] - s[q[0]]).ToArray();
    }
    public static int N11(int[] times, int target)
    {
        int lo = 0, hi = times.Length;
        while (lo < hi)
        {
            int mid = lo + (hi - lo) / 2;
            if (times[mid] >= target) hi = mid;
            else lo = mid + 1;
        }
        return lo;
    }
    public static int N12(string[] map)
    {
        int h = map.Length, w = map[0].Length;
        var dist = new int[h, w];
        int[] dy = { -1, 1, 0, 0 }, dx = { 0, 0, -1, 1 };
        var q = new Queue<(int y, int x)>();
        q.Enqueue((0, 0));
        dist[0, 0] = 1;
        while (q.Count > 0)
        {
            var (y, x) = q.Dequeue();
            if (y == h - 1 && x == w - 1) return dist[y, x] - 1;
            for (int d = 0; d < 4; d++)
            {
                int ny = y + dy[d], nx = x + dx[d];
                if (ny < 0 || ny >= h || nx < 0 || nx >= w) continue;
                if (map[ny][nx] == '#' || dist[ny, nx] != 0) continue;
                dist[ny, nx] = dist[y, x] + 1;
                q.Enqueue((ny, nx));
            }
        }
        return -1;
    }
    public static int N13(int[,] img, int t, int minArea)
    {
        int h = img.GetLength(0), w = img.GetLength(1), count = 0;
        var seen = new bool[h, w];
        int[] dy = { -1, 1, 0, 0 }, dx = { 0, 0, -1, 1 };
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
            {
                if (img[y, x] < t || seen[y, x]) continue;
                int area = 0;
                var q = new Queue<(int y, int x)>();
                q.Enqueue((y, x));
                seen[y, x] = true;
                while (q.Count > 0)
                {
                    var c = q.Dequeue();
                    area++;
                    for (int d = 0; d < 4; d++)
                    {
                        int ny = c.y + dy[d], nx = c.x + dx[d];
                        if (ny < 0 || ny >= h || nx < 0 || nx >= w) continue;
                        if (img[ny, nx] < t || seen[ny, nx]) continue;
                        seen[ny, nx] = true;
                        q.Enqueue((ny, nx));
                    }
                }
                if (area >= minArea) count++;
            }
        return count;
    }
    public static string N14(string[] events)
    {
        string s = "IDLE";
        int ignored = 0;
        foreach (var e in events)
        {
            if (e == "ERROR") s = "ERROR";
            else if (s == "IDLE" && e == "START") s = "RUN";
            else if (s == "RUN" && e == "STOP") s = "IDLE";
            else if (s == "ERROR" && e == "RESET") s = "IDLE";
            else ignored++;
        }
        return s + " " + ignored;
    }
    public static int N15(int[][] jobs)
    {
        int count = 0, end = 0;
        foreach (var j in jobs.OrderBy(j => j[1]))
            if (j[0] >= end) { count++; end = j[1]; }
        return count;
    }
    public static int N16(int[] time, int[] value, int T)
    {
        var dp = new int[T + 1];
        for (int i = 0; i < time.Length; i++)
            for (int t = T; t >= time[i]; t--)
                dp[t] = Math.Max(dp[t], dp[t - time[i]] + value[i]);
        return dp[T];
    }
    public static int N17(int[] w, int target, int i = 0, int sum = 0)
    {
        if (i == w.Length) return sum == target ? 1 : 0;
        return N17(w, target, i + 1, sum + w[i])
             + N17(w, target, i + 1, sum);
    }
    public static int N18(int n, int[][] roads, int start, int goal)
    {
        const int INF = 1000000000;
        var g = new List<(int to, int t)>[n];
        for (int i = 0; i < n; i++) g[i] = new List<(int to, int t)>();
        foreach (var r in roads) { g[r[0]].Add((r[1], r[2])); g[r[1]].Add((r[0], r[2])); }
        var dist = Enumerable.Repeat(INF, n).ToArray();
        var done = new bool[n];
        dist[start] = 0;
        for (int k = 0; k < n; k++)
        {
            int u = -1;
            for (int i = 0; i < n; i++)
                if (!done[i] && (u == -1 || dist[i] < dist[u])) u = i;
            if (dist[u] == INF) break;
            done[u] = true;
            foreach (var e in g[u])
                dist[e.to] = Math.Min(dist[e.to], dist[u] + e.t);
        }
        return dist[goal] == INF ? -1 : dist[goal];
    }
    public static int[,] N19(int[,] img)
    {
        int h = img.GetLength(0), w = img.GetLength(1);
        var res = (int[,])img.Clone();
        for (int y = 1; y < h - 1; y++)
            for (int x = 1; x < w - 1; x++)
            {
                var v = new List<int>();
                for (int dy = -1; dy <= 1; dy++)
                    for (int dx = -1; dx <= 1; dx++)
                        v.Add(img[y + dy, x + dx]);
                v.Sort();
                res[y, x] = v[4];
            }
        return res;
    }
}
