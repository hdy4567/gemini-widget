<#
.SYNOPSIS
  Compares the spec IDs in SCREEN-SPEC.md with the IDs written in source code (web and desktop forms).
  Skill: storyboard-to-screen-review2 v3.0.0.

.DESCRIPTION
  Spec IDs look like SCR01-BTN-SUBMIT or CMN-HDR-MAIN (references/review-contract.md section 1).
  These source forms all count as the same ID (section 2):
    data-spec-id="SCR01-BTN-SUBMIT"   AutomationProperties.AutomationId="SCR01-BTN-SUBMIT"
    Name = "SCR01_BTN_SUBMIT"         IDC_SCR01_BTN_SUBMIT         name="scr01_btn_submit"
  MISSING (in the spec, not in the source) fails the check (exit 1).
  ORPHAN (in the source, not in the spec) is only a warning.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File check-spec-ids.ps1 -Spec SCREEN-SPEC.md -Source src

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File check-spec-ids.ps1 -Spec docs\SCREEN-SPEC.md -Source MyApp, Shared
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Spec,
    [Parameter(Mandatory = $true)][string[]]$Source,
    [string[]]$Extension = @('.html', '.htm', '.js', '.jsx', '.mjs', '.cjs', '.ts', '.tsx', '.vue', '.svelte', '.astro',
        '.cshtml', '.razor', '.xaml', '.axaml', '.cs', '.vb', '.cpp', '.cc', '.cxx', '.c', '.h', '.hpp', '.rc',
        '.py', '.pyw', '.dart', '.kt', '.java', '.swift', '.ui', '.qml'),
    [string[]]$ExcludeDir = @('node_modules', '.git', 'dist', 'build', 'out', 'bin', 'obj', '.next', '.nuxt',
        '.svelte-kit', '.output', 'coverage', '.review', '.vs', 'x64', 'x86', 'Debug', 'Release', '__pycache__',
        '.venv', 'venv', 'packages')
)

$ErrorActionPreference = 'Stop'
$specPattern = '(?<![A-Za-z0-9_-])(?:SCR\d{2,3}|CMN)-[A-Z0-9]+(?:-[A-Z0-9]+)+(?![A-Za-z0-9_-])'
$sourcePattern = '(?i)(?<![A-Za-z0-9])(?:SCR\d{2,3}|CMN)[-_][A-Z0-9]+(?:[-_][A-Z0-9]+)+'

$extSet = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
foreach ($e in $Extension) { [void]$extSet.Add($e) }
$skipSet = New-Object 'System.Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
foreach ($d in $ExcludeDir) { [void]$skipSet.Add($d) }

function Get-SourceFile([string]$root) {
    $stack = New-Object 'System.Collections.Generic.Stack[string]'
    $stack.Push($root)
    while ($stack.Count -gt 0) {
        $dir = $stack.Pop()
        try { $subDirs = [IO.Directory]::GetDirectories($dir) } catch { continue }
        foreach ($s in $subDirs) {
            if (-not $skipSet.Contains([IO.Path]::GetFileName($s))) { $stack.Push($s) }
        }
        try { $files = [IO.Directory]::GetFiles($dir) } catch { continue }
        foreach ($f in $files) {
            if ($extSet.Contains([IO.Path]::GetExtension($f))) { $f }
        }
    }
}

if (-not (Test-Path -LiteralPath $Spec -PathType Leaf)) { throw "Spec file not found: $Spec" }
$specText = [IO.File]::ReadAllText((Resolve-Path -LiteralPath $Spec).Path)
$specIds = New-Object 'System.Collections.Generic.SortedSet[string]' ([StringComparer]::Ordinal)
foreach ($m in [regex]::Matches($specText, $specPattern)) { [void]$specIds.Add($m.Value) }

$found = @{}
$fileCount = 0
$baseDir = (Get-Location).Path
foreach ($src in $Source) {
    if (-not (Test-Path -LiteralPath $src)) { throw "Source path not found: $src" }
    $full = (Resolve-Path -LiteralPath $src).Path
    $files = if (Test-Path -LiteralPath $full -PathType Leaf) { @($full) } else { @(Get-SourceFile $full) }
    foreach ($f in $files) {
        $fileCount++
        $text = [IO.File]::ReadAllText($f)
        $matches2 = [regex]::Matches($text, $sourcePattern)
        if ($matches2.Count -eq 0) { continue }
        $newlines = @([regex]::Matches($text, "`n") | ForEach-Object { $_.Index })
        $rel = $f
        if ($f.StartsWith($baseDir + '\', [StringComparison]::OrdinalIgnoreCase)) { $rel = $f.Substring($baseDir.Length + 1) }
        foreach ($m in $matches2) {
            $id = $m.Value.ToUpperInvariant().Replace('_', '-')
            if ($found.ContainsKey($id)) { continue }
            $line = 1
            foreach ($nl in $newlines) { if ($nl -lt $m.Index) { $line++ } else { break } }
            $found[$id] = $rel + ':' + $line
        }
    }
}

$missing = @($specIds | Where-Object { -not $found.ContainsKey($_) })
$orphans = @($found.Keys | Where-Object { -not $specIds.Contains($_) } | Sort-Object)

Write-Output ('Spec IDs: {0}   source files scanned: {1}   IDs found in source: {2}' -f $specIds.Count, $fileCount, $found.Count)
if ($missing.Count -gt 0) {
    Write-Output ('MISSING ({0}) - in the spec, not in the source:' -f $missing.Count)
    foreach ($id in $missing) { Write-Output ('  ' + $id) }
}
if ($orphans.Count -gt 0) {
    Write-Output ('ORPHAN ({0}) - in the source, not in the spec (warning):' -f $orphans.Count)
    foreach ($id in $orphans) { Write-Output ('  {0}   {1}' -f $id, $found[$id]) }
}
if ($specIds.Count -eq 0) {
    Write-Output 'Result: FAIL - no spec IDs (SCR01-BTN-SUBMIT form) found in the spec file'
    exit 1
}
if ($missing.Count -gt 0) {
    Write-Output 'Result: FAIL'
    exit 1
}
if ($orphans.Count -gt 0) { Write-Output 'Result: PASS (with orphan warnings)' } else { Write-Output 'Result: PASS' }
exit 0
