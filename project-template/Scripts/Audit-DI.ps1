param([string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot))
$ErrorActionPreference = "Stop"

$program = Get-ChildItem $ProjectRoot -Filter "MauiProgram.cs" -Recurse -File |
    Where-Object { $_.FullName -notmatch "\\bin\\|\\obj\\" } |
    Select-Object -First 1

if (-not $program) {
    Write-Host "MauiProgram.cs not found." -ForegroundColor Red
    exit 2
}

function Strip-CSharpComments([string]$Code) {
    $noBlock = [regex]::Replace($Code, '/\*[\s\S]*?\*/', '')
    return [regex]::Replace($noBlock, '//.*$', '', [System.Text.RegularExpressions.RegexOptions]::Multiline)
}

$programCode = Strip-CSharpComments (Get-Content $program.FullName -Raw)
$files = Get-ChildItem $ProjectRoot -Filter "*.cs" -Recurse -File |
    Where-Object { $_.FullName -notmatch "\\bin\\|\\obj\\|\\Tests\\|\\.Tests\\" }

# Include DI registration extension files (e.g. RegisterServices / RegisterViewModels / RegisterViews)
$diRegistrationCode = $programCode
foreach ($cand in $files) {
    if ($cand.FullName -eq $program.FullName) { continue }
    $candCode = Strip-CSharpComments (Get-Content $cand.FullName -Raw)
    if ($candCode -match '\bthis\s+(MauiAppBuilder|IServiceCollection)\b') {
        $diRegistrationCode += "`n" + $candCode
    }
}

# Soft organizational tip if MauiProgram.cs has many inline Add* calls without Register* extension methods
$inlineAddCount = ([regex]::Matches($programCode, '\bServices\s*\.\s*Add(Singleton|Transient|Scoped)\b')).Count
if ($inlineAddCount -ge 4 -and $programCode -notmatch '\.\s*Register(Services|ViewModels|Views|Pages)\s*\(') {
    Write-Host "[DI ORGANIZATION TIP] MauiProgram.cs has $inlineAddCount inline service registrations. Prefer clean MauiAppBuilder extension methods (e.g. builder.RegisterServices().RegisterViewModels().RegisterViews())." -ForegroundColor Cyan
}

$issuesFound = $false

foreach ($file in $files | Where-Object {
    $_.FullName -match "[\\/]Services[\\/]" -or $_.FullName -match "[\\/]ViewModels[\\/]"
}) {
    $name = [IO.Path]::GetFileNameWithoutExtension($file.Name)

    if ($name -match "^I[A-Z]" -or $name -match "BaseViewModel") {
        continue
    }

    $fileCode = Strip-CSharpComments (Get-Content $file.FullName -Raw)
    # Exclude non-DI types: static classes, abstract classes, enums, interfaces, and Exception types
    if ($fileCode -match '\bstatic\s+(?:partial\s+)?class\b' -or
        $fileCode -match '\babstract\s+(?:partial\s+)?class\b' -or
        $fileCode -match '\b(?:public|internal|private|protected)?\s*(?:enum|interface)\s+\w+' -or
        $fileCode -match '\bclass\s+[A-Za-z0-9_]+\s*:[^{]*\b[A-Za-z0-9_.]*Exception\b') {
        continue
    }

    $regPattern = "(?i)\bServices\s*\.\s*Add(Singleton|Transient|Scoped)\s*(<[^>]*\b$([regex]::Escape($name))\b[^>]*>|\([^)]*\b$([regex]::Escape($name))\b)"
    if ($diRegistrationCode -match $regPattern) {
        Write-Host "[OK] $name is registered in DI" -ForegroundColor Green
    }
    else {
        $issuesFound = $true
        Write-Host "[MISSING DI] $name is not registered via Services.Add* in MauiProgram.cs or DI extension methods" -ForegroundColor Yellow
    }

    if ($file.FullName -match "[\\/]ViewModels[\\/]") {
        foreach ($m in [regex]::Matches($fileCode, '\bnew\s+([A-Za-z0-9_]*Service)\s*\(')) {
            $issuesFound = $true
            $svcName = $m.Groups[1].Value
            Write-Host "[DI VIOLATION] $($file.Name) directly instantiates 'new $svcName()'. Inject via constructor instead." -ForegroundColor Red
        }
    }
}

if ($issuesFound) {
    Write-Host "RESULT: CHECK REQUIRED" -ForegroundColor Yellow
    exit 1
}

Write-Host "RESULT: PASS" -ForegroundColor Green
exit 0
