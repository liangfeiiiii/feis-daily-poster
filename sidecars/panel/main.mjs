import { spawn } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { createRequire } from 'node:module';
import { homedir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = dirname(fileURLToPath(import.meta.url));
const PLUGIN_ROOT = resolve(HERE, '..', '..');
const SERVER_PY = join(PLUGIN_ROOT, 'server.py');
const APP_HTML = join(PLUGIN_ROOT, 'ui', 'app.html');
const IS_WIN = process.platform === 'win32';

function resolvePythonBin() {
  const home = homedir();
  const candidates = [process.env.DAILY_POSTER_PYTHON];
  if (IS_WIN) {
    candidates.push(
      join(home, '.local', 'bin', 'python3.13.exe'),
      join(home, '.local', 'bin', 'python3.12.exe'),
      join(home, '.local', 'bin', 'python3.11.exe'),
      join(home, '.local', 'bin', 'python3.10.exe'),
      join(home, '.hub', 'runtimes', 'python', 'python.exe'),
    );
  } else {
    candidates.push(
      '/opt/homebrew/bin/python3',
      '/usr/local/bin/python3',
      join(home, '.local', 'bin', 'python3'),
      '/usr/bin/python3',
    );
  }
  for (const c of candidates) {
    if (c && existsSync(c)) return c;
  }
  return IS_WIN ? 'python' : 'python3';
}

const PYTHON_BIN = resolvePythonBin();

async function loadSidecarSdk() {
  try {
    return await import('sidecar_sdk');
  } catch {
    try {
      const resolved = createRequire(import.meta.url).resolve('sidecar_sdk');
      return await import(pathToFileURL(resolved).href);
    } catch {
      const fallback = join(
        homedir(),
        '.gemini',
        'antigravity',
        'lib',
        'node_modules',
        'sidecar_sdk',
        'index.mjs',
      );
      return await import(pathToFileURL(fallback).href);
    }
  }
}

function runPythonTool(name, args = {}) {
  return new Promise((resolvePromise) => {
    const isBatch = name === 'run_daily_batch';
    const isLong = isBatch || name === 'run_seko_poster' || name === 'run_dreamina_upscale';
    const isPicker = name === 'pick_folder' || name === 'pick_files';
    const timeoutMs = isBatch ? 30 * 60 * 1000 : (isLong ? 20 * 60 * 1000 : 5 * 60 * 1000);

    const env = {
      ...process.env,
      PYTHONUTF8: '1',
      PYTHONIOENCODING: 'utf-8',
    };

    const child = spawn(PYTHON_BIN, [SERVER_PY, '--tool', String(name || ''), '--stdin'], {
      cwd: PLUGIN_ROOT,
      env,
      ...(IS_WIN ? { windowsHide: !isPicker } : {}),
      stdio: ['pipe', 'pipe', 'pipe'],
    });

    let stdout = '';
    let stderr = '';
    let settled = false;

    const timer = setTimeout(() => {
      if (settled) return;
      settled = true;
      try {
        child.kill('SIGKILL');
      } catch {}
      resolvePromise({ ok: false, error: `工具 ${name} 执行超时` });
    }, timeoutMs);

    child.stdout.on('data', (chunk) => {
      stdout += chunk.toString('utf8');
    });
    child.stderr.on('data', (chunk) => {
      stderr += chunk.toString('utf8');
    });
    child.on('error', (err) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolvePromise({ ok: false, error: `无法启动 Python (${PYTHON_BIN}): ${err.message}` });
    });
    child.on('close', (code) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      const lines = stdout
        .split(/\r?\n/)
        .map((s) => s.trim())
        .filter(Boolean);
      for (let i = lines.length - 1; i >= 0; i--) {
        try {
          const parsed = JSON.parse(lines[i]);
          if (parsed && typeof parsed === 'object' && 'ok' in parsed) {
            resolvePromise(parsed);
            return;
          }
        } catch {}
      }
      resolvePromise({
        ok: false,
        error: stderr.trim() || stdout.trim() || `Python 退出码 ${code}`,
      });
    });

    try {
      child.stdin.write(JSON.stringify(args || {}));
      child.stdin.end();
    } catch {}
  });
}

function readAppHtml() {
  return readFileSync(APP_HTML, 'utf8');
}

if (process.env.ANTIGRAVITY_SIDECAR_WEB_PORT) {
  const { SidecarApp, Response } = await loadSidecarSdk();
  const app = new SidecarApp();

  app.api(
    '/',
    () =>
      new Response(readAppHtml(), {
        contentType: 'text/html; charset=utf-8',
        headers: { 'Cache-Control': 'no-store' },
      }),
    'GET',
  );

  app.api(
    '/api/tool',
    async (data) => {
      const name = String(data?.name || '').trim();
      if (!name) {
        return new Response(JSON.stringify({ ok: false, error: '缺少工具名称' }), {
          status: 400,
          contentType: 'application/json; charset=utf-8',
        });
      }
      const result = await runPythonTool(name, data?.arguments || {});
      return new Response(JSON.stringify(result), {
        status: result.ok ? 200 : 400,
        contentType: 'application/json; charset=utf-8',
      });
    },
    'POST',
  );

  await app.run();
} else {
  const port = Number(process.env.DAILY_POSTER_PORT || 17892);
  const server = createServer((req, res) => {
    const url = new URL(req.url || '/', `http://127.0.0.1:${port}`);
    if (req.method === 'GET' && url.pathname === '/') {
      res.writeHead(200, {
        'Content-Type': 'text/html; charset=utf-8',
        'Cache-Control': 'no-store',
      });
      res.end(readAppHtml());
      return;
    }
    if (req.method === 'GET' && url.pathname === '/preload.js') {
      res.writeHead(200, { 'Content-Type': 'application/javascript; charset=utf-8' });
      res.end('// standalone preview');
      return;
    }
    if (req.method === 'POST' && url.pathname === '/api/tool') {
      let body = '';
      req.on('data', (c) => {
        body += c;
      });
      req.on('end', async () => {
        try {
          const parsed = JSON.parse(body || '{}');
          const result = await runPythonTool(parsed.name, parsed.arguments || {});
          res.writeHead(result.ok ? 200 : 400, {
            'Content-Type': 'application/json; charset=utf-8',
          });
          res.end(JSON.stringify(result));
        } catch (err) {
          res.writeHead(500, { 'Content-Type': 'application/json; charset=utf-8' });
          res.end(JSON.stringify({ ok: false, error: err.message }));
        }
      });
      return;
    }
    res.writeHead(404);
    res.end('Not found');
  });
  server.listen(port, '127.0.0.1', () => {
    console.log(`daily-poster preview: http://127.0.0.1:${port}`);
  });
}
