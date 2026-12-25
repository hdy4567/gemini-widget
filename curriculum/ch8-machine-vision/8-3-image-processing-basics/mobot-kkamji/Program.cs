// [깜지] Ch 8-3 이미지 처리 기초 — 05-mobot CAM1 QR 판독 영역(ROI)과 CLAHE 재시도
// 원본: 05-mobot/WPF/RobotFactory.Admin/ViewModels/QrRoiViewModel.cs  ValidRoi(), UpdateCrop()
//       05-mobot/server/mobot/factory_v1/qr_roi.py                    crop_roi(), decode_roi()  원본 먼저 → 실패하면 CLAHE
// 진짜 QR 해독기 대신 합성 영상의 21×21 흑백 칸을 읽는다(실제 해독기의 성공률과는 다르다). 여기서 보는 것은 '영역 자르기'와 '전처리가 필요한 조건'이다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 정규화 ROI 검사 → 픽셀 사각형 ─────────────────────────────────
Console.WriteLine("1. ROI [x, y, w, h] (0~1) → 픽셀 (영상 1920×1080)");
double[][] rois = [[0, 0, 1, 1], [0.25, 0.5, 0.5, 0.25], [0.999, 0.999, 0.01, 0.01], [0.6, 0, 0.5, 1], [0, 0, 0.005, 1], [0, double.NaN, 1, 1]];
foreach (var roi in rois)
    Console.WriteLine($"  [{string.Join(", ", roi),-24}] → {(Roi.Valid(roi) ? Roi.ToPixels(roi, 1920, 1080).ToString() : "거절")}");

// ── 2. stride 가 있는 버퍼에서 자르기 ────────────────────────────────
Console.WriteLine("\n2. stride: 가로 5픽셀, 한 줄 8바이트(끝 3바이트는 빈칸)");
var small = new Gray(5, 3, 8, new byte[8 * 3]);
for (int y = 0; y < 3; y++) for (int x = 0; x < 5; x++) small.Data[y * small.Stride + x] = (byte)(y * 10 + x);
Console.WriteLine($"  (x=1, y=2) 올바른 값 {small.Data[2 * small.Stride + 1]},  stride 를 무시하면 {small.Data[2 * small.Width + 1]}");
var cut = small.Crop(new Rect(1, 1, 3, 2));
Console.WriteLine($"  잘라낸 3×2: {string.Join(' ', cut.Data)}");

// ── 3. Otsu 검산 (TASK.md 의 검산 값) ───────────────────────────────
byte[] sample = [10, 10, 10, 10, 20, 20, 20, 20, 200, 200, 200, 200, 210, 210, 210, 210];
Console.WriteLine($"\n3. Otsu 검산: {Vision.Otsu(sample)} (20 이면 정답)");

// ── 4. 원본 먼저 → 실패하면 CLAHE ───────────────────────────────────
Console.WriteLine("\n4. 조명 조건별 판독 (틀린 칸 / 441칸)");
Console.WriteLine("  원본 | CLAHE | 채택       | 조건");
Console.WriteLine("  -----+-------+------------+-----------------------------");
(string Name, int Black, int White, int Slope)[] lights =
[
    ("고른 조명",                         40, 200,   0),
    ("어둡지만 고름",                     20,  45,   0),
    ("한쪽만 밝음",                       20, 110, 100),
    ("기울었지만 대비가 큼",              20, 150, 120),
    ("강한 기울기 + 낮은 대비",           20,  30, 200),
];
foreach (var light in lights)
{
    var (frame, bits) = Synthetic.Frame(light.Black, light.White, light.Slope);
    var crop = frame.Crop(Roi.ToPixels([0.25, 0.25, 0.5, 0.5], frame.Width, frame.Height));
    // 비교표를 위해 둘 다 계산한다. 원본 decode_roi 는 ORIGINAL 이 성공하면 CLAHE 를 돌리지 않는다
    int original = Vision.WrongCells(crop, bits), corrected = Vision.WrongCells(Vision.Clahe(crop, 2.0, 8), bits);
    string method = "?";   // TODO ⑧: 원본이 성공하면 ORIGINAL, 아니면 CLAHE, 둘 다 실패면 UNREADABLE
    Console.WriteLine($"  {original,4} | {corrected,5} | {method,-10} | {light.Name}");
}
// TODO ⑨ (졸업): 왜 처음부터 CLAHE 를 쓰지 않고 원본을 먼저 읽나? 4번째 줄의 숫자로 답한다
// TODO ⑩ (졸업): 5번째 줄은 소프트웨어로 못 살린다. 현장에서 무엇부터 바꾸겠나?

readonly record struct Rect(int X, int Y, int W, int H);

static class Roi
{
    // TODO ①: 원본 ValidRoi 를 다시 쓴다. 조건: 4개 / 유한한 수 / 시작 ≥ 0 / 크기 ≥ 0.01 / 끝 ≤ 1.000001
    //         왜 1 이 아니라 1.000001 인가? NaN 은 어떤 비교에서 걸리나? → 주석으로 답한다
    public static bool Valid(double[]? r) => false;

    public static Rect ToPixels(double[] r, int width, int height)
    {
        // TODO ②: 시작 x, y 는 버림, 끝 right, bottom 은 반올림으로 구한다
        // TODO ③: Clamp 로 영상 안에 있고 최소 1픽셀이 되게 한다. 최소 1픽셀이 없으면 무슨 일이 생기나?
        return new(0, 0, width, height);
    }
}

