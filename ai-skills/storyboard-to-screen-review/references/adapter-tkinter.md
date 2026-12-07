# Tkinter 어댑터 (v3.1.0)

파일: `assets/tkinter/dev_review_overlay.py` — 그대로 복사한다(표준 라이브러리만 사용, Python 3.7+). 공통 규칙은 `review-contract.md`.

## ID 슬롯
- 위젯 `name=`: `ttk.Button(frame, name="scr01_btn_submit", text="주문하기")` → `SCR01-BTN-SUBMIT`.
- Tk 위젯 이름은 대문자로 시작할 수 없고 같은 부모 안에서 겹치면 안 된다 → **소문자 + `_`**.
- 반복 항목: Listbox 항목·Treeview 행은 어댑터가 `specIndex`(0부터)를 채운다.
- 사용자 위젯 클래스(`class OrderFrame(ttk.Frame)`)에 `name="scr02_sec_order"`를 주면 내부 위젯의 `ancestor` 기준점이 된다.

## 설치
앱 진입점(루트 창을 만든 직후):
```python
import os
import tkinter as tk

root = tk.Tk()
# ... 위젯 생성 ...
if os.environ.get("DEV_REVIEW") == "1":           # 개발할 때만 import
    from dev_review_overlay import DevReviewOverlay
    DevReviewOverlay(root)                         # 선택: project_root="C:/src/myapp"
root.mainloop()
```
실행: `set DEV_REVIEW=1 && python app.py` (PowerShell: `$env:DEV_REVIEW='1'; python app.py`).
환경변수가 없으면 모듈을 import조차 하지 않는다. 그래도 배포물에는 파일을 넣지 않는다(아래).

## 사용
- `Ctrl+Alt+Shift+R` → 리뷰 모드. 위젯 위에 마우스 → 테두리 + ID 라벨.
- 클릭 → 코멘트 창(`Ctrl+Enter` 저장, `Esc` 취소) → `.review/pins.md`·`pins.jsonl` + 클립보드.
- `Esc` → 종료. 코드로는 `overlay.toggle()` / `enable()` / `disable()`.
- 핀 저장 위치: `project_root` 인자 → `DEV_REVIEW_ROOT` → 실행 스크립트(`__main__`) 폴더에서 위로 `.git`·`.sln`이 있는 폴더 → 실행 스크립트 폴더.
- `source`: 위젯이 속한 가장 가까운 사용자 클래스의 정의 줄(`app/views.py:12 (OrderFrame)`).
- 입력 위젯(Entry·Text·Spinbox·Combobox)은 값 대신 `[TEntry]`, 비밀번호(`show="*"`)는 `[TEntry:password]`.
- 테스트·자동화: `DevReviewOverlay(root, ask_comment=lambda pin: "코멘트")`로 입력 창을 바꿔 끼운다.

## ➕ v3 추가: 라벨 보기 · spec-map
- `Ctrl+Alt+Shift+T` → 이름(`name=`)에 spec ID가 있고 화면에 보이는 위젯마다 파란 테두리 + `SCR01-BTN-SUBMIT · 주문하기` 라벨. 다시 누르면 끈다. 리뷰 모드와 따로 동작. 코드로는 `overlay.show_labels(True)` / `toggle_labels()` / `labels_on`.
- spec-map: `DEV_REVIEW_SPEC_MAP`(파일이 있을 때) → `<project_root>/.review/spec-map.tsv`. 파일 시각이 바뀌면 다시 읽는다. 없으면 라벨은 ID만, 명세에 없는 ID는 회색 `ID ?`(spec-map이 있을 때만).
- 라벨은 위젯 위에 놓이지만 라벨을 누른 클릭은 아래 위젯으로 넘겨준다(좌표로 가장 안쪽 위젯을 찾아 `event_generate`) → 라벨이 켜져 있어도 앱을 그대로 조작할 수 있다.
- 켜져 있을 때만 0.5초마다 위치를 다시 잡는다. 최대 300개, 넘으면 창 왼쪽 아래에 `+N`. 끄면 라벨 위젯과 타이머를 모두 없앤다.
- 핀에 `specLabel`·`specBehavior`가 붙고(Markdown에도), 리뷰 모드 마우스 라벨과 코멘트 창 머리에 라벨·`설계: 동작`이 보인다.
- 제거: 같은 파일 안이라 위 제거 규칙 그대로(추가 작업 없음). 규칙 전체: `spec-labels-and-mentions.md`.

## 제거·검증
- 소스 배포: `dev_review_overlay.py`를 배포 목록에서 뺀다.
- PyInstaller:
```powershell
pyinstaller --name MyApp --exclude-module dev_review_overlay app.py
powershell -ExecutionPolicy Bypass -File <skill>\scripts\check-release-clean.ps1 -Path build\MyApp   # Result: CLEAN
```
  `dist\MyApp.exe` 안의 모듈은 압축돼 있어 검사가 안 된다 → `build\MyApp`(수집된 모듈 목록 `.toc` 포함)을 검사한다. `--exclude-module`을 빼고 빌드한 결과에서는 잡혀야 정상이다.

## 동작 원리
- 모든 위젯의 bindtags 맨 앞에 전용 태그를 끼운다(1초마다 새 위젯도 처리). 리뷰 모드에서 이 태그가 누름·뗌·드래그를 받아 `"break"`를 돌려주므로 위젯 자신·클래스·`bind_all` 핸들러까지 실행되지 않는다.
- 하이라이트는 최상위 창 안에 놓는 얇은 Frame 4개 + 라벨, 알림은 창 안 라벨(포커스를 뺏지 않음), 코멘트 창은 `Toplevel` + `grab_set`.
- 단축키는 클래스 태그와 `bind_all` 양쪽에 걸어 어떤 위젯에 포커스가 있어도 동작한다.

## 함정
- **Canvas 항목 바인딩**(`canvas.tag_bind`)은 막지 못한다 → 캔버스 앱은 리뷰 모드에서 클릭 대신 마우스만 올려 위치를 확인하고, 캔버스 위젯 자체에 핀을 단다(`clickPoint`로 위치 전달).
- **Menu**는 네이티브 메뉴라 건너뛴다.
- **콘솔 인코딩**(Windows cp949): 어댑터는 콘솔에 ASCII만 출력한다. 앱이 한국어를 `print`한다면 `PYTHONIOENCODING=utf-8`.
- 위젯을 `name=` 없이 만들면 `!button3` 같은 자동 이름이라 ID가 없다 → 리뷰할 화면은 이름을 준다.
