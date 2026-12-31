#!/usr/bin/env python3
"""每日海报工坊 — Antigravity MCP App Server (stdlib only, zero visual tokens)."""

from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

_STATE_LOCK = threading.Lock()
_SEKO_CANVAS_LOCK = threading.Lock()
_DREAMINA_PROJ_LOCK = threading.Lock()

PLUGIN_ROOT = Path(__file__).resolve().parent
APP_HTML_PATH = PLUGIN_ROOT / "ui" / "app.html"
STATE_FILE = PLUGIN_ROOT / "state.json"
APP_URI = "ui://daily-poster/app.html"

IS_WINDOWS = sys.platform.startswith("win")
IS_MAC = sys.platform == "darwin"

SEKO_BRIDGE_PATH = PLUGIN_ROOT / "seko_mcp_bridge.py"
LEGACY_SEKO_BRIDGE_PATH = Path.home() / ".gemini" / "config" / "plugins" / "seko" / "seko_mcp_bridge.py"
MAKE_CARD_SCRIPT = Path.home() / ".gemini" / "config" / "skills" / "prompt-card-maker" / "scripts" / "make_card.py"
DOWNLOADS_ROOT = Path(os.environ.get("DAILY_POSTER_OUTPUT_ROOT") or (Path.home() / "Downloads"))
WIKI_ASSETS_DIR = Path(os.environ.get("DAILY_POSTER_WIKI_ASSETS") or (Path.home() / "Documents" / "wiki" / "assets"))
ARCHIVE_MD = Path(
    os.environ.get("DAILY_POSTER_ARCHIVE_MD")
    or (Path.home() / "Documents" / "wiki" / "Inbox" / "【语录】自媒体网感.md")
)


def _find_dreamina_bin() -> str:
    env_bin = os.environ.get("DREAMINA_CANVAS_BIN")
    if env_bin and Path(env_bin).exists():
        return env_bin
    for name in ("dreamina-canvas.exe", "dreamina-canvas.cmd", "dreamina-canvas"):
        found = shutil.which(name)
        if found:
            return found
    candidates = [
        Path.home() / ".local" / "bin" / "dreamina-canvas.exe",
        Path.home() / ".local" / "bin" / "dreamina-canvas",
        Path.home() / ".dreamina-canvas" / "bin" / "dreamina-canvas.exe",
    ]
    if IS_WINDOWS:
        if os.environ.get("LOCALAPPDATA"):
            la = Path(os.environ["LOCALAPPDATA"])
            candidates.extend([
                la / "dreamina-canvas" / "dreamina-canvas.exe",
                la / "dreamina-canvas" / "bin" / "dreamina-canvas.exe",
                la / "Programs" / "dreamina-canvas" / "dreamina-canvas.exe",
            ])
        if os.environ.get("APPDATA"):
            candidates.append(Path(os.environ["APPDATA"]) / "npm" / "dreamina-canvas.cmd")
    for c in candidates:
        if c.exists():
            return str(c)
    return "dreamina-canvas"


DREAMINA_BIN = _find_dreamina_bin()

SEKO_FIXED_PROMPT = "Create an award-winning movie poster based on @image1"
SEKO_MODEL = "gimage-2"
SEKO_QUALITY_LOW = 1
SEKO_RES_1K = 2
QUALITY_MAP = {"low": 1, "medium": 2, "high": 3}
RES_MAP = {"1K": 2, "2K": 3, "4K": 5}
RATIO_MAP = {"3:4": 4, "9:16": 2, "16:9": 1, "4:3": 3, "1:1": 6}
SEKO_MODELS = [
    {"id": "gimage-2", "label": "全能图片 G2"},
    {"id": "gimage-2-6-flare", "label": "全能图片 G2.6 Fast"},
    {"id": "gimage-2-6-sunburst", "label": "全能图片 G2.6 Pro"},
    {"id": "nb-3", "label": "全能图片 NB 3"},
    {"id": "nb-2-1", "label": "全能图片 NB 2.1"},
    {"id": "nb-pro", "label": "全能图片 NB Pro"},
    {"id": "jimeng-5-5", "label": "即梦 5.5"},
    {"id": "jimeng-5-pro", "label": "即梦 5.0 Pro"},
    {"id": "kling-image-4-0", "label": "可灵 Image 4.0"},
    {"id": "qwen-image-3.0-pro", "label": "Qwen Image 3.0 Pro"},
    {"id": "wan2.7-image-pro", "label": "Wan 2.7 Pro"},
]
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}

BANNED_WORDS = [
    # 极限与绝对化词（广告法/零克高频红线）
    "最佳", "最好", "最强", "最美", "最爱", "最快", "最稳", "最全", "最新", "最简",
    "最省", "最值", "最火", "最绝", "最牛", "最香", "最像", "最容易", "最重要", "最关键", "最核心",
    "极致", "顶级", "顶配", "天花板", "第一", "唯一", "独一无二", "绝无仅有",
    "史上", "史无前例", "空前绝后", "全网", "全球", "世界级", "国家级", "行业领先",
    "100%", "绝对", "永久", "万能", "首选", "独家", "绝版", "王牌", "冠军", "霸榜",
    "秒杀", "吊打", "碾压", "封神", "无敌", "零失误",
    # 站外导流与诱导互动词
    "微信", "企微", "V信", "VX", "v信", "vx", "威信", "围信", "扣扣", "QQ",
    "手机号", "二维码", "加我", "私我", "私信", "私聊", "后台回复", "加群",
    "公众号", "扣1", "关注领", "点赞收藏", "双击屏幕", "转发抽奖", "一键三连",
    "某宝", "闲鱼", "拼夕夕", "外链",
    # 虚假承诺与夸大词
    "躺赚", "暴富", "月入过万", "副业变现", "零风险", "稳赚", "稳赢",
    "包教包会", "包过", "一键搞定", "有手就行", "闭眼冲", "闭眼抄",
    "必看", "必火", "必收藏", "内部资料", "秘籍", "绝密", "神器", "黑科技",
    "彻底解决", "立刻见效", "永久免费",
    # 禁用互联网黑话
    "锁死", "克制", "赋能", "打造", "助力", "开启", "深度", "全方位", "系统性", "重塑",
]

CANNED_PHRASES = [
    "今天用", "这次拿", "核心架子", "一套骨架", "同一套骨架",
    "茶白提示词卡片", "均由 AI 生成", "均由AI生成", "虚构概念海报",
    "适合拿来做", "适合做", "评论区聊聊", "评论区说说", "来聊聊看",
    "你更喜欢", "你更偏爱", "你最想", "一下就立住了", "自然就出来了",
    "顺势错开", "画面层次",
]


def _log(msg: str) -> None:
    print(f"[daily-poster] {msg}", file=sys.stderr, flush=True)


def _today_str() -> str:
    return datetime.now().strftime("%Y%m%d")


def _norm_date(date_str: Optional[str]) -> str:
    if not date_str:
        return _today_str()
    digits = re.sub(r"\D", "", str(date_str))
    if len(digits) >= 8:
        return digits[:8]
    return _today_str()


def _output_dir(date_str: Optional[str] = None) -> Path:
    d = DOWNLOADS_ROOT / _norm_date(date_str)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _load_state() -> dict[str, Any]:
    with _STATE_LOCK:
        if STATE_FILE.exists():
            try:
                return json.loads(STATE_FILE.read_text(encoding="utf-8"))
            except Exception:
                pass
    return {
        "last_folder": "",
        "date": _today_str(),
        "seko_canvas_id": "",
        "seko_canvas_date": "",
        "dreamina_project_id": "",
        "dreamina_project_date": "",
        "ratio": "3:4",
        "upscale_res": "2K",
    }


