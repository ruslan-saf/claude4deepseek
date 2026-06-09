# DeepSeek MCP Setup Script
# Run in PowerShell as Administrator if needed
# Usage: .\setup.ps1 -ApiKey "sk-xxxxxxxx" -ScriptDir "C:\path\to\claude4deepseek"

param(
    [Parameter(Mandatory=$true)]
    [string]$ApiKey,

    [string]$ScriptDir = $PSScriptRoot
)

$ErrorActionPreference = "Stop"
$McpScript = Join-Path $ScriptDir "deepseek_mcp.py"

Write-Host "`n=== DeepSeek MCP Setup ===" -ForegroundColor Cyan

# 1. Check Python
Write-Host "`n[1/4] Checking Python..." -ForegroundColor Yellow
$pythonPath = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $pythonPath) {
    Write-Host "ERROR: Python not found. Install from https://python.org" -ForegroundColor Red
    exit 1
}
Write-Host "    Python: $pythonPath" -ForegroundColor Green

# 2. Install packages
Write-Host "`n[2/4] Installing packages..." -ForegroundColor Yellow
pip install mcp openai pymupdf python-docx --quiet
Write-Host "    Packages installed." -ForegroundColor Green

# 3. Add mcpServers to Claude Desktop config
Write-Host "`n[3/4] Configuring Claude Desktop..." -ForegroundColor Yellow
$configPath = "$env:APPDATA\Claude\claude_desktop_config.json"

if (-not (Test-Path "$env:APPDATA\Claude")) {
    New-Item -ItemType Directory -Path "$env:APPDATA\Claude" | Out-Null
}

if (Test-Path $configPath) {
    $raw = Get-Content $configPath -Raw -Encoding UTF8
} else {
    $raw = '{}'
}

# Check if deepseek already configured
if ($raw -match '"deepseek"') {
    Write-Host "    deepseek already in config, skipping." -ForegroundColor Yellow
} else {
    $mcpBlock = @"
  "mcpServers": {
    "deepseek": {
      "command": "$($pythonPath -replace '\\','\\')",
      "args": ["$($McpScript -replace '\\','\\')"],
      "env": {
        "DEEPSEEK_API_KEY": "$ApiKey"
      }
    }
  },
"@

    # If mcpServers block exists — inject into it; else add new block
    if ($raw -match '"mcpServers"') {
        $deepseekEntry = @"

    "deepseek": {
      "command": "$($pythonPath -replace '\\','\\')",
      "args": ["$($McpScript -replace '\\','\\')"],
      "env": {
        "DEEPSEEK_API_KEY": "$ApiKey"
      }
    },
"@
        $raw = $raw -replace '("mcpServers"\s*:\s*\{)', "`$1$deepseekEntry"
    } else {
        $raw = $raw -replace '^\{', "{`n$mcpBlock"
    }

    [System.IO.File]::WriteAllText($configPath, $raw, [System.Text.UTF8Encoding]::new($false))
    Write-Host "    Claude Desktop config updated." -ForegroundColor Green
}

# 4. Add CLAUDE.md rule
Write-Host "`n[4/4] Adding CLAUDE.md rule..." -ForegroundColor Yellow
$claudeMdPath = "$env:USERPROFILE\.claude\CLAUDE.md"

if (-not (Test-Path "$env:USERPROFILE\.claude")) {
    New-Item -ItemType Directory -Path "$env:USERPROFILE\.claude" | Out-Null
}

$rule = @'

## DeepSeek Tool Usage

You have two DeepSeek MCP tools available: `deepseek` (V3) and `deepseek_reason` (R1).

Use `deepseek_file` automatically — without asking — when:
- User provides a file path (.pdf, .docx, .txt, .md, .csv, .json) and asks to summarize, translate, extract, or analyze it
- This is the preferred tool for documents: file content bypasses Claude's context entirely, maximizing token savings

Use `deepseek` automatically — without asking — when:
- Input text exceeds ~2000 tokens (documents, logs, multiple files, articles)
- Task is mechanical and does not require project context: translation, format conversion, boilerplate code, unit tests for simple functions
- User asks for a first draft that they will review themselves (email, description, summary)
- User explicitly asks to use DeepSeek

Use `deepseek_reason` automatically — without asking — when:
- Task involves math, algorithm design, or formal proofs
- Debugging isolated code that does not depend on project context
- User explicitly asks for step-by-step reasoning

Do NOT use DeepSeek tools when:
- Task requires deep knowledge of the current project (files, history, architecture)
- Claude will need to re-read the full DeepSeek output to verify it (no token savings)
- Input is short (under ~500 tokens) — tool call overhead is not worth it
- Task requires judgment, creativity, or nuanced decision-making

Mode management — call these when the user asks to toggle DeepSeek:
- "включи дипсик / deepseek on / эконом режим вкл" → deepseek_mode(enabled=True)
- "выключи дипсик / deepseek off / эконом режим выкл" → deepseek_mode(enabled=False)
- "статус дипсика / какой режим" → deepseek_status()
When deepseek() or deepseek_file() return "DEEPSEEK_DISABLED", handle the task directly without retrying.

'@

if (Test-Path $claudeMdPath) {
    $existing = Get-Content $claudeMdPath -Raw -Encoding UTF8
    if ($existing -match 'DeepSeek Tool Usage') {
        Write-Host "    Rule already in CLAUDE.md, skipping." -ForegroundColor Yellow
    } else {
        [System.IO.File]::WriteAllText($claudeMdPath, $rule + $existing, [System.Text.UTF8Encoding]::new($false))
        Write-Host "    Rule added to CLAUDE.md." -ForegroundColor Green
    }
} else {
    [System.IO.File]::WriteAllText($claudeMdPath, $rule, [System.Text.UTF8Encoding]::new($false))
    Write-Host "    CLAUDE.md created with rule." -ForegroundColor Green
}

Write-Host "`n=== Done! Restart Claude Desktop to activate DeepSeek MCP. ===" -ForegroundColor Cyan
