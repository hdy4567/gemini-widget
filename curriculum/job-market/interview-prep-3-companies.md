# 12월 말 3개사 면접 · 코딩테스트 집중 대비표

> **연관 문서:** [포트폴리오 9개 철벽 방어 매트릭스](./portfolio-defense-matrix.md) | [포트폴리오 면접 대본](./portfolio-interview-script.md)

---

## 일정 한눈에 보기

| 일시 | 회사 / 면접 | 위치 · 도메인 | 핵심 요구 스택 | 주력 어필 프로젝트 |
| :--- | :--- | :--- | :--- | :--- |
| **12/28 (월) 14:00** | **브이아이** (1차 면접) | 충남 아산 · 머신비전 SW | `C#`, `WPF`, 머신러닝/비전 연동, 카메라·조명·PLC | **05. MoBot**, **04. 모블컬리**, **01. Moble_Proj01** |
| **12/29 (화) 14:00** | **하나소프트** (코테+면접) | FA/CIM · 검사기 응용 SW · WMS/ECS | `C#`, PC 제어, CIM/검사기 GUI, 통신, 물류 제어 | **05. MoBot**, **03. FleetFlow**, **02. 스시모블** |
| **12/30 (수) 14:00** | **(주)케이티아이시스템** (1차) | 반도체 후공정 장비 제어 SW | `C#`, `C++`, 모션(WMX/아진), 비전, SECS/GEM | **04. 모블컬리**, **05. MoBot**, **01. Moble_Proj01** |

---

## 1. [12/28 월] 브이아이 — 머신비전 SW 개발

### 회사 · 직무 핵심
- 반도체·디스플레이 등 제조 공정에 들어가는 **C# WPF 기반 머신비전 검사 SW** 및 카메라/조명/PLC 연동·AI 결함 검출 통합.

### 반드시 나올 질문 & 내 코드 근거 답변 포인트
1. **Q. 카메라가 여러 대 연결된 환경에서 1대 장애나 프레임 지연이 나면 UI가 멈추지 않나요?**
   - **근거 (`MoBot` `DashboardViewModel.cs`):** `Task.WhenAll` 안에서 카메라별 `FetchCameraAsync`가 개별 예외를 잡아 해당 칸(`Cam1Status`/`Cam3Status`/`Cam4Status`)만 오류를 표시하고 나머지 영상은 살려둡니다. 또한 `frameStamps`를 비교해 바뀐 프레임만 `ImageSource`를 교체해 WPF 렌더링 부하를 줄였습니다.
2. **Q. 비전 판정 결과를 실제 물리 장치(구분기·모터)에 연결해 본 경험이 있나요?**
   - **근거 (`모블컬리` `color_inspection.py` + `MobleKurly_Arduino.ino`):** OpenCV 색 검출 결과에 따라 라즈베리파이에서 시리얼 숫자 명령을 내리고 아두이노 서보 5개·부저 1개를 비차단(`millis()`)으로 구동했습니다. 실물 가이드(폼보드)·각도(150°)·배선 접점 문제까지 현장에서 해결했습니다.
3. **Q. AI/딥러닝 모델을 연동하거나 성능을 검증해 본 경험은?**
   - **근거 (`Subway LSTM` + `MoBot` YOLO):** `Subway LSTM`에서 데이터 누수(`Train-only Scaler`)를 막고 `EarlyStopping`으로 R² 0.9789를 검증했으며, `MoBot`에서 CAM 03 YOLO 검사 영상과 WPF 판정 화면을 연동했습니다.

---

## 2. [12/29 화] 하나소프트 — 코딩테스트 + 면접 (CIM/검사기/WMS·ECS)

