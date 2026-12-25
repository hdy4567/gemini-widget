# 포트폴리오 기반 커리큘럼 실습 견적서

가상 예제 대신 **실제 포트폴리오 코드(`포트폴리오09`)**를 커리큘럼 각 챕터에 직접 연결해 24시간 집중 학습·실습하기 위한 매핑표입니다.

---

## 1. 포트폴리오 9개 자산 분류 (어디에 쓸지)

| 구분 | 포트폴리오 | 기술 스택 | 커리큘럼 활용도 |
| :--- | :--- | :--- | :--- |
| **메인 원픽** | **`05-mobot`** (+ `05-mobot-server`) | C# WPF, Python(시리얼·로봇팔·서버), C++/Arduino(AGV) | **최상.** 이것 1개만으로도 Ch 1~10 + 상부 ⑨ 거의 전부 실습 가능 |
| **보조 (C++/통신/WinForms)** | **`04-moblekurly`** | C++ MFC, CCTV 수신, DB, Arduino | **상.** C++ 포인터/CCTV 버퍼/프로토콜/DB(`CctvReceiver.cpp`, `ConveyorProtocol.h`) |
| **보조 (WinForms/CI)** | **`01-moble-proj01`** | C# WinForms, 센서/비행 DTO, GitHub Actions | **중.** `struct`/값복사(`DTO_flight.cs`), `ci.yml`(상부 ⑧-1) |
| **보조 (키오스크/C++)** | **`02-sushimoble`**, **`03-fleetflow`** | C# WinForms / C++ SFML | **중.** Ch 1-2 키오스크 누수 점검(`02`), C++ 게임루프/렌더링(`03`) |
| **보류 (트랙 다름)** | `06-andtranslate`, `07-sodasystem`, `08-lifeandcare` | Android/Kotlin, 웹 HTML/문서, Flutter/Docker | 장비제어 핵심 트랙에선 제외 (`08`의 `Dockerfile`만 상부 ⑦-1 참고) |

---

## 2. 커리큘럼 챕터별 실습 견적서 (`05-mobot` 메인 + 보조 3개)

> **`05-mobot` 1개만 집중해서 전 챕터를 이어가는 방식**을 메인으로 하고, C++이나 WinForms가 더 직관적인 챕터만 `04`·`01`·`02`를 보조로 배치했습니다.

