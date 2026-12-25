// [깜지] 상부 ① 데이터 저장 — 05-mobot AGV: 명령 기록이 전원이 꺼져도 맞아야 한다
// 원본: 05-mobot/AGV/device_adapter.py   agv_commands(id PRIMARY KEY …), PRAGMA journal_mode=WAL, "with self.db:" 트랜잭션
//       AGV 어댑터는 팀원 담당이었다. 표 모양은 원본을 줄인 것이고 데이터는 만든 값이다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)
using System.Diagnostics;
using Microsoft.Data.Sqlite;

Console.OutputEncoding = System.Text.Encoding.UTF8;
// 자식 프로세스로 다시 실행된 경우: 재고를 옮기다가 중간에 죽는다
if (args is ["crash", var target, var mode]) { using var dying = new Store(target); dying.Transfer(3, transaction: mode == "tx", dieHalfway: true); return; }

string folder = Directory.CreateDirectory(Path.Combine(AppContext.BaseDirectory, "l1-work")).FullName;

// ── 1. 기록 200건: 한 건씩 확정 vs 묶어서 확정 ───────────────────────
Console.WriteLine("1. 명령 200건 저장 (실제 디스크)");
foreach (var (journal, batch) in new[] { ("DELETE", false), ("WAL", false), ("WAL", true) })
{
    using var store = new Store(NewFile($"speed-{journal}-{batch}"), journal);
    var clock = Stopwatch.StartNew(); store.Insert(Enumerable.Range(1, 200).Select(i => ($"cmd-{i:000}", "MOVE")), batch);
    Console.WriteLine($"   {journal,-6} {(batch ? "한 트랜잭션으로 묶음" : "한 건씩 확정      ")} {clock.ElapsedMilliseconds,5} ms, 저장 {store.Count()}건");
}

