# 포트폴리오 9개 프로젝트 — 철벽 방어 매트릭스 (실제 코드 분석 기반)

> **소스 경로:** `G:\내 드라이브\Moble\포트폴리오(ppt,순서도, 자격증 등)\이력서&자소서&포폴PP&자격증공부\포트폴리오09`
> **연관 문서:** [포트폴리오별 사용 스킬 표 & 기술 면접 대본](./portfolio-interview-script.md) | [면접 전체 대본](./interview-full-script.md)
> **번호:** PPT 퇴고본 순서입니다. 표의 `04-moblekurly` 같은 이름은 소스 폴더 이름이라 그대로 둡니다.

---

## 방어 프레임워크 (모든 프로젝트 공통 3대 축 · 6개 세부 항목)
1. **전체적 흐름 이해:** 입력 → 상태/로직 → 출력/피드백 End-to-End 제어·데이터 흐름
2. **연계된 주변 팀원 코드 분석:** 내 모듈과 팀원 모듈(또는 외부 API/HW) 간 인터페이스, 프로토콜, 호출 경계
3. **세밀하게 왜 그런 스킬을 사용했는가:**
   - **3-1. 장애·예외 및 복구 시나리오:** 통신 끊김, 타임아웃, 센서/카메라 이탈, 중복 요청 방어
   - **3-2. 동시성·스레드·UI 안전성:** 백그라운드 I/O vs UI 스레드 분리, 락/큐/크로스 스레드 방지
   - **3-3. 성능·메모리·수치 근거 (리소스 수명·누수 방지):** 측정 도구·수치, 자료구조 트레이드오프, 이벤트 해제/`Dispose`
   - **3-4. 하드웨어·타이밍·물리 오차 대응:** 서보 각도·지연, 배선/접점, 기구 간섭 등 물리 변수 흡수
   - **3-5. 데이터 정합성·권한 경계:** DB 트랜잭션/락, 감사 로그, 권한 검증, 학습 데이터 누수 차단
   - **3-6. 확장성 & 회고:** 장비·카메라 N대 확장 시 병목, 현재 코드 한계와 리팩터링 방향

---

## 진행 현황

| 번호 | 프로젝트 | 상태 | 비고 |
| :---: | :--- | :---: | :--- |
| **01** | **모블컬리** (주문 · 재고 · 출고 자동화) | ✅ 완료 | 6인 팀 (`C++ MFC / Arduino / MySQL`) |
| **02** | **MoBot** (물류 자동화 WPF 관제) | ✅ 완료 | 7인 팀 (`C# WPF / Flask / SQLite`) |
| **03** | **Moble_Proj01** (실시간 항공기 관제 지도) | ✅ 완료 | 개인 프로젝트 (`C# WinForms`) |
| **04** | **스시모블** (키오스크 · 웨이팅) | ✅ 완료 | 5인 팀 (`C# WinForms`) |
| **05** | **AndTranslate** (해외 영상 자막 번역) | ✅ 완료 | 개인 (`Kotlin / Android`) |
| **06** | **FleetFlow** (창고 다중 로봇 관제) | ✅ 완료 | 6인 팀 (`C++17 / SFML`) |
| **07** | **Life & Care** (AI 의료 상담 앱) | ✅ 완료 | 4인 졸업 (`Flutter / FastAPI / Docker`) |
| **08** | **Subway LSTM** (지하철 혼잡도 예측) | ✅ 완료 | 2인 팀 (`Python / Keras`) |
| **09** | **소다시스템 UI 개편** (산학협력) | ✅ 완료 | 5인 팀 (`Figma / HTML5`) |

---

## 01. 모블컬리 — 주문 · 재고 · 출고 자동화 (6인 팀)

### 1) 전체적 흐름 이해 (End-to-End)
- **주문~입고~출고 루프:** 고객 웹(`MobleKurly_Web` Flask) 주문 → 관리자 `C++ MFC`(`MobleKurlyDashboard`)에서 `MySQL(ODBC)` 발주/입고(`Database.cpp`) 및 주문 TCP 전송(`PiTcpClient`) → `Raspberry Pi`(`pi_server.py`, `conveyor_control.py`, `color_inspection.py`)가 OpenCV 색상 검수 + 시리얼로 `Arduino Mega`(`MobleKurly_Arduino.ino`) 제어 → 서보 5개(D2~D6)·스텝모터(D7~D8)·초음파 4개·DHT11·쿨링팬·E-STOP(D24)·부저(D12) 구동 → `DONE` 응답 후 재고 차감.

### 2) 연계된 주변 팀원 코드 분석
- **내 담당(`Database.cpp` 입고/로그인 + `MobleKurly_Arduino.ino` 서보·부저·하드웨어) ↔ 라즈베리파이 팀원(`conveyor_control.py`):**
  - 라즈베리파이가 아두이노 USB 연결 시 리셋 대기(`reset_wait=2.0s`)를 1회만 수행하고, `!`(정지), `?`(상태), `R,<rev>`(재가동), 숫자 명령(`0~9`) 및 `SENSOR`/`FAN`/`STATE` 라인 프로토콜을 서로 다른 큐(`sensor_lines`, `bin_lines`, `fan_lines`, `_job_lines`)로 분리해 ACK/DONE 유실을 막음.
- **MFC UI ↔ MySQL (`Database.cpp`):** `LoginDialog`, `DlgInventory`가 `Database` ODBC 래퍼를 호출하고 웹(`MobleKurly_Web`)과 동일 `moblekurly` DB를 공유함.

### 3) 세밀하게 왜 그런 스킬을 사용했는가

