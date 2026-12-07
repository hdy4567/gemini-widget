<#
.SYNOPSIS
  Fails when review tooling (VisualReviewOverlay / DevReviewOverlay) is found in a release build output.
  Skill: storyboard-to-screen-review2 v3.0.0.

.DESCRIPTION
  Scans every file under -Path byte by byte for the ASCII/UTF-8 and UTF-16LE forms of the markers, so
  minified JS, source maps, .exe/.dll, resources and Electron .asar files are all covered.
  Exit code 0 = clean, 1 = review tooling found.

  Cannot look inside compressed files (.zip .gz .br .7z .nupkg .msi .cab ...): they are listed as NOTE.
  Scan the folder before compression. PyInstaller compresses modules into the exe: scan build\<name>
  (its .toc files list every bundled module) instead of dist.

  Tip: run it on a Debug / dev build once as well. It must report hits there; that proves the scan works.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File check-release-clean.ps1 -Path dist

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File check-release-clean.ps1 -Path bin\Release, obj\Release
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string[]]$Path,
    [string[]]$Pattern = @('VISUAL_REVIEW_OVERLAY_SENTINEL', 'VisualReviewOverlay', 'initVisualReview', 'dev-review-overlay',
        'DevReviewOverlay', 'dev_review_overlay', 'WpfReviewOverlay', 'WinFormsReviewOverlay')
)

$ErrorActionPreference = 'Stop'
$latin1 = [Text.Encoding]::GetEncoding(28591)
$needles = New-Object 'System.Collections.Generic.List[object]'
foreach ($p in $Pattern) {
    $needles.Add([pscustomobject]@{ Key = $p + ' (ascii/utf-8)'; Text = $p })
    $needles.Add([pscustomobject]@{ Key = $p + ' (utf-16)'; Text = $latin1.GetString([Text.Encoding]::Unicode.GetBytes($p)) })
}
$maxLen = 0
foreach ($n in $needles) { if ($n.Text.Length -gt $maxLen) { $maxLen = $n.Text.Length } }
$compressed = @('.zip', '.gz', '.br', '.7z', '.xz', '.bz2', '.zst', '.nupkg', '.snupkg', '.msi', '.cab', '.jar', '.apk', '.aab', '.appx', '.msix', '.appxbundle', '.msixbundle')
$chunkSize = 8MB
$hits = New-Object 'System.Collections.Generic.List[string]'
$notes = New-Object 'System.Collections.Generic.List[string]'
$fileCount = 0
$byteCount = [long]0

foreach ($root in $Path) {
    if (-not (Test-Path -LiteralPath $root)) { throw "Path not found: $root" }
    $full = (Resolve-Path -LiteralPath $root).Path
    if (Test-Path -LiteralPath $full -PathType Leaf) { $files = @(Get-Item -LiteralPath $full -Force) }
    else { $files = @(Get-ChildItem -LiteralPath $full -Recurse -File -Force) }
    foreach ($file in $files) {
        $fileCount++
        $byteCount += $file.Length
        if ($compressed -contains $file.Extension.ToLowerInvariant()) {
            $notes.Add('NOTE  compressed, not inspected: ' + $file.FullName)
            continue
        }
        $foundKeys = @{}
        $stream = [IO.File]::Open($file.FullName, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::ReadWrite)
        try {
            $buffer = New-Object byte[] $chunkSize
            $carry = ''
            while (($read = $stream.Read($buffer, 0, $buffer.Length)) -gt 0) {
                $text = $carry + $latin1.GetString($buffer, 0, $read)
                foreach ($n in $needles) {
                    if (-not $foundKeys.ContainsKey($n.Key) -and $text.IndexOf($n.Text, [StringComparison]::Ordinal) -ge 0) {
                        $foundKeys[$n.Key] = $true
                    }
                }
                $keep = [Math]::Min($text.Length, $maxLen - 1)
                $carry = $text.Substring($text.Length - $keep)
            }
        }
        finally { $stream.Dispose() }
        foreach ($k in $foundKeys.Keys) { $hits.Add(('HIT   {0}   <- {1}' -f $file.FullName, $k)) }
    }
}

Write-Output ('Scanned {0} file(s), {1:N1} MB under: {2}' -f $fileCount, ($byteCount / 1MB), ($Path -join ', '))
foreach ($n in $notes) { Write-Output $n }
if ($fileCount -eq 0) {
    Write-Output 'Result: FAIL - nothing to scan (wrong folder, or the build has not run)'
    exit 1
}
if ($hits.Count -gt 0) {
    foreach ($h in $hits) { Write-Output $h }
    Write-Output ('Result: FAIL - review tooling found in {0} place(s). Check the DEV/DEBUG guard and the build exclusion.' -f $hits.Count)
    exit 1
}
Write-Output 'Result: CLEAN - no review tooling markers found'
exit 0
