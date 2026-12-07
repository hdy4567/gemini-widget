# STM32F446RE + Local AI/RAG Hardware Agent Reference

이 디렉토리는 실제 동작하는 **STM32F446RE** 펌웨어 프로젝트와 로컬 AI/RAG 하드웨어 에이전트 브릿지(`tools/hw_agent`) 레퍼런스입니다.

> **참고**: 로컬 AI 모델 가중치 파일(`.gguf`, `.bin` 등)은 GitHub 파일 크기 제한(100MB)으로 인해 포함되지 않았습니다. 아래 안내에 따라 AI 에이전트 또는 개발자가 로컬 환경에서 모델을 다운로드해 연결할 수 있습니다.

---

## 1. AI 에이전트용 원큐 세팅 가이드 (Quick Setup for AI Agents)

상대편 AI 에이전트는 아래 순서대로 실행하여 환경을 구성할 수 있습니다:

### A. STM32 펌웨어 빌드 & 플래싱
1. **필수 도구**: `arm-none-eabi-gcc`, `cmake`, `ninja`, `STM32_Programmer_CLI` (STM32CubeIDE / CubeCLT 포함)
2. **빌드**:
   ```powershell
   cmake --preset Debug
   cmake --build --preset Debug
   ```
3. **플래싱**:
   ```powershell
   ./flash.ps1
   ```

### B. 로컬 AI + RAG 브릿지 (`tools/hw_agent`) 세팅
1. **Python 환경**: Python 3.10+
2. **로컬 LLM 런타임 (Ollama 권장)**:
   ```powershell
   # Ollama 설치 후 경량 코딩/임베디드 모델 다운로드 예시
   ollama pull qwen2.5-coder:7b
   # 또는
   ollama pull llama3.1:8b
   ```
3. **실행**:
   ```powershell
   python tools/hw_agent/cli.py
   ```

---

## 2. 디렉토리 구성
- `Sources/`: STM32F446RE C 소스 (`main.c`, `syscalls.c`, `sysmem.c`)
- `Startup/`: 스타트업 어셈블리 (`startup_stm32f446retx.s`)
- `CMakeLists.txt`, `CMakePresets.json`, `cubeide-gcc.cmake`, `STM32F446RETX_FLASH.ld`: CMake + GCC 빌드 설정
- `flash.ps1`: ST-Link 플래싱 스크립트
- `tools/hw_agent/`: STM32 레퍼런스 RAG 및 에이전트 브릿지 (`core/`, `providers/`, `agent_bridge.py`, `cli.py`)