| 챕터 / 소단위 | 가져다 쓸 포폴 & 실제 파일 | 만들어볼 실습 내용 (견적) | 예상 분량 |
| :--- | :--- | :--- | :--- |
| **Ch 1-1. 스택 & 값 복사** | `05-mobot`: `DashboardViewModel.cs` (`ConveyorStep` 등)<br>`01-moble-proj01`: `DTO_flight.cs` | 포폴의 상태/좌표 DTO를 `class`/`record` vs `struct`로 바꿔 넘기며 복사 비용·원본 변경 여부 측정 | 파일 1개 (~60줄) |
| **Ch 1-2. GC 힙 & 세대** | `05-mobot`: `DashboardViewModel.cs` L438~456 (`FramesAsync` / `LiveFrameAsync`) | 카메라 3대(`cam1/3/4`)에서 100KB JPEG `byte[]`를 매 15ms 수신할 때 Gen 2(LOH) 폭발 vs `ArrayPool` 비교 | 파일 1개 (~70줄) |
| **Ch 1-3, 1-4. 비관리·제로카피** | `04-moblekurly`: `CctvReceiver.cpp`<br>`05-mobot`: `DashboardInspection.cs` L225 (`MemoryStream`) | `byte[]` 복사 대신 `Span<byte>`/`Memory<byte>` 슬라이스로 패킷·이미지 자르기 | 파일 1개 (~60줄) |
| **Ch 2-1, 2-2. 비트·스레드·원자성** | `05-mobot`: `DashboardViewModel.cs` (`pollingGeneration`, `refreshing`, `when`)<br>`05-mobot/AGV`: `ControlSession.h` | 여러 카메라 태스크(`Task.WhenAll`)가 공유 플래그(`refreshing`/`frameAdvanced`)를 건드릴 때 Race Condition vs `Interlocked` 비교 | 파일 1개 (~70줄) |
| **Ch 2-3. 클럭·상태머신(FSM)** | `05-mobot`: `DashboardViewModel.cs` L106~119 (`ConveyorStepIndex`) | 팔레트 배출→IR1→QR→조립→IR2→AGV 상태 전이 + 타임아웃·비상정지 시 어디서 멈추는지 콘솔 FSM 구현 | 파일 1개 (~90줄) |
| **Ch 3. OS 핸들·동기화·IPC** | `05-mobot`: `QrRoiViewModel.cs` (`IDisposable`, `CancellationTokenSource`)<br>`04-moblekurly`: `ConveyorProtocol.h` | `IDisposable` + `CancellationToken`으로 폴링 루프 안전 종료, 큐(`Channel<T>`/`BlockingCollection`)로 생산자-소비자 분리 | 파일 1개 (~80줄) |
| **Ch 4. 디스크·직렬화·레이아웃** | `05-mobot`: `FactoryApiClient.cs` (`JsonSerializerOptions` snake_case)<br>`04-moblekurly`: `ConveyorProtocol.h` | C# JSON 직렬화 비용 vs C++/바이너리 구조체 패킷(`StructLayout`, 엔디언) 비교 | 파일 1개 (~70줄) |
| **Ch 5. 버스·통신 & 취소·풀링** | `05-mobot`: `FactoryApiClient.cs` (HTTP 타임아웃/취소), `devices/line_pi/serial_link.py` (시리얼 핸드셰이크) | `HttpClient` + `CancellationToken` 타임아웃/재시도, C#으로 `V1 SYNC` 시리얼 패킷 프레이밍 시뮬레이션 | 파일 1~2개 (~90줄) |
| **Ch 7. MCU / 워치독** | `05-mobot/AGV`: `ControlSession.h` (하트비트 타임아웃 `timeoutMs_`, `revoke()`) | 하트비트가 끊겼을 때 자동 정지(`stopRequested_`)되는 워치독 로직을 C# 또는 C++ 테스트로 실행 | 파일 1개 (~70줄) |
| **Ch 8-A. 비전 공정 1 (CAM1 QR)** | `05-mobot`: `QrRoiViewModel.cs` (ROI 정규화 좌표 `[0,0,1,1]`, CLAHE) | 정규화 ROI → 픽셀 좌표 변환 + CLAHE 전처리 필요 조건 실험 | 파일 1개 (~60줄) |
| **Ch 8-B. 비전 공정 2 (CAM3 YOLO)** | `05-mobot`: `DashboardInspection.cs` (`InspectionV1` 판정/재작업) | 검사 결과(`Verdict`, `Reasons`, `ArchiveId`) 기반 합/불 분기 및 재작업(`ReworkCommandId`) 연동 | 파일 1개 (~70줄) |
| **Ch 8-C. 비전 공정 3 (CAM4 스트리밍)** | `05-mobot`: `DashboardViewModel.cs` (`Decode`, `Freeze()`) | `Decode()` + `BitmapImage.Freeze()` + `ArrayPool` 제로카피 비교 | 파일 1개 (~70줄) |
| **Ch 9. 로봇 제어·안전** | `05-mobot`: `devices/mycobot_pi/geometry.py`, `ControlSession.h` (`actuatorsIdle`) | 구동 중 세션 탈취 방지 인터록(`!actuatorsIdle` 거부) + 좌표 변환 C# 이식 테스트 | 파일 1개 (~70줄) |
| **Ch 10 & 상부 ⑨. HMI·레시피·알람** | `05-mobot`: `DashboardViewModel.cs` + `02-sushimoble`: `KioskSession.cs` | 통신 끊김 → 알람 기록 → 복구 시연이 돌아가는 가짜 장비 + 상태머신 통합 콘솔/WPF 미니 데모 | 파일 2개 (~120줄) |

---

## 3. 생성된 실습 코드 (Ch 1~5, 7~10, 14개)

각 소단위 폴더의 `practice/`(내가 직접 쓰는 곳)는 그대로 두고, 그 옆에 두 폴더를 둔다.