| 세부 항목 | 실제 코드 근거 (`04-moblekurly`) | 면접 방어 핵심 논리 |
| :--- | :--- | :--- |
| **3-1. 장애·예외 및 복구** | `Database.cpp:350-396` (`AUTOCOMMIT_OFF` + `SELECT ... FOR UPDATE` + `COMMIT`/`ROLLBACK`), `MobleKurly_Arduino.ino:391-412` (`ESTOP_PIN D24` 해제 디바운스 후 재시작 명령 요구), `conveyor_control.py` (`sensor_lines` 큐 분리) | 입고 버튼 연타·동시 요청에도 `FOR UPDATE` 행 잠금으로 중복 입고를 막고, 1개 SQL이라도 실패하면 `ROLLBACK`함. E-STOP 해제 즉시 자동 재가동하지 않고 명시적 `R,<rev>` 명령을 요구해 안전사고를 예방함. |
| **3-2. 동시성·스레드·UI 안전성** | `conveyor_control.py:30-50` (`_open_lock`, `_write_lock`, `_control_lock`, `_job_lock` + `Condition`, `arduino-reader` 데몬 스레드), `MobleKurly_Arduino.ino:320` (`millis()` 기반 비차단 부저/LED) | 아두이노에서 `delay()`를 쓰면 컨베이어/초음파/비상정지가 먹통이 되므로 `millis()`/`micros()` 비차단 루프로 동시 제어하고, 파이썬 측은 락과 큐를 용도별로 쪼개 센서 로그가 제어 ACK를 가로채지 못하게 함. |
| **3-3. 성능·메모리·수치 근거** | `Database.cpp:74` (`SecureZeroMemory(pwd, sizeof(pwd))`), `Database.cpp:94` (쿼리 타임아웃 5초 + `SQLFreeHandle`), `MobleKurly_Arduino.ino:36` (`100Hz` SW PWM) | ODBC 연결 직후 메모리 내 평문 비밀번호를 `SecureZeroMemory`로 지우고, 매번 `SQLFreeHandle` 및 `Disconnect`를 호출해 C++ MFC 장기 실행 시 핸들 누수를 막음. |
| **3-4. 하드웨어·타이밍·물리 오차** | `MobleKurly_Arduino.ino:277` (`RETURN_DELAY_MS = 2000`, 분기 서보 160°→150° 조정), `MobleKurly_Arduino.ino:34` (D23 하드웨어 PWM 부재 → `micros()` SW PWM), `conveyor_control.py:62` (`reset_wait = 2.0s` 1회), 폼보드 가이드 & 배선 재결선 | 아두이노 시리얼 재접속 시 보드가 리셋되는 2초 지연을 주문마다 겪지 않게 영구 연결을 유지하고, 실물 서보 이탈·접점 불량을 폼보드 가이드·배선 개별 점검·2초 복귀 지연으로 해결함. |
| **3-5. 데이터 정합성·권한 경계** | `Database.cpp:360-386` (`status='ORDERED'` 검증 + `products` 재고 증가 + `stock_logs` `RESTOCK` 기록 + `RECEIVED` 원자적 갱신), `conveyor_control.py:92` (`STATE` 프레임 엄격 검증) | 재고 수량만 바꾸지 않고 `stock_logs` 이력과 발주 상태를 단일 트랜잭션으로 묶어 감사 추적을 보장하며, 아두이노 `STATE`도 `running=1 && pressed=1` 같은 모순 상태를 거부함. |
| **3-6. 확장성 & 회고 ("다시 짠다면")** | `Database.cpp:359` (`CString::Format` SQL 문자열 조합), `MobleKurly_Arduino.ino` (단일 문자 명령) | 당시 빠른 연동을 위해 `CString::Format` SQL을 썼으나 보안·유지보수를 위해 ODBC Prepared Statement(`SQLPrepare`/`SQLBindParameter`)로 전환하고, 시리얼 명령도 체크섬(CRC)이 포함된 패킷 프레임으로 고도화할 것임. |

---

## 02. MoBot — 물류 자동화 WPF 관제 (7인 팀)

### 1) 전체적 흐름 이해 (End-to-End)
- **통합 관제 루프:** 고객/관리자 주문 접수(`OrderApiClient`) → `RobotFactory.Admin`(WPF 대시보드)에서 `ActAsync`로 공정 시작(`START`/`PAUSE`/`RESUME`) 및 `request_id` 발급 → Flask 중앙 서버(`05-mobot-server`)가 SQLite 상태·감사(`V1_AUDIT`) 기록 → 설비 어댑터(`devices/line_pi`, `devices/mycobot_pi`, `AGV/agv_client.py`)가 컨베이어(IR1/IR2)·QR·YOLO 검사·로봇팔·AGV 구동 → WPF `DashboardViewModel`이 폴링으로 `Orders`, `Plant`, `Pallets`, `Stock`, `Cam1/3/4` 갱신.

### 2) 연계된 주변 팀원 코드 분석
- **WPF (`DashboardViewModel`, `DashboardManagement`, `DashboardOrderHistory`) ↔ Flask 서버 (`05-mobot-server`) · 설비 어댑터 (`AGV`, `devices/`):**
  - `ApiConnection` / `AuthApiClient` / `FactoryApiClient`를 경계로 서버 API를 호출하며, `MOBOT_API_URL` 환경변수·시뮬레이션(`IsSimulation`)·컨베이어 시험(`IsConveyorTrial`) 모드를 동일 뷰모델에서 분기함.
  - 팀원이 만든 서버가 `RequestId`로 같은 요청을 한 번만 처리하고, 내가 만든 WPF 화면은 번호를 유지해 응답이 사라져도 같은 번호로 결과를 다시 조회함.

### 3) 세밀하게 왜 그런 스킬을 사용했는가

