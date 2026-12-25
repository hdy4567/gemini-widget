# orca-governor

AI가 명령을 실행하기 직전에 "지금 컴퓨터 괜찮아?"를 묻고, 정해진 규칙대로 **실행 / 코어 줄이기 / 기다리기 / 막기**를 정합니다.
Claude와 안티그래비티(`agy`)의 훅에서 잠깐 실행되고, 계속 떠 있는 프로그램은 없습니다.

설치·업데이트: `python3 tools/orca-governor/governor.py install` (Linux VM에서). `~/.local/share/orca-governor`에 복사하고 두 AI의 설정에 훅을 더합니다. 다른 훅은 그대로 둡니다.

| 하고 싶은 것 | 명령 (`python3 ~/.local/share/orca-governor/governor.py …`) |
|---|---|
| 상태 보기 | `status` |
| 쓸모가 있었는지 보기 | `report` |
| 기록만 하고 개입하지 않기 | `watch` |
| 잠깐 끄기 / 켜기 | `off` / `on` |
| 규칙 파일 바꾸기 | `rules <파일>` |
| 완전히 떼어내기 | `uninstall` 후 `~/.local/share/orca-governor`와 `~/.local/state/orca-governor` 삭제 |

- **규칙**: 설치된 폴더의 `rules/googlebook.toml` — 라벨 `googlebook - (로직 임시)`. 숫자와 답은 모두 여기 있고, 고치면 다음 명령부터 적용됩니다. 다시 설치해도 고친 규칙은 남고, 저장소의 `version`이 더 높을 때만 바뀝니다.
- **대상**: 빌드·테스트 같은 무거운 명령과 기기 화면을 건드리는 명령. 나머지는 그대로 지나갑니다. 실행하는 스크립트 안도 한 단계 들여다봅니다.
- **코어 줄이기**: 그 명령의 셸만 `taskset`으로 앞쪽 코어에 묶습니다. 모든 AI가 같은 코어를 나눠 씁니다. 명령 안에서 `taskset`을 다시 쓰면 풀립니다.
- **기록**: `~/.local/state/orca-governor/log.jsonl`. 명령 내용은 적지 않습니다.
- **못 하는 것**: 이미 실행 중인 명령은 늦추지 못합니다. 이름을 모르는 무거운 명령은 알아보지 못합니다.
- **화면을 건드리는 명령**은 `adb connect`를 따로 먼저 해 두어야 통과합니다.
- 테스트: `cd tools/orca-governor && python3 -m unittest`

## 2026-12-25 측정
안드로이드가 작은 질문에 답하는 시간(중간값). 쉴 때도 25~66ms로 오르내립니다.

| VM이 하는 일 | 제한 없음 | 4코어 | 2코어 | 1코어 |
|---|---|---|---|---|
| Kotlin 빌드 | 26, 26 ms | 27, 26 ms | 24 ms | - |
| 모든 코어를 꽉 채움 | 65, 68 ms | 27, 26 ms | - | 21, 21 ms |
