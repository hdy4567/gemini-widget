---
name: canva-pptx-workflow
description: Use when importing, editing, polishing, or visually verifying Canva presentations/portfolios (PPTX/PDF) on Windows via Canva CLI (`canva.cmd`) and `python-pptx`, especially when Canva MCP is not authenticated in the current session.
---

# Canva PPTX/PDF 편집 · 시각 검수 워크플로우

Canva MCP 커넥터가 현재 세션에 인증되어 있지 않거나, 기존 Canva 디자인을 대량/정밀 수정해야 할 때 **Canva CLI(`canva.cmd`) + `python-pptx` + PNG 시각 검수**로 처리한다.
세팅이 안 돼 있으면 먼저 `tools/canva/README.md`를 따른다.

## 1. 사전 확인 (Windows)
```powershell
$env:PATH = "C:\Program Files\nodejs;$env:APPDATA\npm;$env:PATH"
canva.cmd --version
```
- `canva.cmd`가 없으면 `tools/canva/README.md` 절차대로 Node.js v24+ 및 `@canva/cli`를 설치하고 사용자에게 `canva.cmd login` 승인을 안내한다.
- PowerShell에서는 실행 정책 회피를 위해 항상 `npm.cmd` / `canva.cmd`를 사용한다.

## 2. 최신 Canva 디자인 가져오기
Canva REST API는 기존 디자인의 내부 텍스트/도형 좌표를 직접 수정하는 엔드포인트를 제공하지 않는다. 따라서 사용자가 수정 중인 Canva 디자인(`designId`)이 있으면 먼저 최신본을 내보낸다:
```powershell
canva.cmd api exports create --design-id <DESIGN_ID> --format pptx
# jobId 폴링 후 다운로드: canva.cmd api exports get <JOB_ID>
```
*(전체 페이지 빠른 미리보기 렌더링이 필요하면 `--format pdf`로 내보낸 뒤 `pymupdf`로 PNG 변환한다.)*

## 3. `python-pptx` 정밀 수정 규칙
- Canva가 내보낸 PPTX는 텍스트·도형이 `GROUP`(`shape.shapes`) 안에 중첩되어 있는 경우가 많다. 텍스트 검색·치환 시 반드시 **재귀 탐색(`iter_shapes`)** 을 사용한다.
- 불릿 중복 방지: 텍스트 교체 시 `a:buNone`을 지정해 원치 않는 기본 불릿(`◦`)이 겹치지 않게 한다.
- 기술 스택 로고는 필(Pill) 박스보다 **실제 공식 로고 PNG(GitHub org avatar `https://github.com/<org>.png?size=128` 등) + 하단 짧은 라벨**을 우선 사용한다.
- Canva 폰트 치환 시 좁은 텍스트 박스가 줄바꿈될 수 있으므로, `word_wrap = False` 및 여유 폭을 확보한다.

## 4. Canva 업로드 및 시각 검수 (필수)
1. 수정된 `.pptx` 업로드:
   ```powershell
   canva.cmd api design-imports create --title "<제목>" --mime-type "application/vnd.openxmlformats-officedocument.presentationml.presentation" --file "<경로>"
   canva.cmd api design-imports get <JOB_ID>
   ```
2. 수정한 핵심 페이지를 PNG로 내보내 직접 눈(`read_file`)으로 확인한다:
   ```powershell
   canva.cmd api exports create --design-id <NEW_DESIGN_ID> --format png --format-pages <페이지번호들>
   ```
3. 텍스트 겹침·잘림·줄바꿈이 없는지 확인한 뒤, 사용자에게 **Edit URL**과 **View URL**을 함께 반환한다.
