<#
.SYNOPSIS
  Native Windows PowerShell installer for Uncover Anything (v3.1.0).
.DESCRIPTION
  Installs the `uncover` CLI via pip/python and registers the uncover-anything
  Agent Skill for Claude Code, Codex, Cursor, Antigravity, Gemini CLI,
  OpenCode, or Windsurf using pure file copy (no symlinks required).
.EXAMPLE
  .\install.ps1 -Client claude-code
  .\install.ps1 -Client all -DryRun
#>
param(
  [ValidateSet("claude-code", "codex", "cursor", "antigravity", "gemini-cli", "opencode", "windsurf", "all")]
  [string]$Client = "claude-code",
  [ValidateSet("user", "project")]
  [string]$Scope = "user",
  [string]$ProjectDir = ".",
  [switch]$NoCli,
  [switch]$NoSkill,
  [switch]$DryRun
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$CliScript = Join-Path $RepoRoot ".agents\skills\uncover-anything\scripts\uncover.py"

if (-not (Test-Path $CliScript)) {
  Write-Error "Missing CLI entrypoint: $CliScript"
  exit 1
}

$PythonCmd = $null
foreach ($candidate in @("python", "python3", "py")) {
  if (Get-Command $candidate -ErrorAction SilentlyContinue) {
    $PythonCmd = $candidate
    break
  }
}
if (-not $PythonCmd) {
  Write-Error "Python 3.10+ is required on PATH."
  exit 1
}

Write-Host "Using Python: $PythonCmd"

if (-not $NoCli) {
  $pipArgs = @("-m", "pip", "install", "--user", "--no-build-isolation", "--no-deps", $RepoRoot)
  if ($DryRun) {
    Write-Host "[dry-run] $PythonCmd $($pipArgs -join ' ')"
  } else {
    & $PythonCmd @pipArgs
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  }
}

if (-not $NoSkill) {
  $setupArgs = @($CliScript, "setup", "--client", $Client, "--scope", $Scope, "--project-dir", $ProjectDir, "--yes")
  if ($DryRun) {
    $setupArgs += "--dry-run"
  }
  & $PythonCmd @setupArgs
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

if ($DryRun) {
  Write-Host "Dry run complete. No changes made."
} else {
  Write-Host "Done. Verify with: uncover doctor --json && uncover selftest --json"
}
