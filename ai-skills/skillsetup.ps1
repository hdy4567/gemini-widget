<#
.SYNOPSIS
Registers all skills in ai-skills/ into Antigravity (via ~/.gemini/config/skills.json),
Orca/Codex (~/.agents/skills), and Claude Code (~/.claude/skills).
Antigravity skips Windows directory junctions during directory scans, so it is
registered via skills.json pointing directly to ai-skills/.
#>

$ErrorActionPreference = "Stop"
$SkillsRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

$SkillDirs = Get-ChildItem -Path $SkillsRoot -Directory | Where-Object {
    Test-Path (Join-Path $_.FullName "SKILL.md")
}

if (-not $SkillDirs) {
    Write-Host "No skill directories (containing SKILL.md) found in $SkillsRoot"
    exit 0
}

# 1. Antigravity: register ai-skills/ in ~/.gemini/config/skills.json
$GeminiConfigDir = Join-Path $env:USERPROFILE ".gemini\config"
if (-not (Test-Path $GeminiConfigDir)) {
    New-Item -ItemType Directory -Path $GeminiConfigDir -Force | Out-Null
}

$SkillsJsonPath = Join-Path $GeminiConfigDir "skills.json"
$HomePrefix = $env:USERPROFILE.TrimEnd('\', '/')
if ($SkillsRoot.StartsWith($HomePrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
    $RelPath = $SkillsRoot.Substring($HomePrefix.Length).TrimStart('\', '/') -replace '\\', '/'
    $AntigravityEntryPath = "~/$RelPath"
} else {
    $AntigravityEntryPath = $SkillsRoot -replace '\\', '/'
}

$SkillsConfig = @{ entries = @() }
if (Test-Path $SkillsJsonPath) {
    $RawJson = Get-Content -Path $SkillsJsonPath -Raw -Encoding UTF8
    if ($RawJson.Trim()) {
        $Parsed = $RawJson | ConvertFrom-Json
        $SkillsConfig = @{}
        foreach ($prop in $Parsed.PSObject.Properties) {
            $SkillsConfig[$prop.Name] = $prop.Value
        }
        if (-not $SkillsConfig.ContainsKey("entries") -or $null -eq $SkillsConfig["entries"]) {
            $SkillsConfig["entries"] = @()
        }
    }
}

$ExistingEntries = @($SkillsConfig["entries"])
$AlreadyRegistered = $ExistingEntries | Where-Object {
    $_.path -eq $AntigravityEntryPath -or $_.path -eq ($SkillsRoot -replace '\\', '/')
}

if (-not $AlreadyRegistered) {
    $SkillsConfig["entries"] = $ExistingEntries + @([PSCustomObject]@{ path = $AntigravityEntryPath })
    $SkillsConfig | ConvertTo-Json -Depth 10 | Set-Content -Path $SkillsJsonPath -Encoding UTF8
    Write-Host "[REGISTERED] Antigravity skills.json -> $AntigravityEntryPath"
} else {
    Write-Host "[OK] Already registered in Antigravity skills.json: $AntigravityEntryPath"
}

# Clean up legacy junctions in ~/.gemini/config/skills that point to this repo
$LegacyGeminiSkillsDir = Join-Path $GeminiConfigDir "skills"
if (Test-Path $LegacyGeminiSkillsDir) {
    foreach ($skill in $SkillDirs) {
        $legacyDest = Join-Path $LegacyGeminiSkillsDir $skill.Name
        if (Test-Path $legacyDest) {
            $item = Get-Item $legacyDest -Force
            if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -and ($item.Target -eq $skill.FullName)) {
                cmd /c rmdir "`"$legacyDest`"" | Out-Null
                Write-Host "[CLEANED] Removed ignored Antigravity junction: $legacyDest"
            }
        }
    }
}

# 2. Orca/Codex & Claude Code: link each skill via Windows directory junction
$JunctionRoots = @(
    Join-Path $env:USERPROFILE ".agents\skills"
    Join-Path $env:USERPROFILE ".claude\skills"
)

foreach ($root in $JunctionRoots) {
    if (-not (Test-Path $root)) {
        New-Item -ItemType Directory -Path $root -Force | Out-Null
    }

    foreach ($skill in $SkillDirs) {
        $dest = Join-Path $root $skill.Name
        if (Test-Path $dest) {
            $item = Get-Item $dest -Force
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                if ($item.Target -eq $skill.FullName) {
                    Write-Host "[OK] Already linked: $dest"
                    continue
                }
                cmd /c rmdir "`"$dest`"" | Out-Null
            } else {
                Write-Host "[SKIP] Existing non-junction directory kept: $dest"
                continue
            }
        }
        New-Item -ItemType Junction -Path $dest -Target $skill.FullName | Out-Null
        Write-Host "[LINKED] $dest -> $($skill.FullName)"
    }
}

Write-Host "`nDone! Registered $($SkillDirs.Count) skill(s) for Antigravity (skills.json) and $($JunctionRoots.Count) junction root(s)."
