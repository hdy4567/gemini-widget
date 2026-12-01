---
name: notebooklm-organize
description: Organize a Google NotebookLM notebook — read its sources, classify them into numbered labels, and write a table-of-contents note (plus optional per-label summary notes). Use when the user asks to sort, categorize, label, chapter, or index a NotebookLM notebook, or to build a TOC/summary note for one.
---

# NotebookLM 노트북 정리

`nlm` CLI(또는 MCP 서버 `gemini-notebook-mcp`)로 노트북을 **라벨 + 노트**로 정리한다.
세팅이 안 돼 있으면 먼저 `tools/notebooklm/README.md`를 따른다.

## 원칙
- **소스 제목은 바꾸지 않는다.** 분류는 라벨, 요약은 노트.
- **아무것도 삭제하지 않는다.** 소스·노트·라벨 삭제, `nlm label reorganize`(기존 라벨 전부 교체)는 사용자가 대상을 지정해 요청할 때만.
- **분류안은 실행 전에 사용자 승인을 받는다.** 라벨 이름·개수·배정은 사용자가 바꿀 수 있어야 한다.
- 노트북 ID는 `nlm notebook list --json`에서 제목으로 찾는다.

## 준비
```powershell
[Console]::OutputEncoding = [Text.Encoding]::UTF8; $env:PYTHONIOENCODING = "utf-8"
nlm login --check          # 실패하면 사용자에게 `! nlm login` 요청
```

## 1. 백업
`%USERPROFILE%\.notebooklm-mcp-cli\backup\<노트북제목>_<yyyyMMdd-HHmm>\`에 저장:
`nlm source list <nb> --json`, `nlm note list <nb> --json`, (라벨이 이미 있으면) `nlm label list <nb> --json`.

> 주의: 라벨이 하나도 없는 노트북에서 `nlm label list`를 실행하면 **AI 자동 라벨링이 실행된다.** 라벨이 없을 때는 3단계에서 라벨을 먼저 만든 뒤 조회한다. 라벨 존재 여부는 사용자에게 묻거나 `nlm notebook get <nb> --json`으로 확인한다.

## 2. 읽고 분류
1. `nlm source list <nb> --json`으로 제목·형식·URL을 본다.
2. 제목으로 애매한 소스(대화 기록, "붙여넣은 텍스트", 생성 글 등)는 `nlm source get <id> --json`의 `content` 앞부분(~1,500자)만 읽는다. 웹 소스는 수만 자이므로 전체를 읽지 않는다.
3. 라벨 5~8개를 제안한다.
   - 이름은 번호로 시작(`1.기초 및 실습`, `2.산업 제어` …)해서 학습·작업 순서가 보이게.
   - 역할(내 프로젝트 / 내 메모)과 주제(기술 분야)를 섞어도 된다.
   - 모든 소스가 정확히 하나의 주 라벨에 들어가게. `Miscellaneous` 같은 잔여 라벨은 만들지 않는다.
   - 중복·분기 소스(같은 내용 사본, "분기 •" 대화)는 "정리 후보"로 따로 표시만 한다.
4. 표(라벨 | 개수 | 소스 제목)로 사용자에게 보여 주고 승인받는다.

## 3. 라벨 적용
1. 같은 이름의 라벨이 있으면 재사용, 없으면 `nlm label create <nb> "<이름>" [-e <이모지>]`.
2. `nlm label list <nb> --json`으로 라벨 ID 확인.
3. 소스마다 `nlm label move <nb> <소스ID> <라벨ID>`.
   - `move`는 **추가**만 한다. 다른 라벨(AI 자동 라벨 등)에 이미 들어 있으면 거기서 빠지지 않는다. 빼려면 그 라벨을 지워야 하므로 사용자에게 묻는다.
   - 노트 ID도 라벨에 넣을 수 있다.
4. `nlm label list <nb> --json`으로 결과를 확인하고, 라벨에 안 들어간 소스가 없는지 검사한다.

## 4. 노트 작성
노트 제목은 번호로 시작해서 정렬되게 한다.

| 노트 | 내용 |
|---|---|
| `00 목차` | 전체 요약(2~3문장), 형식별 개수, 라벨별 소스 목록, 정리 후보 |
| `0N <라벨명> 요약` (선택) | 핵심 개념, 먼저 읽을 소스 3개와 이유 |

- 생성: `nlm note create <nb> -t "<제목>" -c "<내용>"` / 이미 있으면 `nlm note update <nb> <노트ID> -t ... -c ...`
- 라벨 요약은 해당 라벨 소스로 범위를 좁혀 NotebookLM에 묻는다:
  `nlm notebook query <nb> "<질문>" -s <소스ID,…> --new-conversation --timeout 180`
  받은 답을 검토·다듬어 노트로 저장한다.
- Windows PowerShell 5.1에서는 인자 속 `"`가 깨지므로 내용의 큰따옴표를 `'`로 바꾸거나, 내용을 파일로 쓰고 `[IO.File]::ReadAllText(...)`로 읽어 넘긴다.
- 기존 사용자 노트의 내용은 바꾸지 않는다(제목 번호 붙이기는 사용자 승인 후).

## 5. 보고
라벨별 개수, 만든·수정한 노트, 정리 후보, 백업 위치, 하지 않은 일(삭제 보류 등)을 짧게 보고한다.
