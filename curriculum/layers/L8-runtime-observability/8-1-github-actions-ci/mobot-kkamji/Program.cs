// [깜지] 상부 ⑧-1 GitHub Actions — 05-mobot 처럼 올릴 때마다 자동으로 빌드·시험하기
// 원본: 05-mobot/.github/workflows/factory-v1.yml   [push, pull_request] 에서 서버 테스트 → WPF 빌드 → 회귀 테스트. 팀 저장소의 워크플로는 팀원이 썼다.
//       01-moble-proj01/.github/workflows/ci.yml      dotnet build → dotnet test → pytest (내 저장소)
// 이 실습의 본체는 같은 폴더의 ci.yml 이다. 이 프로그램은 (1) 시험받을 작은 앱 (2) ci.yml 점검기 두 가지 일을 한다.
// ci.yml 은 저장소의 .github/workflows/ 로 옮겨야 돈다. 여기 두면 GitHub 가 실행하지 않는다.
// 하는 법: TODO 를 번호순으로 한 줄씩 채운다. 막히면 /train-grill-me-v2 로 힌트를 받는다.
// 다 채우면 dotnet run -c Release 결과를 ../mobot-reference 와 비교한다.  (빈 상태로도 빌드·실행은 된다)      (시험만: dotnet run -c Release -- --test   실패하면 종료 코드 1)
using System.Text.RegularExpressions;

Console.OutputEncoding = System.Text.Encoding.UTF8;

// ── 1. 앱의 자체 시험: CI 가 부르는 것 ───────────────────────────────
var tests = new (string Name, Func<bool> Check)[]
{
    ("폭이 범위 안이면 합격", () => Judge.Width(25.0, 24.9, 25.1) == "OK"),
    ("경계값도 합격", () => Judge.Width(25.1, 24.9, 25.1) == "OK"),
    ("범위 밖이면 불합격", () => Judge.Width(25.2, 24.9, 25.1) == "NG"),
    ("측정 실패(NaN)는 합격이 아니다", () => Judge.Width(double.NaN, 24.9, 25.1) == "RETRY"),
};
Console.WriteLine("1. 앱 시험"); int failed = 0;
foreach (var (name, check) in tests) { bool ok = check(); if (!ok) failed++; Console.WriteLine($"   {(ok ? "통과" : "실패")} {name}"); }
if (args.Contains("--test")) return failed == 0 ? 0 : 1;            // CI 는 종료 코드만 본다. 글자로 '실패'라고 써도 0 을 돌려주면 초록불이 된다

// ── 2. ci.yml 점검 ───────────────────────────────────────────────────
Console.WriteLine("\n2. ci.yml 점검 (글자만 본다. 진짜 확인은 GitHub 에서 돌려야 한다)");
string? file = new[] { "ci.yml", Path.Combine(AppContext.BaseDirectory, "../../../ci.yml") }.FirstOrDefault(File.Exists);
string yaml = file is null ? "" : string.Join("\n", File.ReadLines(file).Select(l => Regex.Replace(l, @"(^|\s)#.*$", "")));
foreach (var (what, pattern) in new[]
{
    ("PR 마다 돈다", @"^\s*pull_request:"), ("v 로 시작하는 태그에서 돈다", @"tags:\s*\[\s*['""]v\*"), ("기본 권한은 읽기만", @"^permissions:\s*\n\s+contents:\s*read"),
    ("시험이 실패하면 멈추는 단계", @"--test"), ("릴리스는 시험이 끝난 뒤", @"needs:\s*(build|\[\s*build)"), ("태그일 때만 릴리스", @"if:.*startsWith\(github\.ref,\s*'refs/tags/v'\)"),
    ("릴리스 작업에만 쓰기 권한", @"contents:\s*write"), ("멈춘 작업을 끊는 제한 시간", @"timeout-minutes:"), ("비밀 값은 secrets·github.token 에서", @"\$\{\{\s*(secrets\.|github\.token)"),
}) Console.WriteLine($"   {(Regex.IsMatch(yaml, pattern, RegexOptions.Multiline) ? "O" : "X")} {what}");
Console.WriteLine("\n→ 내 PC 에서만 되는 흔한 이유: 커밋 안 한 파일, 절대 경로, 대소문자(리눅스), 설치해 둔 COM·SDK, 시간대와 언어.");
Console.WriteLine("→ COM 참조가 있는 프로젝트는 dotnet build 가 안 된다. windows 실행기에서 microsoft/setup-msbuild 뒤 msbuild 로 빌드한다.");
// TODO ② (졸업): 내 PC 에서는 되는데 Actions 에서만 깨지면 무엇부터 확인하나? 순서대로 세 가지
// TODO ③ (졸업): 인증서 비밀번호를 yml 에 적으면 나중에 지워도 왜 위험한가?
return 0;

static class Judge
{
    /// 합격 OK, 불합격 NG, 측정 실패 RETRY
    public static string Width(double value, double low, double high)
    {
        // TODO ①: 숫자가 아니면 RETRY, low 이상 high 이하면 OK, 아니면 NG. NaN 은 어떤 비교도 false 라서 순서를 잘못 쓰면 무엇이 되나?
        return "OK";
    }
}
