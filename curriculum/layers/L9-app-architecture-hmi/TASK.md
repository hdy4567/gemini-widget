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
5. 카메라 4대 화면: 가짜 카메라(8-1) 중 한 대만 5초씩 늦게 응답하게 만든다.
   - 먼저 `Task.WhenAll`로 네 대를 함께 기다려 모두 늦어지는 것을 확인한다.
   - 카메라마다 수신 루프와 제한 시간(`CancellationTokenSource.CancelAfter`)을 따로 둔다. 시간을 넘긴 칸에만 "응답 지연"을 표시한다.
   - 고치기 전과 후의 카메라별 초당 프레임을 표로 남긴다. 나머지 세 대의 값이 그대로면 통과다.
   - 취소를 무시하는 카메라, 취소한 뒤 늦게 도착한 프레임도 시험한다.
6. `CommunityToolkit.Mvvm`으로 다시 만들어 줄어든 코드와 자동으로 해 주는 일을 비교한다.

## 실무 개념
| 문제 | 원인 | 확인할 것 |
|---|---|---|
| 화면이 멈춤 | UI 스레드에서 통신·파일·`.Result` 대기 | `async`로 분리, `Dispatcher` 호출량 |
| 값이 화면에 안 바뀜 | 변경 알림 누락, 바인딩 경로 오타 | 출력 창의 바인딩 오류 |
| 다른 스레드 예외 | 장비 스레드가 화면 요소를 직접 수정 | `Dispatcher`, `BindingOperations.EnableCollectionSynchronization` |
| 오래 켜 두면 메모리 증가 | 이벤트 구독 해제 누락, 타이머가 화면을 붙잡음 | 화면을 여닫으며 메모리 비교, 약한 이벤트 |
| 목록이 느림 | 가상화가 꺼짐 | `VirtualizingPanel`, `ScrollViewer`로 감싼 목록 |

**WPF 기본 용어**

| 용어 | 한 줄 설명 |
|---|---|
| 의존 속성 | 값을 바인딩·스타일·애니메이션이 정할 수 있는 속성. 바인딩의 **대상**은 의존 속성이어야 한다 |
| 바인딩 모드 | `OneWay`(값→화면), `TwoWay`(양방향). 입력칸은 `UpdateSourceTrigger`로 언제 반영할지 정한다 |
| `DataTemplate` / `ControlTemplate` | 데이터를 어떻게 보여줄지 / 컨트롤 자체의 모양 |
| `IValueConverter` | 상태 값 → 색·글자로 바꾸기 |
| `INotifyDataErrorInfo` | 레시피 입력값 검증 결과를 화면에 표시 |
| 화면 전환 | `ContentControl`에 ViewModel을 넣고 `DataTemplate`으로 화면을 고른다 |

**비동기에서 자주 틀리는 것**
- `async void`는 이벤트 핸들러에만 쓴다. 호출한 쪽에서 예외를 잡거나 끝나기를 기다릴 수 없다.
- UI 스레드에서 `.Result`나 `.Wait()`로 기다리면, 이어서 할 일이 UI 스레드를 기다리면서 서로 멈춘다.
- `Task.WhenAll`은 **가장 느린 것**까지 기다린다. 오류를 카메라별로 나눠도 한 대가 느리면 모두 늦어진다. 카메라마다 제한 시간이나 별도 루프를 둔다.

**프로그램이 죽거나 꺼질 때**
- 처리되지 않은 예외: `DispatcherUnhandledException`(UI), `AppDomain.UnhandledException`, `TaskScheduler.UnobservedTaskException`에서 로그를 남긴다. 상태를 믿을 수 없으면 계속 돌리지 않는다.
- 종료 순서: 새 명령 막기 → 장비를 안전하게 정지 → 통신 스레드 취소하고 끝나기를 기다림 → 로그 저장 → 장치 닫기

**장비 없이 시험하기**
- ViewModel과 시퀀스는 가짜 `IAxis`·`IPlc`를 넣어 단위 테스트(xUnit 등)로 확인한다.
- 정상 동작보다 응답 유실, 지연, 연결 끊김, 순서가 뒤바뀐 응답을 먼저 시험한다. 시간은 `TimeProvider`로 바꿔 끼워 실제로 기다리지 않는다.
- 가짜 장비로 통과한 것은 실물 검증이 아니다. 무엇을 실물로 확인했는지 따로 적는다.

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
- 카메라 한 대가 오류 없이 5초씩 늦게 응답하면 나머지 화면은 어떻게 되지? 어떻게 고치지?
- WinForms 대신 WPF를 고른 이유는? WinForms가 더 나은 경우는?
- MVVM을 쓰면 정말 좋아지는 점을 테스트 코드로 보여줄 수 있나?
- 명령을 보낸 뒤 응답이 유실되면 화면은 성공·실패·확인 중 무엇을 보여줘야 하지? 다시 보내도 되나?
- `Dispatcher.Invoke`와 `InvokeAsync`는 언제 다르게 행동하지? 데드락은 어떻게 생기지?
- ViewModel이 장비 클래스를 직접 new 하면 무엇이 어려워지지(테스트·교체)?

## 내 코드 위치
`practice/` 폴더에 직접 작성한다.
