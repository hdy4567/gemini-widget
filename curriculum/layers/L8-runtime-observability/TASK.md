# ⑧ 런타임·컴파일러·관측성

> 기반: 언어↔하드웨어 번역·계측기 · 실습 언어: C# · 훈련: `/train-grill-me-v2`

## 대표적인 완제품 / 엔진 / 런타임
.NET CLR, RyuJIT, NativeAOT, Wasm / OpenTelemetry, Prometheus, Wireshark, PerfView

## 실습 과제
앞 챕터 실습 하나를 NativeAOT로 빌드해 시작 시간·크기를 비교하고, Wireshark로 5-2 패킷을, PerfView로 1-2 GC를 관찰한다.

## 하부 원리 연결
이 계층의 완제품이 위 기반 챕터의 어떤 소단위 원리를 쓰는지 표로 정리한다 (완제품 | 쓰는 원리 | 소단위 폴더).

## 졸업 질문 (F 모드)
- 현장 PC에서 느려졌을 때 무엇부터 측정하지?

## 내 코드 위치
`practice/` 폴더에 직접 작성한다.
