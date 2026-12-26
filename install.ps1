# 每日海报工坊 — Windows 一键安装脚本（一体化 Sidecar + CLI 版，不依赖 MCP）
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
$LegacySekoDest = Join-Path $PluginsRoot "seko"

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

$Utf8NoBom = New-Object System.Text.UTF8Encoding($false)

# 安装一体化 daily-poster 插件（含内置 Seko CLI 与 Sidecar 面板）
New-Item -ItemType Directory -Force -Path $PosterDest | Out-Null
Copy-Item -Force (Join-Path $RepoRoot "plugin.json") $PosterDest
Copy-Item -Force (Join-Path $RepoRoot "server.py") $PosterDest
Copy-Item -Force (Join-Path $RepoRoot "seko_mcp_bridge.py") $PosterDest
Copy-Item -Force (Join-Path $RepoRoot "seko_cli.py") $PosterDest
Copy-Item -Force -Recurse (Join-Path $RepoRoot "assets") $PosterDest
Copy-Item -Force -Recurse (Join-Path $RepoRoot "ui") $PosterDest
Copy-Item -Force -Recurse (Join-Path $RepoRoot "skills") $PosterDest
Copy-Item -Force -Recurse (Join-Path $RepoRoot "sidecars") $PosterDest
Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $PosterDest "mcp_config.json")

# 如存在旧版独立 seko 插件的登录令牌，自动迁移到 daily-poster 后清理旧插件目录
$LegacyToken = Join-Path $LegacySekoDest "seko_token.json"
$NewToken = Join-Path $PosterDest "seko_token.json"
if ((Test-Path $LegacyToken) -and (-not (Test-Path $NewToken))) {
    Copy-Item -Force $LegacyToken $NewToken
    Write-Host "已自动迁移旧版 Seko 登录令牌至 $NewToken" -ForegroundColor Green
}
if (Test-Path $LegacySekoDest) {
    Remove-Item -Recurse -Force $LegacySekoDest
    Write-Host "已清理旧版独立插件目录: $LegacySekoDest" -ForegroundColor Yellow
}

# 将检测到的 Python 与可选自定义目录写入 sidecar.json 环境变量
$SidecarJsonPath = Join-Path $PosterDest "sidecars\panel\sidecar.json"
$SidecarCfg = Get-Content $SidecarJsonPath -Raw -Encoding UTF8 | ConvertFrom-Json
$EnvObj = [ordered]@{
    PYTHONUTF8 = "1"
    DAILY_POSTER_PYTHON = $PyCmd
}
if ($OutputRoot) { $EnvObj["DAILY_POSTER_OUTPUT_ROOT"] = $OutputRoot }
if ($WikiAssets) { $EnvObj["DAILY_POSTER_WIKI_ASSETS"] = $WikiAssets }
if ($ArchiveMd)  { $EnvObj["DAILY_POSTER_ARCHIVE_MD"] = $ArchiveMd }
$SidecarCfg | Add-Member -Force -NotePropertyName "env" -NotePropertyValue $EnvObj
[System.IO.File]::WriteAllText($SidecarJsonPath, ($SidecarCfg | ConvertTo-Json -Depth 6), $Utf8NoBom)

Write-Host ""
Write-Host "安装完成（一体化 Sidecar + CLI 版，无需 MCP）！" -ForegroundColor Cyan
Write-Host "  daily-poster -> $PosterDest"
if ($OutputRoot) { Write-Host "  成品根目录   -> $OutputRoot" }
if ($WikiAssets) { Write-Host "  资源检索目录 -> $WikiAssets" }
if ($ArchiveMd)  { Write-Host "  文案归档文件 -> $ArchiveMd" }
Write-Host ""
Write-Host "下一步请重启 Antigravity；如尚未登录 Seko，请执行：" -ForegroundColor Yellow
Write-Host "  `"$PyCmd`" `"$PosterDest\seko_cli.py`" login"
Write-Host "如尚未安装即梦 CLI，请在 PowerShell 执行：" -ForegroundColor Yellow
Write-Host "  irm https://jimeng.jianying.com/canvas-cli/install.ps1 | iex"
