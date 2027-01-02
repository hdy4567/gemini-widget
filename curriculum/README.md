# PC 기반 제어 Software 커리큘럼

직무 키워드 : C# (.NET / WPF / WinForms) 또는 C++ / MFC 옆에 SECS/GEM, Modbus, RS-232/485, TCP/IP, EtherCAT, 모션보드, PLC 연동, 카메라 SDK / OpenCV, 

- 비동기/멀티스레드스레드/태스크 설계 감각: C#에서 통신 수신 스레드, 비전 처리 스레드, 제어 시퀀스 스레드, UI 스레드를 나눌 때 큐(Queue), 뮤텍스/락(Lock), 세마포어, 우선순위 역전, 데드락,인터록(Interlock),하위 컨트롤러로 마이크로 단위 제어 하에 펄스 생성(주파수,듀티,엣지 상하강) 및 펄스 고속 샘플링(네트워킹)  결정론적 클럭 동기화로 다축 동기, 상태머신(State Machine), 알람 처리,DB/MES 연동 및 제어 장비 레시피 (Recipe), git action(머지 큐), docker,


3단 구조: **1단 기반**(Ch 1~7: 하드웨어·커널) → **2단 계층**(①~⑨: 응용·인프라) → **3단 응용 트랙**(Ch 8 머신 비전 → Ch 9 로봇 제어, Ch 10 장비 SW 실무).
앞 단을 전부 끝낼 필요는 없다. 각 소단위의 '다시 쓰는 앞 챕터'만 끝나 있으면 들어간다.


- 언어: **C# (.NET 8)**, Ch 7만 **C (STM32)**, Ch 9-⑦(ROS 2·강화학습)만 **C++/Python**. Spring Boot·AWS 등 클라우드는 다루지 않는다(과투자). DevOps는 Docker(⑦-1)·GitHub Actions(⑧-1)까지만.
- 실습 방법: 각 소단위 폴더의 `TASK.md`를 읽고 `/train-grill-me-v2`를 부른다. 예: `curriculum/ch1-memory/1-1-stack-value-copy 를 D 모드로 훈련`
- 포트폴리오 기반 챕터별 실습 견적서: [PORTFOLIO_PRACTICE_PLAN.md](PORTFOLIO_PRACTICE_PLAN.md) (`05-mobot` 메인 + `04`/`01`/`02` 보조)
- 코드는 각 폴더의 `practice/`에 직접 작성한다. 훈련 기록은 train-grill-me-v2 규칙대로 `.solo-build/`(git 제외)에 남는다.
- 소단위 하나 = 졸업 단위 하나. F 모드 졸업 질문을 스스로 설명하면 체크한다.

## 직무별 학습 경로 (면접 준비는 A·B로)

전부 하지 말고 지원 직무의 경로만 순서대로 끝낸다. 각 소단위는 **바닥부터 구현 → 실무 개념 → 실무 인터페이스** 순서로 진행한다.

