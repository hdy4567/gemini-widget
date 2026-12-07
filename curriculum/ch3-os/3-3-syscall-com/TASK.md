# ③ 네이티브 시스템 콜 & COM 경계

> Ch 3. OS (커널 경계) · 실습 언어: C# · 훈련: `/train-grill-me-v2` (기본 모드 D 백지 설계 → 마지막에 F 코드 디펜스)

## 목표
C#에서 Win32 API를 직접 부르고, COM 객체를 다룰 때의 규칙을 익힌다.

## 핵심 키워드
P/Invoke, DllImport/LibraryImport, Marshal, GetLastError, COM 참조(키오스크 WMPLib)

## 실습 과제
user32의 MessageBox·GetForegroundWindow, kernel32의 GetTickCount64를 P/Invoke로 부른다. 실패하는 호출에서 오류 코드를 읽는다.

## 입력 · 출력 · 예외 (D 모드 역질문의 답)
| 구분 | 내용 |
|---|---|
| 입력 | API 시그니처 |
| 출력 | 반환 값, 오류 코드 |
| 예외 | 구조체 레이아웃이 틀리면? |

## 졸업 질문 (F 모드)
- 키오스크가 dotnet build로 안 되고 MSBuild로만 빌드되던 이유(COM 참조)는?

## 내 코드 위치
`practice/` 폴더에 직접 작성한다. (AI는 이 폴더에 코드를 쓰지 않는다)

## 기록
- 시작일:
- 졸업일:
- 약한 개념:
