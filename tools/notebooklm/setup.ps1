# NotebookLM MCP/CLI setup (idempotent). See tools/notebooklm/README.md
# Usage: powershell -ExecutionPolicy Bypass -File tools\notebooklm\setup.ps1
param(
    [string]$Version = "0.16.10",
    [switch]$SkipClaude
)

$ErrorActionPreference = "Stop"
$ServerName = "gemini-notebook-mcp"
$DisabledGroups = "notebooks_manage,studio,research,sharing,automation"
$DisabledTools = "source_delete,chat_delete,collection_delete"

function Write-Step($msg) { Write-Host "==> $msg" -ForegroundColor Cyan }

# 1. Python 3.11+
Write-Step "Checking Python"
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { throw "Python not found. Install Python 3.11+ first." }
$ver = (& python -c "import sys; print('%d.%d' % sys.version_info[:2])").Trim()
if ([version]$ver -lt [version]"3.11") { throw "Python $ver found; 3.11+ required." }
Write-Host "    Python $ver"

# 2. uv (use 'python -m uv' so PATH does not matter)
Write-Step "Checking uv"
& python -m uv --version 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "    installing uv via pip"
    & python -m pip install --user --quiet uv
    if ($LASTEXITCODE -ne 0) { throw "uv install failed" }
}

# 3. notebooklm-mcp-cli (pinned)
Write-Step "Installing notebooklm-mcp-cli==$Version"
& python -m uv tool install "notebooklm-mcp-cli==$Version"
if ($LASTEXITCODE -ne 0) { throw "uv tool install failed" }
$bin = (& python -m uv tool dir --bin).Trim()
$server = Join-Path $bin "notebooklm-mcp.exe"
$nlm = Join-Path $bin "nlm.exe"
if (-not (Test-Path $server)) { throw "notebooklm-mcp.exe not found in $bin" }
if (($env:PATH -split ";") -notcontains $bin) {
    Write-Warning "$bin is not on PATH. Add it so 'nlm' works in new shells."
}

# 4. Claude Code registration (user scope so every Orca worktree sees it)
if (-not $SkipClaude -and (Get-Command claude -ErrorAction SilentlyContinue)) {
    Write-Step "Registering MCP server '$ServerName' in Claude Code (user scope)"
    & claude mcp get $ServerName *> $null
    if ($LASTEXITCODE -eq 0) {
        & claude mcp remove $ServerName -s user *> $null
    }
    # No '--' separator: Windows PowerShell 5.1 strips it.
    & claude mcp add --scope user $ServerName $server `
        -e "NOTEBOOKLM_DISABLED_GROUPS=$DisabledGroups" `
        -e "NOTEBOOKLM_DISABLED_TOOLS=$DisabledTools"
    if ($LASTEXITCODE -ne 0) { throw "claude mcp add failed" }
} else {
    Write-Host "    Claude Code not found or skipped; see README section 5 for other agents."
}

# 5. Login status
Write-Step "Checking Google login"
& $nlm login --check
if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "NEXT (human): run 'nlm login' and sign in to Google in the browser window." -ForegroundColor Yellow
} else {
    Write-Host "Ready. Try: nlm notebook list --json" -ForegroundColor Green
}