| 세부 항목 | 실제 코드 근거 (`05-mobot`) | 면접 방어 핵심 논리 |
| :--- | :--- | :--- |
| **3-1. 장애·예외 및 복구** | `DashboardViewModel.cs:469-504` (`FetchCameraAsync` + `Task.WhenAll`), `DashboardViewModel.cs:506-517` (`requestIds` 딕셔너리 보관), `DashboardOrderHistory.cs:420-445` (`reconcileAttempt`, `RetireReconcileAttempt`) | 카메라 1대가 끊겨도 `Task.WhenAll` 내 각 `FetchCameraAsync`가 개별 예외를 잡아 해당 칸(`Cam1Status`/`Cam3Status`/`Cam4Status`)만 오류 표시하고 나머지는 유지함. 운전/입고/현장확인 요청 유실 시에도 같은 `request_id`를 유지해 결과를 다시 조회함. 같은 번호를 한 번만 처리하는 서버 쪽은 팀원 담당. |
| **3-2. 동시성·스레드·UI 안전성** | `DashboardViewModel.cs:469, 508` (`framesRefreshing` / `busy` 재진입 가드, `CancellationToken polling`), `DashboardOrderHistory.cs` (`polling` 토큰 취소 처리) | 폴링 타이머가 겹쳐 중복 요청이 나가지 않도록 `framesRefreshing`/`busy` 플래그와 `CancellationToken`으로 비동기 UI 상태를 직렬화함. |
| **3-3. 성능·메모리·수치 근거** | `DashboardViewModel.cs:474, 498` (`frameStamps` 비교로 바뀐 프레임만 `ImageSource` 교체, `qrFrameCount` 실측 FPS), `DashboardManagement.cs:212` (`CryptographicOperations.ZeroMemory(payloadBytes)`) | 프레임 타임스탬프가 그대로면 UI 이미지를 다시 그리지 않아 WPF 렌더링 부하를 줄이고, 계정 생성 시 평문 비밀번호 바이트 버퍼를 `ZeroMemory`로 즉시 지움. |
| **3-4. 하드웨어·타이밍·물리 오차** | `DashboardViewModel.cs:88-90` (`IR1 감지 5.80초 → CAM1 정차·QR → 모의 조립 3초 → IR2 1.75초`), `IsConveyorTrial` 단계 매핑, `AGV` 실차 시험 | 컨베이어 이송·정차·QR 인식의 물리적 타이밍을 상태 머신(`DISPENSING`→`WAIT_FEED_QR`→`TO_ASSEMBLY`→`PICKING_UP`)과 `CycleId`로 동기화해, 운전 회차가 바뀌면 이전 미확인 대조(`RetireReconcileAttempt`)를 자동 은퇴시킴. |
| **3-5. 데이터 정합성·권한 경계** | `DashboardManagement.cs:167, 210, 260-275` (`HMACSHA256` 페이로드 지문, `CanAdminister`·`Roles` 검증, `Accounts.Clear()` 로그아웃 초기화, 본인 강등 시 `ReportSessionExpired()`) | 역할 변경 시 서버 응답의 `AccountId`/`Role`을 재대조하고 본인 강등 시 즉시 세션을 만료시키며, 로그아웃 시 목록·커서·입력값을 비워 다음 로그인자 노출을 차단함. 회귀 테스트(`RobotFactory.Regression`)로 401/403/409 검증. |
| **3-6. 확장성 & 회고 ("다시 짠다면")** | `DashboardViewModel.cs:71-74` (`Cam1`, `Cam3`, `Cam4` 고정 프로퍼티), HTTP 폴링 구조 | 카메라가 3대에서 N대로 늘어나면 프로퍼티를 수동 추가해야 하므로 `ObservableCollection<CameraFeedViewModel>`로 동적 바인딩하고, 상태 폴링은 SignalR/WebSocket 푸시로 전환해 지연과 트래픽을 줄일 것임. |

---

## 03. Moble_Proj01 — OpenSky 실시간 항공기 관제 · 레이더 지도 (개인)

### 1) 전체적 흐름 이해 (End-to-End)
- **수신 계층 (`Data/Map_Data.cs`):** `OpenSkyGate`로 429 한도·잠금 상태를 먼저 체크한 뒤, 10초마다 OpenSky REST API(`Bounding Box`: 위도 33.0~38.5, 경도 124.5~131.5)를 `HttpClient`로 비동기 호출 → `DTO_flight` 파싱 → `OnFlightDataUpdated` 이벤트 발행. (`MOBLE_OPENSKY_REPLAY` 환경변수로 저장된 JSON 재생 모드도 지원)
- **추측 항법 & 공간 인덱싱 (`Form/MapView.cs`):** 이벤트 수신 시 `FlightTracker.ApplyFixes`에 최신 Fix를 넣고, **100ms WinForms 타이머(`DeadReckoningTick`)**가 매 틱마다 예측 위치를 계산 → `RTreeNode`(QuadTree) 재빌드 → `_markersById` 마커 위치 갱신 → ±0.3° 충돌 검사(`destroyedFlights` 블랙리스트 제외) → `NearestKSelector`(기본 K=8) 추출.
- **외부 연동 (3D / SITL / AI):** `NearestSharedMemory`로 3D(Webots)에 근접 기체 스냅샷 전달, `MavlinkOwnshipReceiver`로 ArduPilot SITL 자기 기체 수신, `AvoidanceEngine`(0.5초 Fast Loop) + `ArduPilotCommander`로 회피 명령 송신, `TelemetryBridgeServer`로 챗봇(Slow Loop) 브릿지.

### 2) 연계된 주변 모듈 / 외부 인터페이스 분석
- *(개인 프로젝트이므로 팀원 코드 대신 모듈·프로세스 간 경계)*
- **C# 앱 ↔ OpenSky API:** `Map_Data`가 `OpenSkyGate`를 거쳐 토큰/익명 조회를 수행하고 `Dictionary<string, DTO_flight>`로 추상화해 `MapView`에 전달.
- **C# 앱 ↔ Webots 3D (`sim3d/webots_input_shm.py`):** `NearestSharedMemory` 공유 메모리로 Nearest-K 기체 좌표를 넘기고, `Webots` 창 핸들(`_webotsHwnd`) 우측 하단에 `MapView`가 미니맵으로 도킹.
- **C# 앱 ↔ ArduPilot SITL:** `MavlinkOwnshipReceiver`(수신) ↔ `ArduPilotCommander`(회피 명령 송신)로 제어 루프 분리.

### 3) 세밀하게 왜 그런 스킬을 사용했는가

