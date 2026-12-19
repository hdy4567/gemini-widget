# ✨ Gemini Floating Widget (Web REST API Integration)

윈도우 바탕화면에서 간편하게 사용할 수 있는 4:3 비율의 Gemini 퀵 플로팅 위젯입니다.

## 📌 주요 특징
1. **진짜 Web REST API 기반 연동 (Real Web API Integration):**
   - OS 창 핸들 시뮬레이션의 한계를 극복하고, Google Gemini Web REST API(`gemini-2.5-flash`)와 직접 HTTPS 통신.
   - 실제 HTTP 상태 코드, JSON 응답 객체, 토큰 사용량을 직접 관측·검증.
   - 응답 수신 시 위젯 옆에 깔끔한 **AI 답변 팝업 카드**를 띄워 실시간 답변 확인 및 원클릭 복사 제공.
2. **4:3 비율 데스크톱 위젯:** 320x240 해상도로 화면 구석에 깔끔하게 배치.
3. **상단 컨트롤 및 API 설정:**
   - `🔑` 버튼: Gemini API 키 등록 대화상자 (Google AI Studio 무료 키 링크 포함).
   - `📌` 버튼: '항상 위(Always on Top)' 토글.
   - `—` / `✕` 버튼: 트레이로 숨기기 (카카오톡 스타일).
4. **제로-리크(Zero-leak) 오버레이 플레이스홀더:**
   - 텍스트 입력창 버퍼에 가짜 텍스트를 넣지 않고 투명 오버레이로 처리하여, 플레이스홀더 잔여 문자(`ge` 등) 누출 버그 원천 차단.
5. **밀리초 단위 실시간 파일 로깅:**
   - 모든 사용자 입력, API 요청, 응답 객체 수신 과정이 `gemini_widget.log`에 실시간 기록.

## 🚀 실행 방법
- **전체 실행:** `run_all.vbs` 더블 클릭 (위젯 4개를 콘솔 창 없이 백그라운드로 실행)
- **배치 파일 실행:** `run.bat` 더블 클릭 (검은색 콘솔 창 없이 백그라운드 위젯으로 실행)
- **파이썬 직접 실행:**
  ```bash
  python widget.py
  ```

## 📐 초기 배치
- 저장된 위치가 없는 새 컴퓨터에서는 `default_layout.json`의 배치로 뜹니다. 위젯 간 간격은 유지하고, 묶음 전체를 화면 크기에 비례한 위치에 놓습니다.
- 위젯을 옮기거나 크기를 바꾸면 `default_layout.json`도 자동으로 갱신됩니다. 커밋·푸시하면 다른 컴퓨터에서 같은 배치로 시작합니다.
- 이미 위치가 저장된 컴퓨터에서는 그 컴퓨터의 위치가 우선합니다.

## 🧪 테스트 실행
```bash
python -m unittest -v test_widget.py test_api_client.py test_observer.py
```