def _save_state(st: dict[str, Any]) -> None:
    with _STATE_LOCK:
        tmp = STATE_FILE.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, STATE_FILE)


def _update_state(updates: dict[str, Any]) -> dict[str, Any]:
    with _STATE_LOCK:
        st: dict[str, Any] = {}
        if STATE_FILE.exists():
            try:
                st = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            except Exception:
                st = {}
        st.update(updates)
        tmp = STATE_FILE.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, STATE_FILE)
        return st


def _image_dims_stdlib(path: Path) -> tuple[Optional[int], Optional[int]]:
    """Pure-Python header parser for PNG/JPEG dimensions (Windows/Linux fallback)."""
    try:
        with path.open("rb") as f:
            head = f.read(32)
            if len(head) >= 24 and head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
                w, h = struct.unpack(">II", head[16:24])
                return w, h
            if head[:2] == b"\xff\xd8":
                f.seek(2)
                while True:
                    b = f.read(1)
                    if not b:
                        break
                    if b != b"\xff":
                        continue
                    while b == b"\xff":
                        b = f.read(1)
                    if not b:
                        break
                    marker = b[0]
                    if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                        f.read(3)
                        h, w = struct.unpack(">HH", f.read(4))
                        return w, h
                    if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                        continue
                    seg_len_bytes = f.read(2)
                    if len(seg_len_bytes) < 2:
                        break
                    seg_len = struct.unpack(">H", seg_len_bytes)[0]
                    f.seek(seg_len - 2, 1)
    except Exception:
        pass
    return None, None


