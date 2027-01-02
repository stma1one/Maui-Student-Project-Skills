param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("Project", "Codex", "ClaudeCode")]
    [string] $Target,

    [string] $ProjectPath = ".",

    [switch] $Upgrade,

    [switch] $InstallLearningBookDependencies,

    [Alias("NoDevFlow")]
    [switch] $SkipDevFlow,

    [Alias("NoCli", "SkipDevFlowCli")]
    [switch] $SkipCli
)

$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$packageRoot = Split-Path -Parent $scriptDir
$skillSource = Join-Path $packageRoot "skills\maui-k12-baton-workflow"
$templateRoot = Join-Path $packageRoot "project-template"
$companionSource = Join-Path $packageRoot "companion-skills\maui-step-guide-author\skills\maui-step-guide-author"
$versionFilePath = Join-Path $packageRoot "VERSION"
$packageVersion = if (Test-Path $versionFilePath) { (Get-Content -LiteralPath $versionFilePath -Raw -Encoding UTF8).Trim() } else { "unknown" }

if (-not (Test-Path $skillSource)) {
    throw "Cannot find skill source: $skillSource"
}

function Get-MajorVersion([string]$Ver) {
    if ($Ver -match '^(\d+)\.') {
        return [int]$Matches[1]
    }
    return -1
}

function Report-UpgradeTransition([string]$SkillsDir, [string]$NewVersion, [bool]$IsUpgrade) {
    $installedVersionFile = Join-Path $SkillsDir ".installed-version"
    $oldVersion = $null
    if (Test-Path $installedVersionFile) {
        $oldVersion = (Get-Content -LiteralPath $installedVersionFile -Raw -Encoding UTF8).Trim()
    }

    if (-not [string]::IsNullOrWhiteSpace($oldVersion)) {
        if ($oldVersion -eq $NewVersion) {
            Write-Host "MAUI K12 Baton Workflow version: v$NewVersion (already at v$oldVersion)" -ForegroundColor Cyan
        }
        else {
            Write-Host "Upgrading MAUI K12 Baton Workflow: v$oldVersion -> v$NewVersion" -ForegroundColor Cyan
            $oldMajor = Get-MajorVersion $oldVersion
            $newMajor = Get-MajorVersion $NewVersion
            if ($oldMajor -ge 0 -and $newMajor -gt $oldMajor) {
                Write-Host "[MAJOR UPGRADE WARNING] Upgrading from v$oldVersion to v$NewVersion crosses a MAJOR version boundary. Review CHANGELOG.md ('### Teacher Upgrade Action') and VERSIONING.md for required migration steps." -ForegroundColor Yellow
            }
        }
    }
    elseif ($IsUpgrade) {
        Write-Host "Upgrading MAUI K12 Baton Workflow: (pre-1.6.0 / unknown) -> v$NewVersion" -ForegroundColor Cyan
    }
}

function Write-InstalledVersion([string]$SkillsDir, [string]$NewVersion) {
    New-Item -ItemType Directory -Force -Path $SkillsDir | Out-Null
    $installedVersionFile = Join-Path $SkillsDir ".installed-version"
    [System.IO.File]::WriteAllText($installedVersionFile, "$NewVersion`n", (New-Object System.Text.UTF8Encoding($false)))
    Write-Host "Recorded installed version ($NewVersion) in: $installedVersionFile"
}

function Replace-DirectoryClean($Source, $Destination, [bool]$ExcludeEvals = $false) {
    if (Test-Path $Destination) {
        Remove-Item -LiteralPath $Destination -Recurse -Force
    }
    New-Item -ItemType Directory -Force -Path $Destination | Out-Null
    Get-ChildItem -Path $Source | ForEach-Object {
        if ($ExcludeEvals -and $_.Name -eq "evals") {
            return
        }
        Copy-Item -LiteralPath $_.FullName -Destination $Destination -Recurse -Force
    }
}

function Copy-FileIfMissing($Source, $Destination) {
    if (Test-Path $Destination) {
        Write-Host "Preserved existing file: $Destination"
        return
    }

    $parent = Split-Path -Parent $Destination
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
    Copy-Item -LiteralPath $Source -Destination $Destination
    Write-Host "Created: $Destination"
}

function Get-Sha256Hex([string]$FilePath) {
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        $bytes = [System.IO.File]::ReadAllBytes($FilePath)
        return ([System.BitConverter]::ToString($sha.ComputeHash($bytes))).Replace("-", "")
    }
    finally {
        $sha.Dispose()
    }
}

function Install-OrUpgradeAgentsMd($Source, $Destination, [bool]$IsUpgrade) {
    if (-not (Test-Path $Destination)) {
        Copy-Item -LiteralPath $Source -Destination $Destination
        Write-Host "Created: $Destination"
        return
    }

    $srcHash = Get-Sha256Hex $Source
    $dstHash = Get-Sha256Hex $Destination
    if ($srcHash -eq $dstHash) {
        Write-Host "AGENTS.md is already up to date."
        return
    }

    $newPath = "$Destination.new"
    Copy-Item -LiteralPath $Source -Destination $newPath -Force
    Write-Host "NOTICE: Existing AGENTS.md differs from package template. Wrote updated template to: $newPath" -ForegroundColor Yellow
}

