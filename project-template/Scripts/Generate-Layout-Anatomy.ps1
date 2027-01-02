param(
    [Parameter(Mandatory = $true)]
    [string]$Screen,

    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot),
    [string]$Image = "",
    [string]$Zones = "",
    [string]$Mockup = "",
    [ValidateSet("auto", "live", "mockup")]
    [string]$Source = "auto",
    [double]$Density = 1.0,
    [int]$StatusBarPx = 0,
    [string]$Title = "",
    [string]$Output = "",
    [string]$EmitJson = ""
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

$scriptPath = Join-Path $PSScriptRoot "Generate-Layout-Anatomy.py"
if (-not (Test-Path -LiteralPath $scriptPath)) {
    Write-Error "Cannot find Generate-Layout-Anatomy.py at: $scriptPath"
    exit 1
}

$pythonSpec = @(Find-WorkingPython3 | Where-Object { $null -ne $_ -and $_ -ne "" })
if ($pythonSpec.Count -eq 0) {
    Write-Error "Python 3 is required to run Generate-Layout-Anatomy.py"
    exit 1
}

$pyExe = [string]$pythonSpec[0]
$pyArgs = @()
if ($pythonSpec.Count -gt 1) { $pyArgs += $pythonSpec[1..($pythonSpec.Count - 1)] }
$pyArgs += @($scriptPath, "--project-root", $ProjectRoot, "--screen", $Screen, "--source", $Source, "--density", "$Density", "--status-bar-px", "$StatusBarPx")
if ($Image) { $pyArgs += @("--image", $Image) }
if ($Zones) { $pyArgs += @("--zones", $Zones) }
if ($Mockup) { $pyArgs += @("--mockup", $Mockup) }
if ($Title) { $pyArgs += @("--title", $Title) }
if ($Output) { $pyArgs += @("--output", $Output) }
if ($EmitJson) { $pyArgs += @("--emit-json", $EmitJson) }

& $pyExe @pyArgs
exit $LASTEXITCODE