| 경로 | 순서 | 끝나면 보여줄 것 |
|---|---|---|
| **A. WPF·HMI** | [상부 ⑨ 앱 구조](layers/L9-app-architecture-hmi/TASK.md) → [2-3 상태머신](ch2-cpu/2-3-clock-period-fsm/TASK.md) → [5-3 비동기 취소](ch5-bus-comm/5-3-async-cancel-bufferpool/TASK.md) → [⑤-1 실시간 차트](layers/L5-ai-graphics-hmi/5-1-realtime-chart/TASK.md) → [10-1 레시피·알람](ch10-equipment-sw/10-1-recipe-alarm-auth/TASK.md) | 가짜 장비를 붙인 운영 화면 (통신 끊김·알람·복구 시연) |
| **B. 장비 제어 (비전 + 모션)** | 비전: [8-3 이미지 처리](ch8-machine-vision/8-3-image-processing-basics/TASK.md) → [8-1 카메라](ch8-machine-vision/8-1-camera-interface-trigger/TASK.md) → [8-4 트리거](ch8-machine-vision/8-4-hardware-trigger-sync/TASK.md) → [8-5 AI 추론](ch8-machine-vision/8-5-ai-inference-integration/TASK.md)<br>모션: [9-2 궤적](ch9-robot-control/9-2-trajectory-generation/TASK.md) → [9-3 서보](ch9-robot-control/9-3-servo-control/TASK.md) → [9-6 안전](ch9-robot-control/9-6-safety/TASK.md)<br>통합: [2-3 시퀀스](ch2-cpu/2-3-clock-period-fsm/TASK.md) → [④-1 PLC·Modbus](layers/L4-fieldbus-workflow/4-1-modbus-rtu-tcp/TASK.md) → [9-5 비전 + 로봇](ch9-robot-control/9-5-vision-robot/TASK.md) | 촬영 → 판정 → 축 이동까지 이어지는 시뮬레이터 |
| **C. STM32 시리얼 (기초 체력)** | C 기초 → 링 버퍼 → 메시지 자르기 → … → 동작 순서·알람 → C# 운영 화면. 전체 표와 완료 기준: [stm32-serial-path](stm32-serial-path/README.md) | STM32로 만든 작은 장비와 C# 화면 (통신 끊김·알람·복구) |

A와 B는 앞에서 [3-2 동기화](ch3-os/3-2-sync-ipc/TASK.md)를 먼저 끝낸다.

### 면접 꼬리 질문 점검표

이론을 말한 뒤 "그래서 직접 해봤나요?"까지 답할 수 있어야 통과다. 답이 막히는 줄의 소단위로 돌아간다.

| 경로 | 꼬리 질문 | 소단위 |
|---|---|---|
| 공통 | UI, 통신, 시퀀스 스레드를 어떻게 나누고 데이터는 무엇으로 넘기나? | 3-2 |
| 공통 | 명령을 보냈는데 응답이 없다. 다시 보내도 되나? | 5-3, 상부 ⑨ |
| 공통 | 현장에서만 하루에 한 번 멈춘다. 어떻게 찾나? | 10-1 |
| WPF | 의존 속성과 일반 속성은 무엇이 다른가? | 상부 ⑨ |
| WPF | `async void`는 왜 위험한가? `.Result`는 왜 멈추나? | 상부 ⑨ |
| WPF | 카메라 한 대가 오류 대신 **느리게** 응답하면 다른 화면은? | 상부 ⑨ |
| WPF | 장비 없이 화면과 시퀀스를 어떻게 시험하나? | 상부 ⑨ |
| 장비 | 실린더 전진 신호를 냈는데 센서가 안 들어오면? | 2-3 |
| 장비 | 정지 후 재시작하면 어느 단계부터 이어 가나? | 2-3 |
| 장비 | NPN 센서와 PNP 센서는 무엇이 다른가? | ④-1 |
| 비전 | 조명과 렌즈는 무슨 기준으로 골랐나? | 8-1 |
| 비전 | 측정값을 믿을 수 있다는 근거는? | 8-3 |
| 비전 | 분류·검출·분할 중 왜 그것을 골랐나? | 8-5 |
| 모션 | 서보와 스텝 모터는 언제 각각 쓰나? | 9-3 |
| 모션 | 축이 떨리거나 위치가 조금씩 밀리면 어디부터 보나? | 9-3 |

## 표 1. 하부 하드웨어·커널 제어 소단위