def _image_dims(path: Path) -> tuple[Optional[int], Optional[int]]:
    if IS_MAC and shutil.which("sips"):
        try:
            out = subprocess.check_output(
                ["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=5,
            )
            w = re.search(r"pixelWidth:\s*(\d+)", out)
            h = re.search(r"pixelHeight:\s*(\d+)", out)
            return (int(w.group(1)) if w else None, int(h.group(1)) if h else None)
        except Exception:
            pass
    return _image_dims_stdlib(path)


def _fmt_size(n: int) -> str:
    if n >= 1024 * 1024:
        return f"{n / (1024 * 1024):.1f} MB"
    if n >= 1024:
        return f"{n / 1024:.0f} KB"
    return f"{n} B"


def _load_seko_bridge():
    bridge_path = SEKO_BRIDGE_PATH if SEKO_BRIDGE_PATH.exists() else LEGACY_SEKO_BRIDGE_PATH
    if not bridge_path.exists():
        raise RuntimeError(f"未找到 Seko 桥接脚本: {SEKO_BRIDGE_PATH}")
    spec = importlib.util.spec_from_file_location("seko_mcp_bridge", str(bridge_path))
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


class SekoClient:
    def __init__(self) -> None:
        self.mod = _load_seko_bridge()
        self.session_id: Optional[str] = None
        self._id = 1
        self._call_rpc("initialize", {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "daily-poster", "version": "1.0.0"},
        })
        self.mod._forward_request({"jsonrpc": "2.0", "method": "notifications/initialized"}, self.session_id)

    def _call_rpc(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        req_id = self._id
        self._id += 1
        resps, self.session_id = self.mod._forward_request(
            {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params},
            self.session_id,
        )
        for r in resps:
            if r.get("id") == req_id:
                if "error" in r:
                    raise RuntimeError(f"Seko RPC error: {r['error']}")
                return r.get("result", {})
        raise RuntimeError(f"Seko RPC 未返回结果: {method}")

    def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        res = self._call_rpc("tools/call", {"name": name, "arguments": arguments})
        if res.get("isError"):
            txt = "".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
            raise RuntimeError(f"Seko 工具 {name} 失败: {txt}")
        if isinstance(res.get("structuredContent"), dict):
            return res["structuredContent"]
        for c in res.get("content", []):
            if c.get("type") == "text":
                try:
                    return json.loads(c["text"])
                except Exception:
                    return {"text": c["text"]}
        return res


def _run_dreamina(args: list[str], timeout: int = 300) -> dict[str, Any]:
    bin_path = _find_dreamina_bin()
    if not os.path.exists(bin_path) and not shutil.which(bin_path):
        raise RuntimeError(
            "未检测到即梦官方 CLI (dreamina-canvas)。请先在 PowerShell 安装并登录："
            "irm https://jimeng.jianying.com/canvas-cli/install.ps1 | iex"
        )
    cmd = [bin_path] + args + ["--non-interactive", "--format", "json"]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    raw = (proc.stdout or "").strip()
    data: dict[str, Any] = {}
    if raw:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            # try last JSON line
            for line in reversed(raw.splitlines()):
                try:
                    data = json.loads(line)
                    break
                except json.JSONDecodeError:
                    continue
    if proc.returncode != 0 or data.get("ok") is False:
        err = data.get("error") or proc.stderr.strip() or raw[:400]
        raise RuntimeError(f"dreamina-canvas 失败 (code {proc.returncode}): {err}")
    return data


def _extract_first_key(obj: Any, keys: set[str]) -> Optional[str]:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in keys and isinstance(v, str) and v.strip():
                return v.strip()
        for v in obj.values():
            found = _extract_first_key(v, keys)
            if found:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = _extract_first_key(item, keys)
            if found:
                return found
    return None


def _ensure_seko_canvas(client: SekoClient, date_str: str) -> tuple[str, str]:
    with _SEKO_CANVAS_LOCK:
        st = _load_state()
        if st.get("seko_canvas_id") and st.get("seko_canvas_date") == date_str:
            cid = st["seko_canvas_id"]
            return cid, f"https://seko.sensetime.com/infinite-canvas?canvasId={cid}&utm_source=codex"
        c_res = client.call_tool("create_canvas", {
            "name": f"daily-poster-{date_str}",
            "idempotency_key": f"daily-poster-canvas-{date_str}",
        })
        cid = c_res["canvas"]["id"]
        url = c_res["canvas"].get("url", f"https://seko.sensetime.com/infinite-canvas?canvasId={cid}&utm_source=codex")
        _update_state({"seko_canvas_id": cid, "seko_canvas_date": date_str})
        return cid, url


def _ensure_dreamina_project(date_str: str) -> str:
    with _DREAMINA_PROJ_LOCK:
        st = _load_state()
        if st.get("dreamina_project_id") and st.get("dreamina_project_date") == date_str:
            return st["dreamina_project_id"]
        resp = _run_dreamina(["canvas", "create", f"每日海报放大-{date_str}", "--use"])
        pid = _extract_first_key(resp, {"projectId"})
        if not pid:
            raise RuntimeError(f"未能从即梦回执解析 projectId: {json.dumps(resp, ensure_ascii=False)[:300]}")
        _update_state({"dreamina_project_id": pid, "dreamina_project_date": date_str})
        return pid


def tool_get_state(args: dict[str, Any]) -> dict[str, Any]:
    st = _load_state()
    date_str = _norm_date(args.get("date"))
    out_dir = _output_dir(date_str)
    outputs = _scan_output_files(out_dir)
    return {
        "date": date_str,
        "last_folder": st.get("last_folder", ""),
        "ratio": st.get("ratio", "3:4"),
        "upscale_res": st.get("upscale_res", "2K"),
        "upscale_mode": st.get("upscale_mode", "pro"),
        "upscale_detail": st.get("upscale_detail", 50),
        "upscale_delete_source": st.get("upscale_delete_source", True),
        "output_root": str(DOWNLOADS_ROOT),
        "output_dir": str(out_dir),
        "archive_md": str(ARCHIVE_MD),
        "wiki_assets": str(WIKI_ASSETS_DIR),
        "platform": "windows" if IS_WINDOWS else ("mac" if IS_MAC else "linux"),
        "seko_fixed_prompt": st.get("seko_prompt", SEKO_FIXED_PROMPT),
        "seko_prompt": st.get("seko_prompt", SEKO_FIXED_PROMPT),
        "outputs": outputs,
        "seko_model": st.get("seko_model", SEKO_MODEL),
        "seko_quality": st.get("seko_quality", "low"),
        "seko_resolution": st.get("seko_resolution", "1K"),
        "seko_models": SEKO_MODELS,
    }


def _scan_output_files(out_dir: Path) -> list[dict[str, Any]]:
    if not out_dir.exists():
        return []
    files = []
    for entry in sorted(out_dir.iterdir(), key=lambda p: p.name):
        if entry.is_file() and entry.suffix.lower() in IMAGE_EXTS:
            w, h = _image_dims(entry)
            files.append({
                "name": entry.name,
                "path": str(entry),
                "size": _fmt_size(entry.stat().st_size),
                "dims": f"{w}×{h}" if w and h else "未知",
            })
    return files


def _resolve_md_image(raw_ref: str, md_dir: Path) -> Optional[Path]:
    ref = raw_ref.strip()
    if re.search(r'\s+["\'].*["\']$', ref):
        ref = re.sub(r'\s+["\'].*["\']$', "", ref).strip()
    ref = urllib.parse.unquote(ref).split("|")[0].strip().strip("<>")
    if not ref or ref.startswith(("http://", "https://", "data:")):
        return None
    p = Path(ref).expanduser()
    candidates = [p] if p.is_absolute() else [
        md_dir / ref,
        md_dir.parent / ref,
        md_dir / "assets" / ref,
        md_dir.parent / "assets" / ref,
        WIKI_ASSETS_DIR / ref,
        WIKI_ASSETS_DIR.parent / ref,
    ]
    for c in candidates:
        if c.is_file() and c.suffix.lower() in IMAGE_EXTS:
            return c.resolve()
    # Obsidian 仅写文件名时在周边目录做一次浅层查找
    target_name = Path(ref).name
    for root in (md_dir, md_dir.parent, WIKI_ASSETS_DIR):
        if root.is_dir():
            for match in root.rglob(target_name):
                if match.is_file() and match.suffix.lower() in IMAGE_EXTS:
                    return match.resolve()
    return None


def _extract_md_date(text: str, md_path: Path) -> Optional[str]:
    m = re.search(r"(20\d{2})[-_/年]?(\d{2})[-_/月]?(\d{2})", md_path.stem)
    if m:
        return f"{m.group(1)}{m.group(2)}{m.group(3)}"
    head = "\n".join(text.splitlines()[:25])
    m = re.search(r"(20\d{2})[-_/年](\d{1,2})[-_/月](\d{1,2})", head)
    if m:
        return f"{m.group(1)}{int(m.group(2)):02d}{int(m.group(3)):02d}"
    return None


def _extract_prompt_spans(text: str) -> list[tuple[int, int, str]]:
    """提取 Markdown 中所有提示词区块（优先 fenced 代码块，同时兜底裸 MJ 参数段落）。"""
    spans: list[tuple[int, int, str]] = []
    code_pat = re.compile(r"```(?:[a-zA-Z0-9_-]*)\n([\s\S]*?)```")
    code_ranges: list[tuple[int, int]] = []
    for cm in code_pat.finditer(text):
        body = cm.group(1).strip()
        if body:
            spans.append((cm.start(), cm.end(), body))
            code_ranges.append((cm.start(), cm.end()))

    mj_flag_pat = re.compile(r"(?:^|\s)--(?:ar|v|niji|s|c|raw|hd|q|style|sref|cref|no)\b")
    for pm in re.finditer(r"(?:^|\n\n)([^\n][\s\S]*?)(?=\n\n|\Z)", text):
        p_start, p_end = pm.start(1), pm.end(1)
        if any(cs <= p_start < ce or cs < p_end <= ce for cs, ce in code_ranges):
            continue
        raw = pm.group(1).strip()
        if not raw or raw.startswith(("![", "<img", "#")) or len(raw) < 20:
            continue
        if mj_flag_pat.search(raw):
            spans.append((p_start, p_end, raw))

    spans.sort(key=lambda x: x[0])
    return spans


def _parse_markdown_assets(md_path: Path) -> dict[str, Any]:
    text = md_path.read_text(encoding="utf-8", errors="replace")
    md_dir = md_path.parent
    md_date = _extract_md_date(text, md_path)

    # 匹配 ![alt](path) / ![[path|size]] / <img src="path">
    img_pat = re.compile(
        r'!\[[^\]]*\]\(([^)]+)\)|!\[\[([^\]]+)\]\]|<img[^>]+src=["\']([^"\']+)["\']',
        re.IGNORECASE,
    )
    img_matches = list(img_pat.finditer(text))
    prompt_spans = _extract_prompt_spans(text)

    # 自动判定文档体例：首条提示词在首张图片之前 -> 先词后图（默认）；否则 -> 先图后词
    image_first = bool(img_matches and prompt_spans and img_matches[0].start() < prompt_spans[0][0])

    items: list[dict[str, Any]] = []
    seen_paths: set[str] = set()

    for idx, m in enumerate(img_matches):
        raw_ref = m.group(1) or m.group(2) or m.group(3) or ""
        resolved = _resolve_md_image(raw_ref, md_dir)
        if not resolved or str(resolved) in seen_paths:
            continue
        seen_paths.add(str(resolved))

        next_start = img_matches[idx + 1].start() if idx + 1 < len(img_matches) else len(text)
        prompt_text = ""
        if image_first:
            for ps, pe, ptxt in prompt_spans:
                if m.end() <= ps < next_start:
                    prompt_text = ptxt
                    break
            if not prompt_text:
                for ps, pe, ptxt in reversed(prompt_spans):
                    if pe <= m.start():
                        prompt_text = ptxt
                        break
        else:
            # 先词后图：优先取图片上方最近的提示词（支持多张图共享上方同一条 prompt）
            for ps, pe, ptxt in reversed(prompt_spans):
                if pe <= m.start():
                    prompt_text = ptxt
                    break
            if not prompt_text:
                for ps, pe, ptxt in prompt_spans:
                    if m.end() <= ps < next_start:
                        prompt_text = ptxt
                        break

        w, h = _image_dims(resolved)
        items.append({
            "name": resolved.name,
            "stem": resolved.stem,
            "path": str(resolved),
            "size": _fmt_size(resolved.stat().st_size),
            "dims": f"{w}×{h}" if w and h else "未知",
            "prompt": prompt_text,
            "zh": "",
        })

    return {
        "folder": str(md_path),
        "source_type": "markdown",
        "md_path": str(md_path),
        "date": md_date or "",
        "count": len(items),
        "images": items,
    }


def tool_scan_images(args: dict[str, Any]) -> dict[str, Any]:
    folder = str(args.get("folder_path", "")).strip()
    if not folder:
        raise RuntimeError("请提供本地图片文件夹或 .md 文档路径。")
    p = Path(folder).expanduser()
    if not p.exists():
        raise RuntimeError(f"路径不存在: {p}")

    # 直接传入 .md 文件：解析图文
    if p.is_file():
        if p.suffix.lower() in (".md", ".markdown"):
            res = _parse_markdown_assets(p)
            st = _load_state()
            st["last_folder"] = str(p)
            _save_state(st)
            return res
        if p.suffix.lower() in IMAGE_EXTS:
            w, h = _image_dims(p)
            return {
                "folder": str(p.parent),
                "source_type": "image",
                "count": 1,
                "images": [{
                    "name": p.name,
                    "stem": p.stem,
                    "path": str(p),
                    "size": _fmt_size(p.stat().st_size),
                    "dims": f"{w}×{h}" if w and h else "未知",
                    "prompt": "",
                    "zh": "",
                }],
            }
        raise RuntimeError(f"不支持的文件类型: {p.suffix}")

    # 传入目录：先找直接图片，若无图片则自动解析目录下的 .md 文档
    items = []
    for entry in sorted(p.iterdir(), key=lambda e: e.name):
        if entry.is_file() and entry.suffix.lower() in IMAGE_EXTS:
            w, h = _image_dims(entry)
            items.append({
                "name": entry.name,
                "stem": entry.stem,
                "path": str(entry),
                "size": _fmt_size(entry.stat().st_size),
                "dims": f"{w}×{h}" if w and h else "未知",
                "prompt": "",
                "zh": "",
            })
    if not items:
        md_files = sorted(
            [e for e in p.iterdir() if e.is_file() and e.suffix.lower() in (".md", ".markdown")],
            key=lambda e: e.stat().st_mtime,
            reverse=True,
        )
        if md_files:
            res = _parse_markdown_assets(md_files[0])
            st = _load_state()
            st["last_folder"] = str(p)
            _save_state(st)
            return res

    st = _load_state()
    st["last_folder"] = str(p)
    _save_state(st)
    return {"folder": str(p), "source_type": "folder", "count": len(items), "images": items}


def tool_run_prompt_cards(args: dict[str, Any]) -> dict[str, Any]:
    items = args.get("items") or []
    if not items:
        raise RuntimeError("没有可排版的图片项。")
    date_str = _norm_date(args.get("date"))
    out_dir = _output_dir(date_str)
    if not MAKE_CARD_SCRIPT.exists():
        raise RuntimeError(f"未找到 make_card.py: {MAKE_CARD_SCRIPT}")

    payload = []
    missing_prompts: list[str] = []
    for it in items:
        img_path = str(it.get("path") or it.get("img") or "").strip()
        prompt = str(it.get("prompt") or "").strip()
        zh = str(it.get("zh") or prompt).strip()
        name = str(it.get("name") or Path(img_path).stem).strip()
        if not img_path or not os.path.isfile(img_path):
            raise RuntimeError(f"图片不存在: {img_path}")
        if not prompt:
            missing_prompts.append(Path(img_path).name)
            continue
        payload.append({
            "img": img_path,
            "name": name,
            "prompt": prompt,
            "zh": zh or prompt,
            "date": date_str,
            "out_dir": str(out_dir),
        })
    if missing_prompts:
        preview = "、".join(missing_prompts[:3]) + (f" 等 {len(missing_prompts)} 张" if len(missing_prompts) > 3 else "")
        raise RuntimeError(f"缺少提示词，无法生成 Prompt Card：{preview}。请先导入含提示词的 .md 文档或补填提示词。")

    proc = subprocess.run(
        [sys.executable, str(MAKE_CARD_SCRIPT)],
        input=json.dumps(payload, ensure_ascii=False),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    ok_paths: list[str] = []
    errs: list[str] = []
    notes: list[str] = []
    for line in (proc.stdout or "").splitlines():
        if line.startswith("OK "):
            p_ok = line[3:].strip()
            ok_paths.append(p_ok)
            if not IS_WINDOWS:
                try:
                    os.chmod(p_ok, 0o644)
                except Exception:
                    pass
        elif line.startswith("ERR "):
            errs.append(line[4:].strip())
        elif line.startswith("NOTE "):
            notes.append(line[5:].strip())
    if not ok_paths and errs:
        raise RuntimeError("Prompt Card 生成失败: " + "; ".join(errs))
    return {
        "output_dir": str(out_dir),
        "cards": ok_paths,
        "errors": errs,
        "notes": notes,
        "outputs": _scan_output_files(out_dir),
    }


def tool_run_seko_poster(args: dict[str, Any]) -> dict[str, Any]:
    img_path = Path(str(args.get("image_path", "")).strip()).expanduser()
    if not img_path.is_file():
        raise RuntimeError(f"参考图不存在: {img_path}")
    date_str = _norm_date(args.get("date"))
    ratio_label = str(args.get("ratio") or "3:4")
    vision_ratio_id = RATIO_MAP.get(ratio_label, 4)
    model_id = str(args.get("model") or SEKO_MODEL).strip()
    quality_label = str(args.get("quality") or "low").lower()
    image_quality = QUALITY_MAP.get(quality_label, SEKO_QUALITY_LOW)
    res_label = str(args.get("resolution") or "1K").upper()
    resolution_type = RES_MAP.get(res_label, SEKO_RES_1K)
    poster_prompt = str(args.get("prompt") or SEKO_FIXED_PROMPT).strip() or SEKO_FIXED_PROMPT
    node_label = str(args.get("name") or img_path.stem).strip()

    _update_state({
        "ratio": ratio_label,
        "seko_model": model_id,
        "seko_quality": quality_label,
        "seko_resolution": res_label,
        "seko_prompt": poster_prompt,
    })
    client = SekoClient()
    canvas_id, canvas_url = _ensure_seko_canvas(client, date_str)

    target_label = f"{node_label}_海报{res_label}"
    data = img_path.read_bytes()
    sha256 = hashlib.sha256(data).hexdigest()
    md5_b64 = base64.b64encode(hashlib.md5(data).digest()).decode("ascii")
    # 确定性幂等键（不含时间戳），防止任何重试或 503 导致重复创建与重复扣费
    stable_sig = hashlib.sha256(
        f"{canvas_id}|{sha256}|{model_id}|{image_quality}|{resolution_type}|{vision_ratio_id}|{poster_prompt}".encode("utf-8")
    ).hexdigest()[:20]
    upload_key = f"dp-up-{sha256[:16]}"
    gen_key = f"dp-gen-{stable_sig}"

    # 硬防线：提交前先检查画布中是否已有同名节点在生成中或已完成，绝不重复提交
    try:
        ov = client.call_tool("get_canvas_overview", {"canvas_id": canvas_id})
        existing_node = None
        for n in (ov.get("canvas") or {}).get("nodes") or []:
            if n.get("label") == target_label:
                st_existing = (n.get("generation") or {}).get("status")
                if st_existing in ("succeeded", "running", "queued", "pending", "processing"):
                    existing_node = n
                    break
        if existing_node is not None:
            ex_status = (existing_node.get("generation") or {}).get("status")
            if ex_status == "succeeded":
                ex_items = (existing_node.get("result") or {}).get("items") or []
                if ex_items and ex_items[0].get("url"):
                    image_url = ex_items[0]["url"]
                    tmp_dir = Path(tempfile.gettempdir()) / "daily_poster_seko"
                    tmp_dir.mkdir(parents=True, exist_ok=True)
                    ext = Path(image_url.split("?")[0]).suffix or ".png"
                    safe_name = re.sub(r'[\\/:*?"<>|]', "_", node_label)
                    tmp_poster = tmp_dir / f"{safe_name}_seko_{res_label.lower()}{ext}"
                    req = urllib.request.Request(image_url, headers={"User-Agent": "daily-poster/1.0"})
                    with urllib.request.urlopen(req, timeout=120) as resp:
                        tmp_poster.write_bytes(resp.read())
                    w, h = _image_dims(tmp_poster)
                    return {
                        "canvas_id": canvas_id,
                        "canvas_url": canvas_url,
                        "operation_id": f"reused-{existing_node.get('id')}",
                        "poster_path": str(tmp_poster),
                        "poster_url": image_url,
                        "size": _fmt_size(tmp_poster.stat().st_size),
                        "dims": f"{w}×{h}" if w and h else "未知",
                        "reused": True,
                    }
            raise RuntimeError(
                f"画布中已存在任务“{target_label}”（当前状态：{ex_status}），已拦截重复提交以保护积分，请等待原任务完成。"
            )
    except RuntimeError:
        raise
    except Exception as e:
        _log(f"预检查画布状态跳过: {e}")

    safe_upload_name = img_path.name if len(img_path.name) <= 80 else f"ref_{sha256[:12]}{img_path.suffix.lower()}"
    prep = client.call_tool("prepare_media_upload", {
        "canvas_id": canvas_id,
        "idempotency_key": upload_key,
        "files": [{
            "file_name": safe_upload_name,
            "node_label": node_label[:60],
            "size": len(data),
            "sha256": sha256,
            "content_md5": md5_b64,
        }],
    })
    up = prep["uploads"][0]
    if up.get("status") == "awaiting_upload":
        req = urllib.request.Request(
            up["upload_url"],
            data=data,
            headers=up.get("upload_headers", {}),
            method="PUT",
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            if resp.status >= 300:
                raise RuntimeError(f"OSS 上传失败: HTTP {resp.status}")
    upload_id = up["upload_id"]
    ref_node_id = None
    for _ in range(30):
        comp = client.call_tool("complete_media_upload", {"upload_ids": [upload_id]})
        cu = comp["uploads"][0]
        if cu.get("status") == "succeeded":
            ref_node_id = cu["node_id"]
            break
        if cu.get("status") in ("failed", "rejected"):
            raise RuntimeError(f"Seko 图片审核/上传失败: {cu}")
        time.sleep(2)
    if not ref_node_id:
        raise RuntimeError("Seko 上传处理超时")

    gen = client.call_tool("generate_image", {
        "canvas_id": canvas_id,
        "prompt": poster_prompt,
        "image_model": model_id,
        "image_quality": image_quality,
        "resolution_type": resolution_type,
        "vision_ratio_id": vision_ratio_id,
        "ref_node_ids": [ref_node_id],
        "count": 1,
        "node_label": target_label,
        "idempotency_key": gen_key,
    })
    op = gen["operation"]
    op_id = op["id"]
    op_rev = op.get("revision", 1)

    if op.get("status") == "pending":
        try:
            client.call_tool("confirm_generation", {
                "operation_id": op_id,
                "revision": op_rev,
            })
        except Exception as e:
            # Seko 网关偶发 HTTP 503 但任务实际已提交，继续轮询 get_generation 核实
            if "503" not in str(e) and "502" not in str(e) and "504" not in str(e):
                raise
            _log(f"confirm_generation 返回网关错误 ({e})，转入 get_generation 轮询核实...")

    image_url = None
    for _ in range(120):
        info = client.call_tool("get_generation", {"operation_id": op_id})
        node = info.get("node") or {}
        gen_status = (node.get("generation") or {}).get("status") or (info.get("task") or {}).get("status")
        if gen_status == "succeeded":
            items = (node.get("result") or {}).get("items") or []
            if items and items[0].get("url"):
                image_url = items[0]["url"]
                break
        if gen_status in ("failed", "cancelled", "canceled"):
            raise RuntimeError(f"Seko 海报生成失败: status={gen_status}")
        time.sleep(3)
    if not image_url:
        raise RuntimeError("Seko 海报生成超时")

    tmp_dir = Path(tempfile.gettempdir()) / "daily_poster_seko"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(image_url.split("?")[0]).suffix or ".png"
    safe_name = re.sub(r'[\\/:*?"<>|]', "_", node_label)
    tmp_poster = tmp_dir / f"{safe_name}_seko_1k_{int(time.time())}{ext}"
    req = urllib.request.Request(image_url, headers={"User-Agent": "daily-poster/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        tmp_poster.write_bytes(resp.read())
    w, h = _image_dims(tmp_poster)
    return {
        "canvas_id": canvas_id,
        "canvas_url": canvas_url,
        "operation_id": op_id,
        "poster_path": str(tmp_poster),
        "poster_url": image_url,
        "size": _fmt_size(tmp_poster.stat().st_size),
        "dims": f"{w}×{h}" if w and h else "未知",
    }


def tool_run_dreamina_upscale(args: dict[str, Any]) -> dict[str, Any]:
    poster_path = Path(str(args.get("poster_path", "")).strip()).expanduser()
    if not poster_path.is_file():
        raise RuntimeError(f"待放大海报不存在: {poster_path}")
    date_str = _norm_date(args.get("date"))
    res_tier = str(args.get("resolution") or "2K").upper()
    if res_tier not in ("2K", "4K", "8K"):
        res_tier = "2K"
    mode = str(args.get("mode") or "pro").lower()
    if mode not in ("pro", "normal"):
        mode = "pro"
    try:
        detail = max(1, min(100, int(args.get("detail", 50))))
    except Exception:
        detail = 50
    target_name = re.sub(r'[\\/:*?"<>|]', "_", str(args.get("target_name") or poster_path.stem).strip())
    suffix_raw = re.sub(r'[\\/:*?"<>|]', "_", str(args.get("suffix") or "海报").strip()) or "海报"
    delete_source = bool(args.get("delete_source", True))

    _update_state({
        "upscale_res": res_tier,
        "upscale_mode": mode,
        "upscale_detail": detail,
        "upscale_delete_source": delete_source,
    })

    out_dir = _output_dir(date_str)
    project_id = _ensure_dreamina_project(date_str)

    # 先上传资源到即梦画布，再创建图片节点
    res_up = _run_dreamina([
        "resource", "upload",
        "--file", str(poster_path),
        "--project-id", project_id,
        "--import-kind", "external_generated",
        "--name", target_name,
    ], timeout=120)
    src_res_id = _extract_first_key(res_up, {"resourceId"})
    if not src_res_id:
        raise RuntimeError(f"未能获取即梦上传 resourceId: {json.dumps(res_up, ensure_ascii=False)[:300]}")

    up_resp = _run_dreamina([
        "node", "create", "image",
        "--project-id", project_id,
        "--title", target_name,
        "--resource-id", src_res_id,
        "--import-kind", "external_generated",
    ], timeout=120)
    src_node_id = _extract_first_key(up_resp, {"nodeId"})
    if not src_node_id:
        raise RuntimeError(f"未能获取即梦源图片 nodeId: {json.dumps(up_resp, ensure_ascii=False)[:300]}")

    # 执行高清放大（参数可选：pro/normal、2K/4K/8K、detail 1..100）
    upscale_cmd = ["node", "upscale", "image", "--project-id", project_id, "--mode", mode, "--node-id", src_node_id]
    if mode == "pro":
        upscale_cmd += ["--resolution", res_tier, "--detail", str(detail)]
    upscale_cmd += ["--wait", "--yes"]
    upscale_resp = _run_dreamina(upscale_cmd, timeout=600)
    res_id = _extract_first_key(upscale_resp, {"resourceId", "selectedResourceId"})
    if not res_id:
        raise RuntimeError(f"未能获取即梦放大结果 resourceId: {json.dumps(upscale_resp, ensure_ascii=False)[:300]}")

    out_path = out_dir / f"{target_name}_{suffix_raw}_{res_tier}.png"
    i = 2
    while out_path.exists():
        out_path = out_dir / f"{target_name}_{suffix_raw}_{res_tier}_{i}.png"
        i += 1

    _run_dreamina([
        "resource", "download", res_id,
        "--project-id", project_id,
        "--output", str(out_path),
    ], timeout=180)
    if not IS_WINDOWS:
        try:
            os.chmod(out_path, 0o644)
        except Exception:
            pass

    # 安全校验：只允许自动删除系统临时目录中的 Seko 临时海报，绝不误删用户目录原图
    seko_tmp_root = (Path(tempfile.gettempdir()) / "daily_poster_seko").resolve()
    try:
        is_seko_temp = poster_path.resolve().is_relative_to(seko_tmp_root)
    except Exception:
        is_seko_temp = False

    deleted_source = False
    if delete_source and is_seko_temp and poster_path.exists():
        try:
            poster_path.unlink()
            deleted_source = True
        except Exception as e:
            _log(f"删除临时 1K 海报失败: {e}")

    w, h = _image_dims(out_path)
    return {
        "project_id": project_id,
        "output_path": str(out_path),
        "size": _fmt_size(out_path.stat().st_size),
        "dims": f"{w}×{h}" if w and h else "未知",
        "resolution": res_tier,
        "deleted_source": deleted_source,
        "outputs": _scan_output_files(out_dir),
    }


def tool_run_daily_batch(args: dict[str, Any]) -> dict[str, Any]:
    """一站式批处理：单次调用自动串跑 Prompt Card -> Seko 分批出图 -> 即梦并发 2K 放大与清理。"""
    items = args.get("items") or []
    if not items:
        raise RuntimeError("items 不能为空。")
    date_str = _norm_date(args.get("date"))
    out_dir = _output_dir(date_str)
    _update_state({"date": date_str})

    seko_cfg = args.get("seko") or {}
    upscale_cfg = args.get("upscale") or {}
    skip_cards_all = bool(args.get("skip_cards", False))
    skip_seko_all = bool(args.get("skip_seko", False))
    skip_upscale_all = bool(args.get("skip_upscale", False))
    seko_batch_size = max(1, min(3, int(args.get("seko_batch_size", 2))))
    upscale_workers = max(1, min(4, int(args.get("upscale_workers", 3))))

    errors: list[str] = []
    cards: list[str] = []
    card_notes: list[str] = []

    # 1. 批量 Prompt Card
    if not skip_cards_all:
        card_items = [it for it in items if not it.get("skip_card")]
        if card_items:
            try:
                c_res = tool_run_prompt_cards({"date": date_str, "items": card_items})
                cards = c_res.get("cards") or []
                card_notes = c_res.get("notes") or []
                errors.extend(f"卡片: {e}" for e in (c_res.get("errors") or []))
            except Exception as e:
                errors.append(f"卡片批量失败: {e}")

    # 2. Seko 分批生成无水印 1K 海报（主线程先锁定唯一画布，避免并发重复建画布）
    seko_canvas_id = ""
    seko_canvas_url = ""
    upscale_jobs: list[dict[str, Any]] = []

    seko_targets = []
    for it in items:
        name = str(it.get("name") or Path(str(it.get("path") or it.get("img") or "")).stem).strip()
        if it.get("poster_path"):
            if not skip_upscale_all and not it.get("skip_upscale"):
                upscale_jobs.append({
                    "name": name,
                    "poster_path": str(it["poster_path"]),
                    "delete_source": bool(it.get("delete_source", False)),
                    "suffix": str(it.get("suffix") or upscale_cfg.get("suffix") or "海报"),
                })
        elif not skip_seko_all and not it.get("skip_seko"):
            seko_targets.append((name, str(it.get("path") or it.get("img") or "").strip(), bool(it.get("skip_upscale", False))))

    if seko_targets:
        init_client = SekoClient()
        seko_canvas_id, seko_canvas_url = _ensure_seko_canvas(init_client, date_str)
        base_seko_args = {
            "date": date_str,
            "model": seko_cfg.get("model") or SEKO_MODEL,
            "quality": seko_cfg.get("quality") or "low",
            "resolution": seko_cfg.get("resolution") or "1K",
            "ratio": seko_cfg.get("ratio") or "3:4",
            "prompt": seko_cfg.get("prompt") or SEKO_FIXED_PROMPT,
        }
        del_src = bool(upscale_cfg.get("delete_source", True))
        suffix = str(upscale_cfg.get("suffix") or "海报")
        for start in range(0, len(seko_targets), seko_batch_size):
            batch = seko_targets[start:start + seko_batch_size]
            with ThreadPoolExecutor(max_workers=len(batch)) as pool:
                fut_map = {
                    pool.submit(
                        tool_run_seko_poster,
                        {**base_seko_args, "image_path": path, "name": name},
                    ): (name, skip_up)
                    for name, path, skip_up in batch
                }
                for fut in as_completed(fut_map):
                    name, skip_up = fut_map[fut]
                    try:
                        r = fut.result()
                        seko_canvas_id = seko_canvas_id or r.get("canvas_id", "")
                        seko_canvas_url = seko_canvas_url or r.get("canvas_url", "")
                        if not skip_upscale_all and not skip_up:
                            upscale_jobs.append({
                                "name": name,
                                "poster_path": r["poster_path"],
                                "delete_source": del_src,
                                "suffix": suffix,
                            })
                    except Exception as e:
                        errors.append(f"Seko({name}): {e}")

    # 3. 即梦并发 2K 放大并清理临时 1K 原图
    dreamina_project_id = ""
    posters_2k: list[str] = []
    deleted_count = 0

    if upscale_jobs and not skip_upscale_all:
        dreamina_project_id = _ensure_dreamina_project(date_str)
        base_up_args = {
            "date": date_str,
            "mode": upscale_cfg.get("mode") or "pro",
            "resolution": upscale_cfg.get("resolution") or "2K",
            "detail": int(upscale_cfg.get("detail", 50)),
        }
        with ThreadPoolExecutor(max_workers=min(upscale_workers, len(upscale_jobs))) as pool:
            fut_map = {
                pool.submit(
                    tool_run_dreamina_upscale,
                    {
                        **base_up_args,
                        "poster_path": job["poster_path"],
                        "target_name": job["name"],
                        "suffix": job["suffix"],
                        "delete_source": job["delete_source"],
                    },
                ): job["name"]
                for job in upscale_jobs
            }
            for fut in as_completed(fut_map):
                name = fut_map[fut]
                try:
                    r = fut.result()
                    posters_2k.append(r["output_path"])
                    if r.get("deleted_source"):
                        deleted_count += 1
                except Exception as e:
                    errors.append(f"即梦放大({name}): {e}")

    cards.sort()
    posters_2k.sort()
    return {
        "date": date_str,
        "output_dir": str(out_dir),
        "seko_canvas_id": seko_canvas_id,
        "seko_canvas_url": seko_canvas_url,
        "dreamina_project_id": dreamina_project_id,
        "cards": cards,
        "posters_2k": posters_2k,
        "deleted_temp_count": deleted_count,
        "card_notes": card_notes,
        "errors": errors,
        "summary": f"卡片 {len(cards)}，2K海报 {len(posters_2k)}，已删临时图 {deleted_count}，报错 {len(errors)}",
    }


def tool_check_and_archive(args: dict[str, Any]) -> dict[str, Any]:
    date_str = _norm_date(args.get("date"))
    title = str(args.get("title", "")).strip()
    body = str(args.get("body", "")).strip()
    tags_raw = args.get("tags", "")
    if isinstance(tags_raw, list):
        tags = " ".join(t if t.startswith("#") else f"#{t}" for t in tags_raw if str(t).strip())
    else:
        tags = str(tags_raw).strip()
    if not title or not body:
        raise RuntimeError("标题和正文不能为空。")

    text_all = title + "\n" + body + ("\n" + tags if tags else "")
    hits = [w for w in BANNED_WORDS if w in text_all]
    if "最" in (title + "\n" + body) and not any("最" in h for h in hits):
        hits.append("含高危极限字「最」")
    canned_hits = [p for p in CANNED_PHRASES if p in (title + "\n" + body)]
    if re.search(r"[^。！？\n]*、[^。！？\n]*、[^。！？\n]*、", body):
        canned_hits.append("单句三项及以上顿号罗列(F16)")
    if not args.get("force", False) and (hits or canned_hits):
        reasons = []
        if hits:
            reasons.append("违禁词: " + "、".join(hits))
        if canned_hits:
            reasons.append("罐头/AI味废话: " + "、".join(canned_hits))
        raise RuntimeError("归档前质检未通过，请改写后重提（" + "；".join(reasons) + "）")

    target_md = Path(str(args.get("archive_path")).strip()).expanduser() if args.get("archive_path") else ARCHIVE_MD
    if args.get("save", True):
        target_md.parent.mkdir(parents=True, exist_ok=True)
        existing_non_empty = target_md.exists() and bool(target_md.read_text(encoding="utf-8", errors="replace").strip())
        if existing_non_empty:
            block = f"\n\n---\n\n### {date_str}\n\n{title}\n\n{body}\n"
        else:
            block = f"# 自媒体文案归档\n\n### {date_str}\n\n{title}\n\n{body}\n"
        if tags:
            block += f"\n{tags}\n"
        with target_md.open("a", encoding="utf-8") as f:
            f.write(block)
    return {
        "saved": bool(args.get("save", True)),
        "archive_path": str(target_md),
        "date": date_str,
        "banned_hits": hits,
        "canned_hits": canned_hits,
    }


def tool_open_output_folder(args: dict[str, Any]) -> dict[str, Any]:
    out_dir = _output_dir(args.get("date"))
    if IS_WINDOWS:
        os.startfile(str(out_dir))  # type: ignore[attr-defined]
    elif IS_MAC:
        subprocess.Popen(["open", str(out_dir)])
    else:
        subprocess.Popen(["xdg-open", str(out_dir)])
    return {"opened": str(out_dir)}


def tool_list_outputs(args: dict[str, Any]) -> dict[str, Any]:
    out_dir = _output_dir(args.get("date"))
    return {"output_dir": str(out_dir), "outputs": _scan_output_files(out_dir)}


def tool_pick_folder(_args: dict[str, Any]) -> dict[str, Any]:
    if IS_MAC:
        try:
            out = subprocess.check_output(
                ["osascript", "-e", 'POSIX path of (choose folder with prompt "选择当日图片文件夹")'],
                text=True,
                timeout=120,
            ).strip()
            if not out:
                return {"cancelled": True}
            return tool_scan_images({"folder_path": out})
        except subprocess.CalledProcessError:
            return {"cancelled": True}
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        selected = filedialog.askdirectory(title="选择当日图片文件夹")
        root.destroy()
        if not selected:
            return {"cancelled": True}
        return tool_scan_images({"folder_path": selected})
    except Exception as e:
        raise RuntimeError(f"无法打开系统文件夹选择器，请直接粘贴路径扫描: {e}") from e


def tool_pick_files(_args: dict[str, Any]) -> dict[str, Any]:
    selected_paths: list[str] = []
    if IS_MAC:
        try:
            script = (
                'set fs to choose file with prompt "选择图片或 Markdown 文档" '
                'with multiple selections allowed\n'
                'set out to ""\n'
                'repeat with f in fs\n'
                '  set out to out & POSIX path of f & linefeed\n'
                'end repeat\n'
                'return out'
            )
            out = subprocess.check_output(["osascript", "-e", script], text=True, timeout=120).strip()
            selected_paths = [line.strip() for line in out.splitlines() if line.strip()]
        except subprocess.CalledProcessError:
            return {"cancelled": True}
    else:
        try:
            import tkinter as tk
            from tkinter import filedialog
            root = tk.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            selected_paths = list(filedialog.askopenfilenames(
                title="选择图片或 Markdown 文档",
                filetypes=[("图片或 Markdown", "*.png *.jpg *.jpeg *.webp *.md *.markdown"), ("所有文件", "*.*")],
            ))
            root.destroy()
        except Exception as e:
            raise RuntimeError(f"无法打开系统文件选择器，请直接粘贴路径扫描: {e}") from e
    if not selected_paths:
        return {"cancelled": True}
    try:
        items = []
        md_date = ""
        md_path = ""
        for line in selected_paths:
            p = Path(line.strip())
            if not p.is_file():
                continue
            if p.suffix.lower() in (".md", ".markdown"):
                parsed = _parse_markdown_assets(p)
                items.extend(parsed["images"])
                md_date = md_date or parsed.get("date", "")
                md_path = str(p)
            elif p.suffix.lower() in IMAGE_EXTS:
                w, h = _image_dims(p)
                items.append({
                    "name": p.name,
                    "stem": p.stem,
                    "path": str(p),
                    "size": _fmt_size(p.stat().st_size),
                    "dims": f"{w}×{h}" if w and h else "未知",
                    "prompt": "",
                    "zh": "",
                })
        return {"count": len(items), "images": items, "date": md_date, "md_path": md_path}
    except subprocess.CalledProcessError:
        return {"cancelled": True}


TOOLS: list[dict[str, Any]] = [
    {
        "name": "open_daily_poster",
        "title": "每日海报工坊",
        "description": "打开每日海报自动化工坊面板（Prompt Card → Seko 1K 海报 → 即梦 2K 放大 → 文案归档）。",
        "inputSchema": {"type": "object", "properties": {"date": {"type": "string"}}},
        "_meta": {
            "ui": {"resourceUri": APP_URI},
            "com.google.antigravity/ui": {
                "entrypoints": [
                    {"type": "aux_pane", "title": "每日海报工坊", "hideFloatingComposer": True},
                    {"type": "global", "title": "每日海报工坊"},
                ]
            },
        },
    },
    {
        "name": "get_state",
        "title": "读取工坊状态",
        "description": "读取当日配置与输出目录状态。",
        "inputSchema": {"type": "object", "properties": {"date": {"type": "string"}}},
    },
    {
        "name": "pick_folder",
        "title": "选择图片文件夹",
        "description": "弹出系统文件夹选择器并扫描图片元数据（零视觉 token）。",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "pick_files",
        "title": "选择图片文件",
        "description": "弹出系统文件选择器导入单张/多张图片或 Markdown 文档元数据（零视觉 token）。",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "scan_images",
        "title": "扫描文件夹图片",
        "description": "仅读取本地文件夹或 .md 文档内图片的文件名、大小、分辨率与附近提示词（绝不读取图像内容）。",
        "inputSchema": {
            "type": "object",
            "properties": {"folder_path": {"type": "string"}},
            "required": ["folder_path"],
        },
    },
    {
        "name": "run_prompt_cards",
        "title": "生成 Prompt Card",
        "description": "批量渲染 1536×2048 茶白提示词卡片到 ~/Downloads/YYYYMMDD/（可通过 DAILY_POSTER_OUTPUT_ROOT 覆盖）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "date": {"type": "string"},
                "items": {"type": "array", "items": {"type": "object"}},
            },
            "required": ["items"],
        },
    },
    {
        "name": "run_seko_poster",
        "title": "Seko 生成 1K 海报",
        "description": "使用 Seko 指定模型（默认全能图片 G2 / low / 1K，固定提示词）直接提交并下载无水印临时海报。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "image_path": {"type": "string"},
                "name": {"type": "string"},
                "ratio": {"type": "string"},
                "model": {"type": "string"},
                "quality": {"type": "string"},
                "resolution": {"type": "string"},
                "prompt": {"type": "string"},
                "date": {"type": "string"},
            },
            "required": ["image_path"],
        },
    },
    {
        "name": "run_dreamina_upscale",
        "title": "即梦双档 2K 放大",
        "description": "调用即梦超清/智能超清（可选 pro/normal、2K/4K/8K、detail 1..100）放大任意本地图片或 Seko 临时海报，保存到 ~/Downloads/YYYYMMDD/，仅自动删除系统临时目录中的 Seko 原海报，绝不删除用户原图。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "poster_path": {"type": "string"},
                "target_name": {"type": "string"},
                "suffix": {"type": "string"},
                "mode": {"type": "string"},
                "resolution": {"type": "string"},
                "detail": {"type": "integer"},
                "date": {"type": "string"},
                "delete_source": {"type": "boolean"},
            },
            "required": ["poster_path"],
        },
    },
    {
        "name": "run_daily_batch",
        "title": "一站式批量出图与放大",
        "description": "单次调用自动串跑 Prompt Card、Seko 分批生图（唯一画布+防重扣）与即梦并发 2K 放大及清理，将多轮工具调用压缩为 1 次。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "date": {"type": "string"},
                "items": {"type": "array", "items": {"type": "object"}},
                "seko": {"type": "object"},
                "upscale": {"type": "object"},
                "seko_batch_size": {"type": "integer"},
                "upscale_workers": {"type": "integer"},
                "skip_cards": {"type": "boolean"},
                "skip_seko": {"type": "boolean"},
                "skip_upscale": {"type": "boolean"},
            },
            "required": ["items"],
        },
    },
    {
        "name": "archive_copywriting",
        "title": "检查并归档自媒体文案",
        "description": "前置拦截违禁词、罐头废话与正文 AI 免责声明，校验通过后按 ### YYYYMMDD 追加到【语录】自媒体网感.md（支持 archive_path 覆盖）。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "date": {"type": "string"},
                "title": {"type": "string"},
                "body": {"type": "string"},
                "tags": {"type": "string"},
                "archive_path": {"type": "string"},
                "save": {"type": "boolean"},
                "force": {"type": "boolean"},
            },
            "required": ["title", "body"],
        },
    },
    {
        "name": "open_output_folder",
        "title": "打开当日成品目录",
        "description": "在系统文件管理器（Finder / 资源管理器）中打开当日成品目录。",
        "inputSchema": {"type": "object", "properties": {"date": {"type": "string"}}},
    },
    {
        "name": "list_outputs",
        "title": "列出当日成品",
        "description": "列出当日成品目录中的卡片与高清海报。",
        "inputSchema": {"type": "object", "properties": {"date": {"type": "string"}}},
    },
]

