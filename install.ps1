<#
.SYNOPSIS
  Install the exhaustive-testing-debugging Agent Skill for local AI agents.
.DESCRIPTION
  Copies the skill folder (SKILL.md, references/, scripts/, evals/) into the
  skills directory of each requested agent. Only the
  exhaustive-testing-debugging subfolder of each target is written.
  Use -DryRun to preview without copying.
.PARAMETER Target
  claude, codex, agents, antigravity, cursor, windsurf, freebuff, or all.
.EXAMPLE
  .\install.ps1 -Target claude, codex, antigravity
.EXAMPLE
  .\install.ps1 -Target all -DryRun
#>
[CmdletBinding()]
param(
    [string[]]$Target = @('all'),
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$SkillName = 'exhaustive-testing-debugging'
$Source = Join-Path $PSScriptRoot $SkillName
if (-not (Test-Path (Join-Path $Source 'SKILL.md'))) {
    throw "SKILL.md introuvable dans $Source - lance ce script depuis la racine du repo clone."
}

$freebuffDir = if ($IsWindows -or $env:OS -eq 'Windows_NT') {
    Join-Path $env:APPDATA 'Freebuff\skills'
} else {
    Join-Path $HOME 'Library/Application Support/Freebuff/skills'
}

$Targets = [ordered]@{
    claude      = (Join-Path $HOME '.claude\skills')
    codex       = (Join-Path $HOME '.codex\skills')
    agents      = (Join-Path $HOME '.agents\skills')
    antigravity = (Join-Path $HOME '.gemini\skills')
    cursor      = (Join-Path $HOME '.cursor\skills')
    windsurf    = (Join-Path $HOME '.windsurf\skills')
    freebuff    = $freebuffDir
}

$requested = @()
foreach ($t in $Target) {
    if ($t -eq 'all') { $requested = @($Targets.Keys); break }
    if (-not $Targets.Contains($t)) {
        throw "Cible inconnue '$t'. Connues : $($Targets.Keys -join ', '), all"
    }
    $requested += $t
}

foreach ($name in $requested) {
    $destRoot = $Targets[$name]
    $dest = Join-Path $destRoot $SkillName
    if ($DryRun) {
        Write-Host "[dry-run] $name -> $dest"
        continue
    }
    New-Item -ItemType Directory -Force -Path $destRoot | Out-Null
    if (Test-Path $dest) { Remove-Item -Recurse -Force $dest }
    Copy-Item -Recurse -Force $Source $dest
    Get-ChildItem -Recurse -Directory $dest -Filter '__pycache__' -ErrorAction SilentlyContinue |
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    $skillFile = Join-Path $dest 'SKILL.md'
    if (Test-Path $skillFile) {
        Write-Host "[ok] $name -> $dest"
    } else {
        Write-Host "[ECHEC] $name -> $dest (SKILL.md absent)"
        exit 1
    }
}
Write-Host "Termine : $($requested -join ', ')"