| 챕터 | 소단위 | 폴더 | 졸업 |
|---|---|---|---|
| Ch 1. 메모리 (RAM) | ① 스택 프레임 & 값 복사 | [`ch1-memory/1-1-stack-value-copy`](ch1-memory/1-1-stack-value-copy/TASK.md) | ☐ |
| Ch 1. 메모리 (RAM) | ② GC 힙 & 세대별 수거 | [`ch1-memory/1-2-gc-heap-generations`](ch1-memory/1-2-gc-heap-generations/TASK.md) | ☐ |
| Ch 1. 메모리 (RAM) | ③ 비관리 주소 & 캐시 라인 정렬 | [`ch1-memory/1-3-unmanaged-cacheline`](ch1-memory/1-3-unmanaged-cacheline/TASK.md) | ☐ |
| Ch 1. 메모리 (RAM) | ④ [추가] 가상 메모리 & 소유권 vs GC 힙 vs 제로카피 뷰 | [`ch1-memory/1-4-virtual-memory-ownership`](ch1-memory/1-4-virtual-memory-ownership/TASK.md) | ☐ |
| Ch 2. CPU (코어) | ① 비트/레지스터 & SIMD 병렬 연산 | [`ch2-cpu/2-1-bits-simd`](ch2-cpu/2-1-bits-simd/TASK.md) | ☐ |
| Ch 2. CPU (코어) | ② 멀티코어 스케줄링(코어 격리) & 원자적 경합 | [`ch2-cpu/2-2-scheduling-atomics`](ch2-cpu/2-2-scheduling-atomics/TASK.md) | ☐ |
| Ch 2. CPU (코어) | ③ 하드웨어 클럭, 정밀 주기 & 상태머신(FSM) | [`ch2-cpu/2-3-clock-period-fsm`](ch2-cpu/2-3-clock-period-fsm/TASK.md) | ☐ |
| Ch 3. OS (커널 경계) | ① 프로세스 & OS 핸들 수명 관리 | [`ch3-os/3-1-process-handles`](ch3-os/3-1-process-handles/TASK.md) | ☐ |
| Ch 3. OS (커널 경계) | ② 커널 동기화 객체 & IPC | [`ch3-os/3-2-sync-ipc`](ch3-os/3-2-sync-ipc/TASK.md) | ☐ |
| Ch 3. OS (커널 경계) | ③ 네이티브 시스템 콜 & COM 경계 | [`ch3-os/3-3-syscall-com`](ch3-os/3-3-syscall-com/TASK.md) | ☐ |
| Ch 3. OS (커널 경계) | ④ 제조사 DLL 연동 (C++/CLI 래퍼, 콜백 마샬링) | [`ch3-os/3-4-vendor-dll-cppcli`](ch3-os/3-4-vendor-dll-cppcli/TASK.md) | ☐ |
| Ch 4. 디스크 (스토리지) | ① OS 페이지 캐시 우회 & 블록 I/O | [`ch4-disk/4-1-pagecache-blockio`](ch4-disk/4-1-pagecache-blockio/TASK.md) | ☐ |
| Ch 4. 디스크 (스토리지) | ② 바이트 직렬화 & 엔디언 | [`ch4-disk/4-2-serialization-endian`](ch4-disk/4-2-serialization-endian/TASK.md) | ☐ |
| Ch 4. 디스크 (스토리지) | ③ 구조체 메모리 레이아웃 매핑 | [`ch4-disk/4-3-struct-layout`](ch4-disk/4-3-struct-layout/TASK.md) | ☐ |
| Ch 5. 버스 & 통신 | ① UART 비동기 직렬 프레임 (RS-485) | [`ch5-bus-comm/5-1-uart-rs485`](ch5-bus-comm/5-1-uart-rs485/TASK.md) | ☐ |
| Ch 5. 버스 & 통신 | ② 생 소켓(NIC) & TCP 스트림 프레이밍 | [`ch5-bus-comm/5-2-socket-tcp-framing`](ch5-bus-comm/5-2-socket-tcp-framing/TASK.md) | ☐ |
| Ch 5. 버스 & 통신 | ③ 비동기 I/O 취소 & 버퍼 풀링 | [`ch5-bus-comm/5-3-async-cancel-bufferpool`](ch5-bus-comm/5-3-async-cancel-bufferpool/TASK.md) | ☐ |
| Ch 5. 버스 & 통신 | ④ [추가] 비동기 I/O 멀티플렉싱 & async 상태머신 | [`ch5-bus-comm/5-4-io-multiplexing-async`](ch5-bus-comm/5-4-io-multiplexing-async/TASK.md) | ☐ |
| Ch 6. GPU (병렬 가속기) [외부] | ① Host↔Device(VRAM) 메모리 복사 & 피닝 | [`ch6-gpu/6-1-host-device-copy`](ch6-gpu/6-1-host-device-copy/TASK.md) | ☐ |
| Ch 6. GPU (병렬 가속기) [외부] | ② 커맨드 큐 & 컴퓨트 셰이더 디스패치 | [`ch6-gpu/6-2-command-queue-compute`](ch6-gpu/6-2-command-queue-compute/TASK.md) | ☐ |
| Ch 6. GPU (병렬 가속기) [외부] | ③ CPU-GPU 비동기 펜스 동기화 | [`ch6-gpu/6-3-cpu-gpu-fence`](ch6-gpu/6-3-cpu-gpu-fence/TASK.md) | ☐ |
| Ch 6. GPU (병렬 가속기) [외부] | ④ [추가] 이벤트 루프 → 레이아웃 → 렌더 트리 → GPU 컴포지터 | [`ch6-gpu/6-4-event-loop-render-pipeline`](ch6-gpu/6-4-event-loop-render-pipeline/TASK.md) | ☐ |
| Ch 7. 외부 MCU (STM32) [외부] | ① 물리 메모리 & MMIO 레지스터 직접 제어 | [`ch7-mcu-stm32/7-1-mmio-registers`](ch7-mcu-stm32/7-1-mmio-registers/TASK.md) | ☐ |
| Ch 7. 외부 MCU (STM32) [외부] | ② NVIC 선점, 하드웨어 타이머 & 제어 시퀀스 | [`ch7-mcu-stm32/7-2-nvic-timer-sequence`](ch7-mcu-stm32/7-2-nvic-timer-sequence/TASK.md) | ☐ |
| Ch 7. 외부 MCU (STM32) [외부] | ③ DMA 컨트롤러 & 캐시 일관성 | [`ch7-mcu-stm32/7-3-dma-cache-coherency`](ch7-mcu-stm32/7-3-dma-cache-coherency/TASK.md) | ☐ |
| Ch 7. 외부 MCU (STM32) [외부] | ④ 산업용 버스 페리퍼럴 (UART/CAN/SPI/I2C) | [`ch7-mcu-stm32/7-4-industrial-bus-peripherals`](ch7-mcu-stm32/7-4-industrial-bus-peripherals/TASK.md) | ☐ |
| Ch 7. 외부 MCU (STM32) [외부] | ⑤ RTOS 커널 프리미티브 (FreeRTOS) | [`ch7-mcu-stm32/7-5-rtos-freertos`](ch7-mcu-stm32/7-5-rtos-freertos/TASK.md) | ☐ |