| 세부 항목 | 실제 코드 근거 (`01-moble-proj01`) | 면접 방어 핵심 논리 |
| :--- | :--- | :--- |
| **3-1. 장애·예외 및 복구** | `Map_Data.cs` (`OpenSkyGate`, `429 RetryAfter`, `MOBLE_OPENSKY_REPLAY`), `MapView.cs` (`destroyedFlights` `HashSet`) | 429 한도 초과 시 `RetryAfter`만큼 PC 내 모든 인스턴스가 호출을 멈춰 차단 악화를 막고, 파괴된 기체는 `icao24` 블랙리스트로 재등장을 차단함. |
| **3-2. 동시성·스레드·UI 안전성** | `MapView.cs:265` (`InvokeRequired` → `Invoke`), `BeginInvoke`, `IsDisposed`/`IsHandleCreated` 가드, `volatile NearestPayload` | `Map_Data` 비동기 스레드 이벤트를 `Invoke`로 UI 스레드에 마샬링해 크로스 스레드 예외를 막고, `DeadReckoningTick`은 WinForms `Timer`(UI 스레드)에서 돌려 `_markersById` 경합을 제거함. |
| **3-3. 성능·메모리·수치 근거** | `RTreeNode`(노드 4대 초과 시 4분할), ±0.3° 범위 탐색(**103대→10대** 정밀 비교), `_markersById` 마커 재사용 | 매 100ms마다 마커를 새로 `new`하지 않고 `Dictionary`로 재사용해 GDI/메모리 할당을 줄이고, QuadTree로 충돌 후보를 좁힘. *(단, 103대 규모에서는 트리 재빌드 비용 vs 전수 비교 실측이 다음 단계)* |
| **3-4. 하드웨어·타이밍·물리 오차** | `DeadReckoning` (100ms 주기), 줌 비례 이동 폭 (`0.03 / 2^(zoom-7)`), `ProcessCmdKey` | OpenSky 10초 폴링 간격의 뚝뚝 끊김을 100ms 추측 항법으로 보간하고, WinForms 기본 포커스 이동 대신 `ProcessCmdKey`로 방향키를 선점해 조종 응답성을 확보함. |
| **3-5. 데이터 정합성·권한 경계** | `OpenSkyGate` (단일 인스턴스 조회·토큰 분리), `StartInAutoMode = false` (초기 수동 모드 강제) | 자동 회피(`AUTO`)가 의도치 않게 바로 개입하지 않도록 항상 `MANUAL`로 시작해 사용자 명시 입력(`A`키/버튼/챗봇)으로만 전환함. |
| **3-6. 확장성 & 회고 ("다시 짠다면")** | `MapView.cs:155` (`Map_Data.OnFlightDataUpdated += ...`), `FormClosing` (`_avoidanceEngine.Dispose()` 등) | `FormClosing`에서 엔진·타이머·SHM은 `Dispose`했지만 `Map_Data.OnFlightDataUpdated` **정적 이벤트 구독 해제(`-=`)**는 빠져 있어, 창을 여러 번 여닫는 구조로 확장한다면 반드시 해제를 추가하고 `MapView.cs`(1,671줄) 책임을 더 쪼갤 것임. |

---

## 04. 스시모블 — 키오스크 · 웨이팅 시스템 (5인 팀)

### 1) 전체적 흐름 이해 (End-to-End)
- **화면/세션 흐름:** `Firstform`(한·영·일 언어 선택 + 매장/포장) → `Here_In`(매장 시 좌석 `T01`~`T10` 선택, `TableStateStore`로 사용 중 테이블 차단) → `MenuForm`(장바구니 구성) → `Pop_MemberNum`(회원 번호/포인트 조회) → `Payment`(할인·포인트 적용 결제) → `ReceiptForm` / `Waiting`(SOLAPI SMS 안내).
- **통신 계층 (`AdminServerClient.cs`):** 모든 주문/회원/결제 요청을 `SendAsync<TResponse>` 단일 관문으로 보내고, `TcpClient` 연결 → UTF-8 JSON 전송 → `SocketShutdown.Send`(half-close) → `MemoryStream` 응답 수신 → 역직렬화로 처리.

### 2) 연계된 주변 팀원 코드 분석
- **User 파트 팀원 (`MenuForm.cs`, `ReceiptForm.cs`):** 내 담당(`Firstform`, `Here_In`, `Pop_MemberNum`, `Payment`)과 `KioskSession` 및 `BaseLanguageForm`(`LanguageManager`)으로 연결되어 언어 전환 시 열려 있는 다른 팀원 폼까지 일괄 갱신됨.
- **Admin/TCP 서버 팀원 (`AdminServerClient.cs` ↔ 서버 192.168.0.62:9000):** `Action` 문자열 기반 JSON 프로토콜(`GET_MENU`, `GET_MEMBER`, `NEW_ORDER`, `PAYMENT_COMPLETE`)로 서버·DB·웨이팅 프로그램과 연동.

### 3) 세밀하게 왜 그런 스킬을 사용했는가

| 세부 항목 | 실제 코드 근거 (`02-sushimoble`) | 면접 방어 핵심 논리 |
| :--- | :--- | :--- |
| **3-1. 장애·예외 및 복구** | `AdminServerClient.cs:139-186` (`CancellationTokenSource.CancelAfter(10s)`, `10MB` 응답 상한, `TimeoutException`/`SocketException`/`JsonException` 분기), `Here_In.cs:89` (`OCCUPIED` 차단) | TCP 응답 무한 대기를 10초 타임아웃으로 막고, 빈 응답·10MB 초과·잘못된 JSON을 구분해 앱 크래시 없이 사용자에게 안내함. |
| **3-2. 동시성·스레드·UI 안전성** | `AdminServerClient.cs` (`async/await` `ConnectAsync`/`ReadAsync` + `CancellationToken`) | 네트워크 I/O를 비동기 `async/await`로 처리해 서버 지연 중에도 키오스크 UI가 얼지 않음. |
| **3-3. 성능·메모리·수치 근거** | `LanguageManager.cs:29-31` (`FormClosed`에서 `LanguageManager.LanguageChanged -= ApplyLanguageInternal`), `Here_In.cs:54` (`Controls.Find` + `Tag` 공통 핸들러) | 정적 이벤트가 닫힌 폼을 붙잡아 발생하는 메모리 누수를 `FormClosed` 해제로 차단함. 결제창 반복 진입 시 **0.78→0.90→0.92→0.95MB**(`GC.GetTotalMemory`)로 증가 폭이 작아지는 것을 확인했고, 수정 전후 비교는 아님. |
| **3-4. 하드웨어·타이밍·물리 오차** | `AdminServerClient.cs:152` (`Shutdown(SocketShutdown.Send)`), `Here_In.cs` (터치 버튼 `Tag` 매핑) | 요청마다 새 TCP 연결 후 송신 종료(`Shutdown(Send)`)를 명시해 서버가 EOF를 즉시 인식하고 응답을 돌려주도록 타이밍을 맞춤. |
| **3-5. 데이터 정합성·권한 경계** | `AdminServerClient.cs:96-102, 122-125` (`Quantity <= 0`, `DiscountQty > Quantity`, `usedPoint > originalAmount`, `memberId == 0 && usedPoint != 0` 사전 검증) | UI 조작/변조를 막기 위해 서버 전송 직전에 수량·할인·비회원 포인트 사용 금지 불변식을 한 번 더 검증함. |
| **3-6. 확장성 & 회고 ("다시 짠다면")** | `AdminServerClient.cs:143` (요청마다 `new TcpClient()`), `Here_In.cs:54` (`i <= 10` 고정 vs 주석 `1~34`) | 매 요청마다 TCP를 새로 열고 닫는 구조라 동시 키오스크가 늘면 소켓 오버헤드가 커지므로, 길이 헤더(Framing) 기반 영구 연결 풀과 테이블 수 동적 로딩으로 개선할 것임. |

