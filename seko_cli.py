#!/usr/bin/env python3
"""Seko CLI — 直接调用商汤 Seko 画布与生图/视频接口（不依赖 Antigravity MCP）。"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Optional

import seko_mcp_bridge as bridge


class SekoSession:
    def __init__(self) -> None:
        self.session_id: Optional[str] = None
        self._id = 1
        self.rpc(
            "initialize",
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "seko-cli", "version": "1.0.0"},
            },
        )
        bridge._forward_request(
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            self.session_id,
        )

    def rpc(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        req_id = self._id
        self._id += 1
        resps, self.session_id = bridge._forward_request(
            {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params},
            self.session_id,
        )
        for r in resps:
            if r.get("id") == req_id:
                if "error" in r:
                    raise RuntimeError(f"Seko RPC error: {r['error']}")
                return r.get("result", {})
        raise RuntimeError(f"Seko RPC 未返回结果: {method}")

    def list_tools(self) -> list[dict[str, Any]]:
        res = self.rpc("tools/list", {})
        return list(res.get("tools") or [])

    def call_tool(self, name: str, arguments: dict[str, Any]) -> Any:
        res = self.rpc("tools/call", {"name": name, "arguments": arguments})
        if res.get("isError"):
            txt = "".join(
                c.get("text", "") for c in res.get("content", []) if c.get("type") == "text"
            )
            raise RuntimeError(f"Seko 工具 {name} 失败: {txt or res}")
        if isinstance(res.get("structuredContent"), dict):
            return res["structuredContent"]
        for c in res.get("content", []):
            if c.get("type") == "text":
                try:
                    return json.loads(c["text"])
                except Exception:
                    return {"text": c["text"]}
        return res


def _cmd_status() -> int:
    tok = bridge._load_token()
    if not tok or not tok.get("access_token"):
        print(
            json.dumps(
                {
                    "ok": True,
                    "signed_in": False,
                    "token_file": str(bridge.TOKEN_FILE),
                    "hint": f'"{sys.executable}" "{Path(__file__).resolve()}" login',
                },
                ensure_ascii=False,
            )
        )
        return 0
    expires_at = float(tok.get("expires_at", 0))
    remaining = int(expires_at - time.time())
    print(
        json.dumps(
            {
                "ok": True,
                "signed_in": True,
                "has_refresh_token": bool(tok.get("refresh_token")),
                "expires_in_seconds": remaining,
                "token_file": str(bridge.TOKEN_FILE),
            },
            ensure_ascii=False,
        )
    )
    return 0


def _cmd_list_tools(brief: bool) -> int:
    sess = SekoSession()
    tools = sess.list_tools()
    if brief:
        tools = [
            {
                "name": t.get("name"),
                "description": t.get("description", ""),
            }
            for t in tools
        ]
    print(json.dumps({"ok": True, "count": len(tools), "tools": tools}, ensure_ascii=False))
    return 0


def _cmd_call(argv: list[str]) -> int:
    if not argv:
        print(json.dumps({"ok": False, "error": "缺少工具名称，例如: call list_canvases"}, ensure_ascii=False))
        return 2
    tool_name = argv[0]
    args_raw: Optional[str] = None
    args_file: Optional[str] = None
    use_stdin = False
    i = 1
    while i < len(argv):
        tok = argv[i]
        if tok == "--args" and i + 1 < len(argv):
            args_raw = argv[i + 1]
            i += 2
        elif tok == "--args-file" and i + 1 < len(argv):
            args_file = argv[i + 1]
            i += 2
        elif tok == "--stdin":
            use_stdin = True
            i += 1
        else:
            i += 1
    arguments: dict[str, Any] = {}
    if args_file:
        arguments = json.loads(Path(args_file).read_text(encoding="utf-8-sig"))
    elif use_stdin:
        raw = sys.stdin.read().strip()
        if raw:
            arguments = json.loads(raw)
    elif args_raw is not None:
        arguments = json.loads(args_raw)
    if not isinstance(arguments, dict):
        raise ValueError("参数必须是 JSON 对象")

    sess = SekoSession()
    data = sess.call_tool(tool_name, arguments)
    print(json.dumps({"ok": True, "data": data}, ensure_ascii=False))
    return 0


def main() -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help"):
        print("Usage: seko_cli.py <status|login|list-tools [--full]|call <tool_name> [--args JSON | --args-file PATH | --stdin]>")
        return 0

    cmd = argv[0]
    try:
        if cmd == "login":
            return bridge.do_login()
        if cmd == "status":
            return _cmd_status()
        if cmd == "list-tools":
            return _cmd_list_tools(brief="--full" not in argv[1:])
        if cmd == "call":
            return _cmd_call(argv[1:])
        print(json.dumps({"ok": False, "error": f"未知子命令: {cmd}"}, ensure_ascii=False))
        return 2
    except Exception as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
