#!/usr/bin/env python3
"""Seko remote MCP bridge with OAuth 2.0 PKCE + token refresh (stdlib only)."""

from __future__ import annotations

import base64
import hashlib
import http.server
import json
import os
import secrets
import stat
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any, Optional

MCP_URL = "https://seko.sensetime.com/seko-api/seko-agent-canvas/v1/mcp/seko"
AUTH_URL = "https://seko.sensetime.com/seko-api/auth/oauth2/authorize"
TOKEN_URL = "https://seko.sensetime.com/seko-api/auth/oauth2/token"
CLIENT_ID = "seko-codex-plugin"
TOKEN_FILE = Path(__file__).resolve().parent / "seko_token.json"
LEGACY_TOKEN_FILE = Path.home() / ".gemini" / "config" / "plugins" / "seko" / "seko_token.json"


def _log(msg: str) -> None:
    print(f"[seko-bridge] {msg}", file=sys.stderr, flush=True)


def _save_token(data: dict[str, Any]) -> None:
    expires_in = int(data.get("expires_in", 3600))
    data["expires_at"] = time.time() + expires_in
    TOKEN_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(TOKEN_FILE, stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def _load_token() -> Optional[dict[str, Any]]:
    target = TOKEN_FILE if TOKEN_FILE.exists() else (LEGACY_TOKEN_FILE if LEGACY_TOKEN_FILE.exists() else None)
    if target is None:
        return None
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        if target == LEGACY_TOKEN_FILE and not TOKEN_FILE.exists():
            try:
                _save_token(dict(data))
            except Exception:
                pass
        return data
    except Exception:
        return None


def _token_request(form: dict[str, str]) -> dict[str, Any]:
    body = urllib.parse.urlencode(form).encode("utf-8")
    req = urllib.request.Request(
        TOKEN_URL,
        data=body,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Token request failed ({e.code}): {detail}") from e


def _refresh_token(tok: dict[str, Any]) -> dict[str, Any]:
    rt = tok.get("refresh_token")
    if not rt:
        raise RuntimeError("No refresh_token available. Please re-run --login.")
    new_tok = _token_request(
        {
            "grant_type": "refresh_token",
            "client_id": CLIENT_ID,
            "refresh_token": rt,
            "resource": MCP_URL,
        }
    )
    if "refresh_token" not in new_tok:
        new_tok["refresh_token"] = rt
    _save_token(new_tok)
    return new_tok


def _get_valid_access_token() -> str:
    tok = _load_token()
    if not tok or not tok.get("access_token"):
        raise RuntimeError(
            f"Not signed in to Seko. Run: \"{sys.executable}\" \"{Path(__file__).resolve()}\" --login"
        )
    if time.time() >= float(tok.get("expires_at", 0)) - 60:
        tok = _refresh_token(tok)
    return str(tok["access_token"])


def do_login() -> int:
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest())
        .rstrip(b"=")
        .decode("ascii")
    )
    state = secrets.token_urlsafe(16)
    result: dict[str, str] = {}
    done = threading.Event()

    class CallbackHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/callback":
                self.send_response(404)
                self.end_headers()
                return
            qs = urllib.parse.parse_qs(parsed.query)
            if "error" in qs:
                result["error"] = qs["error"][0]
                if "error_description" in qs:
                    result["error_description"] = qs["error_description"][0]
            elif "code" in qs:
                result["code"] = qs["code"][0]
                result["state"] = qs.get("state", [""])[0]
            html = (
                "<!doctype html><meta charset='utf-8'>"
                "<title>Seko 授权完成</title>"
                "<body style='font-family:system-ui;padding:48px;text-align:center'>"
                "<h2>Seko 授权已收到</h2><p>可以关闭此页面并返回 Antigravity。</p>"
                "</body>"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            done.set()

        def log_message(self, format: str, *args: Any) -> None:
            return

    server = http.server.HTTPServer(("127.0.0.1", 0), CallbackHandler)
    port = server.server_address[1]
    redirect_uri = f"http://127.0.0.1:{port}/callback"

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    params = {
        "client_id": CLIENT_ID,
        "response_type": "code",
        "redirect_uri": redirect_uri,
        "resource": MCP_URL,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "state": state,
    }
    url = f"{AUTH_URL}?{urllib.parse.urlencode(params)}"
    print("请在浏览器中打开以下链接完成 Seko 登录授权：", flush=True)
    print(url, flush=True)
    try:
        webbrowser.open(url)
    except Exception:
        pass

    if not done.wait(timeout=300):
        server.shutdown()
        print("授权超时（300 秒）。请重新运行。", file=sys.stderr)
        return 1

    server.shutdown()
    if "error" in result:
        print(f"授权失败: {result.get('error')} {result.get('error_description', '')}", file=sys.stderr)
        return 1
    if result.get("state") != state:
        print("授权失败: state 不匹配。", file=sys.stderr)
        return 1

    tok = _token_request(
        {
            "grant_type": "authorization_code",
            "client_id": CLIENT_ID,
            "code": result["code"],
            "redirect_uri": redirect_uri,
            "code_verifier": verifier,
            "resource": MCP_URL,
        }
    )
    _save_token(tok)
    print(f"Seko 授权成功！令牌已保存至 {TOKEN_FILE}", flush=True)
    return 0


def _write_stdout(msg: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _parse_sse_messages(raw: str) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []
    data_lines: list[str] = []
    for line in raw.splitlines():
        if line.startswith("data:"):
            data_lines.append(line[5:].lstrip())
        elif line.strip() == "" and data_lines:
            payload = "\n".join(data_lines).strip()
            data_lines = []
            if payload and payload != "[DONE]":
                try:
                    messages.append(json.loads(payload))
                except json.JSONDecodeError:
                    _log(f"Skipping invalid SSE JSON: {payload[:200]}")
    if data_lines:
        payload = "\n".join(data_lines).strip()
        if payload and payload != "[DONE]":
            try:
                messages.append(json.loads(payload))
            except json.JSONDecodeError:
                _log(f"Skipping invalid trailing SSE JSON: {payload[:200]}")
    return messages


def _forward_request(
    payload: dict[str, Any], session_id: Optional[str], retry_auth: bool = True
) -> tuple[list[dict[str, Any]], Optional[str]]:
    token = _get_valid_access_token()
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "Authorization": f"Bearer {token}",
    }
    if session_id:
        headers["Mcp-Session-Id"] = session_id

    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(MCP_URL, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=1200) as resp:
            new_session_id = resp.headers.get("Mcp-Session-Id") or session_id
            content_type = resp.headers.get("Content-Type", "")
            raw = resp.read().decode("utf-8", errors="replace").strip()
            if not raw:
                return [], new_session_id
            if "text/event-stream" in content_type:
                return _parse_sse_messages(raw), new_session_id
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return parsed, new_session_id
            return [parsed], new_session_id
    except urllib.error.HTTPError as e:
        if e.code == 401 and retry_auth:
            tok = _load_token()
            if tok and tok.get("refresh_token"):
                _log("Received 401, attempting token refresh...")
                _refresh_token(tok)
                return _forward_request(payload, session_id, retry_auth=False)
        detail = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code}: {detail}") from e


def run_bridge() -> int:
    session_id: Optional[str] = None
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as e:
            _log(f"Invalid JSON on stdin: {e}")
            continue

        has_id = isinstance(msg, dict) and "id" in msg and msg["id"] is not None
        try:
            responses, session_id = _forward_request(msg, session_id)
            for resp in responses:
                _write_stdout(resp)
        except Exception as e:
            _log(str(e))
            if has_id:
                _write_stdout(
                    {
                        "jsonrpc": "2.0",
                        "id": msg["id"],
                        "error": {"code": -32001, "message": str(e)},
                    }
                )
    return 0


def main() -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if len(sys.argv) > 1 and sys.argv[1] == "--login":
        return do_login()
    return run_bridge()


if __name__ == "__main__":
    raise SystemExit(main())