---

## 05. AndTranslate — 해외 영상 자막 번역 앱 (개인)

### 1) 전체적 흐름 이해 (End-to-End)
- **파이프라인:** 웹뷰(`BrowserFragment`, `YoutubeJsBridgeImpl`, `HijackDispatcher`)가 영상 자막 스트림을 추출 → `PipelineEngine`이 문맥 버퍼와 함께 `GoogleTranslationAgent.fetchFullTranslation` 호출 → `Dispatchers.IO`에서 번역(`dt=t`) + 발음(`dt=rm`) 수신 → `GlobalSubtitleRelay` 싱글톤(`StateFlow`, `LinkedHashMap` 최대 10개 버퍼)을 통해 포그라운드 `OverlayViewManager`에 원문·번역·발음 3단 자막 표시 + `VocabularyDao` 단어 저장.

### 2) 연계된 주변 모듈 분석
- **브라우저/JS 브릿지 (`YoutubeJsBridgeImpl`, `TwitchHijackEngine`) ↔ 번역 파이프라인 (`PipelineEngine`, `GoogleTranslationAgent`) ↔ 오버레이 (`OverlayViewManager`, `SubtitleCaptureService`):** `GlobalSubtitleRelay`가 중간 데이터 브릿지 역할을 해, 영상 소스(YouTube/Twitch)가 바뀌어도 오버레이·2탭 스크립트(`ScriptFragment`)·단어장(`WordsFragment`)이 동일 3단 자막 데이터를 구독함.

### 3) 세밀하게 왜 그런 스킬을 사용했는가

| 세부 항목 | 실제 코드 근거 (`06-andtranslate`) | 면접 방어 핵심 논리 |
| :--- | :--- | :--- |
| **3-1. 장애·예외 및 복구** | `GoogleTranslationAgent.kt` (`ENDPOINT_POOL` 로테이션, `maxRetries = 3`, 지수 백오프, `useCaches = false`), `CustomExceptions.kt` | 무료 번역 엔드포인트 차단(429/블록)을 피하기 위해 다중 엔드포인트·클라이언트·User-Agent 로테이션과 최대 3회 재시도(지수 백오프)로 복원력을 확보함. |
| **3-2. 동시성·스레드·UI 안전성** | `GoogleTranslationAgent.kt:71, 83` (`withContext(Dispatchers.IO)`), `ConcurrentHashMap`, `GlobalSubtitleRelay.kt:52` (`MutableStateFlow`) | 초기 메인 스레드 네트워크/번역 호출로 인한 영상 멈춤을 `Dispatchers.IO` 코루틴 전환으로 분리하고, 다중 자막 요청 동시 접근을 `ConcurrentHashMap`·`StateFlow`로 안전하게 처리함. |
| **3-3. 성능·메모리·수치 근거** | `GoogleTranslationAgent.kt:30` (`translationMemoryCache`), `GlobalSubtitleRelay.kt:19` (`MAX_BUFFER_SIZE = 10` `LinkedHashMap`), Logcat/Profiler 진단 | 한 문장마다 API를 치던 구조를 여러 줄 묶음 요청 + 메모리 캐시 히트 우선으로 바꿔 API 호출 빈도와 기기 발열을 낮추고, 버퍼 크기를 10개로 상한해 메모리 누적을 막음. |
| **3-4. 하드웨어·타이밍·물리 오차** | `GlobalSubtitleRelay.kt:45-64` (`LoopConfig` A-B 구간 반복 `startMs`~`endMs`, `shadowPauseMs = 1500L`) | 음성 재생 시점과 자막 표시·섀도잉 일시정지 타이밍(최소 1,000ms 구간 보장)을 밀리초 단위로 동기화해 싱크 밀림을 방지함. |
| **3-5. 데이터 정합성·권한 경계** | `GlobalSubtitleRelay.kt:36` (`vocab` 공백 trim·Set 정규화), `Tab1MemoryManager` | 저장 단어를 `trim()` 및 `Set`으로 정규화해 중복 하이라이트와 빈 문자열 오탐을 차단하고, 오버레이 권한/메모리 브로커(`ResourceBroker`)로 리소스를 통제함. |
| **3-6. 확장성 & 회고 ("다시 짠다면")** | `GoogleTranslationAgent.kt:30` (무한 성장 가능한 `ConcurrentHashMap`), 비공식 웹 번역 엔드포인트 의존 | 장기 시청 시 `translationMemoryCache`가 무한정 커질 수 있으므로 Android `LruCache`(최대 엔트리 상한)로 교체하고, 오프라인 fallback으로 ML Kit 온디바이스 번역 경로를 기본 탑재할 것임. |

---

## 06. FleetFlow — 창고 다중 로봇 관제 시뮬레이터 (6인 팀)

