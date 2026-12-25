// [정답] Ch 8-5 AI 추론 연결 — 05-mobot 조립 검사(CAM 03 화면): YOLO 결과를 합격/불합격으로 바꾸기
// 원본: 05-mobot/server/mobot/assembly_vision/inspection.py   detect() 레터박스·NMS(0.25 / 0.45), 부위 배정, SEEN 0.60
//       05-mobot/server/mobot/factory_v1/contracts.py          판정 순서 PART_MISSING → MISMATCH → INDETERMINATE → PASS
//       05-mobot/WPF/.../ViewModels/DashboardInspection.cs     DescribeVerdict(), 벨트 정차 유지
// 모델(best.onnx)은 돌리지 않는다. 모델이 뱉은 것과 같은 모양의 숫자를 넣고, 현장 오류가 많이 나는 '뒤처리'를 만든다.
// (YOLO 검사 자체는 팀원 담당이었다. 면접에서는 "흐름을 이해하고 뒤처리를 직접 다시 만들어 봤다"까지만 말한다)
// 실행: dotnet run -c Release
Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 레터박스: 원본 좌표 ↔ 모델(640×640) 좌표 ──────────────────────
var lb = Letterbox.For(1080, 1920);   // CAM1 을 90° 돌린 세로 영상
Console.WriteLine($"1. 레터박스 1080×1920 → 배율 {lb.Scale:F4}, 여백 x={lb.PadX} y={lb.PadY}");
var origin = new Box(300, 200, 700, 600);
var back = lb.ToSource(lb.ToModel(origin));
Console.WriteLine($"   원본 {origin} → 모델 {lb.ToModel(origin)} → 되돌림 {back}");
Console.WriteLine($"   여백을 빼지 않으면 x 가 {lb.PadX / lb.Scale:F0}px 밀린다");

// ── 2. IoU 검산과 NMS ────────────────────────────────────────────────
Console.WriteLine($"\n2. IoU 검산 (0,0,10,10) vs (5,0,15,10) = {Post.IoU(new(0, 0, 10, 10), new(5, 0, 15, 10)):F3} (0.333 이면 정답)");

// ── 3. 검사 시나리오 ─────────────────────────────────────────────────
// 주문: 머리 H2, 왼팔 L3, 오른팔 R1 / 팔레트 PALLET-03
var slots = new Dictionary<char, Box> { ['H'] = new(400, 200, 680, 520), ['L'] = new(120, 560, 420, 1100), ['R'] = new(660, 560, 960, 1100) };
Hit h2 = new("H2", .93f, new(420, 220, 660, 500)), l3 = new("L3", .88f, new(140, 600, 400, 1060)), r1 = new("R1", .90f, new(680, 600, 940, 1060));
Hit[] good = [h2, h2 with { Score = .71f, Box = new(430, 230, 670, 510) }, l3, r1];   // H2 가 겹쳐서 두 번 잡힘
(string Name, Hit[] Raw, string? Qr, HashSet<char> Empty)[] cases =
[
    ("정상 (H2 가 두 번 잡힘)",    good, "PALLET-03", []),
    ("왼팔 없음 (빈 자리 확인됨)", [h2, r1], "PALLET-03", ['L']),
    ("왼팔 안 보임 (가림)",        [h2, r1], "PALLET-03", []),
    ("오른팔에 R2 장착",           [h2, l3, r1 with { Code = "R2" }], "PALLET-03", []),
    ("왼팔 신뢰도 낮음 0.41",      [h2, l3 with { Score = .41f }, r1], "PALLET-03", []),
    ("다른 팔레트 QR",             good, "PALLET-05", []),
    ("검사 때 QR 못 읽음",               good, null, []),
];
Console.WriteLine("\n3. 판정 (주문 H2-L3-R1, PALLET-03)");
foreach (var c in cases)
{
    var hits = Post.Nms(c.Raw, 0.25f, 0.45f);
    var seen = slots.ToDictionary(s => s.Key, s => Inspect.Observe(s.Value, s.Key, hits, c.Empty));
    var (verdict, reasons) = Inspect.Decide(seen, "H2-L3-R1", c.Qr, "PALLET-03");
    Console.WriteLine($"  {verdict,-13} {Inspect.Belt(verdict)} · 상자 {c.Raw.Length}→{hits.Count}  {c.Name}{(reasons.Count > 0 ? "  · " + string.Join(", ", reasons) : "")}");
}
Console.WriteLine("\n→ '없음'과 '모름'은 다르다. 안 보인다고 누락으로 판정하면 가려진 양품을 불량으로 만든다(과검).");
Console.WriteLine("→ 애매하면 합격시키지 않고 벨트를 세운 채 사람에게 넘긴다. 불량을 흘려보내는 미검이 더 위험하기 때문이다.");

