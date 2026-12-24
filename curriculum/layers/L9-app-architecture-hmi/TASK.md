# ⑨ 앱 아키텍처·HMI 프레임워크

> 기반: Ch 3, 6 · 실습 언어: C# · 훈련: `/train-grill-me-v2`

## 대표적인 완제품 / 엔진 / 런타임
WPF MVVM(CommunityToolkit.Mvvm), DI·Generic Host(Microsoft.Extensions.*), 로그(Serilog, NLog), 설정(appsettings.json·Options)

## 실습 과제
WPF + Generic Host로 앱을 만들고, 장비 서비스(가짜 장비)를 DI로 주입해 MVVM 화면에 상태를 표시한다. 로그를 파일·화면에 동시에 남기고 설정 파일에서 포트·주기를 읽는다.

## 바닥부터 구현 (MVVM 라이브러리 없이)
1. `INotifyPropertyChanged`를 직접 구현한 `ObservableObject`
2. `ICommand`를 직접 구현한 `RelayCommand`, 실행 중에는 버튼이 잠기는 `AsyncRelayCommand`(취소·예외 포함)
3. 생성자 주입만으로 화면과 장비 연결하기. 그다음 Generic Host로 바꾼다.
4. 장비 스레드 → 큐 → 화면 갱신. 값이 올 때마다가 아니라 30~100 ms마다 최신 값만 그린다.
5. `CommunityToolkit.Mvvm`으로 다시 만들어 줄어든 코드와 자동으로 해 주는 일을 비교한다.

## 실무 개념
| 문제 | 원인 | 확인할 것 |
|---|---|---|
| 화면이 멈춤 | UI 스레드에서 통신·파일·`.Result` 대기 | `async`로 분리, `Dispatcher` 호출량 |
| 값이 화면에 안 바뀜 | 변경 알림 누락, 바인딩 경로 오타 | 출력 창의 바인딩 오류 |
| 다른 스레드 예외 | 장비 스레드가 화면 요소를 직접 수정 | `Dispatcher`, `BindingOperations.EnableCollectionSynchronization` |
| 오래 켜 두면 메모리 증가 | 이벤트 구독 해제 누락, 타이머가 화면을 붙잡음 | 화면을 여닫으며 메모리 비교, 약한 이벤트 |
| 목록이 느림 | 가상화가 꺼짐 | `VirtualizingPanel`, `ScrollViewer`로 감싼 목록 |

- 한 장치의 오류가 다른 장치의 화면까지 지우지 않게 장치마다 예외를 따로 처리한다.
- 마지막 갱신 시각을 보여준다. 통신이 끊겼는데 옛 값이 정상처럼 보이면 위험하다.

## 실무 인터페이스
- 화면은 `ICamera`(8-1), `IAxis`(9-3), `IPlc` 같은 인터페이스만 안다. 실물과 가짜 장비는 설정 파일로 고른다.
- 카메라 영상: 프레임마다 새 이미지를 만들지 말고 `WriteableBitmap` 하나를 갱신한다. 화면이 느리면 오래된 프레임을 버린다.
- 운영 화면의 기본: 자동/수동 전환, 조그, I/O 모니터, 알람 목록, 레시피, 권한별 잠금 (10-1과 연결)
- WPF의 비상정지 버튼은 보조 수단이다. 실제 비상정지는 하드웨어 회로가 맡는다(9-6).

## 하부 원리 연결
이 계층의 완제품이 위 기반 챕터의 어떤 소단위 원리를 쓰는지 표로 정리한다 (완제품 | 쓰는 원리 | 소단위 폴더).

## 졸업 질문 (F 모드)
- 명령을 보낸 뒤 응답이 유실되면 화면은 성공·실패·확인 중 무엇을 보여줘야 하지? 다시 보내도 되나?
- `Dispatcher.Invoke`와 `InvokeAsync`는 언제 다르게 행동하지? 데드락은 어떻게 생기지?
- ViewModel이 장비 클래스를 직접 new 하면 무엇이 어려워지지(테스트·교체)?

## 내 코드 위치
`practice/` 폴더에 직접 작성한다.