### 1) 전체적 흐름 이해 (End-to-End)
- **지도·작업 모델 (`engine.hpp`):** `Grid`(41×27 격자, 선반 A1~E4, 하단 3개 시설 구역 및 단방향 `waitingBay` 대기열) 위에서 4대 로봇의 입고/출고 `Job`을 `Planner::find`(시공간 A*)로 계획하고 `Reservations`에 전체 경로를 `(x, y, t)`로 예약.
- **실시간 시뮬레이션 & 재계획 (`live.hpp`):** 매 틱(1틱=0.12초) `LiveSimulation`이 `FixedObstacle`(2×2 고정 장애물) 및 이동 지게차(`forkliftCells`)를 반영해 이동 가능 여부를 판단하고, 경로 차단 시 즉시 정지·재계획(`dirty = true`), 로봇별 실패는 대기 후 다음 틱에 재탐색. `retryAt = ticks + 8`은 전체 계획 실패용이며, 최종판을 20회 돌렸을 때 쓰인 적 없음.

### 2) 연계된 주변 팀원 코드 분석
- **Planner/Reservations (`engine.hpp`) ↔ LiveSimulation (`live.hpp`) · SFML 렌더러 (`main.cpp`):** `engine.hpp`는 SFML 의존성이 전혀 없는 순수 C++17 도메인 엔진으로 분리되어 있어, 콘솔/유닛 테스트(`live_tests.hpp`, `outbound_truck_tests.hpp`)와 팀원이 만든 SFML 시각화(`route_overlay.hpp`, `outbound_visuals.hpp`)가 동일 엔진을 공유함.
- **팀 공통 A* vs 내 담당(장애물 감지·우회·충돌 방지):** `Planner::find` 탐색 엔진과 `Reservations.free()`/`reserve()` 충돌 규칙 위에서, 동적 장애물(`block()`) 및 재탐색 루프가 맞물림.

### 3) 세밀하게 왜 그런 스킬을 사용했는가

| 세부 항목 | 실제 코드 근거 (`03-fleetflow`) | 면접 방어 핵심 논리 |
| :--- | :--- | :--- |
| **3-1. 장애·예외 및 복구** | `live.hpp:395, 704` (`dirty=false; retryAt=ticks+8;`), `engine.hpp:314` (`nodes.size() > 250000` 탐색 상한 예외), `engine.hpp:138` (`accessPoint` 범위 검증) | 통로가 완전히 막혔을 때 매 틱 A*를 돌리면 프레임이 멈추므로, 탐색 노드 상한(250,000)으로 무한 루프를 끊음. 우회로를 못 찾은 로봇은 대기하고 다음 틱에 재탐색함(8틱 보류는 전체 계획 실패용). |
| **3-2. 동시성·스레드·UI 안전성** | `engine.hpp:198-236` (`Reservations`: `vertex[t+1]`, `edge[t]` swap 차단, `zones[t]`/`zones[t+1]` 시설 배타 점유), `live.hpp:78` (`priorityKey`) | 멀티스레드 대신 단일 시뮬레이션 틱 루프에서 우선순위(`priorityKey`: 시설 점유자→복귀→대기열 순) 순으로 `Reservations`를 선점해 교착(Deadlock)과 정면 충돌을 결정론적으로 제거함. |
| **3-3. 성능·메모리·수치 근거** | `engine.hpp:249-291` (목표별 BFS 거리 하한 사전 계산 + `uint64_t` 비트 패킹 키 `(phase*(horizon+1)+time)*(W*H)+cell`, `reserve(8192)`) | 3차원 시공간 상태 `(phase, time, x, y)`를 `std::tuple` 대신 `uint64_t` 정수 키 하나로 패킹하고 `seen`/`nodes`를 `reserve(8192)`해 해시·재할당 비용을 줄임. |
| **3-4. 하드웨어·타이밍·물리 오차** | `live.hpp:31` (`1틱 = 0.12초`), `engine.hpp:206` (`block()` 시 `t+1`의 `from` 칸까지 점유), `engine.hpp:81` (`allowsMove` 단방향 대기 차선) | 장애물이 막 떠난 칸에 뒤 로봇이 같은 틱에 들이받지 않도록 `from` 칸까지 `t+1` 예약으로 안전 마진을 두고, 대기열 내 추월을 금지해 실물 차선 제약을 반영함. |
| **3-5. 데이터 정합성·권한 경계** | `engine.hpp:327-332` (`holding` 구역 외 시설 지름길 진입 차단, 미할당 시 타 로봇 `home` 침범 금지), `live.hpp:88` (단방향 BFS 거리 기반 순번 확정) | 경로 비용만 따지다 다른 로봇 충전소나 타 공정 구역을 지름길로 가로지르는 비정상 경로를 도메인 제약으로 원천 차단함. |
| **3-6. 확장성 & 회고 ("다시 짠다면")** | `engine.hpp:250` (재계획 시마다 전체 `distances` BFS 재계산), `live.hpp:66` (`retryAt = ticks + 8` 고정값) | 로봇 4대·41×27 격자에서는 충분하지만 로봇 수십 대로 늘면 매 재계획마다 정적 BFS를 다시 도는 부분이 병목이 되므로, 정적 거리맵 캐싱과 로봇별 개별 백오프(Exponential Backoff)로 개선할 것임. |

---

## 07. Life & Care — AI 의료 상담 앱 (4인 졸업작품)

### 1) 전체적 흐름 이해 (End-to-End)
- **증상 상담 → 병원 지도 → 리포트:** Flutter 3탭 MVVM(`main_scaffold_shell.dart`)에서 사용자가 증상을 입력하면 `FastAPI` + `Gemini` 백엔드가 진료과/응급도를 판별 → `MapViewModel`(`map_view_model.dart`)이 사용자 위치 기준 의료기관 목록을 거리·카테고리별로 필터링 → 모바일은 네이티브 지도, 웹은 `MapWebImpl`(`map_web_service_web.dart`)가 JS 브릿지로 렌더링 → 로컬 이력은 `Drift`(`native.dart` SQLite / `web.dart` IndexedDB)로 영구 저장 → Docker 2단계 멀티스테이지 빌드(`Dockerfile`)로 단일 컨테이너 배포.

