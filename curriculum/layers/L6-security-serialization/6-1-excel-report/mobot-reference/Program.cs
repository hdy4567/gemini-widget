// [정답] 상부 ⑥-1 엑셀 리포트 — 05-mobot 정산·검사 이력을 엑셀로 내보내기
// 원본: 05-mobot/server/mobot/factory_v1/settlement_pdf.py   정산 내역을 PDF 로 만든다. 엑셀·CSV 내보내기는 원본에 없다.
//       05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardOrderHistory.cs   이력 조회 화면. 데이터는 만든 값이다.
// 실행: dotnet run -c Release      (만든 파일은 실행 파일 옆 reports 폴더에 남는다)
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

record Record(DateTime Time, string Product, string Verdict, double Width, string Memo);

static class Report
{
    static readonly string[] Titles = ["시각", "제품", "판정", "폭(mm)", "메모"];
    const int RowLimit = 1_048_576 - 1;                              // 제목 한 줄을 뺀다

    /// to 날짜의 23:59 까지 포함한다
    public static Record[] Select(IEnumerable<Record> all, DateOnly from, DateOnly to)
    {
        DateTime start = from.ToDateTime(TimeOnly.MinValue), end = to.AddDays(1).ToDateTime(TimeOnly.MinValue);
        return all.Where(r => r.Time >= start && r.Time < end).ToArray();
    }
    public static int SheetsNeeded(int rows) => Math.Max(1, (int)Math.Ceiling(rows / (double)RowLimit));

    public static void Xlsx(string path, Record[] rows)
    {
        using var book = new XLWorkbook();
        for (int s = 0; s < SheetsNeeded(rows.Length); s++)
        {
            var sheet = book.AddWorksheet($"이력{s + 1}"); var part = rows.Skip(s * RowLimit).Take(RowLimit).ToArray();
            for (int c = 0; c < Titles.Length; c++) sheet.Cell(1, c + 1).Value = Titles[c];
            sheet.Cell(2, 1).InsertData(part.Select(r => new object[] { r.Time, r.Product, r.Verdict, r.Width, r.Memo }));   // InsertData 는 "=" 로 시작해도 글자로 넣는다
            sheet.Row(1).Style.Font.Bold = true; sheet.SheetView.FreezeRows(1);
            sheet.Column(1).Style.DateFormat.Format = "yyyy-mm-dd hh:mm"; sheet.Column(4).Style.NumberFormat.Format = "0.00";
            sheet.Column(1).Width = 18; sheet.Column(5).Width = 24;
            sheet.Range(1, 1, part.Length + 1, Titles.Length).SetAutoFilter();
            if (part.Length > 0) sheet.Range(2, 3, part.Length + 1, 3).AddConditionalFormat().WhenEquals("NG").Fill.SetBackgroundColor(XLColor.LightPink);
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
        if (text.Length > 0 && "=+-@".Contains(text[0])) text = "'" + text;
        if (text.AsSpan().IndexOfAny(",\"\n") >= 0) text = $"\"{text.Replace("\"", "\"\"")}\"";
        return text;
    }
    /// 열려 있어 못 쓰면 이름을 바꿔 저장하고, 실제로 저장한 경로를 돌려준다
    public static string SaveSafely(string path, Action<string> save)
    {
        for (int i = 0; ; i++)
        {
            string candidate = i == 0 ? path : Path.Combine(Path.GetDirectoryName(path)!, $"{Path.GetFileNameWithoutExtension(path)}_{i}{Path.GetExtension(path)}");
            try { save(candidate); return candidate; }
            catch (IOException) when (i < 10) { }
        }
    }
}