## 표 2. 상부 응용·인프라 계층

| 계층 | 기반 챕터 | 대표 완제품 | 폴더 | 졸업 |
|---|---|---|---|---|
| ① 데이터·저장 엔진 | Ch 1, 4 | 로컬 DB(SQLite), RDBMS(PostgreSQL, MSSQL), 인메모리 캐시(Redis), 시계열·컬럼형 DB(Timescale, ClickHouse), 검색·벡터 DB(Elasticsearch, Qdrant) | [`layers/L1-data-storage`](layers/L1-data-storage/TASK.md) | ☐ |
| ② 서버·API 프레임워크 | Ch 2, 5 | 웹·API 서버(ASP.NET Core, FastAPI, Nginx), RPC·게이트웨이(gRPC, Envoy, 리버스 프록시, 로드밸런서) | [`layers/L2-server-api`](layers/L2-server-api/TASK.md) | ☐ |
| ③ 메시징·이벤트 브로커 | Ch 1, 4, 5 | IoT/설비 브로커(Mosquitto MQTT, Sparkplug B), 분산 스트리밍·큐(Kafka, RabbitMQ) | [`layers/L3-messaging-broker`](layers/L3-messaging-broker/TASK.md) | ☐ |
| ④ 산업용 필드버스·워크플로우 | Ch 2, 5, 7 | 설비 프로토콜 스택(OPC UA, EtherCAT, PROFINET, CC-Link), SoftPLC 런타임, 분산 워크플로우 엔진(Temporal, Airflow) | [`layers/L4-fieldbus-workflow`](layers/L4-fieldbus-workflow/TASK.md) | ☐ |
| └ ④-1 Modbus RTU/TCP (PLC 통신) — ④ 실습은 여기서 시작 | Ch5-1, Ch5-2, Ch7-4 | (소단위) | [`layers/L4-fieldbus-workflow/4-1-modbus-rtu-tcp`](layers/L4-fieldbus-workflow/4-1-modbus-rtu-tcp/TASK.md) | ☐ |
| ⑤ AI 추론·그래픽·HMI 엔진 | Ch 2, 6 | AI 런타임(ONNX Runtime, TensorRT, CUDA, DirectML), 2D/UI 렌더러(Skia, Direct2D, WPF/Avalonia 렌더링 엔진) | [`layers/L5-ai-graphics-hmi`](layers/L5-ai-graphics-hmi/TASK.md) | ☐ |
| └ ⑤-1 실시간 차트 | Ch1-2, Ch6-4 | (소단위) | [`layers/L5-ai-graphics-hmi/5-1-realtime-chart`](layers/L5-ai-graphics-hmi/5-1-realtime-chart/TASK.md) | ☐ |
| ⑥ 보안·직렬화 미들웨어 | Ch 1, 2, 5 | 암호화 터널(TLS/SSL), 인증·인가(OAuth 2.0, JWT), 바이너리·텍스트 직렬화기(Protobuf, FlatBuffers, System.Text.Json) | [`layers/L6-security-serialization`](layers/L6-security-serialization/TASK.md) | ☐ |
| └ ⑥-1 엑셀 리포트 출력 | Ch4-2, 상부 ① | (소단위) | [`layers/L6-security-serialization/6-1-excel-report`](layers/L6-security-serialization/6-1-excel-report/TASK.md) | ☐ |
| ⑦ OS 가상화·컨테이너 인프라 | Ch 3 | 컨테이너·오케스트레이션(Docker, Kubernetes, etcd), 커널 격리(Linux namespaces/cgroups, Windows Job Objects, eBPF), 하이퍼바이저(Hyper-V, KVM) | [`layers/L7-virtualization-container`](layers/L7-virtualization-container/TASK.md) | ☐ |
| └ ⑦-1 Docker (장비 옆 서버 띄우기) | 상부 ①·②·③, Ch3-1 | (소단위) | [`layers/L7-virtualization-container/7-1-docker-compose`](layers/L7-virtualization-container/7-1-docker-compose/TASK.md) | ☐ |
| ⑧ 런타임·컴파일러·관측성 | 언어↔하드웨어 번역·계측기 | .NET CLR, RyuJIT, NativeAOT, Wasm / OpenTelemetry, Prometheus, Wireshark, PerfView | [`layers/L8-runtime-observability`](layers/L8-runtime-observability/TASK.md) | ☐ |
| └ ⑧-1 GitHub Actions (빌드·테스트·릴리스 자동화) | 상부 ⑧, 상부 ⑨ | (소단위) | [`layers/L8-runtime-observability/8-1-github-actions-ci`](layers/L8-runtime-observability/8-1-github-actions-ci/TASK.md) | ☐ |
| ⑨ 앱 아키텍처·HMI 프레임워크 | Ch 3, 6 | WPF MVVM(CommunityToolkit.Mvvm), DI·Generic Host(Microsoft.Extensions.*), 로그(Serilog, NLog), 설정(appsettings.json·Options) | [`layers/L9-app-architecture-hmi`](layers/L9-app-architecture-hmi/TASK.md) | ☐ |