### 회사 · 직무 핵심
- 반도체·디스플레이·배터리 라인 **CIM/검사기 응용 SW(C#)** 및 **물류 자동화(WMS/ECS)** 개발.
- 코딩테스트는 대기업 고난도 DP/그래프보다 **C# 기본 문법, 문자열/배열/자료구조(`Dictionary`, `HashSet`, `Queue`), 구현력, 시뮬레이션/탐색 기초** 출제 가능성 높음.

### 코딩테스트 직전 체크리스트 (C# 기준)
- `Dictionary<TKey, TValue>`, `HashSet<T>`, `Queue<T>`, `Stack<T>` 시간복잡도(`O(1)`)와 `TryGetValue`
- `StringBuilder`, `string.Split`, `int.TryParse` 파싱 패턴
- 간단한 BFS/DFS(격자 탐색) 및 상태 시뮬레이션 (`FleetFlow`·`Moble_Proj01` 경험 복기)

### 면접 핵심 답변 포인트
1. **Q. 물류 자동화(WMS/ECS)나 다중 설비 제어를 설계해 본 경험이 있나요?**
   - **근거 (`FleetFlow` `engine.hpp` + `MoBot`):** 41×27 격자에서 로봇 4대의 정점/간선/구역 충돌을 `Reservations`로 예약 차단하고, 장애물 시 즉시 우회 + 실패 시 `8틱 보류`로 CPU 부하를 줄였습니다. `MoBot`에서는 `request_id` 멱등 복구와 `IsConveyorTrial` 단계별 공정 추적을 구현했습니다.
2. **Q. C# 클라이언트-서버 통신 중 응답이 느리거나 끊겼을 때 어떻게 처리했나요?**
   - **근거 (`스시모블` `AdminServerClient.cs`):** `CancellationTokenSource(10s)` 타임아웃, `SocketShutdown.Send` EOF 명시, `10MB` 응답 상한, `TimeoutException`/`SocketException`/`JsonException` 분기 처리.

---

## 3. [12/30 수] (주)케이티아이시스템 — 반도체 후공정 장비 제어 SW

### 회사 · 직무 핵심
- 반도체 후공정 장비의 **C#/C++ PC 제어 SW, 모션 제어(WMX/아진엑스텍), 비전 연동, SECS/GEM(HSMS), 현장 셋업·디버깅**.

### 반드시 나올 질문 & 내 코드 근거 답변 포인트
1. **Q. C++과 C#을 둘 다 써보셨는데, 장비 제어 프로젝트에서 각각 어떻게 활용했나요?**
   - **근거 (`모블컬리` `Database.cpp` + `MoBot` `DashboardViewModel.cs`):** `모블컬리`에서는 C++ MFC로 로그인·입고 GUI와 ODBC `FOR UPDATE` 트랜잭션을 구현했고, `MoBot`과 `Moble_Proj01`에서는 C# WPF/WinForms로 실시간 상태 머신·카메라 관제·100ms 보간(`DeadReckoning`)을 구현했습니다.
2. **Q. 장비 제어에서 비상정지(E-STOP)나 트랜잭션 중복 같은 안전/정합성 처리는 어떻게 했나요?**
   - **근거 (`모블컬리` `MobleKurly_Arduino.ino` & `Database.cpp`):** D24 E-STOP 버튼 해제 시 디바운스 후에도 자동 재가동하지 않고 명시적 `R,<rev>` 명령을 요구하도록 설계했고, DB 입고는 `SQL_AUTOCOMMIT_OFF` + `FOR UPDATE` 행 잠금 + `COMMIT`/`ROLLBACK`으로 중복 증가를 막았습니다.
3. **Q. SECS/GEM이나 WMX/아진 보드는 아직 실무에서 안 써봤을 텐데 어떻게 따라갈 건가요?**
   - **근거 (포트폴리오 공통 제어 구조):** 아직 실무 보드/SECS-GEM 경험은 없지만, C# WPF/WinForms 이벤트·비동기 루프(`Invoke`, `Task.WhenAll`), `request_id` 기반 멱등 통신, 아두이노 시리얼/E-STOP 인터록·비차단 타이밍 제어를 직접 구현해 보았기 때문에, 제조사 SDK/API와 메시지 규약만 익히면 제어 루프에 바로 적용할 수 있습니다.
