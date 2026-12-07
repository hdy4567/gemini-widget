# ⑨ 앱 아키텍처·HMI 프레임워크

> 기반: Ch 3, 6 · 실습 언어: C# · 훈련: `/train-grill-me-v2`

## 대표적인 완제품 / 엔진 / 런타임
WPF MVVM(CommunityToolkit.Mvvm), DI·Generic Host(Microsoft.Extensions.*), 로그(Serilog, NLog), 설정(appsettings.json·Options)

## 실습 과제
WPF + Generic Host로 앱을 만들고, 장비 서비스(가짜 장비)를 DI로 주입해 MVVM 화면에 상태를 표시한다. 로그를 파일·화면에 동시에 남기고 설정 파일에서 포트·주기를 읽는다.

## 하부 원리 연결
이 계층의 완제품이 위 기반 챕터의 어떤 소단위 원리를 쓰는지 표로 정리한다 (완제품 | 쓰는 원리 | 소단위 폴더).

## 졸업 질문 (F 모드)
- ViewModel이 장비 클래스를 직접 new 하면 무엇이 어려워지지(테스트·교체)?

## 내 코드 위치
`practice/` 폴더에 직접 작성한다.
