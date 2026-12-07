# ③ 구조체 메모리 레이아웃 매핑

> Ch 4. 디스크 (스토리지) · 실습 언어: C# · 훈련: `/train-grill-me-v2` (기본 모드 D 백지 설계 → 마지막에 F 코드 디펜스)

## 목표
바이트 묶음을 구조체로 바로 읽는다(복사 없이).

## 핵심 키워드
StructLayout(Sequential/Explicit, Pack), MemoryMarshal.Cast, Unsafe.SizeOf

## 실습 과제
고정 크기 레코드 헤더를 struct로 정의하고 byte[]를 MemoryMarshal로 struct로 해석한다. Pack 값에 따라 크기가 바뀌는 것을 확인한다.

## 입력 · 출력 · 예외 (D 모드 역질문의 답)
| 구분 | 내용 |
|---|---|
| 입력 | 레코드 바이트 |
| 출력 | 필드 값, 구조체 크기 |
| 예외 | Pack을 안 맞추면? |

## 졸업 질문 (F 모드)
- 패딩은 왜 생기지?

## 내 코드 위치
`practice/` 폴더에 직접 작성한다. (AI는 이 폴더에 코드를 쓰지 않는다)

## 기록
- 시작일:
- 졸업일:
- 약한 개념:
