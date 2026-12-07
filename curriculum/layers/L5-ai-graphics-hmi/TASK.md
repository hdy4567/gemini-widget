# ⑤ AI 추론·그래픽·HMI 엔진

> 기반: Ch 2, 6 · 실습 언어: C# · 훈련: `/train-grill-me-v2`

## 대표적인 완제품 / 엔진 / 런타임
AI 런타임(ONNX Runtime, TensorRT, CUDA, DirectML), 2D/UI 렌더러(Skia, Direct2D, WPF/Avalonia 렌더링 엔진)

## 실습 과제
ONNX Runtime(C#)으로 작은 모델을 CPU/DirectML로 각각 추론해 비교하고, 6-4 렌더 파이프라인에 결과를 그린다.

## 하부 원리 연결
이 계층의 완제품이 위 기반 챕터의 어떤 소단위 원리를 쓰는지 표로 정리한다 (완제품 | 쓰는 원리 | 소단위 폴더).

## 졸업 질문 (F 모드)
- GPU 드라이버가 없으면?

## 내 코드 위치
`practice/` 폴더에 직접 작성한다.
