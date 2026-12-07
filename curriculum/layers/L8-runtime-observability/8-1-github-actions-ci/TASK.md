# ⑧-1 GitHub Actions (빌드·테스트·릴리스 자동화)

> ⑧ 런타임·컴파일러·관측성 · 실습 언어: C# · 훈련: `/train-grill-me-v2` (기본 모드 D 백지 설계 → 마지막에 F 코드 디펜스)

## 목표
push하면 자동으로 빌드·테스트하고, 태그를 붙이면 장비에 설치할 릴리스 파일을 만든다.

## 핵심 키워드
workflow YAML, on: push/pull_request/tag, windows-latest 러너, setup-dotnet, MSBuild(COM 참조 프로젝트), dotnet test, 아티팩트·Release 업로드, 버전 태그 · 다시 쓰는 앞 챕터: 상부 ⑧, 상부 ⑨

## 실습 과제
앞 실습 프로젝트 하나(예: 상부 ⑨ 앱)에 workflow를 붙여 PR마다 빌드·테스트를 돌린다. v1.0.0 태그를 push하면 Release 빌드 zip을 GitHub Release에 올린다. COM 참조가 있어 dotnet build가 안 되는 프로젝트는 MSBuild 단계로 빌드한다.

## 입력 · 출력 · 예외 (D 모드 역질문의 답)
| 구분 | 내용 |
|---|---|
| 입력 | push·PR·태그 이벤트 |
| 출력 | 빌드·테스트 결과(체크 표시), Release zip |
| 예외 | 테스트가 실패하면? 비밀 값(인증서·토큰)은 어디에 두지? |

## 졸업 질문 (F 모드)
- 내 PC에서는 되는데 Actions에서만 빌드가 깨지면 무엇부터 의심하지?

## 내 코드 위치
`practice/` 폴더에 직접 작성한다. (AI는 이 폴더에 코드를 쓰지 않는다)

## 기록
- 시작일:
- 졸업일:
- 약한 개념:
