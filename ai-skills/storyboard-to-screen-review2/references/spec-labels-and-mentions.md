# 설계서 라벨 · `@핀` 지목 수정 (v3.0.0, storyboard-to-screen-review2 전용)

v2(`storyboard-to-screen-review`)에 없던 두 기능의 공통 규칙이다. 모든 어댑터(웹·WPF·WinForms·MFC/Win32·Tkinter·UIA 피커)가 이 문서를 따른다. 나머지 규칙(ID 문법·핀 형식·제거)은 `review-contract.md` 그대로.

목차: 1 spec-map 파일 · 2 라벨 보기 · 3 핀에 붙는 설계서 정보 · 4 `@핀` 지목 수정 · 5 PR 기록 · 6 제거·리소스

---

## 1. spec-map — 설계서를 앱이 읽는 형태로

`SCREEN-SPEC.md`의 컴포넌트 표(첫 칸 머리글이 `Spec ID`인 표)를 한 줄에 ID 하나인 TSV로 바꾼 파일이다.

```powershell
python <skill>/scripts/build-spec-map.py --spec docs/SCREEN-SPEC.md --root .
# → .review/spec-map.tsv  (.review/는 .gitignore "*" — 커밋 안 됨, 설계서가 바뀌면 다시 실행)
```

형식 (UTF-8, BOM 없음, LF):
```
# spec-map v1	source=docs/SCREEN-SPEC.md	generated=2026-12-07T05:00:00Z
SCR01-BTN-SUBMIT	BTN	주문하기	누르면 검증 → 전송 (→ SCR02)	SCR01 주문 입력
CMN-HDR-MAIN	HDR	로고, 사용자 메뉴		전체
```
- 칸: `ID` · `kind`(종류) · `label`(라벨/내용) · `behavior`(동작·검증 규칙, 이동이 있으면 ` (→ SCR02)` 덧붙임) · `screen`(화면 ID + 이름, CMN은 "쓰는 화면").
- `#`로 시작하는 줄은 주석. 칸 안의 탭·줄바꿈은 공백으로 바뀌어 있다. 빈 칸은 빈 문자열.
- ID는 정규형(대문자, `-`). 앱 쪽에서도 `ToSpecId` 정규화 후 찾는다.
- 같은 ID가 두 번 나오면 먼저 나온 줄이 이긴다.

**앱이 파일을 찾는 순서**
- 데스크톱(WPF·WinForms·MFC·Tkinter·UIA): 환경변수 `DEV_REVIEW_SPEC_MAP`(그 파일이 있을 때만) → `<프로젝트 루트>/.review/spec-map.tsv`(루트는 핀 저장 위치와 같은 규칙). 없으면 라벨은 ID만 보인다(오류 아님). 파일 시각이 바뀌면 라벨을 켤 때 다시 읽는다.
- 웹: 옵션 `specMap`(객체 `{ "SCR01-BTN-SUBMIT": { label, behavior, kind, screen } }`) → 옵션 `specMapUrl`(TSV 주소) → `endpoint`가 `/pins`로 끝나면 같은 서버의 `/spec-map`(review-receiver가 `.review/spec-map.tsv`를 내줌). 다 없으면 ID만.

## 2. 라벨 보기 — 앱 화면 위에 설계서처럼

| 항목 | 규칙 |
|---|---|
| 켜고 끄기 | `Ctrl+Alt+Shift+L` (리뷰 모드와 따로 동작). 웹은 툴바 `라벨` 버튼도. 코드로는 각 어댑터의 `ToggleLabels()`/`toggleLabels()` |
| 대상 | **자기 자신에** spec ID 슬롯이 있는 요소만(조상에게 물려받은 ID는 라벨 안 함). 화면(창·뷰포트)에 실제로 보이는 것만 |
| 라벨 글자 | `SCR01-BTN-SUBMIT · 주문하기` — label이 24자를 넘으면 `…`로 자름. spec-map에 없는 ID는 `SCR01-BTN-X ?` (명세에 없음 표시, 회색). spec-map 파일 자체가 없으면 `?` 없이 ID만 |
| 모양 | 요소 둘레에 1px 파란 점선(`#2563eb`), 요소 왼쪽 위 바깥(공간이 없으면 안쪽)에 파란 바탕(`#1d4ed8`) 흰 글씨 11px 라벨. 클릭은 통과(라벨이 앱 조작을 막지 않음) |
| 자세히 | 리뷰 모드에서 요소 위에 마우스 → 하이라이트 라벨에 `ID · label`. 클릭해서 여는 코멘트 창 머리에 `label` + `behavior` + `screen` |
| 상한 | 한 번에 최대 300개. 넘으면 300개만 그리고 끝에 `+N` 표시 |
| 플랫폼 차이 | 라벨 레이어: 웹 Shadow DOM `.labels` · WPF 창마다 Adorner(`IsHitTestVisible=false`) · WinForms/MFC 창마다 클릭 통과 레이어 창(그 창 소유, 항상-위 아님) · Tk 창 안 위젯(클릭을 아래 위젯으로 전달). "보이는"은 창 안 기준(모니터 밖 창도 라벨). UIA 외부 피커는 라벨 보기 없음(핀 필드·하이라이트 라벨만). WPF Popup·호스팅 컨트롤, MFC 직접 그린 항목은 라벨 없음 |
| 갱신 | 켜져 있을 때만, 최대 초당 2회(스크롤·창 크기 변경·주기 타이머). 꺼지면 타이머·레이어 모두 정리 |

