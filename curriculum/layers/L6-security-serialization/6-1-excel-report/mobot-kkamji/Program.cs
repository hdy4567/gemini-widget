// [깜지] 상부 ⑥-1 엑셀 리포트 — 05-mobot 정산·검사 이력을 엑셀로 내보내기
// 원본: 05-mobot/server/mobot/factory_v1/settlement_pdf.py   정산 내역을 PDF 로 만든다. 엑셀·CSV 내보내기는 원본에 없다.
//       05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardOrderHistory.cs   이력 조회 화면. 데이터는 만든 값이다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)      (만든 파일은 실행 파일 옆 reports 폴더에 남는다)
using System.Diagnostics;
using System.Text;
using ClosedXML.Excel;

Console.OutputEncoding = Encoding.UTF8;
string folder = Directory.CreateDirectory(Path.Combine(AppContext.BaseDirectory, "reports")).FullName;
foreach (string old in Directory.GetFiles(folder)) File.Delete(old);
var history = Enumerable.Range(0, 6000).Select(i => new Record(new DateTime(2026, 12, 1).AddMinutes(i * 7), $"P-{i:00000}", i % 9 == 0 ? "NG" : "OK", 25 + i % 40 * 0.01, i % 9 == 0 ? "긁힘, \"모서리\"" : "")).ToArray();
history[420] = history[420] with { Memo = "=1+1" };                     // 사용자가 메모 칸에 수식을 적었다

// ── 1. 날짜 범위로 골라 저장 ─────────────────────────────────────────
var rows = Report.Select(history, new DateOnly(2026, 12, 3), new DateOnly(2026, 12, 20));
Console.WriteLine($"1. 12/3 ~ 12/20 이력 {rows.Length:N0}건 (전체 {history.Length:N0}건), 첫 기록 {(rows.Length > 0 ? rows[0].Time : default):MM/dd HH:mm}, 마지막 {(rows.Length > 0 ? rows[^1].Time : default):MM/dd HH:mm}");
Report.Xlsx(Path.Combine(folder, "warmup.xlsx"), rows[..Math.Min(10, rows.Length)]);
foreach (var (name, save) in new (string, Action<string, Record[]>)[] { ("history.xlsx", (p, r) => Report.Xlsx(p, r)), ("history.csv", Report.Csv) })
{
    string path = Path.Combine(folder, name); var clock = Stopwatch.StartNew(); save(path, rows);
    Console.WriteLine($"   {name,-13} {clock.ElapsedMilliseconds,5}ms, {(File.Exists(path) ? new FileInfo(path).Length / 1024 : 0),4}KB");
}

// ── 2. 다시 읽어 확인 ────────────────────────────────────────────────
Console.WriteLine("\n2. 파일을 다시 열어 확인");
if (File.Exists(Path.Combine(folder, "history.xlsx")))
{
    using var book = new XLWorkbook(Path.Combine(folder, "history.xlsx")); var sheet = book.Worksheet(1);
    Console.WriteLine($"   엑셀: 줄 {sheet.LastRowUsed()?.RowNumber() ?? 0:N0} (제목 포함), 시각의 형식 {sheet.Cell(2, 1).DataType}, 치수의 형식 {sheet.Cell(2, 4).DataType}");
    var memo = sheet.Column(5).CellsUsed().FirstOrDefault(c => c.HasFormula || c.GetString().StartsWith("=1"));
    Console.WriteLine($"   엑셀의 \"=1+1\" 메모: {(memo is null ? "없음" : memo.HasFormula ? "수식으로 들어감 (위험)" : "글자로 들어감")}");
}
string[] lines = File.Exists(Path.Combine(folder, "history.csv")) ? File.ReadAllLines(Path.Combine(folder, "history.csv")) : [];
Console.WriteLine($"   CSV: 줄 {lines.Length:N0}, 쉼표·따옴표가 든 줄 {lines.FirstOrDefault(l => l.Contains("긁힘")) ?? "없음"}");
Console.WriteLine($"   메모의 \"=1+1\" → CSV 에는 {Report.CsvCell("=1+1")}  (그대로 두면 엑셀이 수식으로 실행한다)");

