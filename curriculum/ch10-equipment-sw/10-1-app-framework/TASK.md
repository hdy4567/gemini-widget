# ① 장비 SW 기본 틀

> Ch 10. 장비 SW 실무 · 실습 언어: C# (10-4만 C++/CLI 포함) · 훈련: `/train-grill-me-v2` (기본 모드 D 백지 설계 → 마지막에 F 코드 디펜스)

## 목표
실무 장비 프로그램의 뼈대(화면·서비스·로그·설정)를 처음부터 세운다.

## 핵심 키워드
WPF MVVM(CommunityToolkit.Mvvm), DI(Microsoft.Extensions.DependencyInjection/Hosting), 로그(Serilog 또는 NLog), 설정(appsettings.json·Options) · 다시 쓰는 앞 챕터: Ch6-4, Ch3-1

## 실습 과제
WPF + Generic Host로 앱을 만들고, 장비 서비스(가짜 장비)를 DI로 주입해 MVVM 화면에 상태를 표시한다. 로그를 파일·화면에 동시에 남기고 설정 파일에서 포트·주기를 읽는다.

## 입력 · 출력 · 예외 (D 모드 역질문의 답)
| 구분 | 내용 |
|---|---|
| 입력 | 설정 파일, 가짜 장비 상태 |
| 출력 | 상태 화면, 날짜별 로그 파일 |
| 예외 | 설정 파일이 없거나 값이 틀리면? |

## 졸업 질문 (F 모드)
- ViewModel이 장비 클래스를 직접 new 하면 무엇이 어려워지지(테스트·교체)?

## 내 코드 위치
`practice/` 폴더에 직접 작성한다. (AI는 이 폴더에 코드를 쓰지 않는다)

## 기록
- 시작일:
- 졸업일:
- 약한 개념:
