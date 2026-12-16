param(
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot),
    [string]$OutputDir = "",
    [string]$FooterText = "",
    [string]$Author = "",
    [switch]$SkipCovers,
    [switch]$IncludeMockups
)

$ErrorActionPreference = "Stop"

function Find-WorkingPython3 {
    foreach ($candidate in @("python", "python3", "py")) {
        $cmds = @(Get-Command $candidate -CommandType Application -ErrorAction SilentlyContinue)
        foreach ($cmd in $cmds) {
            if ($cmd.Source -match '[\\/]Microsoft[\\/]WindowsApps[\\/]') { continue }
            try {
                if ($candidate -eq "py") {
                    & $cmd.Source -3 -c "import sys; raise SystemExit(0 if sys.version_info[0] >= 3 else 1)" *> $null
                    if ($LASTEXITCODE -eq 0) { return ,@($cmd.Source, "-3") }
                } else {
                    & $cmd.Source -c "import sys; raise SystemExit(0 if sys.version_info[0] >= 3 else 1)" *> $null
                    if ($LASTEXITCODE -eq 0) { return ,@($cmd.Source) }
                }
            } catch {}
        }
    }
    return $null
}

$scriptPath = Join-Path $PSScriptRoot "Export-Docs-Pdfs.py"
if (-not (Test-Path -LiteralPath $scriptPath)) {
    Write-Error "Cannot find Export-Docs-Pdfs.py at: $scriptPath"
    exit 1
}

$pythonSpec = @(Find-WorkingPython3 | Where-Object { $null -ne $_ -and $_ -ne "" })
if ($pythonSpec.Count -eq 0) {
    Write-Error "Python 3 is required to run Export-Docs-Pdfs.py"
    exit 1
}

$pyExe = [string]$pythonSpec[0]
$pyArgs = @()
if ($pythonSpec.Count -gt 1) { $pyArgs += $pythonSpec[1..($pythonSpec.Count - 1)] }
$pyArgs += @($scriptPath, "--project-root", $ProjectRoot)
if ($OutputDir) { $pyArgs += @("--output-dir", $OutputDir) }
if ($FooterText) { $pyArgs += @("--footer-text", $FooterText) }
if ($Author) { $pyArgs += @("--author", $Author) }
if ($SkipCovers) { $pyArgs += "--skip-covers" }
if ($IncludeMockups) { $pyArgs += "--include-mockups" }

& $pyExe @pyArgs
exit $LASTEXITCODE
