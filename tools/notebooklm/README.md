# NotebookLM 연동 (MCP + CLI)

AI 에이전트(Claude Code, Antigravity, Codex 등)가 Google NotebookLM 노트북의 **소스 원문을 읽고, 라벨·노트로 정리**할 수 있게 하는 세팅입니다.
이 저장소를 clone한 뒤 **스크립트 1회 실행 + 구글 로그인 1회**로 끝나도록 구성했습니다.

> 에이전트에게: 이 문서를 위에서부터 그대로 따라 하면 됩니다. 사람이 해야 하는 단계는 `[사람]`으로 표시했습니다.

---

## 1. 출처

| 항목 | 내용 |
|---|---|
| 도구 | jacob-bd/notebooklm-mcp-cli (현재 저장소 이름 `gemini-notebook-mcp-cli`) — https://github.com/jacob-bd/notebooklm-mcp-cli |
| 패키지 | PyPI `notebooklm-mcp-cli` |
| 검증 버전 | **0.16.10** (2026-12-01, Windows 10 / Python 3.14에서 확인) |
| 실행 파일 | `nlm` (CLI), `notebooklm-mcp` (MCP 서버, stdio) |
| 라이선스 | MIT |
| 성격 | **비공식.** 구글 공식 API가 아니라 문서화되지 않은 내부 API와 브라우저 쿠키를 사용. 구글이 내부를 바꾸면 깨질 수 있고, 구글 약관과 맞지 않을 수 있음(원 저장소 README 고지). 개인 용도로만 사용. |

구글 공식 API(NotebookLM Enterprise API, Google Cloud 유료·`v1alpha`)는 기업용 노트북 전용이라 개인 노트북에는 쓸 수 없어서 이 도구를 선택했습니다.

---

## 2. 설치 (자동)

```powershell
powershell -ExecutionPolicy Bypass -File tools\notebooklm\setup.ps1
```

스크립트가 하는 일 (여러 번 실행해도 안전):
1. Python 3.11+ 확인
2. `uv` 없으면 `python -m pip install --user uv`
3. `uv tool install notebooklm-mcp-cli==0.16.10` → `nlm`, `notebooklm-mcp`가 `%USERPROFILE%\.local\bin`에 설치됨
4. Claude Code가 있으면 MCP 서버 `gemini-notebook-mcp`를 **user 범위**로 등록 (삭제 도구 차단 포함)
5. 로그인 상태 확인

## 3. `[사람]` 구글 로그인

브라우저 창이 떠야 하므로 사람이 직접 실행합니다. Claude Code 안이라면 프롬프트에 `! nlm login`.

```powershell
nlm login
nlm login --check   # 확인
```

- 로그인 정보 저장 위치: `%USERPROFILE%\.notebooklm-mcp-cli\profiles\default`
- **이 폴더는 구글 세션 쿠키입니다. 절대 저장소에 커밋하거나 공유하지 마세요.**
- 세션이 만료되면 `nlm login`을 다시 실행합니다.

## 4. 확인

```powershell
nlm notebook list --json
```

노트북 목록이 나오면 성공입니다.

---

## 5. 에이전트별 등록

### Claude Code (setup.ps1이 자동 처리)

```powershell
claude mcp add --scope user gemini-notebook-mcp "$env:USERPROFILE\.local\bin\notebooklm-mcp.exe" `
  -e "NOTEBOOKLM_DISABLED_GROUPS=notebooks_manage,studio,research,sharing,automation" `
  -e "NOTEBOOKLM_DISABLED_TOOLS=source_delete,chat_delete,collection_delete"
```

- 허용: 읽기(노트북·소스·원문), 질문, 소스 이름 변경·추가, 라벨(`label`), 노트(`note`)
- 차단: 노트북 생성·삭제, 소스 삭제, 채팅 삭제, 컬렉션 삭제, 공유, 스튜디오·리서치, 일괄 자동화
- **한계:** `label`과 `note`는 생성·수정·삭제가 한 도구에 묶여 있어서 삭제만 따로 막을 수 없습니다. 라벨·노트 삭제는 7번 규칙으로 막습니다.
- `--scope user` 필수. 기본값(local)은 현재 폴더에만 등록돼서 Orca의 다른 worktree·워커에서 보이지 않습니다.
- 등록 후 **새로 시작한 세션**부터 도구가 보입니다.