function Sync-ProjectScripts($TemplateScriptsDir, $CompanionScriptsDir, $DestinationDir, [bool]$IsUpgrade) {
    New-Item -ItemType Directory -Force -Path $DestinationDir | Out-Null

    Get-ChildItem -Path $TemplateScriptsDir -File | ForEach-Object {
        $destFile = Join-Path $DestinationDir $_.Name
        if (-not (Test-Path $destFile)) {
            Copy-Item -LiteralPath $_.FullName -Destination $destFile
            Write-Host "Installed script: $destFile"
        }
        elseif ($IsUpgrade) {
            Copy-Item -LiteralPath $_.FullName -Destination $destFile -Force
            Write-Host "Upgraded script: $destFile"
        }
        else {
            $srcHash = Get-Sha256Hex $_.FullName
            $dstHash = Get-Sha256Hex $destFile
            if ($srcHash -ne $dstHash) {
                Write-Host "NOTICE: Script '$($_.Name)' differs from package version. Re-run with -Upgrade to overwrite." -ForegroundColor Yellow
            }
        }
    }

    # Ensure canonical Python tools from companion skill are synced when upgrading or missing
    $toolMap = @{
        "generate_book_pdf.py" = "Generate-Learning-Book-Pdf.py"
        "export_docs_pdfs.py" = "Export-Docs-Pdfs.py"
        "generate_layout_anatomy.py" = "Generate-Layout-Anatomy.py"
        "capture_mockup_blocks.py" = "Capture-Mockup-Blocks.py"
        "validate_learning_book.py" = "Validate-Learning-Book.py"
        "validate_bagrut_compliance.py" = "Validate-Bagrut-Compliance.py"
        "generate_architecture_diagrams.py" = "Generate-Architecture-Diagrams.py"
        "ensure_maui_devflow.py" = "Ensure-Maui-DevFlow.py"
        "ensure_test_project.py" = "Ensure-Test-Project.py"
        "validate_tests.py" = "Validate-Tests.py"
        "requirements-learning-book.txt" = "Learning-Book-Requirements.txt"
    }
    foreach ($entry in $toolMap.GetEnumerator()) {
        $srcTool = Join-Path $CompanionScriptsDir $entry.Key
        $dstTool = Join-Path $DestinationDir $entry.Value
        if (Test-Path $srcTool) {
            Copy-Item -LiteralPath $srcTool -Destination $dstTool -Force
        }
    }
}

function Copy-CompanionSkill($Destination, [bool]$ExcludeEvals = $false) {
    if (Test-Path $companionSource) {
        Replace-DirectoryClean $companionSource $Destination $ExcludeEvals
        Write-Host "Installed companion skill: maui-step-guide-author"
    }
}