readonly record struct Box(float X1, float Y1, float X2, float Y2)
{
    public float Area => Math.Max(0, X2 - X1) * Math.Max(0, Y2 - Y1);
    public bool ContainsCenterOf(Box b) { float x = (b.X1 + b.X2) / 2, y = (b.Y1 + b.Y2) / 2; return X1 <= x && x < X2 && Y1 <= y && y < Y2; }
    public override string ToString() => $"({X1:F0},{Y1:F0})-({X2:F0},{Y2:F0})";
}
sealed record Hit(string Code, float Score, Box Box);

readonly record struct Letterbox(float Scale, int PadX, int PadY)
{
    public static Letterbox For(int width, int height, int input = 640)
    {
        float scale = (float)input / Math.Max(width, height);   // 긴 변을 640 에 맞춰 비율을 지킨다
        return new(scale, (input - (int)Math.Round(width * scale)) / 2, (input - (int)Math.Round(height * scale)) / 2);
    }
    public Box ToModel(Box b) => new(b.X1 * Scale + PadX, b.Y1 * Scale + PadY, b.X2 * Scale + PadX, b.Y2 * Scale + PadY);
    public Box ToSource(Box b) => new((b.X1 - PadX) / Scale, (b.Y1 - PadY) / Scale, (b.X2 - PadX) / Scale, (b.Y2 - PadY) / Scale);   // 여백 먼저 빼고 나눈다
}

static class Post
{
    public static float IoU(Box a, Box b)
    {
        float both = new Box(Math.Max(a.X1, b.X1), Math.Max(a.Y1, b.Y1), Math.Min(a.X2, b.X2), Math.Min(a.Y2, b.Y2)).Area;
        return both == 0 ? 0 : both / (a.Area + b.Area - both);
    }

    // 점수 높은 것부터 남기고, 같은 종류끼리 많이 겹치면 버린다
    public static List<Hit> Nms(IEnumerable<Hit> raw, float minScore, float maxIoU)
    {
        var kept = new List<Hit>();
        foreach (var hit in raw.Where(h => h.Score >= minScore).OrderByDescending(h => h.Score))
            if (!kept.Any(k => k.Code == hit.Code && IoU(k.Box, hit.Box) > maxIoU)) kept.Add(hit);
        return kept;
    }
}

enum Seen { Unknown, Missing, Found }
sealed record Observation(Seen State, string? Code = null);

static class Inspect
{
    // 상자 중심이 부위 안에 있는 것만 본다. 0.60 이상이 정확히 1개일 때만 '봤다'고 한다
    public static Observation Observe(Box slot, char name, List<Hit> hits, HashSet<char> confirmedEmpty)
    {
        var inside = hits.Where(h => slot.ContainsCenterOf(h.Box)).ToList();
        var strong = inside.Where(h => h.Score >= 0.60f).ToList();
        if (strong.Count == 1) return new(Seen.Found, strong[0].Code);
        if (inside.Count == 0 && confirmedEmpty.Contains(name)) return new(Seen.Missing);   // 빈 자리 사진과 비슷할 때만 '없음'
        return new(Seen.Unknown);
    }

    public static (string Verdict, List<string> Reasons) Decide(Dictionary<char, Observation> seen, string spec, string? qr, string pallet)
    {
        var reasons = new List<string>();
        var expected = spec.Split('-').ToDictionary(code => code[0]);
        bool missing = seen.Values.Any(o => o.State == Seen.Missing);
        bool wrong = seen.Any(s => s.Value.State == Seen.Found && s.Value.Code != expected[s.Key]);
        if (missing) reasons.Add("PART_MISSING");
        if (wrong) reasons.Add("WRONG_PART");
        if (qr is not null && qr != pallet) reasons.Add("QR_MISMATCH");
        if (seen.Values.Any(o => o.State == Seen.Unknown)) reasons.Add("OCCLUDED");
        // 원본은 검사 때 QR 을 못 읽은 것(null)을 사유로 넣지 않는다. 팔레트는 조립 전에 이미 QR 로 배정했기 때문이다
        string verdict = missing ? "PART_MISSING" : wrong || reasons.Contains("QR_MISMATCH") ? "MISMATCH" : reasons.Count > 0 ? "INDETERMINATE" : "PASS";
        return (verdict, reasons);
    }

    public static string Belt(string verdict) => verdict == "PASS" ? "IR2 로 이송 " : "벨트 정차 유지";
}