### Antigravity

Agent 창 → `…` → MCP Servers → View raw config → `mcp_config.json`에 추가 후 새로고침:

```json
{
  "mcpServers": {
    "gemini-notebook-mcp": {
      "command": "C:\\Users\\<사용자>\\.local\\bin\\notebooklm-mcp.exe",
      "env": {
        "NOTEBOOKLM_DISABLED_GROUPS": "notebooks_manage,studio,research,sharing,automation",
        "NOTEBOOKLM_DISABLED_TOOLS": "source_delete,chat_delete,collection_delete"
      }
    }
  }
}
```

### MCP를 못 쓰는 워커 (Codex 등)

쉘에서 `nlm` 명령을 직접 사용합니다(아래 6번). 쉘에는 삭제 차단이 걸리지 않으므로 **7번 규칙을 지시로 지켜야 합니다.**

---

## 6. 자주 쓰는 명령

| 목적 | 명령 |
|---|---|
| 노트북 목록 | `nlm notebook list --json` |
| 소스 목록 | `nlm source list <노트북ID> --json` |
| 소스 원문 | `nlm source get <소스ID> --json` (`content`에 원문 텍스트) |
| 라벨 목록 | `nlm label list <노트북ID> --json` |
| 라벨 생성 | `nlm label create <노트북ID> <이름> [-e 이모지]` |
| 소스를 라벨에 추가 | `nlm label move <노트북ID> <소스ID> <라벨ID>` (기존 라벨에 **추가**되며 빠지지 않음) |
| 노트 목록 | `nlm note list <노트북ID> --json` |
| 노트 생성 | `nlm note create <노트북ID> -t <제목> -c <내용>` |
| 노트 수정 | `nlm note update <노트북ID> <노트ID> [-t 제목] [-c 내용]` |
| 소스 범위 지정 질문 | `nlm notebook query <노트북ID> "<질문>" -s <소스ID,소스ID> --new-conversation` |

노트북 정리 절차는 프로젝트 스킬 `.claude/skills/notebooklm-organize/SKILL.md`를 따릅니다.

---

## 7. 운영 규칙

1. **삭제 금지.** 소스·노트북·노트·라벨 삭제(`nlm source delete`, `nlm note delete`, `nlm label delete`, `nlm delete ...`, `nlm label reorganize`)는 사용자가 그 대상을 명시해서 요청할 때만.
2. **일괄 변경 전 백업.** 제목·라벨을 여러 개 바꾸기 전에 `nlm source list --json`, `nlm label list --json` 결과를 `%USERPROFILE%\.notebooklm-mcp-cli\backup\`에 저장.
3. **소스 제목은 바꾸지 않는다.** 분류는 라벨로, 요약은 노트로.
4. 웹 소스는 메뉴까지 섞여 한 개가 수만 자일 수 있음. 필요한 소스만 골라 읽기.
5. PDF 속 그림·도표는 이미지 링크로만 나오고 내용은 읽히지 않음.

## 8. Windows 주의점

- 한글 출력: 먼저 `[Console]::OutputEncoding = [Text.Encoding]::UTF8; $env:PYTHONIOENCODING = "utf-8"`
- Windows PowerShell 5.1은 외부 프로그램 인자 안의 큰따옴표(`"`)를 깨뜨림 → 노트 내용 등에 `"`가 있으면 `'`로 바꾸거나 PowerShell 7(`pwsh`) 사용
- PowerShell 5.1은 `--`를 삼킴 → `claude mcp add ... -- 명령` 형식 대신 위 5번처럼 `--` 없이 작성
- `pip install`로 설치한 실행 파일은 PATH에 없을 수 있음 → `uv tool` 사용 (`%USERPROFILE%\.local\bin`)

## 9. 문제 해결

| 증상 | 조치 |
|---|---|
| `Profile not found` / 인증 실패 | `[사람]` `nlm login` |
| 한글 깨짐 | 8번 인코딩 설정 |
| Claude 세션에 도구가 안 보임 | 새 세션 시작, `claude mcp get gemini-notebook-mcp`로 Connected 확인 |
| 갑자기 전부 실패 | 구글 내부 변경 가능성 → 원 저장소 이슈 확인 후 `uv tool upgrade notebooklm-mcp-cli` (검증 버전이 바뀌면 이 문서 갱신) |