// ── 2. 같은 명령이 두 번 오면 ────────────────────────────────────────
Console.WriteLine("\n2. 응답이 유실돼 cmd-001 이 다시 옴");
using (var store = new Store(NewFile("same")))
{
    Console.WriteLine($"   첫 번째 → {(store.Accept("cmd-001", "MOVE") ? "새 명령, 실행" : "이미 받음, 실행 안 함")}");
    Console.WriteLine($"   두 번째 → {(store.Accept("cmd-001", "MOVE") ? "새 명령, 실행" : "이미 받음, 실행 안 함")}");
    Console.WriteLine($"   이름에 SQL 을 넣어도 → {(store.Accept("x'); DROP TABLE commands; --", "MOVE") ? "값으로만 저장됨" : "?")}, 표는 그대로 {store.Count()}건");
}

// ── 3. 트랜잭션 중간에 프로그램이 죽으면 ─────────────────────────────
Console.WriteLine("\n3. 창고 10개, 작업대 0개. 3개를 옮기다가 '창고에서 빼기' 직후 프로세스가 죽음");
foreach (string how in new[] { "no", "tx" })
{
    string file = NewFile("crash-" + how); using (new Store(file)) { }
    RunSelfAndWait("crash", file, how);
    using var after = new Store(file); var (warehouse, bench) = after.Stock();
    Console.WriteLine($"   {(how == "tx" ? "트랜잭션 사용" : "트랜잭션 없음")} → 창고 {warehouse}, 작업대 {bench}, 합계 {warehouse + bench} {(warehouse + bench == 10 ? "(맞음)" : "(3개가 사라졌다)")}");
}
SqliteConnection.ClearAllPools(); Directory.Delete(folder, true);
Console.WriteLine("\n→ WAL: 바뀐 내용을 -wal 파일 끝에 이어 쓰고(4-1 의 순차 쓰기), 나중에 본 파일로 옮긴다. 확정 표시가 없으면 다시 열 때 버린다.");
Console.WriteLine("→ 시간은 디스크마다 다르다. 한 건씩 확정하면 매번 디스크를 기다린다는 순서만 본다.");
// TODO ⑤ (졸업): synchronous=NORMAL 로 바꾸면 무엇이 빨라지고, 전원이 꺼질 때 무엇을 잃을 수 있나?
// TODO ⑥ (졸업): 표로 정리한다: 트랜잭션·WAL·인덱스가 각각 Ch 4 의 어느 원리를 쓰나?

string NewFile(string name) { string path = Path.Combine(folder, name + ".db"); foreach (string end in new[] { "", "-wal", "-shm", "-journal" }) File.Delete(path + end); return path; }
static void RunSelfAndWait(params string[] arguments)
{
    var info = new ProcessStartInfo(Environment.ProcessPath!) { UseShellExecute = false };
    if (Path.GetFileNameWithoutExtension(info.FileName) == "dotnet") info.ArgumentList.Add(Environment.GetCommandLineArgs()[0]);
    foreach (string a in arguments) info.ArgumentList.Add(a);
    using var child = Process.Start(info)!; child.WaitForExit();
}

sealed class Store : IDisposable
{
    readonly SqliteConnection db;
    public Store(string path, string journal = "WAL")
    {
        db = new SqliteConnection($"Data Source={path}"); db.Open();
        Execute($"PRAGMA journal_mode={journal}"); Execute("PRAGMA synchronous=FULL");
        Execute("CREATE TABLE IF NOT EXISTS commands (id TEXT PRIMARY KEY, action TEXT NOT NULL)");
        Execute("CREATE TABLE IF NOT EXISTS stock (place TEXT PRIMARY KEY, amount INTEGER NOT NULL CHECK (amount >= 0))");
        Execute("INSERT OR IGNORE INTO stock VALUES ('warehouse', 10), ('bench', 0)");
    }
    int Execute(string sql, SqliteTransaction? transaction = null, params (string Name, object Value)[] values)
    {
        using var command = db.CreateCommand(); command.CommandText = sql; command.Transaction = transaction;
        foreach (var (name, value) in values) command.Parameters.AddWithValue(name, value);
        return command.ExecuteNonQuery();
    }
    public long Count() { using var c = db.CreateCommand(); c.CommandText = "SELECT COUNT(*) FROM commands"; return (long)c.ExecuteScalar()!; }

    /// 처음 보는 명령이면 저장하고 true
    public bool Accept(string id, string action)
    {
        // TODO ①: INSERT OR IGNORE 로 넣고, 바뀐 줄 수가 1 인지 본다. 값은 반드시 $id, $action 매개변수로 넘긴다. 문자열로 이어 붙이면 셋째 예에서 어떻게 되나?
        return true;
    }
    public void Insert(IEnumerable<(string Id, string Action)> rows, bool batch)
    {
        const string sql = "INSERT INTO commands VALUES ($id, $action)";
        if (!batch) { foreach (var r in rows) Execute(sql, null, ("$id", r.Id), ("$action", r.Action)); return; }
        // TODO ②: 트랜잭션 하나를 열고 모두 넣은 뒤 Commit 한다  (키워드: db.BeginTransaction, using)
    }
    public void Transfer(int amount, bool transaction, bool dieHalfway)
    {
        // TODO ③: transaction 이 true 이면 트랜잭션을 연다
        SqliteTransaction? t = null; _ = transaction;
        Execute("UPDATE stock SET amount = amount - $n WHERE place = 'warehouse'", t, ("$n", amount));
        if (dieHalfway) Process.GetCurrentProcess().Kill();                       // 정리할 틈 없이 죽는다
        Execute("UPDATE stock SET amount = amount + $n WHERE place = 'bench'", t, ("$n", amount));
        // TODO ④: 두 줄이 모두 끝난 뒤에만 확정한다
    }
    public (long Warehouse, long Bench) Stock()
    {
        long Read(string place) { using var c = db.CreateCommand(); c.CommandText = "SELECT amount FROM stock WHERE place = $p"; c.Parameters.AddWithValue("$p", place); return (long)c.ExecuteScalar()!; }
        return (Read("warehouse"), Read("bench"));
    }
    public void Dispose() => db.Dispose();
}
