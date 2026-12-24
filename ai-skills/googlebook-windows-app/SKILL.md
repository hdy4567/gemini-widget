---
name: googlebook-windows-app
description: >-
  Googlebook의 데비안 VM(윈도우 없음)에서 WinForms·WPF·MFC 앱을 빌드하고 Wine으로 실행해 화면까지 확인하는 스킬.
  두 조건이 모두 맞을 때만 사용한다: (1) 지금 환경이 Googlebook VM이고(`uname -r`에 android),
  (2) 윈도우 전용 UI 프로젝트(UseWPF·UseWindowsForms·UseOfMfc)나 .exe를 빌드·실행·캡처해야 할 때.
  윈도우 PC에서 작업 중이거나 웹·Android·Python·콘솔 .NET 작업, 코드 읽기·리뷰만 할 때는 쓰지 않는다.
---

# Googlebook에서 윈도우 앱 빌드·실행

`<skill>`은 이 파일이 있는 폴더다.

## 1. 먼저 필요한지 확인
```bash
<skill>/scripts/winapp.sh check <프로젝트.csproj|.vcxproj>
```
`do not use this skill`이나 `not needed`가 나오면 여기서 멈추고 평소 방식(`dotnet run` 등)으로 한다.

## 2. 도구가 없으면 설치 (한 번만)
`dotnet: missing`이나 `wine: missing`이면 **내려받기 수백 MB, 디스크 1GB 이상**이라고 알리고 승인을 받은 뒤 실행한다.
```bash
<skill>/scripts/winapp.sh setup
```

## 3. 종류별 방법

| 종류 | 빌드 | 실행 |
|---|---|---|
| WinForms, WPF (.NET 5 이상) | VM | Wine |
| MFC | GitHub 윈도우 서버 | Wine |
| 옛 .NET Framework (4.x 이하) | GitHub 윈도우 서버 | 미확인 |

**WinForms, WPF:** 빌드와 실행을 한 번에 한다. 창을 닫을 때까지 끝나지 않으니 에이전트는 백그라운드로 실행한다.
```bash
<skill>/scripts/winapp.sh run App.csproj
```
스크립트가 하는 일은 아래 두 줄에 Wine 첫 설정(글꼴 등록)을 더한 것이다.
```bash
dotnet publish App.csproj -c Release -r win-x64 --self-contained -p:EnableWindowsTargeting=true -o bin/run/win/x64
wine bin/run/win/x64/App.exe
```

**MFC:** VM에서 빌드할 수 없으니, 프로젝트에 빌드·캡처 파일을 만들어 GitHub 윈도우 서버에 맡긴다.
1. `.github/workflows/mfc-build.yml`이 없으면 `references/mfc-build.yml`을 그 위치에 복사한다. 이미 있으면 그대로 쓴다.
2. 앱에서 확인할 키와 클릭을 `STEPS`에 적는다. 단계마다 진짜 윈도우 화면이 한 장씩 찍힌다.
3. 수동 실행 버튼은 이 파일이 기본 브랜치에 있어야 나온다. push와 병합은 사용자 승인을 받는다.
4. 실행하고 exe와 캡처를 받는다. 캡처는 직접 열어 확인하고, 더 만져 볼 때는 exe를 Wine으로 켠다.
```bash
gh workflow run mfc-build.yml && gh run watch
gh run download -n mfc -D out          # exe
gh run download -n mfc-shots -D shots  # 캡처
<skill>/scripts/winapp.sh run out/App.exe
```

## 4. 확인하고 보고
- 창이 떴다는 것만으로 성공이라 하지 않는다. 주요 버튼을 하나 이상 눌러 보고 화면을 캡처한다.
- Wine은 진짜 윈도우가 아니다. 제출·배포 전에는 GitHub `windows-latest`나 윈도우 PC에서 한 번 더 확인한다.
- 안 되는 것: Visual Studio 디자이너와 F5 디버깅, PLC 툴, USB 드라이버가 필요한 프로그램. 이때는 원격 윈도우를 권한다.

## 5. 문제 해결

| 증상 | 원인과 해결 |
|---|---|
| WPF 한글이 □로 나오거나 `TypefaceMap` 오류로 종료 | 글꼴이 Wine 레지스트리에 없음. `rm -r ~/.local/share/winapp/prefix` 후 다시 `run` |
| `SQLite.Interop.dll`을 찾을 수 없음 | `mscoree`가 꺼짐. `WINEDLLOVERRIDES`에 `mscoree=`를 넣지 않는다 |
| `Font '?' cannot be found` | 기본 글꼴 없음. `setup`을 다시 실행 |
| MFC 앱이 `mfc140u.dll`을 찾음 | `/p:UseOfMfc=Static`으로 다시 빌드 |
| `winebth`, `ntlm_auth` 오류 줄 | 블루투스·NTLM 안내일 뿐이라 무시해도 됨 |

## 확인한 범위 (2026-12-24)
GitHub의 데비안 13 컨테이너, Wine 10.0, .NET SDK 10에서 확인했다. **Googlebook VM에서는 아직 실행하지 않았다.**
- WinForms: `Moble_Proj01` (지도, SQLite, ONNX) 실행
- WPF: 시험용 창 하나. 한글, 버튼 클릭, DataGrid, 그라데이션
- MFC: `Simplemfc_Test`를 GitHub 윈도우에서 빌드·캡처(메뉴 열기, 클릭)하고, Wine에서 창과 한글 메뉴 표시