HANDLERS = {
    "open_daily_poster": tool_get_state,
    "get_state": tool_get_state,
    "pick_folder": tool_pick_folder,
    "pick_files": tool_pick_files,
    "scan_images": tool_scan_images,
    "run_prompt_cards": tool_run_prompt_cards,
    "run_seko_poster": tool_run_seko_poster,
    "run_dreamina_upscale": tool_run_dreamina_upscale,
    "run_daily_batch": tool_run_daily_batch,
    "archive_copywriting": tool_check_and_archive,
    "open_output_folder": tool_open_output_folder,
    "list_outputs": tool_list_outputs,
}


def _send(obj: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _handle(msg: dict[str, Any]) -> Optional[dict[str, Any]]:
    method = msg.get("method")
    req_id = msg.get("id")
    params = msg.get("params") or {}

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2025-03-26",
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"listChanged": False, "subscribe": False},
                },
                "serverInfo": {"name": "daily-poster", "version": "1.0.0"},
            },
        }
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "resources/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "resources": [{
                    "uri": APP_URI,
                    "name": "每日海报工坊",
                    "description": "苹果极简黑白风格每日海报流水线控制台",
                    "mimeType": "text/html;profile=mcp-app",
                }]
            },
        }
    if method == "resources/read":
        uri = params.get("uri")
        if uri == APP_URI and APP_HTML_PATH.exists():
            html = APP_HTML_PATH.read_text(encoding="utf-8")
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "contents": [{
                        "uri": APP_URI,
                        "mimeType": "text/html;profile=mcp-app",
                        "text": html,
                        "_meta": {
                            "ui": {"prefersBorder": False},
                            "com.google.antigravity/ui": {"scrollable": False},
                        },
                    }]
                },
            }
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32002, "message": f"Resource not found: {uri}"},
        }
    if method == "tools/call":
        name = params.get("name", "")
        arguments = params.get("arguments") or {}
        fn = HANDLERS.get(name)
        if not fn:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Unknown tool: {name}"},
            }
        try:
            data = fn(arguments)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
                    "structuredContent": data,
                    "isError": False,
                },
            }
        except Exception as e:
            _log(f"{name} failed: {e}")
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": str(e)}],
                    "isError": True,
                },
            }
    if req_id is not None:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }
    return None


