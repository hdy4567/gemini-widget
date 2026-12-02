<#
.SYNOPSIS
Registers all skills in ai-skills/ into Antigravity, Orca/Codex, and Claude Code
using Windows directory junctions so edits in this repo sync immediately.
#>

$ErrorActionPreference = "Stop"
$SkillsRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

$TargetRoots = @(
    Join-Path $env:USERPROFILE ".gemini\config\skills"
    Join-Path $env:USERPROFILE ".agents\skills"
    Join-Path $env:USERPROFILE ".claude\skills"
)

$SkillDirs = Get-ChildItem -Path $SkillsRoot -Directory | Where-Object {
    Test-Path (Join-Path $_.FullName "SKILL.md")
}

if (-not $SkillDirs) {
    Write-Host "No skill directories (containing SKILL.md) found in $SkillsRoot"
    exit 0
}

foreach ($root in $TargetRoots) {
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

Write-Host "`nDone! Registered $($SkillDirs.Count) skill(s) across $($TargetRoots.Count) agent roots."
