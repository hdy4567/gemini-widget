# Ch 8. 머신 비전 [외부]

실습 언어: C#

- [① 카메라 인터페이스 & 트리거](8-1-camera-interface-trigger/TASK.md)
- [② 프레임 버퍼 & 제로카피](8-2-frame-buffer-zero-copy/TASK.md)
- [③ 이미지 처리 기초](8-3-image-processing-basics/TASK.md)
- [④ 하드웨어 트리거 동기화](8-4-hardware-trigger-sync/TASK.md)
- [⑤ AI 추론 연결](8-5-ai-inference-integration/TASK.md)

## 비전 검사 한눈에 보기

`조명·렌즈 → 촬영 → 전처리 → 찾기(정렬) → 판별·측정 → 판정 → PLC·모션으로 전달`

판별 방법은 문제에 맞춰 고른다. 규칙으로 되면 규칙을 먼저 쓴다.

| 방법 | 답하는 질문 | 대표 도구·모델 | 소단위 |
|---|---|---|---|
| 규칙 기반 | 크기·위치가 기준 안인가? | 이진화, 블롭, 에지, 템플릿 매칭 | 8-3 |
| 분류 (Classification) | 이 이미지는 **무엇**인가? (양품/불량) | ResNet, EfficientNet | 8-5 |
| 검출 (Detection) | **어디에** 무엇이 있나? (사각형) | YOLO, Faster R-CNN | 8-5 |
| 분할 (Segmentation) | **어느 픽셀**이 불량인가? (모양·면적) | U-Net, DeepLab, Mask R-CNN | 8-5 |
| 이상 탐지 (Anomaly) | 양품과 **다른가**? (불량 사진이 부족할 때) | PatchCore, PaDiM | 8-5 |

## 공정별로 달라지는 기술

대표적인 예다. 같은 공정도 회사와 장비에 따라 다르므로 공고의 장비 이름으로 다시 확인한다.

| 공정 | 주로 보는 것 | 자주 쓰는 기술 |
|---|---|---|
| 반도체 (웨이퍼·패키징) | 정렬 마크, 다이 위치, 본딩, 문자 | 패턴 매칭, 서브픽셀 에지, OCR |
| 디스플레이 | 정렬 마크, 얼룩(무라), 점·선 결함 | 정렬, 배경 보정, 주기 패턴 제거, 라인 스캔 |
| 2차전지 | 전극 코팅 폭, 표면 찍힘·이물, 적층 정렬 | 라인 스캔, 에지 측정, 분할, X-ray 영상 |
| PCB·SMT | 부품 누락·틀어짐, 납땜 | AOI, 템플릿 매칭, 3D 높이 측정, 분류 |
| 조립·물류 | 부품 유무, 코드, 집을 위치 | QR·바코드, 색·블롭, 검출, 로봇 좌표 변환 |

## 실무 라이브러리

| 종류 | 예 | 언제 |
|---|---|---|
| 공개 라이브러리 | OpenCV (C#은 OpenCvSharp) | 학습, 비용이 중요한 장비, 직접 만드는 알고리즘 |
| 상용 비전 | Cognex VisionPro, MVTec HALCON, Euresys Open eVision | 패턴 매칭·측정의 정밀도와 기술 지원이 필요할 때 |
| 카메라 SDK | Basler pylon, HIKROBOT MVS | 촬영과 카메라 설정 |
| 추론 | ONNX Runtime, TensorRT, OpenVINO | 학습한 모델을 장비 PC에서 실행 |
