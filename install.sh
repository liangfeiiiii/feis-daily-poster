#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")" && pwd)"
PLUGINS_ROOT="$HOME/.gemini/config/plugins"
POSTER_DEST="$PLUGINS_ROOT/daily-poster"
LEGACY_SEKO_DEST="$PLUGINS_ROOT/seko"

PY_BIN="$(command -v python3 || command -v python || true)"
if [ -z "$PY_BIN" ]; then
  echo "未检测到 Python 3，请先安装 Python 3.10+" >&2
  exit 1
fi

if ! command -v node >/dev/null 2>&1; then
  echo "未检测到 Node.js，请先安装 Node.js 20+" >&2
  exit 1
fi

mkdir -p "$POSTER_DEST"
cp -f "$REPO_ROOT/plugin.json" "$POSTER_DEST/"
cp -f "$REPO_ROOT/server.py" "$POSTER_DEST/"
cp -f "$REPO_ROOT/seko_mcp_bridge.py" "$POSTER_DEST/"
cp -f "$REPO_ROOT/seko_cli.py" "$POSTER_DEST/"
cp -Rf "$REPO_ROOT/assets" "$POSTER_DEST/"
cp -Rf "$REPO_ROOT/ui" "$POSTER_DEST/"
cp -Rf "$REPO_ROOT/skills" "$POSTER_DEST/"
cp -Rf "$REPO_ROOT/sidecars" "$POSTER_DEST/"
rm -f "$POSTER_DEST/mcp_config.json"
chmod +x "$POSTER_DEST/server.py" "$POSTER_DEST/seko_mcp_bridge.py" "$POSTER_DEST/seko_cli.py"

# 自动迁移旧版独立 seko 插件的登录令牌并清理旧目录
if [ -f "$LEGACY_SEKO_DEST/seko_token.json" ] && [ ! -f "$POSTER_DEST/seko_token.json" ]; then
  cp -f "$LEGACY_SEKO_DEST/seko_token.json" "$POSTER_DEST/seko_token.json"
  echo "已自动迁移旧版 Seko 登录令牌至 $POSTER_DEST/seko_token.json"
fi
if [ -d "$LEGACY_SEKO_DEST" ]; then
  rm -rf "$LEGACY_SEKO_DEST"
  echo "已清理旧版独立插件目录: $LEGACY_SEKO_DEST"
fi

"$PY_BIN" - "$POSTER_DEST/sidecars/panel/sidecar.json" "$PY_BIN" <<'PY'
import json, sys
from pathlib import Path
p = Path(sys.argv[1])
cfg = json.loads(p.read_text(encoding="utf-8"))
env = cfg.get("env") or {}
env["PYTHONUTF8"] = "1"
env["DAILY_POSTER_PYTHON"] = sys.argv[2]
cfg["env"] = env
p.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
PY

echo "安装完成（一体化 Sidecar + CLI 版，无需 MCP）："
echo "  daily-poster -> $POSTER_DEST"
echo ""
echo "请重启 Antigravity；首次使用请执行 Seko 登录授权："
echo "  $PY_BIN \"$POSTER_DEST/seko_cli.py\" login"
