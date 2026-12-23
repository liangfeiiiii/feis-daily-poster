#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")" && pwd)"
PLUGINS_ROOT="$HOME/.gemini/config/plugins"
POSTER_DEST="$PLUGINS_ROOT/daily-poster"
SEKO_DEST="$PLUGINS_ROOT/seko"

PY_BIN="$(command -v python3 || command -v python || true)"
if [ -z "$PY_BIN" ]; then
  echo "未检测到 Python 3，请先安装 Python 3.10+" >&2
  exit 1
fi

mkdir -p "$POSTER_DEST" "$SEKO_DEST"
cp -f "$REPO_ROOT/plugin.json" "$POSTER_DEST/"
cp -f "$REPO_ROOT/server.py" "$POSTER_DEST/"
cp -Rf "$REPO_ROOT/assets" "$POSTER_DEST/"
cp -Rf "$REPO_ROOT/ui" "$POSTER_DEST/"
cp -Rf "$REPO_ROOT/skills" "$POSTER_DEST/"
chmod +x "$POSTER_DEST/server.py"

cat > "$POSTER_DEST/mcp_config.json" <<EOF
{
  "mcpServers": {
    "daily_poster": {
      "command": "$PY_BIN",
      "args": [
        "\${PLUGIN_ROOT}/server.py"
      ]
    }
  }
}
EOF

cp -f "$REPO_ROOT/companion/seko/plugin.json" "$SEKO_DEST/"
cp -f "$REPO_ROOT/companion/seko/seko_mcp_bridge.py" "$SEKO_DEST/"
chmod +x "$SEKO_DEST/seko_mcp_bridge.py"

cat > "$SEKO_DEST/mcp_config.json" <<EOF
{
  "mcpServers": {
    "seko": {
      "command": "$PY_BIN",
      "args": [
        "\${PLUGIN_ROOT}/seko_mcp_bridge.py"
      ]
    }
  }
}
EOF

echo "安装完成："
echo "  daily-poster -> $POSTER_DEST"
echo "  seko         -> $SEKO_DEST"
echo ""
echo "首次使用请执行 Seko 登录授权："
echo "  $PY_BIN \"$SEKO_DEST/seko_mcp_bridge.py\" --login"