## 3. 핀에 붙는 설계서 정보

spec-map에 ID가 있으면 핀에 두 필드가 더 붙는다(Markdown에도 그대로 출력):
- `specLabel` — 라벨/내용
- `specBehavior` — 동작·검증 규칙(+이동)

AI는 이걸로 "사용자가 지금 화면과 설계서 중 무엇을 기준으로 말하는지"를 바로 안다.

## 4. `@핀` 지목 수정

사용자 오더에 `@R-003`, `@R-005`처럼 핀 번호가 있으면:

1. **대상 고정** — 오더에서 `@R-\d+`를 모두 뽑는다. 그 핀**만** 고친다. 다른 열린 핀은 읽기만 하고 건드리지 않는다(같은 곳을 고치다 겹치면 PR에 적는다).
2. **핀 찾기** — `.review/pins.jsonl`(없으면 사용자가 붙여넣은 Markdown)에서 pinId로 찾는다. 없는 번호는 고치지 않고 답변에 "없는 핀"이라고 적는다.
3. **위치 찾기** — `review-contract.md` §3 순서: `specId` grep → `source`(파일:줄) → `selector` → `textSnippet`. `specLabel`/`specBehavior`는 의도 확인용.
4. **고친 뒤 상태 바꾸기**
   ```powershell
   python <skill>/scripts/pin-status.py --root . --status resolved R-003 R-005
   python <skill>/scripts/pin-status.py --root . --status needs-info R-007 --note "색 기준 질문"
   ```
   - `pins.jsonl`의 `status`·`updatedAt`(·`note`)를 바꾸고, `pins.md`에서 그 핀 제목 줄의 상태를 바꾼다. 핀은 **지우지 않는다**(기록용).
   - 웹: review-receiver가 켜져 있으면 오버레이가 5초마다 `/pins/status`를 읽어 핀 색을 바꾼다(브라우저가 예전 상태로 덮어쓰지 않게 receiver가 더 새로운 쪽을 유지).
5. **PR** — §5 표를 PR 본문에 넣는다. 기본은 **오더 1개 = PR 1개**.

`@` 없이 "리뷰 반영해"라고만 하면 v2와 같이 열린 핀 전체가 대상이다.

## 5. PR 본문 표

```markdown
## 리뷰 핀 반영
| 핀 | 요소 | 요청 | 고친 곳 | 확인 방법 | 상태 |
|---|---|---|---|---|---|
| R-003 | `SCR01-BTN-SUBMIT` (주문하기) | 버튼 더 크게 | `src/OrderForm.tsx:42` | `/order`에서 버튼 높이 48px | resolved |
| R-005 | `SCR02-LST-ITEMS` [2] | 금액 정렬 | `src/ItemRow.tsx:17` | 3번째 행 금액 오른쪽 정렬 | resolved |
| R-007 | `SCR01-INP-MEMO` | 색 바꾸기 | — | 어떤 색인지 질문 남김 | needs-info |
```
같은 표를 `QA-REVIEW.md` 핀 표에도 적는다.

## 6. 제거 · 리소스

- 라벨 코드는 **각 어댑터 파일 안**에 있다 → 기존 제거 규칙(웹 DEV import, .NET `Compile Remove`, C++ `ExcludedFromBuild`, Python `DEV_REVIEW=1`)으로 같이 빠진다. 별도 철거 작업 없음. `check-release-clean.ps1` 마커도 같다.
- spec-map·핀 파일은 `.review/`(커밋 안 됨) — 배포본에 들어갈 길이 없다.
- 꺼져 있을 때 하는 일: 단축키 확인뿐. 켜져 있을 때: 보이는 요소만, 초당 최대 2회.
- spec ID(`data-spec-id`, `AutomationId`, `Name`, `IDC_…`, Tk `name=`)는 배포본에 남는다(사용자 결정 2026-12-07: 테스트용으로 유지).
