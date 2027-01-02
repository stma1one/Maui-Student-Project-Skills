param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("Project", "Codex", "ClaudeCode")]
    [string] $Target,

    [string] $ProjectPath = ".",

    [switch] $Upgrade
)
& (Join-Path $PSScriptRoot "scripts\Install-Skill.ps1") -Target $Target -ProjectPath $ProjectPath -Upgrade:$Upgrade
