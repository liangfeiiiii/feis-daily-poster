# 每日海报工坊 — Windows 一键安装脚本
# 用法：在仓库根目录打开 PowerShell，执行： .\install.ps1

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$PluginsRoot = Join-Path $env:USERPROFILE ".gemini\config\plugins"
$PosterDest = Join-Path $PluginsRoot "daily-poster"
$SekoDest = Join-Path $PluginsRoot "seko"

# 探测 Python 可执行文件
$PyCmd = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $PyCmd) {
    $PyCmd = (Get-Command python3 -ErrorAction SilentlyContinue).Source
}
if (-not $PyCmd) {
    Write-Error "未检测到 Python 3，请先从 https://www.python.org/downloads/ 安装 Python 3.10+ 并勾选 Add Python to PATH。"
    exit 1
}
Write-Host "检测到 Python: $PyCmd" -ForegroundColor Green

# 安装 daily-poster 插件
New-Item -ItemType Directory -Force -Path $PosterDest | Out-Null
Copy-Item -Force (Join-Path $RepoRoot "plugin.json") $PosterDest
Copy-Item -Force (Join-Path $RepoRoot "server.py") $PosterDest
Copy-Item -Force -Recurse (Join-Path $RepoRoot "assets") $PosterDest
Copy-Item -Force -Recurse (Join-Path $RepoRoot "ui") $PosterDest
Copy-Item -Force -Recurse (Join-Path $RepoRoot "skills") $PosterDest

# 写入指向当前 Windows Python 的 mcp_config.json
$PosterMcp = @{
    mcpServers = @{
        daily_poster = @{
            command = $PyCmd
            args = @('${PLUGIN_ROOT}/server.py')
        }
    }
} | ConvertTo-Json -Depth 4
Set-Content -Encoding UTF8 -Path (Join-Path $PosterDest "mcp_config.json") -Value $PosterMcp

# 安装 companion Seko 桥接插件（保留已有 seko_token.json）
New-Item -ItemType Directory -Force -Path $SekoDest | Out-Null
Copy-Item -Force (Join-Path $RepoRoot "companion\seko\plugin.json") $SekoDest
Copy-Item -Force (Join-Path $RepoRoot "companion\seko\seko_mcp_bridge.py") $SekoDest

$SekoMcp = @{
    mcpServers = @{
        seko = @{
            command = $PyCmd
            args = @('${PLUGIN_ROOT}/seko_mcp_bridge.py')
        }
    }
} | ConvertTo-Json -Depth 4
Set-Content -Encoding UTF8 -Path (Join-Path $SekoDest "mcp_config.json") -Value $SekoMcp

Write-Host ""
Write-Host "安装完成！" -ForegroundColor Cyan
Write-Host "  daily-poster -> $PosterDest"
Write-Host "  seko         -> $SekoDest"
Write-Host ""
Write-Host "下一步请执行一次 Seko 账号 OAuth 登录：" -ForegroundColor Yellow
Write-Host "  `"$PyCmd`" `"$SekoDest\seko_mcp_bridge.py`" --login"
Write-Host "完成后重启 Antigravity 即可在左侧栏或右侧 + 菜单打开「每日海报工坊」。"