// ── 3. 저장이 안 되는 경우 ───────────────────────────────────────────
Console.WriteLine("\n3. 엑셀로 열어 둔 파일에 다시 저장");
string locked = Path.Combine(folder, "daily.csv"); File.WriteAllText(locked, "열려 있음");
using (File.Open(locked, FileMode.Open, FileAccess.ReadWrite, FileShare.None))
    Console.WriteLine($"   저장된 이름: {Path.GetFileName(Report.SaveSafely(locked, p => Report.Csv(p, rows[..Math.Min(5, rows.Length)])))}");
Console.WriteLine($"   250만 건이면 시트를 {Report.SheetsNeeded(2_500_000)}개로 나눈다 (엑셀 한 시트는 1,048,576줄까지)");
Console.WriteLine("\n→ CSV: 빠르고 작지 않아도 단순하다. 다른 프로그램에 넘길 때. 엑셀: 서식·필터·날짜 형식이 필요한 사람이 볼 때.");
// TODO ⑨ (졸업): CSV 로 충분한 경우와 엑셀이 필요한 경우는? 100만 줄이라면 둘 다 아닌 방법은?

record Record(DateTime Time, string Product, string Verdict, double Width, string Memo);

static class Report
{
    static readonly string[] Titles = ["시각", "제품", "판정", "폭(mm)", "메모"];
    const int RowLimit = 1_048_576 - 1;                              // 제목 한 줄을 뺀다

    /// to 날짜의 23:59 까지 포함한다
    public static Record[] Select(IEnumerable<Record> all, DateOnly from, DateOnly to)
    {
        // TODO ①: from 0시 이상, (to 다음 날) 0시 '미만'으로 고른다. to 23:59:59 이하로 비교하면 무엇을 놓치나?
        return all.ToArray();
    }
    // TODO ②: 필요한 시트 수 = 올림(줄 수 ÷ RowLimit), 최소 1
    public static int SheetsNeeded(int rows) => 1;

    public static void Xlsx(string path, Record[] rows)
    {
        using var book = new XLWorkbook();
        for (int s = 0; s < SheetsNeeded(rows.Length); s++)
        {
            var sheet = book.AddWorksheet($"이력{s + 1}"); var part = rows.Skip(s * RowLimit).Take(RowLimit).ToArray();
            // TODO ③: 첫 줄에 제목, 둘째 줄부터 데이터를 넣는다. 한 칸씩 넣는 것보다 InsertData 가 빠르다. 시각과 숫자는 글자로 바꾸지 말고 그대로 넣는다
            // TODO ④: 제목은 굵게, 첫 줄 고정, 시각 열은 "yyyy-mm-dd hh:mm", 폭 열은 "0.00" 서식, 자동 필터  (키워드: SheetView.FreezeRows, SetAutoFilter)
            // TODO ⑤: 메모 열은 수식이 아닌 글자로 넣는다. 판정이 NG 인 칸은 조건부 서식으로 붉게
            _ = part; sheet.Cell(1, 1).Value = "아직 안 만듦";
        }
        book.SaveAs(path);
    }

    public static void Csv(string path, Record[] rows)
    {
        using var writer = new StreamWriter(path, false, new UTF8Encoding(encoderShouldEmitUTF8Identifier: true));       // BOM 이 없으면 엑셀에서 한글이 깨질 수 있다
        writer.WriteLine(string.Join(",", Titles));
        foreach (var r in rows) writer.WriteLine(string.Join(",", r.Time.ToString("yyyy-MM-dd HH:mm"), CsvCell(r.Product), CsvCell(r.Verdict), r.Width.ToString("F2", System.Globalization.CultureInfo.InvariantCulture), CsvCell(r.Memo)));
    }
    public static string CsvCell(string text)
    {
        // TODO ⑥: = + - @ 로 시작하면 앞에 작은따옴표를 붙여 수식으로 실행되지 않게 한다
        // TODO ⑦: 쉼표·큰따옴표·줄바꿈이 있으면 전체를 큰따옴표로 감싸고, 안의 큰따옴표는 두 번 쓴다
        return text;
    }
    /// 열려 있어 못 쓰면 이름을 바꿔 저장하고, 실제로 저장한 경로를 돌려준다
    public static string SaveSafely(string path, Action<string> save)
    {
        // TODO ⑧: save(path) 를 해 보고 IOException 이면 이름 뒤에 _1, _2 … 를 붙여 다시 한다. 10번 안에 안 되면 예외를 그대로 낸다
        return "(아직 안 만듦)";
    }
}
