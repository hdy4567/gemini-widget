// V1~V8: 영상 처리
static class Vision
{
    public static byte[] V1(byte[] bgr, int w, int h, int stride)
    {
        var gray = new byte[w * h];
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
            {
                int i = y * stride + x * 3;
                gray[y * w + x] = (byte)((bgr[i] + bgr[i + 1] + bgr[i + 2]) / 3);
            }
        return gray;
    }
    public static int V2(int[] px)
    {
        var hist = new int[256];
        foreach (var p in px) hist[p]++;
        long total = px.Length, sumAll = 0;
        for (int i = 0; i < 256; i++) sumAll += (long)i * hist[i];
        long w0 = 0, sum0 = 0; double best = -1; int t = 0;
        for (int i = 0; i < 256; i++)
        {
            w0 += hist[i]; sum0 += (long)i * hist[i];
            long w1 = total - w0;
            if (w0 == 0) continue;
            if (w1 == 0) break;
            double m0 = (double)sum0 / w0, m1 = (double)(sumAll - sum0) / w1;
            double between = (double)w0 * w1 * (m0 - m1) * (m0 - m1);
            if (between > best) { best = between; t = i; }
        }
        return t;
    }
    public static string V3(int[,] img, int t)
    {
        int h = img.GetLength(0), w = img.GetLength(1);
        int x0 = w, y0 = h, x1 = -1, y1 = -1, n = 0; long sx = 0, sy = 0;
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
            {
                if (img[y, x] < t) continue;
                x0 = Math.Min(x0, x); x1 = Math.Max(x1, x);
                y0 = Math.Min(y0, y); y1 = Math.Max(y1, y);
                sx += x; sy += y; n++;
            }
        if (n == 0) return "없음";
        return $"({x0},{y0}) {x1 - x0 + 1}x{y1 - y0 + 1} 중심({(double)sx / n:0.0},{(double)sy / n:0.0})";
    }
    public static int[,] V4(int[,] a, bool erode)
    {
        int h = a.GetLength(0), w = a.GetLength(1);
        var r = new int[h, w];
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
            {
                bool all = true, any = false;
                for (int dy = -1; dy <= 1; dy++)
                    for (int dx = -1; dx <= 1; dx++)
                    {
                        int ny = y + dy, nx = x + dx;
                        bool on = ny >= 0 && ny < h && nx >= 0 && nx < w && a[ny, nx] == 1;
                        all &= on; any |= on;
                    }
                r[y, x] = (erode ? all : any) ? 1 : 0;
            }
        return r;
    }
    public static int Sum(int[,] a) { int s = 0; foreach (var v in a) s += v; return s; }
    public static (int y, int x) V5(int[,] img, int[,] tpl)
    {
        int H = img.GetLength(0), W = img.GetLength(1), h = tpl.GetLength(0), w = tpl.GetLength(1);
        int best = int.MaxValue; var pos = (y: -1, x: -1);
        for (int y = 0; y <= H - h; y++)
            for (int x = 0; x <= W - w; x++)
            {
                int sad = 0;
                for (int i = 0; i < h && sad < best; i++)
                    for (int j = 0; j < w; j++)
                        sad += Math.Abs(img[y + i, x + j] - tpl[i, j]);
                if (sad < best) { best = sad; pos = (y, x); }
            }
        return pos;
    }
    public static int V6(int[,] img, int x0, int y0, int x1, int y1)
    {
        int h = img.GetLength(0), w = img.GetLength(1);
        var s = new int[h + 1, w + 1];
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
                s[y + 1, x + 1] = img[y, x] + s[y, x + 1] + s[y + 1, x] - s[y, x];
        return s[y1 + 1, x1 + 1] - s[y0, x1 + 1] - s[y1 + 1, x0] + s[y0, x0];
    }
    public static double V7(int[] a, int[] b)
    {
        int w = Math.Max(0, Math.Min(a[2], b[2]) - Math.Max(a[0], b[0]));
        int h = Math.Max(0, Math.Min(a[3], b[3]) - Math.Max(a[1], b[1]));
        double inter = w * h;
        double union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter;
        return union == 0 ? 0 : inter / union;
    }
    public static string V8(int px, double mmPerPx, double spec, double tol)
    {
        double mm = px * mmPerPx;
        return Math.Abs(mm - spec) <= tol + 1e-9 ? "OK" : "NG";
    }
}
