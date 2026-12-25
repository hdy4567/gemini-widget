// [깜지] Ch 4-1 페이지 캐시와 진짜 저장 — 05-mobot 로봇팔: 가르친 위치를 전원이 꺼져도 잃지 않게
// 원본: 05-mobot/devices/mycobot_pi/simple_move.py   save_point(): 임시 파일에 쓰기 → flush → os.fsync → os.replace
// 시간은 디스크마다 크게 다르다. 순서(어느 것이 느린가)를 본다. 실제로 전원을 끄지는 않고, 중간에 멈춘 상태를 흉내 낸다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
using System.Diagnostics;
using System.Text;

Console.OutputEncoding = Encoding.UTF8;
// 임시 폴더(/tmp)는 메모리 디스크일 수 있어 차이가 안 보인다. 실행 파일 옆의 실제 디스크에 쓴다
string folder = Directory.CreateDirectory(Path.Combine(AppContext.BaseDirectory, "ch4-1-work")).FullName;

// ── 1. 같은 4KB 를 100번 쓰기 ────────────────────────────────────────
Console.WriteLine("1. 4KB 기록 100번");
var record = new byte[4096]; Random.Shared.NextBytes(record);
Writer.Run(Path.Combine(folder, "warmup"), record, 100, SaveMode.Cache);
foreach (var (mode, meaning) in new[]
{
    (SaveMode.Cache, "운영체제 캐시까지만. 전원이 꺼지면 최근 기록을 잃을 수 있다"),
    (SaveMode.FlushEach, "기록마다 Flush(true). 돌아오면 디스크까지 내려간 것"),
    (SaveMode.WriteThrough, "WriteThrough 로 열기. 쓰기마다 디스크까지 기다린다"),
    (SaveMode.FlushOnce, "모아 쓰고 마지막에 한 번만 Flush(true)"),
})
{
    var clock = Stopwatch.StartNew(); long size = Writer.Run(Path.Combine(folder, mode.ToString()), record, 100, mode);
    Console.WriteLine($"   {mode,-13} {clock.Elapsed.TotalMilliseconds,8:F1} ms  {size / 1024,4}KB | {meaning}");
}

// ── 2. 저장 도중에 멈추면 ────────────────────────────────────────────
Console.WriteLine("\n2. 위치 파일을 고치다가 절반만 쓰고 프로그램이 죽으면");
string file = Path.Combine(folder, "points.json");
const string old = """{"home":[150,0,200],"pick":[210,40,60]}""", next = """{"home":[150,0,200],"pick":[215,42,60],"place":[180,-90,80]}""";
foreach (bool atomic in new[] { false, true })
{
    File.WriteAllText(file, old);
    try { if (atomic) Points.SaveAtomic(file, next, crashHalfway: true); else Points.SaveInPlace(file, next, crashHalfway: true); }
    catch (IOException) { }                                    // 여기서 죽었다고 생각한다
    string now = File.ReadAllText(file);
    Console.WriteLine($"   {(atomic ? "임시 파일에 쓰고 바꾸기" : "원본에 바로 덮어쓰기    ")} → {(now == old ? "옛 내용 그대로 (안전)" : $"깨짐: {now}")}");
}
Points.SaveAtomic(file, next, crashHalfway: false);
Console.WriteLine($"   끝까지 저장하면 → {(File.ReadAllText(file) == next ? "새 내용" : "아직 옛 내용")}, 남은 임시 파일 {Directory.GetFiles(folder, "*.tmp").Length}개");
Directory.Delete(folder, true);
Console.WriteLine("\n→ Flush() 는 .NET 버퍼를 운영체제에 넘길 뿐이다. Flush(true) 라야 디스크까지 내려보낸다.");
Console.WriteLine("→ 이름 바꾸기는 '옛 파일 아니면 새 파일' 둘 중 하나다. 단, 내용을 먼저 디스크에 내려보낸 뒤 바꿔야 한다.");
// TODO ⑦ (졸업): 결제나 재고 기록은 1번의 네 방식 중 무엇을 써야 하나? 초당 1000건이면?
// TODO ⑧ (졸업): 데이터베이스의 WAL 은 이 두 가지(모아 쓰기, 옛 내용 보존)를 어떻게 함께 얻나?

enum SaveMode { Cache, FlushEach, WriteThrough, FlushOnce }

static class Writer
{
    public static long Run(string path, byte[] record, int times, SaveMode mode)
    {
        // TODO ①: WriteThrough 일 때만 FileOptions.WriteThrough 를 넣어 연다. bufferSize 는 0 으로 해서 .NET 버퍼를 끈다
        using var file = new FileStream(path, FileMode.Create, FileAccess.Write, FileShare.None, 0);
        for (int i = 0; i < times; i++)
        {
            file.Write(record);
            // TODO ②: FlushEach 이면 디스크까지 내려보낸다  (키워드: Flush(flushToDisk))
        }
        // TODO ③: FlushOnce 이면 마지막에 한 번만 내려보낸다
        return file.Length;
    }
}

static class Points
{
    public static void SaveInPlace(string path, string text, bool crashHalfway)
    {
        using var file = new FileStream(path, FileMode.Create);
        WriteText(file, text, crashHalfway);
    }
    public static void SaveAtomic(string path, string text, bool crashHalfway)
    {
        string temporary = path + "." + Guid.NewGuid().ToString("N")[..8] + ".tmp";      // 같은 폴더여야 한다. 왜?
        try
        {
            // TODO ④: temporary 에 WriteText 로 쓰고 Flush(true) 한 뒤 닫는다
            // TODO ⑤: 닫힌 다음 path 로 이름을 바꿔 덮어쓴다  (키워드: File.Move(…, overwrite: true))
        }
        finally
        {
            // TODO ⑥: 실패했을 때 남은 임시 파일을 지운다
        }
    }
    static void WriteText(FileStream file, string text, bool crashHalfway)
    {
        var bytes = Encoding.UTF8.GetBytes(text);
        file.Write(bytes, 0, crashHalfway ? bytes.Length / 2 : bytes.Length);
        if (crashHalfway) throw new IOException("여기서 전원이 꺼졌다");
    }
}
