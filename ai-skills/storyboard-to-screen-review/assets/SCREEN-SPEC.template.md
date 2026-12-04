# SCREEN-SPEC — <프로젝트 / 기능 이름>

| 항목 | 값 |
|---|---|
| 원본 | <스토리보드·기획서 파일 이름 또는 링크, 버전·날짜> |
| 명세 버전 | v0.1 (YYYY-MM-DD) |
| 상태 | 초안 / 승인 대기 / 승인됨 |
| 플랫폼 | 웹(React·Vue …) / WPF / WinForms / MFC·Win32 / Tkinter |
| ID 규칙 | `references/review-contract.md` §1–2 — 예: `SCR01-BTN-SUBMIT`, 공통 `CMN-HDR-MAIN` |

## 1. Screen Inventory

| Screen ID | Screen Name | Route/Entry | Primary Goal | Component Count | 스토리보드 출처 |
|---|---|---|---|---|---|
| SCR01 | 주문 입력 | `/order` | 주문 정보를 입력하고 제출한다 | 8 | p.3 컷 1–2 |
| SCR02 | 주문 확인 | `/order/confirm` | 입력 내용을 확인하고 확정한다 | 5 | p.4 컷 1 |

데스크톱은 Route/Entry 칸에 창·대화상자를 적는다. 예: `OrderWindow`, `IDD_SCR01_ORDER` / `COrderDlg`, `OrderFrame(ttk.Frame)`.

## 2. 화면 흐름

```mermaid
flowchart LR
  SCR01["SCR01 주문 입력"] -- "SCR01-BTN-SUBMIT" --> SCR02["SCR02 주문 확인"]
  SCR02 -- "SCR02-BTN-BACK" --> SCR01
```

## 3. 화면별 컴포넌트 & 인터랙션

### SCR01 — 주문 입력
- 목적: <이 화면에서 사용자가 끝내야 하는 일>
- 들어오는 길: <어디서·무엇을 눌러서> / 나가는 길: <어디로>

| Spec ID | 종류 | 라벨 / 내용 | 상태 (default · hover · disabled · loading · error · empty) | 동작 · 검증 규칙 | 이동 | 출처 |
|---|---|---|---|---|---|---|
| `SCR01-INP-CUSTOMER` | INP | 고객명 | default, error(빈 값) | 필수, 2–40자 | — | p.3 컷1 |
| `SCR01-LST-ITEMS` | LST | 주문 항목 목록 | default, empty("담긴 상품이 없어요") | 행마다 `SCR01-CARD-ITEM` + 인덱스 | — | p.3 컷1 |
| `SCR01-CARD-ITEM` | CARD | 상품명 · 수량 · 금액 (반복 항목) | default, selected | 수량 1–99 | — | p.3 컷1 |
| `SCR01-BTN-SUBMIT` | BTN | 주문하기 | default, hover, disabled(필수값 누락), loading(전송 중) | 누르면 검증 → 전송 | SCR02 | p.3 컷2 |

상태 미리보기 (프로토타입이 바로 보여줘야 하는 상태):

| 상태 | 무엇이 보이나 | 재현 방법 |
|---|---|---|
| default | 빈 입력 폼 | 기본 |
| loading | 버튼 스피너, 입력칸 비활성 | 웹 `?state=loading` (오버레이 `states` 옵션으로 전환) · 데스크톱: 디버그 메뉴 / 실행 인자 |
| empty | 목록 대신 빈 상태 문구 | `?state=empty` |
| error | 입력칸 아래 오류 문구 | `?state=error` |

### SCR02 — 주문 확인
(같은 형식으로)

## 4. 공통 컴포넌트 (CMN)

| Spec ID | 종류 | 쓰는 화면 | 설명 |
|---|---|---|---|
| `CMN-HDR-MAIN` | HDR | 전체 | 로고, 사용자 메뉴 |
| `CMN-MSG-TOAST` | MSG | 전체 | 저장·오류 알림 |

## 5. 디자인 토큰 & 레이아웃

| 분류 | 토큰 | 값 | 쓰는 곳 |
|---|---|---|---|
| 색 | `color.primary` | `#3B5BDB` | 주요 버튼, 링크 |
| 색 | `color.danger` | `#E03131` | 오류 문구 |
| 글자 | `font.body` | 14px / 1.5 | 본문 |
| 간격 | `space.2` | 8px | 요소 사이 기본 간격 |
| 모서리 | `radius.md` | 8px | 카드, 입력칸 |
| 화면 폭 | `bp.md` | 768px | 이하에서 1열 배치 (데스크톱: 최소 창 크기 1024×700, 150% DPI 확인) |

## 6. 용어표 (새로 만든 종류 약어)

| 약어 | 뜻 |
|---|---|
| `STEP` | 단계 표시기 (예시 — 필요할 때만 추가) |

## 7. 가정 (Assumptions)
스토리보드에 없어서 정한 것. 근거를 같이 적는다.
- A1. <가정> — 근거: <비슷한 화면, 일반 관례 …>

## 8. 질문 (Open Questions)
지어내지 않고 사용자에게 묻는 것.
- Q1. <질문> → 답: (미정)

## 9. 승인 체크 (Stage 2로 넘어가기 전)
- [ ] 화면 목록·흐름이 스토리보드와 맞다
- [ ] 모든 인터랙티브 요소와 주요 영역에 spec ID가 있다 (문법 §1 통과, 글자 그대로 한 번)
- [ ] 화면마다 loading · error · empty 상태가 정의됐다
- [ ] 가정·질문을 사용자와 확인했다
- 승인: <이름> / <날짜>

## 변경 기록

| 날짜 | 버전 | 변경 내용 | 바뀐 ID (구 → 새) |
|---|---|---|---|
| YYYY-MM-DD | v0.1 | 초안 | — |
