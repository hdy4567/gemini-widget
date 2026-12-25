# orca-board

Googlebook 홈 화면의 "Orca 브릿지" 위젯(`android/`)에 Orca 보드를 전하는 작은 서비스입니다. Orca가 도는 Linux VM에서 실행하고, 파이썬 표준 라이브러리만 씁니다.

## 설치

1. VM에서 `tools/orca-board/install.sh`를 실행합니다. 사용자 서비스 `orca-board`로 등록되고, VM이 켜질 때 함께 켜집니다. 업데이트할 때도 다시 실행하면 됩니다.
2. Gemini Widgets 앱을 설치하고, 무선 디버깅으로 연결한 VM에서 한 번 연결합니다. 화면에 뜨는 창에서 **연결**을 누릅니다.
   ```bash
   adb shell am start -d "$(python3 ~/.local/share/orca-board/orca_board.py pair)"
   ```
3. 앱의 "Orca" 줄에서 🖥 고정을 누릅니다.

`pair`가 출력하는 주소에는 키가 들어 있습니다. 공유하거나 커밋하지 마세요. 키를 바꾸려면 `~/.local/share/orca-board/key`를 지우고 1번부터 다시 합니다.

## 동작

- `127.0.0.1:7010`에서만 듣습니다. Android가 VM의 포트를 자기 `127.0.0.1`로 넘겨주므로 앱이 바로 닿습니다. 키가 없는 요청과 웹 페이지에서 온 요청은 거절합니다.
- 읽기는 Orca의 유닉스 소켓, 바꾸기는 `orca` 명령을 씁니다.
- 카드를 열면 그 폴더의 대화로 갑니다. 답을 기다리는 대화, 작업 중인 대화, 가장 최근 대화 순으로 고릅니다. `orca worktree activate`는 데스크톱 창만 바꾸므로, 브라우저 창을 바꾸는 요청을 소켓으로 직접 보냅니다. Orca가 꺼져 있으면 Orca만 켜집니다.
- 앱의 요청 하나를 최대 25초 열어 두고, 보드가 달라지면 바로 답합니다.
- **Orca를 켜거나 orca-web-bridge(7000·7001)에 접속하지 않습니다.** 접속만으로 Orca 창이 넘어가 작업이 끊길 수 있습니다.
- Orca가 꺼져 있을 때 넣은 주소는 보관했다가 켜지면 넣습니다.
- 웹 주소와 VM에 있는 경로를 받습니다. 폴더는 그대로 Orca 작업 공간이 되고, 파일과 웹 주소는 주소만 든 작은 폴더를 만들어 넣습니다. 기기의 폴더는 터미널 앱에서 VM과 공유해야 `/mnt/shared`에 보입니다.
- 앱이 혼자 할 수 없는 세 가지는 `adb`로 합니다. VM에 `adb`가 있고 이 기기와 한 번 짝지어져 있어야 하며(`adb pair`), 끝나면 새로 만든 연결을 끊습니다.
  - `/tabs`: Chrome의 열린 탭 제목과 주소. 앱에서 목록을 열거나 탭을 놓을 때만 읽고, 어디에도 저장하지 않습니다.
  - `/arm`: 앱의 `DragPermit`을 실행해, 탭과 앱 아이콘의 끌기도 앱에 알려지게 합니다. 앱이 새로 켜질 때마다 한 번입니다.
  - `/home`: 홈 화면에서 위젯이 있는 자리. 위젯 위에 무언가 올라왔을 때는 위젯이 다른 창에 가려졌는지와, 끌기 시작한 자리에 있는 앱도.
- 주소 카드의 폴더와 키는 `~/.local/share/orca-board`에 있습니다.

## 확인

```bash
cd tools/orca-board && python3 -m unittest   # 테스트
systemctl --user status orca-board           # 상태
```

지우기: `systemctl --user disable --now orca-board`