sealed record Gray(int Width, int Height, int Stride, byte[] Data)
{
    public Gray Crop(Rect r)
    {
        var data = new byte[r.W * r.H];
        // TODO ④: 한 줄씩 복사한다. 읽는 위치는 Stride 간격, 쓰는 위치는 r.W 간격이다  (키워드: AsSpan, CopyTo)
        return new(r.W, r.H, r.W, data);
    }
}

static class Vision
{
    public static int Otsu(ReadOnlySpan<byte> pixels)
    {
        // TODO ⑤: 히스토그램 256칸을 채운다
        // TODO ⑥: 임계값 t 를 0~255 로 옮기며 어두운 무리/밝은 무리의 개수와 평균을 구한다
        // TODO ⑦: (어두운 수 × 밝은 수 × 평균 차이²) 이 가장 큰 t 를 돌려준다. 한쪽이 0개면 건너뛴다
        return 128;
    }

    // 칸 가운데 픽셀이 임계값보다 밝으면 흰 칸으로 읽고, 정답과 다른 칸을 센다
    public static int WrongCells(Gray image, bool[,] bits)
    {
        int n = bits.GetLength(0), threshold = Otsu(image.Data), wrong = 0;
        for (int row = 0; row < n; row++)
            for (int col = 0; col < n; col++)
            {
                int x = (2 * col + 1) * image.Width / (2 * n), y = (2 * row + 1) * image.Height / (2 * n);
                if (image.Data[y * image.Stride + x] > threshold != bits[row, col]) wrong++;
            }
        return wrong;
    }

    // [제공] 읽고 이해만 한다. 졸업 질문: clip 이 없으면 빈 배경의 잡음은 어떻게 되나?
    // CLAHE: 타일마다 히스토그램을 고르게 펴되, 한 밝기에 몰린 양은 clip 으로 자른다. 타일 경계는 네 이웃을 섞어 잇는다
    public static Gray Clahe(Gray src, double clip, int tiles)
    {
        var maps = new byte[tiles, tiles][];
        for (int ty = 0; ty < tiles; ty++)
            for (int tx = 0; tx < tiles; tx++)
            {
                int x0 = tx * src.Width / tiles, x1 = (tx + 1) * src.Width / tiles, y0 = ty * src.Height / tiles, y1 = (ty + 1) * src.Height / tiles;
                var hist = new int[256]; int area = (x1 - x0) * (y1 - y0), limit = Math.Max(1, (int)(clip * area / 256)), excess = 0;
                for (int y = y0; y < y1; y++) for (int x = x0; x < x1; x++) hist[src.Data[y * src.Stride + x]]++;
                for (int i = 0; i < 256; i++) if (hist[i] > limit) { excess += hist[i] - limit; hist[i] = limit; }
                var map = maps[ty, tx] = new byte[256]; double sum = 0;
                for (int i = 0; i < 256; i++) { sum += hist[i] + excess / 256.0; map[i] = (byte)Math.Min(255, sum * 255 / area); }
            }
        var data = new byte[src.Width * src.Height];
        for (int y = 0; y < src.Height; y++)
            for (int x = 0; x < src.Width; x++)
            {
                double fx = (x + .5) * tiles / src.Width - .5, fy = (y + .5) * tiles / src.Height - .5;
                int tx = (int)Math.Floor(fx), ty = (int)Math.Floor(fy); double ax = fx - tx, ay = fy - ty;
                int l = Math.Max(tx, 0), r = Math.Min(tx + 1, tiles - 1), t = Math.Max(ty, 0), b = Math.Min(ty + 1, tiles - 1);
                byte v = src.Data[y * src.Stride + x];
                data[y * src.Width + x] = (byte)((maps[t, l][v] * (1 - ax) + maps[t, r][v] * ax) * (1 - ay) + (maps[b, l][v] * (1 - ax) + maps[b, r][v] * ax) * ay);
            }
        return new(src.Width, src.Height, src.Width, data);
    }
}

static class Synthetic
{
    // 가운데 절반에 21×21 칸 무늬가 있는 672×672 영상. 왼쪽→오른쪽으로 slope 만큼 밝아진다
    public static (Gray, bool[,]) Frame(int black, int white, int slope)
    {
        const int Size = 672, N = 21, Cell = 16, Stride = 704;
        var random = new Random(7); var bits = new bool[N, N];
        for (int r = 0; r < N; r++) for (int c = 0; c < N; c++) bits[r, c] = random.Next(2) == 1;
        var data = new byte[Stride * Size];
        for (int y = 0; y < Size; y++)
            for (int x = 0; x < Size; x++)
            {
                int c = (x - Size / 4) / Cell, r = (y - Size / 4) / Cell;
                bool inside = x >= Size / 4 && y >= Size / 4 && c < N && r < N;
                int light = Math.Clamp((x - Size / 4) * slope / (Size / 2), 0, slope);
                data[y * Stride + x] = (byte)Math.Clamp((inside && !bits[r, c] ? black : white) + light + random.Next(-3, 4), 0, 255);
            }
        return (new(Size, Size, Stride, data), bits);
    }
}