### 2) 연계된 주변 팀원 코드 분석
- **Flutter 앱 (`front-module`) ↔ FastAPI/Gemini 백엔드 (`backend-module/main.py`):**
  - `Dockerfile` Stage 1(`flutter build web --web-renderer canvaskit`) 산출물을 Stage 2(`python:3.11-slim` + `uvicorn`)의 `/app/lifeand_care_app/build/web`로 복사해 동일 오리진(상대 경로)에서 서빙함으로써 CORS 및 절대 주소 연결 오류를 원천 차단함.
- **Dart (`MapViewModel`) ↔ Browser JS (`index.html` Naver/Leaflet):** `js.context['onMarkerClick']`, `onCameraIdleWeb` 콜백과 `updateHospitalsCache(jsonData)`로 데이터 주권은 Dart에 두고 렌더링만 JS에 위임함.

### 3) 세밀하게 왜 그런 스킬을 사용했는가

| 세부 항목 | 실제 코드 근거 (`08-lifeandcare`) | 면접 방어 핵심 논리 |
| :--- | :--- | :--- |
| **3-1. 장애·예외 및 복구** | `map_web_service_web.dart:61-71` (`_retryInitNaverMap(5)` 500ms 간격 재시도), Naver SDK 인증 실패 시 Leaflet 자동 폴백, HTTP `429`/`500` 구분 안내 | 네이버 지도 플러그인이 웹을 미지원하고 JS SDK가 비동기 로드 실패하면 앱 전체가 멈추므로, 5회 재시도 가드와 Leaflet 폴백으로 지도 가용성을 보장함. |
| **3-2. 동시성·스레드·UI 안전성** | `map_view_model.dart:216` (`final int taskId = ++_applyFilterTaskId;` 비동기 작업 경합 방지) | 사용자가 카테고리 칩을 빠르게 연타할 때 이전 필터링 작업이 최신 결과를 덮어쓰지 않도록 단조 증가 `taskId`로 구형 비동기 응답을 무효화함. |
| **3-3. 성능·메모리·수치 근거** | `map_web_service_web.dart:27` (`onMarkerClick`에 마커 ID만 전달, 원본 객체는 Dart 메모리 유지), `Dockerfile` 2단계 빌드 | JS 브릿지 직렬화 비용을 줄이기 위해 JS 마커에는 `id`만 쥐여주고 실제 병원 객체는 Dart 메모리에서 조회하며, Docker 멀티스테이지로 최종 이미지에 Flutter SDK를 제외해 용량을 줄임. |
| **3-4. 하드웨어·타이밍·물리 오차** | `map_web_service_web.dart:16-18` (Hot-Restart 시 `naver-map-sdk` 중복 주입 방지 + 즉시 재초기화), `map_view_model.dart:226` (카테고리별 쏠림 방지) | 약국이 밀집한 지역에서 `take(1000)`만 하면 응급실·소아과가 밀려나므로, 전체 조회 시 5대 카테고리별 균등 상한(`limitPerCategory`)을 둬 응급실 노출을 보장함. |
| **3-5. 데이터 정합성·권한 경계** | `DB/connection/native.dart` vs `web.dart` (모바일 SQLite / 웹 IndexedDB 추상화), 상대 경로 API 호출 | 플랫폼이 달라도 동일 `AppDatabase` 스키마를 쓰도록 Drift 커넥션을 분리하고, 배포 환경별 도메인이 바뀌어도 동작하도록 상대 경로로 API를 통합함. |
| **3-6. 확장성 & 회고 ("다시 짠다면")** | `map_view_model.dart:202` (클라이언트 메모리 내 `_allModels` 전체 거리 계산/정렬) | 전국 단위로 데이터가 수만 건 넘으면 클라이언트 정렬 및 JSON 일괄 전송이 무거워지므로, 서버(PostGIS) 측 반경 쿼리·타일 클러스터링으로 위임할 것임. |

---

## 08. Subway LSTM — 지하철 혼잡도 예측 (2인 팀)

### 1) 전체적 흐름 이해 (End-to-End)
- **시계열 파이프라인 (`09-subway-lstm.ipynb`):** 서울 지하철 월별 Wide 데이터(136행×24열)를 `melt()`로 Long 형태(3,264행×1열) 변환 & 정수 시간 정렬 → 시계열 순서를 보존한 채 앞 80% Train / 뒤 20% Test 분할 → `MinMaxScaler`를 **Train에만 `fit`** 후 Test `transform` → 24시간 슬라이딩 윈도우 생성 → `Input` → `LSTM(50)` → `Dropout(0.2)` → `Dense(1)` (`Adam(lr=0.001)`, `MSE`, `EarlyStopping`, `ModelCheckpoint`) → 역정규화 후 `R² 0.9789`, `MAE 8,940명`, `RMSE 12,637명` 검증 + `units` 32/50/100 비교.

### 2) 연계된 주변 팀원 코드 분석
- **전처리/모델링(내 담당: 시계열 분할·스케일링·LSTM·콜백·튜닝·시각화) ↔ 입력층/데이터 수집(팀원):**
  - 팀원이 구성한 입력 스펙 `(batch, 24, 1)`과 강남역 데이터셋을 받아, 시간 정렬 버그(문자열 정렬 시 `'4' > '23'`)와 정규화 데이터 누수를 잡아 모델 학습·검증 루프로 연결함.

### 3) 세밀하게 왜 그런 스킬을 사용했는가

