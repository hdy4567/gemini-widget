# QA-REVIEW — <프로젝트 / 기능 이름>

| 항목 | 값 |
|---|---|
| 기준 명세 | `SCREEN-SPEC.md` vX (YYYY-MM-DD) |
| 검수 대상 | <브랜치 · 커밋 · 빌드 번호> |
| 검수일 | YYYY-MM-DD |
| 환경 | <브라우저·OS, 창 크기, DPI 배율> |

## 1. 요약

| 항목 | 결과 |
|---|---|
| 리뷰 핀 | 총 N · resolved N · wontfix N · needs-info N · open N |
| spec ID 대조 | PASS / FAIL (빠진 ID N · 명세에 없는 ID N) |
| 화면·상태 | N / N 명세대로 |
| 배포본 검사 | CLEAN / FAIL |

## 2. spec ID 대조

`powershell -ExecutionPolicy Bypass -File <skill>\scripts\check-spec-ids.ps1 -Spec SCREEN-SPEC.md -Source <소스 폴더>`

```text
(출력 붙여넣기)
```

## 3. 리뷰 핀 처리

| 핀 ID | specId | 요청 | 수정한 파일:줄 | 상태 | 확인 방법 |
|---|---|---|---|---|---|
| R-001 | `SCR01-BTN-SUBMIT` | 오른쪽 정렬, 전송 중 비활성 | `src/pages/OrderForm.tsx:42` | resolved | `?state=loading` 전/후 스크린샷 |
| R-002 | `SCR01-INP-CUSTOMER` | 오류 문구 바꾸기 | — | needs-info | 어떤 문구로 바꿀지 질문함 |
| R-003 | `SCR02-BTN-SAVE` | 버튼 크기 키우기 | `OrderApp/OrderApp.rc:88` | resolved | 150% DPI 캡처 |

- 상태: `resolved`(고침) · `wontfix`(안 고침 — 이유를 요청 칸에) · `needs-info`(정보 부족 — 질문을 적음).
- 핀 찾는 순서: `specId` grep(데스크톱 표기 포함, contract §2) → `source` → `selector` → `textSnippet`. 그래도 못 찾으면 `needs-info`.
- 상태 돌려주기: 웹은 `.review/status.json`(`{"pins":[{"pinId":"R-001","status":"resolved"}]}`)을 만들어 오버레이 툴바 **불러오기**, 데스크톱은 `.review/pins.md` 섹션 제목의 상태를 고친다.

## 4. 화면·상태 검수

| Screen | 상태 | 명세대로? | 메모 |
|---|---|---|---|
| SCR01 | default | ✅ | |
| SCR01 | loading | ⚠️ | 스피너 없음 |
| SCR01 | empty | ❌ | 빈 상태 문구 누락 |
| SCR01 | error | ✅ | |

## 5. 레이아웃 회귀

| 위치 (specId) | 증상 | 재현 (창 크기 · DPI · 브라우저) | 스크린샷 |
|---|---|---|---|
| | | | |

## 6. 배포 위생 (Release hygiene)

- [ ] 리뷰 도구 초기화가 개발용 가드 안에만 있다 (`import.meta.env.DEV` · `NODE_ENV === 'development'` · `#if DEBUG` · `#ifdef _DEBUG` · `DEV_REVIEW=1`)
- [ ] 빌드에서 파일이 빠진다 (가드 안 동적 `import()` · `Compile Remove` · `ExcludedFromBuild` · `--exclude-module` · `data-dev-only` 삭제)
- [ ] `check-release-clean.ps1 -Path <배포 출력>` → `Result: CLEAN`
- [ ] 같은 검사를 Debug / 개발 출력에 돌리면 잡힌다 (검사가 실제로 동작함)
- [ ] `.review/`가 커밋되지 않았다 (`git status`에 없음)
- [ ] `data-spec-id` · AutomationId 정책: **유지** / **빌드에서 제거** — <어느 쪽인지와 이유>
- [ ] 배포본에 `data-review-*` 속성이 없다

```text
(check-release-clean.ps1 출력 붙여넣기)
```

## 7. 남은 일
- [ ] <남은 작업 · 담당 · 기한>
