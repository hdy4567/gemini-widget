// [깜지] Ch 1-1 스택 프레임 & 값 복사 — 05-mobot 공정 단계 DTO로 실습
// 원본: 포트폴리오09/05-mobot/WPF/RobotFactory.Admin/ViewModels/DashboardViewModel.cs:17
//       public sealed record ConveyorStep(string Label,bool Active,bool Completed);
// 하는 법: TODO 를 위에서부터 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트(방향→이름→흐름→공개)를 받는다.
// 다 채우면 dotnet run 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드는 된다)
using System.Diagnostics;
using System.Runtime.CompilerServices;
using System.Runtime.InteropServices;

Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 같은 필드, 다른 그릇: class / struct / record ──────────────────
// TODO ①: StepClass, StepStruct 를 Label="QR 인식", Active=true 로 하나씩 만든다
// TODO ②: StepRecord 를 ("QR 인식", false, false) 로 만든다

Console.WriteLine("방식                  | 호출 전 | 호출 후 | 원본이 바뀌었나");
Console.WriteLine("----------------------+---------+---------+----------------");

// TODO ③: 각 그릇마다 [호출 전 Completed 저장 → Steps.Complete(...) 호출 → Print(이름, 전, 후)] 를 한다
//         순서: class / struct / struct + ref / record
//         record 는 Complete 가 돌려준 새 객체도 받아서, 원본과 같은 객체인지 ReferenceEquals 로 출력한다

// ── 2. 졸업 질문: List<struct> 에서 꺼내 바꾸면 왜 원본이 안 바뀌나 ──────
// TODO ④: StepStruct 2개("팔레트 배출", "QR 인식")가 든 List 를 만든다
// TODO ⑤: line[0].Completed = true; 를 먼저 써 보고 어떤 컴파일 오류가 나는지 확인한 뒤 주석 처리한다
// TODO ⑥: line[0] 을 변수로 꺼내 바꾸고 → 출력, 다시 line[0] 에 넣고 → 출력
// TODO ⑦: CollectionsMarshal.AsSpan 으로 line[1] 을 '제자리'에서 바꾸고 출력

// ── 3. 예외 질문: 큰 struct(256바이트)를 반복 전달하는 비용 ───────────
const int N = 20_000_000;
var big = new BigPose();
for (int i = 0; i < 32; i++) big[i] = i;
double sum = 0;
var sw = Stopwatch.StartNew();
// TODO ⑧: N 번 Steps.ByValue(big) 를 sum 에 더하고 걸린 ms 를 저장
// TODO ⑨: 같은 일을 Steps.ByIn(in big) 으로 하고 ms 저장
// TODO ⑩: 두 시간을 한 줄로 출력하고, 왜 차이가 나는지 한 문장으로 주석에 적는다

static void Print(string name, bool before, bool after) =>
    Console.WriteLine($"{name,-21} | {before,-7} | {after,-7} | {(before != after ? "예" : "아니오")}");

sealed class StepClass { public string Label = ""; public bool Active; public bool Completed; }
struct StepStruct { public string Label; public bool Active; public bool Completed; }
sealed record StepRecord(string Label, bool Active, bool Completed);   // mobot 원본과 같은 모양

[InlineArray(32)] struct BigPose { private double _e0; }   // double 32개 = 256바이트

static class Steps
{
    // TODO ⑪: 네 메서드 몸통을 채운다. 각 줄 끝에 '무엇이 복사되는지' 주석을 단다
    public static void Complete(StepClass s) { }
    public static void Complete(StepStruct s) { }
    public static void Complete(ref StepStruct s) { }
    public static StepRecord Complete(StepRecord s) => s;   // 힌트 키워드: with

    [MethodImpl(MethodImplOptions.NoInlining)] public static double ByValue(BigPose p) => p[0] + p[31];
    [MethodImpl(MethodImplOptions.NoInlining)] public static double ByIn(in BigPose p) => p[0] + p[31];
}