| 세부 항목 | 실제 코드 근거 (`09-subway-lstm.ipynb`) | 면접 방어 핵심 논리 |
| :--- | :--- | :--- |
| **3-1. 장애·예외 및 복구** | Cell 23 (`EarlyStopping(patience=10)` + `ModelCheckpoint('best_lstm_model.keras')`), Cell 25 (`load_model`) | 학습 중 후반 epoch에서 검증 오차가 튀더라도 `EarlyStopping`으로 멈추고 `ModelCheckpoint`로 저장된 **최적 epoch 가중치**를 다시 로드해 평가함. |
| **3-2. 동시성·스레드·UI 안전성** | Cell 15 (`np.random.seed(42)`, `tf.random.set_seed(42)`), Cell 27 (units=50 기존 메트릭 재사용) | 모델 비교 실험 시 난수 시드를 고정해 재현성을 확보하고, 이미 학습한 `units=50` 결과를 재사용해 불필요한 중복 학습 시간을 줄임. |
| **3-3. 성능·메모리·수치 근거** | Cell 26-27 (`units=32/50/100` 정량 비교), Cell 31 (**R² 0.9789**, MAE 8,940명, RMSE 12,637명) | `units=32`(표현력 부족)와 `units=100`(연산/과적합 위험) 사이에서 `units=50` + `Dropout(0.2)`로 균형을 잡고, 데이터 누수 제거 후에도 R² 0.9789가 나온 이유를 출퇴근 주기성으로 검증함. |
| **3-4. 하드웨어·타이밍·물리 오차** | Cell 10 (`str.extract(r'^(\d+)시').astype(int)`), Cell 16 (`MinMaxScaler` 0~1 정규화) | 문자열 `'4'`와 `'23'` 정렬 시 시계열 순서가 깨지는 문제를 정수 파싱으로 막고, LSTM `sigmoid`/`tanh` 게이트 포화·기울기 폭발을 막기 위해 0~1 스케일링을 적용함. |
| **3-5. 데이터 정합성·권한 경계** | Cell 15-16 (랜덤 스플릿 금지 → 시간순 80:20 분할 후 Train-only `MinMaxScaler.fit`) | 시계열 데이터에서 랜덤 분할이나 전체 `fit()`을 하면 미래 Test의 최댓값/최솟값이 학습에 누수(Data Leakage)되므로, 분할 선행 후 Train 통계만으로 정규화함. |
| **3-6. 확장성 & 회고 ("다시 짠다면")** | Cell 0 (2호선 강남역 단일 역 대상), Cell 31 (시간대 단일 피처) | 단일 역·승차인원 1개 변수 기반이라 공휴일·날씨·코로나 같은 비정형 외부 변수가 약함. 전 노선 확장 시 역 임베딩 + 요일/공휴일/기상 피처를 추가한 다변량(Multivariate) LSTM/Transformer로 개선할 것임. |

---

## 09. 소다시스템 — GIS 기업 홈페이지 UI 개편 (5인 산학협력)

### 1) 전체적 흐름 이해 (End-to-End)
- **산학 납품 파이프라인:** 현황 자료 분석 → 메뉴 구조 및 화면설계서(`소다시스템_화면설계서_BUSINESS-1.pptx` 등 4개 메뉴) → 공통 디자인 토큰(`--soda-pink`, `--soda-blue`, `--soda-green`, `--max: 1180px`) 및 통합 프레임 정의 → `비지니스.html`·`sodasystem_hybrid_scroll_v2_distinct.html` 정적 HTML5/CSS3 시안 구현 및 반응형 검증.

### 2) 연계된 주변 팀원 코드 분석
- **공통 통합 프레임(`소다시스템_통합프레임_*`) ↔ 내 담당(구축사례) ↔ 타 팀원(`COMPANY/RECRUIT`, `TECH/NEWS`, `CONTACT`):**
  - 팀원마다 담당 메뉴(`company-2~4.html`, `recruit-1~3.html`, `tech.html`, `news.html`)를 나눠 작업해 로고·GNB·문의하기 버튼·모바일 메뉴가 어긋날 수 있었으므로, 통합 프레임 ZIP 및 CSS `:root` 변수 규약으로 스타일을 통일함.

### 3) 세밀하게 왜 그런 스킬을 사용했는가

| 세부 항목 | 실제 코드 근거 (`07-sodasystem`) | 면접 방어 핵심 논리 |
| :--- | :--- | :--- |
| **3-1. 장애·예외 및 복구** | 요구 변경(WordPress → Figma·HTML5 전환), `mobile-toggle` 반응형 폴백 | 고객사 실무자와 상급 책임자 간 방향 충돌로 WordPress 구축이 중단되자, 화면설계서 기준으로 즉시 순수 HTML5 시안으로 전환해 납기 지연 리스크를 방어함. |
| **3-2. 동시성·스레드·UI 안전성** | `backdrop-filter: blur(18px)`, `z-index: 1000`(Header) / `900`(Quick nav), `overflow-x: hidden` | 고정 헤더(`78px`)와 우측 퀵 네비게이션이 스크롤 중 본문 요소에 가리거나 가로 스크롤이 터지지 않도록 레이어(`z-index`)와 `scroll-padding-top: 88px`를 맞춤. |
| **3-3. 성능·메모리·수치 근거** | CSS 변수(`:root`) + 순수 HTML/CSS (외부 프레임워크/빌드 의존성 제거) | WordPress 플러그인 오버헤드 없이 단일 HTML/CSS로 경량화해 브라우저 초기 렌더링과 시안 검토 속도를 높임. |
| **3-4. 하드웨어·타이밍·물리 오차** | `word-break: keep-all`, `@media` 모바일 반응형, `scroll-behavior: smooth` | 데스크톱(`1340px` nav)과 스마트폰(`프리징사용법.pdf` / `핸드폰확인_수정본`) 화면 비율 차이로 한글 줄바꿈·버튼 잘림이 나지 않게 `keep-all`과 반응형 브레이크포인트를 맞춤. |
| **3-5. 데이터 정합성·권한 경계** | `소다시스템_통합프레임_로고_메뉴폰트_엄격통일본` | 팀원별 HTML 파일 간 로고 크기·메뉴 폰트·문의하기 CTA가 달라지는 문제를 통합 프레임 기준 파일로 통제해 일관성을 유지함. |
| **3-6. 확장성 & 회고 ("다시 짠다면")** | 정적 HTML 파일마다 헤더/푸터 마크업 중복 (`company-*.html`, `비지니스.html` 등) | 순수 정적 파일로 급히 납품하다 보니 공통 헤더 수정 시 모든 HTML을 열어야 했음. 다시 한다면 컴포넌트 템플릿(Astro/Next 또는 Jinja/SSI)과 실제 운영 CMS 연동까지 마무리할 것임. |
