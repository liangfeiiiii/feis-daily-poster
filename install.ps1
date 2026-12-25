# 每日海报工坊 — Windows 一键安装脚本
# 用法：在仓库根目录打开 PowerShell，执行： .\install.ps1

param(
    [string]$OutputRoot = "",
    [string]$WikiAssets = "",
    [string]$ArchiveMd = ""
)

$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$PluginsRoot = Join-Path $env:USERPROFILE ".gemini\config\plugins"
$PosterDest = Join-Path $PluginsRoot "daily-poster"
$SekoDest = Join-Path $PluginsRoot "seko"

function Get-PythonVersionTuple([string]$PyExe) {
    try {
        $ver = & $PyExe -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
        if ($ver -match '^(\d+)\.(\d+)$') {
            return @([int]$Matches[1], [int]$Matches[2])
        }
    } catch {}
    return $null
}

# 优先探测 Python 3.10+（避免误选系统旧版 Python 3.7）
$Candidates = @(
    (Join-Path $env:USERPROFILE ".local\bin\python3.13.exe"),
    (Join-Path $env:USERPROFILE ".local\bin\python3.12.exe"),
    (Join-Path $env:USERPROFILE ".local\bin\python3.11.exe"),
    (Join-Path $env:USERPROFILE ".local\bin\python3.10.exe"),
    (Join-Path $env:USERPROFILE ".hub\runtimes\python\python.exe")
)
foreach ($cmdName in @("python3", "python")) {
    $cmd = Get-Command $cmdName -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -and ($cmd.Source -notmatch "WindowsApps")) {
        $Candidates += $cmd.Source
    }
}

$PyCmd = $null
foreach ($cand in ($Candidates | Select-Object -Unique)) {
    if ($cand -and (Test-Path $cand)) {
        $vt = Get-PythonVersionTuple $cand
        if ($vt -and (($vt[0] -gt 3) -or ($vt[0] -eq 3 -and $vt[1] -ge 10))) {
            $PyCmd = $cand
            break
        }
    }
}
if (-not $PyCmd) {
    Write-Error "未检测到 Python 3.10+，请安装 Python 3.10+（或使用 uv 安装 python3.12）后重试。"
    exit 1
}
Write-Host "检测到 Python: $PyCmd" -ForegroundColor Green

# 仅当用户通过参数显式指定自定义目录时，写入环境变量覆盖默认值
$PosterEnv = @{ PYTHONUTF8 = "1" }
if ($OutputRoot) { $PosterEnv["DAILY_POSTER_OUTPUT_ROOT"] = $OutputRoot }
if ($WikiAssets) { $PosterEnv["DAILY_POSTER_WIKI_ASSETS"] = $WikiAssets }
if ($ArchiveMd) { $PosterEnv["DAILY_POSTER_ARCHIVE_MD"] = $ArchiveMd }

$Utf8NoBom = New-Object System.Text.UTF8Encoding($false)

# 安装 daily-poster 插件
New-Item -ItemType Directory -Force -Path $PosterDest | Out-Null
Copy-Item -Force (Join-Path $RepoRoot "plugin.json") $PosterDest
Copy-Item -Force (Join-Path $RepoRoot "server.py") $PosterDest
Copy-Item -Force -Recurse (Join-Path $RepoRoot "assets") $PosterDest
Copy-Item -Force -Recurse (Join-Path $RepoRoot "ui") $PosterDest
Copy-Item -Force -Recurse (Join-Path $RepoRoot "skills") $PosterDest

# 写入指向当前 Windows Python 3.10+ 的 mcp_config.json（无 BOM UTF-8）
$PosterMcp = @{
    mcpServers = @{
        daily_poster = @{
            command = $PyCmd
            args = @('${PLUGIN_ROOT}/server.py')
            env = $PosterEnv
        }
    }
} | ConvertTo-Json -Depth 5
[System.IO.File]::WriteAllText((Join-Path $PosterDest "mcp_config.json"), $PosterMcp, $Utf8NoBom)

# 安装 companion Seko 桥接插件（保留已有 seko_token.json）
New-Item -ItemType Directory -Force -Path $SekoDest | Out-Null
Copy-Item -Force (Join-Path $RepoRoot "companion\seko\plugin.json") $SekoDest
Copy-Item -Force (Join-Path $RepoRoot "companion\seko\seko_mcp_bridge.py") $SekoDest

$SekoMcp = @{
    mcpServers = @{
        seko = @{
            command = $PyCmd
            args = @('${PLUGIN_ROOT}/seko_mcp_bridge.py')
            env = @{
                PYTHONUTF8 = "1"
            }
        }
    }
} | ConvertTo-Json -Depth 5
[System.IO.File]::WriteAllText((Join-Path $SekoDest "mcp_config.json"), $SekoMcp, $Utf8NoBom)

Write-Host ""
Write-Host "安装完成！" -ForegroundColor Cyan
Write-Host "  daily-poster -> $PosterDest"
Write-Host "  seko         -> $SekoDest"
if ($OutputRoot) { Write-Host "  成品根目录   -> $OutputRoot" }
if ($WikiAssets) { Write-Host "  资源检索目录 -> $WikiAssets" }
if ($ArchiveMd)  { Write-Host "  文案归档文件 -> $ArchiveMd" }
Write-Host ""
Write-Host "下一步请执行一次 Seko 账号 OAuth 登录：" -ForegroundColor Yellow
Write-Host "  `"$PyCmd`" `"$SekoDest\seko_mcp_bridge.py`" --login"
Write-Host "如尚未安装即梦 CLI，请在 PowerShell 执行：" -ForegroundColor Yellow
Write-Host "  irm https://jimeng.jianying.com/canvas-cli/install.ps1 | iex"
