// [깜지] Ch 9-7 이동 로봇·강화학습 — 05-mobot AGV: 지도를 만들고, 길을 찾고, 막히면 돌아가기
// 원본: 05-mobot/AGV/AgvRouteTest/AgvRouteTest.ino   appendRoute(): 정해진 지점 7개 사이의 길을 너비 우선 탐색으로 찾는다
//       원본은 바닥의 선을 따라간다. 라이다도 지도도 없다. AGV 는 팀원 담당이었다.
// 과제는 Gazebo·Nav2·Isaac Sim 이지만 이 PC 에 없어서 원리만 C# 콘솔로 줄였다. ROS2 와 ONNX 내보내기는 하지 않는다.
// 로봇의 위치는 안다고 가정한다. 그래서 '지도 작성'이지 완전한 SLAM 은 아니다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
Console.OutputEncoding = System.Text.Encoding.UTF8;
string[] world =
[
    "####################",
    "#........#.........#",
    "#........#.........#",
    "#....#####....##...#",
    "#.............##...#",
    "#..................#",
    "#...####...........#",
    "#...#..#....#......#",
    "#...........#......#",
    "####################",
];

// ── 1. 라이다로 지도 만들기 ──────────────────────────────────────────
Console.WriteLine("1. 네 지점에서 72방향으로 거리를 재 지도 만들기 (라이다의 5%는 엉뚱한 값)");
var map = new GridMap(20, 10); var lidar = new Random(7);
foreach (var (cx, cy) in new[] { (2, 1), (2, 7), (14, 5), (17, 1) })
    for (int scan = 0; scan < 5; scan++)
        for (int i = 0; i < 72; i++) map.AddRay(cx, cy, i * 5, Lidar.Measure(world, cx, cy, i * 5, lidar));
map.Print();
int wrong = 0, known = 0; for (int y = 0; y < 10; y++) for (int x = 0; x < 20; x++) if (map.Known(x, y)) { known++; if (map.Blocked(x, y) != (world[y][x] == '#')) wrong++; }
Console.WriteLine($"   아는 칸 {known}/200, 그중 틀린 칸 {wrong}");

// ── 2. A* 로 길 찾기, 막히면 다시 ────────────────────────────────────
Console.WriteLine("\n2. (2,2) → (17,2) 주행. 가는 길에 지도에 없던 상자가 놓여 있다");
var truth = world.Select(r => r.ToCharArray()).ToArray(); foreach (int y in new[] { 1, 2, 3, 4, 5 }) truth[y][12] = '#';
var at = (X: 2, Y: 2); int moved = 0, plans = 0; var path = Planner.Find(map, at, (17, 2)); plans++;
Console.WriteLine($"   처음 계획 {path.Count}칸");
while (path.Count > 0 && moved < 200)
{
    var next = path[0];
    if (truth[next.Y][next.X] == '#')                                  // 앞을 보니 막혀 있다
    {
        map.MarkBlocked(next.X, next.Y); path = Planner.Find(map, at, (17, 2)); plans++;
        continue;
    }
    at = next; path.RemoveAt(0); moved++;
}
Console.WriteLine($"   {(at == (17, 2) ? "도착" : "못 감")}: {moved}칸 이동, 계획 {plans}번");

// ── 3. 강화학습: 미끄러운 바닥 ───────────────────────────────────────
Console.WriteLine("\n3. Q-러닝: 웅덩이(~) 옆을 지나 G 까지 (학습 3000번)");
foreach (var (name, trainSlip) in new[] { ("미끄러지지 않는 시뮬레이터에서 학습", 0.0), ("20% 미끄러지는 시뮬레이터에서 학습", 0.2) })
{
    var q = Learner.Train(trainSlip, 3000, seed: 3);
    Console.WriteLine($"   {name}: 경로 {Learner.Route(q)}");
    Console.WriteLine($"      같은 조건 성공률 {Learner.Test(q, trainSlip),4:P0}, 20% 미끄러지는 '실제' 바닥 성공률 {Learner.Test(q, 0.2):P0}");
}
Console.WriteLine("\n→ 시뮬레이터에 없던 미끄러짐이 실제에 있으면 가장 짧은 길이 가장 위험한 길이 된다(sim-to-real).");
Console.WriteLine("→ 그래서 학습할 때 마찰·무게·지연을 일부러 흔들어 준다(도메인 무작위화).");
// TODO ⑦ (졸업): 원본은 너비 우선 탐색을 쓴다. 지점이 7개일 때 A* 로 바꿀 가치가 있나?
// TODO ⑧ (졸업): 라이다가 사람 다리에 가려졌다. 지도에 벽으로 남기면 어떻게 되나? 언제 지워야 하나?

static class Lidar
{
    public static double Measure(string[] world, int cx, int cy, double degrees, Random random)
    {
        if (random.NextDouble() < 0.05) return 0.5 + random.NextDouble() * 3;
        double dx = Math.Cos(degrees * Math.PI / 180), dy = Math.Sin(degrees * Math.PI / 180);
        for (double d = 0; d < 25; d += 0.05) if (world[(int)(cy + 0.5 + dy * d)][(int)(cx + 0.5 + dx * d)] == '#') return d;
        return 25;
    }
}

