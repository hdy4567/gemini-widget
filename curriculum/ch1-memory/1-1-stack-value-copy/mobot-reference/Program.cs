// [정답] Ch 1-1 스택 프레임 & 값 복사 — 05-mobot 공정 단계 DTO로 실습
// 원본: 포트폴리오09/05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs:17
//       public sealed record ConveyorStep(string Label,bool Active,bool Completed);
// 실행: dotnet run   (먼저 mobot-kkamji 를 직접 채운 뒤 비교용으로 연다)
using System.Diagnostics;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;

Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 같은 필드, 다른 그릇: class / struct / record ──────────────────
var cls = new StepClass { Label = "QR 인식", Active = true };
var st = new StepStruct { Label = "QR 인식", Active = true };
var rec = new StepRecord("QR 인식", Active: false, Completed: false);

Console.WriteLine("방식                  | 호출 전 | 호출 후 | 원본이 바뀌었나");
Console.WriteLine("----------------------+---------+---------+----------------");

bool before = cls.Completed; Steps.Complete(cls);
Print("class (참조 복사)", before, cls.Completed);

before = st.Completed; Steps.Complete(st);
Print("struct (값 복사)", before, st.Completed);

before = st.Completed; Steps.Complete(ref st);
Print("struct + ref", before, st.Completed);

before = rec.Completed; var rec2 = Steps.Complete(rec);
Print("record (with 새 객체)", before, rec.Completed);
Console.WriteLine($"  → record 는 원본 대신 새 객체가 나온다: rec2.Completed={rec2.Completed}, 같은 객체? {ReferenceEquals(rec, rec2)}");

// ── 2. 졸업 질문: List<struct> 에서 꺼내 바꾸면 왜 원본이 안 바뀌나 ──────
var line = new List<StepStruct> { new() { Label = "팔레트 배출" }, new() { Label = "QR 인식" } };
// line[0].Completed = true;  // CS1612 컴파일 오류: 인덱서는 '복사본'을 돌려주므로 바꿔도 의미가 없다
var copy = line[0];
copy.Completed = true;
Console.WriteLine($"\n꺼낸 복사본만 바꿈   → line[0].Completed = {line[0].Completed}");
line[0] = copy;
Console.WriteLine($"복사본을 다시 넣음   → line[0].Completed = {line[0].Completed}");
CollectionsMarshal.AsSpan(line)[1].Completed = true;   // 리스트 내부 배열을 직접 빌려 씀 (넣고 빼는 동안 List 크기 변경 금지)
Console.WriteLine($"Span으로 제자리 수정 → line[1].Completed = {line[1].Completed}");

// ── 3. 예외 질문: 큰 struct(256바이트)를 반복 전달하는 비용 ───────────
const int N = 20_000_000;
var big = new BigPose();
for (int i = 0; i < 32; i++) big[i] = i;

var sw = Stopwatch.StartNew();
double sum = 0;
for (int i = 0; i < N; i++) sum += Steps.ByValue(big);
var byValue = sw.ElapsedMilliseconds;

sw.Restart();
for (int i = 0; i < N; i++) sum += Steps.ByIn(in big);
var byIn = sw.ElapsedMilliseconds;

Console.WriteLine($"\n256B struct {N:N0}회 전달: 값 복사 {byValue} ms / in(참조) {byIn} ms   (sum={sum:E1})");
Console.WriteLine("→ struct 는 16바이트 안팎일 때만 이득. 크면 in/ref 로 넘기거나 class 로 바꾼다.");

static void Print(string name, bool before, bool after) =>
    Console.WriteLine($"{name,-21} | {before,-7} | {after,-7} | {(before != after ? "예" : "아니오")}");

sealed class StepClass { public string Label = ""; public bool Active; public bool Completed; }
struct StepStruct { public string Label; public bool Active; public bool Completed; }
sealed record StepRecord(string Label, bool Active, bool Completed);   // mobot 원본과 같은 모양

// 6축 관절각 + 보정값 등 double 32개 = 256바이트짜리 큰 값 타입
[InlineArray(32)] struct BigPose { private double _e0; }

static class Steps
{
    public static void Complete(StepClass s) => s.Completed = true;          // 같은 객체를 가리키는 주소가 복사됨
    public static void Complete(StepStruct s) => s.Completed = true;         // 스택 프레임에 통째 복사본이 생김
    public static void Complete(ref StepStruct s) => s.Completed = true;     // 호출한 쪽 변수 자체의 주소가 넘어감
    public static StepRecord Complete(StepRecord s) => s with { Completed = true };

    [MethodImpl(MethodImplOptions.NoInlining)] public static double ByValue(BigPose p) => p[0] + p[31];
    [MethodImpl(MethodImplOptions.NoInlining)] public static double ByIn(in BigPose p) => p[0] + p[31];
}
