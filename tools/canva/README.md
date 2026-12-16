# Canva CLI & MCP 셋업 가이드 (Windows)

새 PC 또는 새 에이전트 세션에서 Canva 작업을 빠르게 시작하기 위한 1분 셋업 가이드입니다.

---

## 1. Canva CLI 설치 및 로그인 (권장 · 바로 동작)

`@canva/cli`는 **Node.js v24+** 및 **npm v11+** 가 필요합니다.

```powershell
# 1) Node.js 설치 확인 (미설치 시 winget으로 설치)
node -v
winget install --id OpenJS.NodeJS --exact --silent --accept-package-agreements --accept-source-agreements

# 2) 현재 PowerShell 세션 PATH 보강 + @canva/cli 설치
# 주의: Windows PowerShell 실행 정책 때문에 npm / canva 대신 npm.cmd / canva.cmd 사용!
$env:PATH = "C:\Program Files\nodejs;$env:APPDATA\npm;$env:PATH"
npm.cmd install -g @canva/cli@latest

# 3) 브라우저 OAuth 로그인 (최초 1회)
canva.cmd login
```

### Windows 트러블슈팅
- **`npm.ps1 cannot be loaded` 오류:** PowerShell 실행 정책 제한이므로 `npm` 대신 **`npm.cmd`**, `canva` 대신 **`canva.cmd`** 를 실행합니다.
- **Canva 인증 확인:** `canva.cmd api users me` 또는 `canva.cmd api design-imports create --dry-run` 으로 로그인 상태를 확인합니다.

---

## 2. Canva MCP 커넥터 (선택)

Antigravity / Orca 세션에서 Canva MCP 툴(`https://mcp.canva.com/mcp`)을 직접 쓰려면:
1. 플러그인 설정 위치: `~/.gemini/config/plugins/canva/mcp_config.json`
2. 전역 MCP 설정 위치: `~/.gemini/config/mcp_config.json`
   ```json
   {
     "mcpServers": {
       "canva": {
         "url": "https://mcp.canva.com/mcp"
       }
     }
   }
   ```
3. 설정 후 Antigravity 앱/CLI의 MCP 커넥터 메뉴에서 OAuth 인증을 완료하고 새 세션을 엽니다.
4. **현재 세션에 Canva MCP가 연결되어 있지 않으면**, 위 1번의 **`canva.cmd` (Canva CLI)** 경로로 즉시 진행하면 됩니다.