def _run_cli(argv: list[str]) -> int:
    if "--list-tools" in argv:
        items = [{"name": t["name"], "title": t.get("title", ""), "description": t.get("description", "")} for t in TOOLS]
        print(json.dumps({"ok": True, "tools": items}, ensure_ascii=False))
        return 0
    tool_name = ""
    args_raw: Optional[str] = None
    args_file: Optional[str] = None
    use_stdin = False
    i = 0
    while i < len(argv):
        tok = argv[i]
        if tok == "--tool" and i + 1 < len(argv):
            tool_name = argv[i + 1]
            i += 2
        elif tok == "--args" and i + 1 < len(argv):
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
    if not tool_name:
        print(json.dumps({"ok": False, "error": "缺少 --tool <name> 参数"}, ensure_ascii=False))
        return 2
    fn = HANDLERS.get(tool_name)
    if not fn:
        print(json.dumps({"ok": False, "error": f"未知工具: {tool_name}"}, ensure_ascii=False))
        return 2
    arguments: dict[str, Any] = {}
    try:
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
        data = fn(arguments)
        print(json.dumps({"ok": True, "data": data}, ensure_ascii=False))
        return 0
    except Exception as e:
        _log(f"CLI {tool_name} failed: {e}")
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        return 1


def main() -> int:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if len(sys.argv) > 1 and any(flag in sys.argv[1:] for flag in ("--tool", "--list-tools")):
        return _run_cli(sys.argv[1:])
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = _handle(msg)
        if resp is not None:
            _send(resp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
