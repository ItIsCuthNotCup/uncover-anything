<#
.SYNOPSIS
  Native Windows PowerShell installer for Uncover Anything (v5.0.0, pure Blood).
.DESCRIPTION
  Compiles the native `uncover.exe` binary via `blood build`, installs the bundled
  165k offline wordlist, and copies the uncover-anything Agent Skill for Claude Code,
  Codex, Cursor, Antigravity, Gemini CLI, OpenCode, or Windsurf (no symlinks required).
.EXAMPLE
  .\install.ps1 -Client claude-code
  .\install.ps1 -Client all -DryRun
#>
param(
  [ValidateSet("claude-code", "codex", "cursor", "antigravity", "gemini-cli", "opencode", "windsurf", "all")]
  [string]$Client = "claude-code",
  [string]$BinDir = "$env:LOCALAPPDATA\Programs\Uncover\bin",
  [switch]$NoCli,
  [switch]$NoSkill,
  [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$SkillSrc = Join-Path $RepoRoot ".agents\skills\uncover-anything"
$WordlistSrc = Join-Path $RepoRoot "data\english_clean.txt.gz"
$BinaryPath = Join-Path $BinDir "uncover.exe"

if (-not (Test-Path (Join-Path $SkillSrc "SKILL.md"))) {
  Write-Error "Missing SKILL.md under $SkillSrc"
  exit 1
}

$BloodDefaultBin = Join-Path $env:LOCALAPPDATA "Programs\Blood\bin"
if ((Test-Path $BloodDefaultBin) -and ($env:PATH -notlike "*$BloodDefaultBin*")) {
  $env:PATH = "$BloodDefaultBin;$env:PATH"
}

if (-not $NoCli) {
  $BloodCmd = Get-Command "blood" -ErrorAction SilentlyContinue
  if (-not $BloodCmd) {
    Write-Error "Blood compiler not found on PATH. Install from https://blood-lang.org/install.ps1"
    exit 1
  }
  if ($DryRun) {
    Write-Host "[dry-run] mkdir $BinDir"
    Write-Host "[dry-run] blood build -o $BinaryPath"
  } else {
    New-Item -ItemType Directory -Force -Path $BinDir | Out-Null
    $ShareDir = Join-Path $env:USERPROFILE ".local\share\uncover-anything"
    New-Item -ItemType Directory -Force -Path $ShareDir | Out-Null
    if (Test-Path $WordlistSrc) {
      Copy-Item -Force $WordlistSrc (Join-Path $ShareDir "english_clean.txt.gz")
    }
    Push-Location $RepoRoot
    try {
      & blood build -o $BinaryPath
      if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    } finally {
      Pop-Location
    }
    Write-Host "Built native Blood binary: $BinaryPath"
  }
}

if (-not $NoSkill) {
  if ($DryRun) {
    Write-Host "[dry-run] uncover setup --client $Client --skill-dir $SkillSrc --dry-run"
  } elseif (Test-Path $BinaryPath) {
    & $BinaryPath setup --client $Client --skill-dir $SkillSrc
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  } else {
    $Target = Join-Path $env:USERPROFILE ".agents\skills\uncover-anything"
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Target) | Out-Null
    Copy-Item -Recurse -Force $SkillSrc $Target
    Write-Host "Copied skill to $Target"
  }
}

if ($DryRun) {
  Write-Host "Dry run complete. No changes made."
} else {
  Write-Host "Done. Verify with: & '$BinaryPath' doctor --json; & '$BinaryPath' selftest --json"
}