- `mobot-kkamji/` — 깜지. 05-mobot 원본 위치(파일:줄)와 TODO만 있다. 빈 상태로도 빌드된다. 위에서부터 한 줄씩 채우고, 막히면 `/train-grill-me-v2`로 힌트를 받는다.
- `mobot-reference/` — 정답. 깜지를 다 채운 뒤 `dotnet run -c Release` 결과와 비교하는 용도. 먼저 열면 훈련이 안 된다.

| 견적서 행 | 폴더 | 정답 실행 결과 (Ch 1~2: i7-9700 PC / Ch 3 이후: Googlebook 리눅스 VM) |
| :--- | :--- | :--- |
| Ch 1-1 | `ch1-memory/1-1-stack-value-copy/mobot-*` | 256B struct 2천만 회 전달: 값 복사 148ms vs `in` 76ms |
| Ch 1-2 | `ch1-memory/1-2-gc-heap-generations/mobot-*` | 1분치 프레임: `new byte[]` Gen2 387회·1.1GB 할당 vs `ArrayPool` 0회·0.1MB |
| Ch 1-3, 1-4 | `ch1-memory/1-4-virtual-memory-ownership/mobot-*` | 묶음 2천 회 자르기: 복사 587MB vs Span 0.2MB |
| Ch 2-1, 2-2 | `ch2-cpu/2-2-scheduling-atomics/mobot-*` | 그냥 `++` 300만 중 약 198만 유실 / bool 게이트 4개 동시 진입 vs `CompareExchange` 1개 |
| Ch 2-3 | `ch2-cpu/2-3-clock-period-fsm/mobot-*` | `Task.Delay(10)` 실제 15.8ms / 시나리오 5개(정상·QR 재시도·QR 3회 실패·IR1 타임아웃·비상정지) |
| Ch 3-2 | `ch3-os/3-2-sync-ipc/mobot-*` | 큐 20개: 오래된 것 버리기 4개 도착 vs 기다리기 20개 / 종료 2ms, 종료 뒤 화면 갱신 0번 |
| Ch 4-2 | `ch4-disk/4-2-serialization-endian/mobot-*` | 명령 1개 JSON 53B vs 바이너리 8B / 20만 회 왕복 188ms·37MB vs 18ms·5MB |
| Ch 5-3 | `ch5-bus-comm/5-3-async-cancel-bufferpool/mobot-*` | 느린 카메라 1대가 있을 때 갱신 1506ms → 카메라별 제한 300ms로 306ms / 응답 유실 뒤 새 ID는 두 번 실행, 같은 ID는 한 번 |
| Ch 7-2 | `ch7-mcu-stm32/7-2-nvic-timer-sequence/mobot-*` | 보드 없는 C# 시뮬레이션. 하트비트 끊긴 뒤 1000ms에 정지, `delay(1500)`이 있으면 1600ms / 버튼 7번 → 1번 |
| Ch 8-2 | `ch8-machine-vision/8-2-frame-buffer-zero-copy/mobot-*` | 최대 지연 1205ms → 46ms, 할당 58.6MB → 0MB (대신 200장 중 111장 버림) |
| Ch 8-3 | `ch8-machine-vision/8-3-image-processing-basics/mobot-*` | 한쪽만 밝은 QR: 틀린 칸 18 → CLAHE 뒤 0 / 대비가 충분한 영상은 0 → 4로 오히려 나빠짐 |
| Ch 8-5 | `ch8-machine-vision/8-5-ai-inference-integration/mobot-*` | 모델 실행 없이 전·후처리만. 좌표 복원, IoU 0.333, NMS, 판정 시나리오 7개 |
| Ch 9-6 | `ch9-robot-control/9-6-safety/mobot-*` | 제어권·비상정지·이동 전 검사, 카메라 점 → 로봇 좌표 (180, 30, 50), 짐벌락 |
| Ch 10-1 + HMI | `ch10-equipment-sw/10-1-recipe-alarm-auth/mobot-*` | 가짜 장비로 통신 끊김 → 알람 → 확인 → 재시작. 조회 실패 15번 → 알람 1건 |