if ($Target -eq "Project") {
    New-Item -ItemType Directory -Force -Path $ProjectPath | Out-Null
    $resolvedProject = (Resolve-Path $ProjectPath).Path

    Install-OrUpgradeAgentsMd (Join-Path $templateRoot "AGENTS.md") (Join-Path $resolvedProject "AGENTS.md") $Upgrade.IsPresent

    $projectAgents = Join-Path $resolvedProject ".agents"
    $projectSkillsDir = Join-Path $projectAgents "skills"
    $projectSkillDest = Join-Path $projectSkillsDir "maui-k12-baton-workflow"
    $projectTemplateDest = Join-Path $projectAgents "templates"
    $projectLearningDest = Join-Path $resolvedProject "Learning"
    $projectScriptsDest = Join-Path $resolvedProject "Scripts"

    Report-UpgradeTransition $projectSkillsDir $packageVersion $Upgrade.IsPresent

    Replace-DirectoryClean $skillSource $projectSkillDest $true
    Replace-DirectoryClean (Join-Path $templateRoot ".agents\templates") $projectTemplateDest
    Copy-CompanionSkill (Join-Path $projectSkillsDir "maui-step-guide-author") $true
    Write-InstalledVersion $projectSkillsDir $packageVersion

    Sync-ProjectScripts (Join-Path $templateRoot "Scripts") (Join-Path $companionSource "scripts") $projectScriptsDest $Upgrade.IsPresent

    New-Item -ItemType Directory -Force -Path $projectAgents | Out-Null
    Copy-FileIfMissing (Join-Path $templateRoot ".agents\MAUI-Agent-Mode.json") (Join-Path $projectAgents "MAUI-Agent-Mode.json")

    foreach ($subDir in @("Learning", "Learning\Guides", "Learning\Mockups", "Learning\Images", "Learning\Diagrams")) {
        New-Item -ItemType Directory -Force -Path (Join-Path $resolvedProject $subDir) | Out-Null
    }
    # Create Docs/Guides and Docs/Diagrams inside the MAUI app project directory (alongside Views/, ViewModels/, etc.)
    $mauiProjectDir = $resolvedProject
    $csprojFiles = Get-ChildItem -Path $resolvedProject -Filter "*.csproj" -Recurse -File -ErrorAction SilentlyContinue |
        Where-Object {
            $_.FullName -notmatch '[\\/](bin|obj|\.git|\.vs|\.idea|\.agents|\.claude|node_modules|Scripts|Learning|project-template|companion-skills)[\\/]' -and
            $_.BaseName -notmatch '(?i)(\.tests|test)$'
        } | Sort-Object FullName
    foreach ($cp in $csprojFiles) {
        $cpText = Get-Content -LiteralPath $cp.FullName -Raw -ErrorAction SilentlyContinue
        if ($cpText -match '<UseMaui>true</UseMaui>|Microsoft\.Maui\.Controls') {
            $mauiProjectDir = $cp.DirectoryName
            break
        }
    }
    foreach ($docsSub in @("Docs", "Docs\Guides", "Docs\Diagrams")) {
        New-Item -ItemType Directory -Force -Path (Join-Path $mauiProjectDir $docsSub) | Out-Null
    }
    Copy-FileIfMissing (Join-Path $templateRoot "Learning\Current-Phase.md") (Join-Path $projectLearningDest "Current-Phase.md")
    Copy-FileIfMissing (Join-Path $templateRoot "Learning\Student-Mastery.md") (Join-Path $projectLearningDest "Student-Mastery.md")
    Copy-FileIfMissing (Join-Path $templateRoot "Learning\MAUI-Learning-Book.md") (Join-Path $projectLearningDest "MAUI-Learning-Book.md")
    Copy-FileIfMissing (Join-Path $templateRoot "Learning\Bagrut-Compliance.md") (Join-Path $projectLearningDest "Bagrut-Compliance.md")
    Copy-FileIfMissing (Join-Path $templateRoot "Learning\AI-And-External-Code-Attribution.md") (Join-Path $projectLearningDest "AI-And-External-Code-Attribution.md")
    Copy-FileIfMissing (Join-Path $templateRoot "Learning\Test-Documentation.md") (Join-Path $projectLearningDest "Test-Documentation.md")

    $ensureTests = Join-Path $projectScriptsDest "Ensure-Test-Project.ps1"
    if (Test-Path $ensureTests) {
        & $ensureTests -ProjectRoot $resolvedProject
    }

    $learningBookSetup = Join-Path $projectScriptsDest "Setup-Learning-Book.ps1"
    if (Test-Path $learningBookSetup) {
        $setupArguments = @{ ProjectRoot = $resolvedProject }
        if ($InstallLearningBookDependencies) {
            $setupArguments.InstallMissing = $true
        }

        & $learningBookSetup @setupArguments
    }

    $ensureDevFlow = Join-Path $projectScriptsDest "Ensure-Maui-DevFlow.ps1"
    if ($SkipDevFlow) {
        Write-Host "[SKIP] MAUI DevFlow automatic injection skipped (-SkipDevFlow)." -ForegroundColor Yellow
    }
    elseif (Test-Path $ensureDevFlow) {
        $devFlowArgs = @{ ProjectRoot = $resolvedProject }
        if ($Upgrade) {
            $devFlowArgs.Upgrade = $true
        }
        if ($SkipCli) {
            $devFlowArgs.SkipCli = $true
        }
        & $ensureDevFlow @devFlowArgs
    }

    Write-Host "Installed MAUI K12 Baton Workflow (v$packageVersion) into project: $resolvedProject" -ForegroundColor Green
    return
}

if ($Target -eq "Codex") {
    $skillsDir = Join-Path $env:USERPROFILE ".codex\skills"
    $dest = Join-Path $skillsDir "maui-k12-baton-workflow"
    Report-UpgradeTransition $skillsDir $packageVersion $Upgrade.IsPresent
    Replace-DirectoryClean $skillSource $dest
    Copy-CompanionSkill (Join-Path $skillsDir "maui-step-guide-author")
    Write-InstalledVersion $skillsDir $packageVersion
    Write-Host "Installed Codex skill (v$packageVersion): $dest"
    return
}

if ($Target -eq "ClaudeCode") {
    $skillsDir = Join-Path $env:USERPROFILE ".claude\skills"
    $dest = Join-Path $skillsDir "maui-k12-baton-workflow"
    Report-UpgradeTransition $skillsDir $packageVersion $Upgrade.IsPresent
    Replace-DirectoryClean $skillSource $dest
    Copy-CompanionSkill (Join-Path $skillsDir "maui-step-guide-author")
    Write-InstalledVersion $skillsDir $packageVersion
    Write-Host "Installed Claude Code skill (v$packageVersion): $dest"
    Write-Host "Also copy CLAUDE.md or project-template\AGENTS.md into the target project root."
    return
}