/// 칸마다 '막혔을 가능성'을 로그 오즈로 쌓는다. 0 = 모름, + = 막힘, - = 빔
sealed class GridMap(int width, int height)
{
    readonly double[,] odds = new double[width, height];
    public bool Inside(int x, int y) => x >= 0 && y >= 0 && x < width && y < height;
    public bool Known(int x, int y) => Math.Abs(odds[x, y]) > 0.5;
    public bool Blocked(int x, int y) => odds[x, y] > 0.5;
    public void MarkBlocked(int x, int y) => odds[x, y] = 10;
    public void AddRay(int cx, int cy, double degrees, double distance)
    {
        double dx = Math.Cos(degrees * Math.PI / 180), dy = Math.Sin(degrees * Math.PI / 180);
        int hx = (int)(cx + 0.5 + dx * (distance + 0.02)), hy = (int)(cy + 0.5 + dy * (distance + 0.02)); var last = (-1, -1);
        for (double d = 0; d < distance; d += 0.1)
        {
            int x = (int)(cx + 0.5 + dx * d), y = (int)(cy + 0.5 + dy * d);
            if ((x, y) == last || (x, y) == (hx, hy) || !Inside(x, y)) continue;
            last = (x, y);
            // TODO ①: 광선이 지나간 칸은 비어 있다는 증거다. 0.4 를 뺀다. 한 번에 '빔'으로 확정하지 않는 이유는?
        }
        // TODO ②: 광선이 끝난 칸(hx, hy)은 막혔다는 증거다. 0.9 를 더한다 (지도 안일 때만)
    }
    public void Print() { for (int y = 0; y < height; y++) Console.WriteLine("   " + string.Concat(Enumerable.Range(0, width).Select(x => !Known(x, y) ? '?' : Blocked(x, y) ? '#' : '.'))); }
}

static class Planner
{
    static readonly (int X, int Y)[] Steps = [(1, 0), (-1, 0), (0, 1), (0, -1)];
    /// 시작 칸을 뺀 경로. 없으면 빈 목록. 모르는 칸은 지나가지 않는다
    public static List<(int X, int Y)> Find(GridMap map, (int X, int Y) start, (int X, int Y) goal)
    {
        var open = new PriorityQueue<(int X, int Y), int>(); var cost = new Dictionary<(int, int), int> { [start] = 0 }; var from = new Dictionary<(int X, int Y), (int X, int Y)>();
        open.Enqueue(start, 0);
        while (open.TryDequeue(out var now, out _))
        {
            if (now == goal) break;
            foreach (var (dx, dy) in Steps)
            {
                var next = (X: now.X + dx, Y: now.Y + dy);
                if (!map.Inside(next.X, next.Y) || !map.Known(next.X, next.Y) || map.Blocked(next.X, next.Y)) continue;
                // TODO ③: 새 비용 = 지금까지 + 1. 처음 보거나 더 싸면 cost 와 from 을 적고, (비용 + 목표까지의 맨해튼 거리)를 우선순위로 넣는다
            }
        }
        var path = new List<(int X, int Y)>();
        // TODO ④: goal 에서 from 을 거꾸로 따라가 start 까지 모은 다음 뒤집는다. goal 에 못 갔으면 빈 목록
        return path;
    }
}

static class Learner
{
    // S 에서 G 까지. 맨 아래 줄 가운데가 웅덩이다. 바로 위로 지나가면 짧고, 한 줄 더 위로 가면 안전하다
    static readonly string[] Field = ["........", "........", "........", "S~~~~~~G"];
    static readonly (int X, int Y)[] Moves = [(0, -1), (1, 0), (0, 1), (-1, 0)]; const string Arrows = "↑→↓←";

    static ((int X, int Y) Next, double Reward, bool End) Step((int X, int Y) s, int action, double slip, Random r)
    {
        if (r.NextDouble() < slip) action = r.Next(2) == 0 ? (action + 1) % 4 : (action + 3) % 4;      // 옆으로 미끄러진다
        var n = (X: Math.Clamp(s.X + Moves[action].X, 0, 7), Y: Math.Clamp(s.Y + Moves[action].Y, 0, 3));
        return Field[n.Y][n.X] switch { '~' => (n, -30, true), 'G' => (n, 20, true), _ => (n, -1, false) };
    }
    static int Best(double[,,] q, (int X, int Y) s) => Enumerable.Range(0, 4).MaxBy(a => q[s.X, s.Y, a]);

    public static double[,,] Train(double slip, int episodes, int seed)
    {
        var q = new double[8, 4, 4]; var r = new Random(seed);
        for (int e = 0; e < episodes; e++)
        {
            var s = (X: 0, Y: 3);
            for (int step = 0; step < 100; step++)
            {
                // TODO ⑤: 20% 는 아무 행동이나(탐험), 나머지는 지금 가장 좋은 행동을 고른다. 탐험이 0 이면 어떻게 되나?
                int action = 0;
                var (next, reward, end) = Step(s, action, slip, r);
                // TODO ⑥: 목표 = 보상 + (끝이 아니면) 0.98 × 다음 칸의 가장 큰 값. q 를 목표 쪽으로 10% 옮긴다
                _ = reward;
                if (end) break;
                s = next;
            }
        }
        return q;
    }
    public static double Test(double[,,] q, double slip)
    {
        var r = new Random(99); int success = 0;
        for (int i = 0; i < 1000; i++)
        {
            var s = (X: 0, Y: 3);
            for (int step = 0; step < 60; step++) { var (n, reward, end) = Step(s, Best(q, s), slip, r); if (end) { if (reward > 0) success++; break; } s = n; }
        }
        return success / 1000.0;
    }
    public static string Route(double[,,] q)
    {
        var s = (X: 0, Y: 3); var text = new System.Text.StringBuilder(); var r = new Random(0);
        for (int i = 0; i < 20; i++) { int a = Best(q, s); text.Append(Arrows[a]); var (n, _, end) = Step(s, a, 0, r); if (end) break; s = n; }
        return text.ToString();
    }
}