## 표 3. 응용 트랙 (Ch 8 → Ch 9, Ch 10)

| 챕터 | 소단위 | 다시 쓰는 앞 챕터 | 폴더 | 졸업 |
|---|---|---|---|---|
| Ch 8. 머신 비전 [외부] | ① 카메라 인터페이스 & 트리거 | Ch5 (통신) | [`ch8-machine-vision/8-1-camera-interface-trigger`](ch8-machine-vision/8-1-camera-interface-trigger/TASK.md) | ☐ |
| Ch 8. 머신 비전 [외부] | ② 프레임 버퍼 & 제로카피 | Ch1-4, Ch5-3 | [`ch8-machine-vision/8-2-frame-buffer-zero-copy`](ch8-machine-vision/8-2-frame-buffer-zero-copy/TASK.md) | ☐ |
| Ch 8. 머신 비전 [외부] | ③ 이미지 처리 기초 | Ch2-1 (SIMD) | [`ch8-machine-vision/8-3-image-processing-basics`](ch8-machine-vision/8-3-image-processing-basics/TASK.md) | ☐ |
| Ch 8. 머신 비전 [외부] | ④ 하드웨어 트리거 동기화 | Ch2-3, Ch7-2 | [`ch8-machine-vision/8-4-hardware-trigger-sync`](ch8-machine-vision/8-4-hardware-trigger-sync/TASK.md) | ☐ |
| Ch 8. 머신 비전 [외부] | ⑤ AI 추론 연결 | 상부 ⑤ | [`ch8-machine-vision/8-5-ai-inference-integration`](ch8-machine-vision/8-5-ai-inference-integration/TASK.md) | ☐ |
| Ch 9. 로봇 제어 | ① 좌표계 & 기구학 | Ch2-1 (SIMD 행렬 연산) | [`ch9-robot-control/9-1-coordinates-kinematics`](ch9-robot-control/9-1-coordinates-kinematics/TASK.md) | ☐ |
| Ch 9. 로봇 제어 | ② 궤적 생성 | Ch2-3 | [`ch9-robot-control/9-2-trajectory-generation`](ch9-robot-control/9-2-trajectory-generation/TASK.md) | ☐ |
| Ch 9. 로봇 제어 | ③ 서보 제어 | Ch7-2, 상부 ④ | [`ch9-robot-control/9-3-servo-control`](ch9-robot-control/9-3-servo-control/TASK.md) | ☐ |
| Ch 9. 로봇 제어 | ④ 로봇 팔 연동 | Ch5-2 | [`ch9-robot-control/9-4-robot-arm-integration`](ch9-robot-control/9-4-robot-arm-integration/TASK.md) | ☐ |
| Ch 9. 로봇 제어 | ⑤ 비전 + 로봇 | Ch8 | [`ch9-robot-control/9-5-vision-robot`](ch9-robot-control/9-5-vision-robot/TASK.md) | ☐ |
| Ch 9. 로봇 제어 | ⑥ 안전 | Ch2-3, Ch3-2 | [`ch9-robot-control/9-6-safety`](ch9-robot-control/9-6-safety/TASK.md) | ☐ |
| Ch 9. 로봇 제어 | ⑦ (선택) 이동 로봇·AMR·휴머노이드 & 강화학습 | 상부 ⑤ | [`ch9-robot-control/9-7-ros2-mobile-rl`](ch9-robot-control/9-7-ros2-mobile-rl/TASK.md) | ☐ |
| Ch 10. 장비 SW 실무 | ① 레시피·알람·이력·사용자 권한 | 상부 ①·⑨, Ch4-2 | [`ch10-equipment-sw/10-1-recipe-alarm-auth`](ch10-equipment-sw/10-1-recipe-alarm-auth/TASK.md) | ☐ |

## 미확인 사항
- 원본 이미지 2장과의 대조는 아직 직접 하지 않았다.
- '4대 원리' 중 표에 편입된 것은 3곳(1-4, 5-4, 6-4)뿐이다. 1-4가 원래 2개였다면 1-4·1-5로 나눈다.
