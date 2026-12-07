# ⑦ OS 가상화·컨테이너 인프라

> 기반: Ch 3 · 실습 언어: C# · 훈련: `/train-grill-me-v2`

## 대표적인 완제품 / 엔진 / 런타임
컨테이너·오케스트레이션(Docker, Kubernetes, etcd), 커널 격리(Linux namespaces/cgroups, Windows Job Objects, eBPF), 하이퍼바이저(Hyper-V, KVM)

## 실습 과제
Windows Job Object(P/Invoke)로 자식 프로세스의 메모리를 제한하고, 같은 개념이 컨테이너 cgroups와 어떻게 대응되는지 정리한다. (클라우드 CI/CD는 필요할 때)

## 하부 원리 연결
이 계층의 완제품이 위 기반 챕터의 어떤 소단위 원리를 쓰는지 표로 정리한다 (완제품 | 쓰는 원리 | 소단위 폴더).

## 졸업 질문 (F 모드)
- 제한을 넘으면 프로세스는?

## 내 코드 위치
`practice/` 폴더에 직접 작성한다.
