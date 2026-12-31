'use strict';

const fs = require('node:fs');
const http = require('node:http');
const os = require('node:os');
const path = require('node:path');
const { execFile } = require('node:child_process');

const DEFAULT_CUA_BIN = '/data/storage/el1/bundle/libs/arm64/ark-cua.bin';
const PROTOCOL_VERSION = '2024-11-05';

function getCuaBin() {
  return process.env.ARK_CUA_BIN || DEFAULT_CUA_BIN;
}

function getCapturesDir() {
  const home = process.env.HOME || os.homedir();
  return path.join(home, '.gemini', 'antigravity', 'captures');
}

function getBridgeMetaPath() {
  const home = process.env.HOME || os.homedir();
  return path.join(home, '.gemini', 'antigravity', '.ark-bridge.json');
}

function captureViaElectronBridge(filePath, fmt, quality, timeoutMs = 15000) {
  return new Promise((resolve) => {
    const metaPath = getBridgeMetaPath();
    let meta;
    try {
      if (!fs.existsSync(metaPath)) {
        resolve({ ok: false, error: 'Electron bridge metadata not found' });
        return;
      }
      meta = JSON.parse(fs.readFileSync(metaPath, 'utf8'));
    } catch (err) {
      resolve({ ok: false, error: `Failed to read bridge metadata: ${err?.message || String(err)}` });
      return;
    }
    if (!meta || !meta.port || !meta.token) {
      resolve({ ok: false, error: 'Invalid Electron bridge metadata' });
      return;
    }
    const payload = JSON.stringify({
      format: fmt,
      quality,
      outputPath: filePath,
    });
    const req = http.request(
      {
        hostname: '127.0.0.1',
        port: Number(meta.port),
        path: '/capture',
        method: 'POST',
        timeout: timeoutMs,
        headers: {
          'Content-Type': 'application/json',
          'Content-Length': Buffer.byteLength(payload),
          Authorization: `Bearer ${meta.token}`,
        },
      },
      (res) => {
        const chunks = [];
        res.on('data', (chunk) => chunks.push(chunk));
        res.on('end', () => {
          const text = Buffer.concat(chunks).toString('utf8');
          try {
            const parsed = JSON.parse(text);
            if (res.statusCode === 200 && parsed && parsed.ok !== false) {
              resolve(parsed);
            } else {
              resolve({ ok: false, error: parsed?.error || `Bridge HTTP ${res.statusCode}` });
            }
          } catch {
            resolve({ ok: false, error: `Bridge invalid JSON (HTTP ${res.statusCode})` });
          }
        });
      },
    );
    req.on('timeout', () => {
      req.destroy();
      resolve({ ok: false, error: 'Electron bridge /capture timeout' });
    });
    req.on('error', (err) => {
      resolve({ ok: false, error: `Electron bridge error: ${err?.message || String(err)}` });
    });
    req.write(payload);
    req.end();
  });
}

function runCua(args, timeoutMs = 20000) {
  const bin = getCuaBin();
  return new Promise((resolve, reject) => {
    if (!fs.existsSync(bin)) {
      reject(new Error(`ark-cua binary not found at ${bin}. Build with build_cua.sh and repack HAP.`));
      return;
    }
    execFile(bin, args, { timeout: timeoutMs, maxBuffer: 4 * 1024 * 1024 }, (err, stdout, stderr) => {
      const text = String(stdout || '').trim();
      const lastLine = text ? text.split('\n').pop() : '';
      let parsed = null;
      if (lastLine) {
        try {
          parsed = JSON.parse(lastLine);
        } catch {
          parsed = null;
        }
      }
      if (parsed && typeof parsed === 'object') {
        if (err && parsed.ok === true && err.signal === 'SIGSEGV') {
          resolve(parsed);
        } else if (err && parsed.ok !== false) {
          resolve({ ok: false, error: err.message, raw: lastLine });
        } else {
          resolve(parsed);
        }
        return;
      }
      if (err) {
        reject(new Error(String(stderr || err.message || 'ark-cua execution failed').trim()));
        return;
      }
      resolve({ ok: true, raw: text });
    });
  });
}

async function resolveCoords(x, y, coordSpace) {
  const nx = Number(x);
  const ny = Number(y);
  if (!Number.isFinite(nx) || !Number.isFinite(ny)) {
    throw new Error('Coordinates must be finite numbers');
  }
  const space = coordSpace || 'logical';
  if (space === 'physical') {
    return { x: Math.round(nx), y: Math.round(ny), physical: true };
  }
  if (space === 'normalized_1000') {
    const info = await runCua(['info'], 5000);
    if (!info || info.ok === false || !info.logicalWidth || !info.logicalHeight) {
      throw new Error(`Unable to read display dimensions for normalized_1000 mapping: ${JSON.stringify(info)}`);
    }
    return {
      x: Math.round((nx / 1000) * info.logicalWidth),
      y: Math.round((ny / 1000) * info.logicalHeight),
      physical: false,
    };
  }
  return { x: Math.round(nx), y: Math.round(ny), physical: false };
}

const TOOLS = [
  {
    name: 'computer_screen_info',
    description: 'Query HarmonyOS PC display dimensions (physical/logical vp), virtualPixelRatio, DPI, and input injection authorization status.',
    inputSchema: { type: 'object', properties: {}, additionalProperties: false },
  },
  {
    name: 'computer_request_auth',
    description: 'Prompt the user for HarmonyOS input injection authorization (CONTROL_DEVICE / OH_Input_RequestInjection).',
    inputSchema: {
      type: 'object',
      properties: {
        timeoutMs: { type: 'integer', minimum: 1000, maximum: 60000, default: 15000 },
      },
      additionalProperties: false,
    },
  },
  {
    name: 'computer_screenshot',
    description: 'Capture the HarmonyOS PC desktop screen natively via OH_NativeDisplayManager_CaptureScreenPixelmap and return both metadata and the image.',
    inputSchema: {
      type: 'object',
      properties: {
        format: { type: 'string', enum: ['jpeg', 'png'], default: 'jpeg' },
        quality: { type: 'integer', minimum: 40, maximum: 100, default: 85 },
      },
      additionalProperties: false,
    },
  },
  {
    name: 'computer_click',
    description: 'Move cursor and click on the HarmonyOS PC screen.',
    inputSchema: {
      type: 'object',
      properties: {
        x: { type: 'number' },
        y: { type: 'number' },
        coordSpace: { type: 'string', enum: ['logical', 'physical', 'normalized_1000'], default: 'logical' },
        button: { type: 'string', enum: ['left', 'right', 'middle'], default: 'left' },
        count: { type: 'integer', enum: [1, 2], default: 1 },
      },
      required: ['x', 'y'],
      additionalProperties: false,
    },
  },
  {
    name: 'computer_move',
    description: 'Move the mouse cursor to the target position.',
    inputSchema: {
      type: 'object',
      properties: {
        x: { type: 'number' },
        y: { type: 'number' },
        coordSpace: { type: 'string', enum: ['logical', 'physical', 'normalized_1000'], default: 'logical' },
      },
      required: ['x', 'y'],
      additionalProperties: false,
    },
  },
  {
    name: 'computer_drag',
    description: 'Drag the mouse smoothly from (x1, y1) to (x2, y2).',
    inputSchema: {
      type: 'object',
      properties: {
        x1: { type: 'number' },
        y1: { type: 'number' },
        x2: { type: 'number' },
        y2: { type: 'number' },
        coordSpace: { type: 'string', enum: ['logical', 'physical', 'normalized_1000'], default: 'logical' },
        steps: { type: 'integer', minimum: 2, maximum: 60, default: 12 },
        durationMs: { type: 'integer', minimum: 20, maximum: 5000, default: 240 },
      },
      required: ['x1', 'y1', 'x2', 'y2'],
      additionalProperties: false,
    },
  },
  {
    name: 'computer_scroll',
    description: 'Scroll vertically or horizontally at the given screen coordinates.',
    inputSchema: {
      type: 'object',
      properties: {
        x: { type: 'number' },
        y: { type: 'number' },
        delta: { type: 'number' },
        axis: { type: 'string', enum: ['vertical', 'horizontal'], default: 'vertical' },
        coordSpace: { type: 'string', enum: ['logical', 'physical', 'normalized_1000'], default: 'logical' },
      },
      required: ['x', 'y', 'delta'],
      additionalProperties: false,
    },
  },
  {
    name: 'computer_key',
    description: 'Press a single key or modifier combo (e.g. "enter", "meta", "ctrl+c", "alt+tab").',
    inputSchema: {
      type: 'object',
      properties: {
        combo: { type: 'string', minLength: 1 },
      },
      required: ['combo'],
      additionalProperties: false,
    },
  },
  {
    name: 'computer_type',
    description: 'Type printable ASCII text using keyboard events.',
    inputSchema: {
      type: 'object',
      properties: {
        text: { type: 'string' },
      },
      required: ['text'],
      additionalProperties: false,
    },
  },
];

let inputAuthorized = false;

async function ensureInputAuthorized() {
  if (inputAuthorized) return { ok: true };
  try {
    const info = await runCua(['info'], 5000);
    if (info && info.ok !== false && info.injectionStatus === 'AUTHORIZED') {
      inputAuthorized = true;
      return { ok: true };
    }
  } catch {
    // Fall through to request-auth attempt
  }
  const auth = await runCua(['request-auth', '15000'], 20000);
  if (auth && auth.ok !== false && auth.status === 'AUTHORIZED') {
    inputAuthorized = true;
    return { ok: true };
  }
  return {
    ok: false,
    error: auth?.error || `Input injection not authorized (status=${auth?.status || 'UNKNOWN'})`,
    status: auth?.status || 'UNKNOWN',
  };
}

async function callTool(name, args = {}) {
  switch (name) {
    case 'computer_screen_info': {
      const res = await runCua(['info'], 5000);
      return { content: [{ type: 'text', text: JSON.stringify(res) }], isError: res.ok === false };
    }
    case 'computer_request_auth': {
      const timeout = Number.isInteger(args.timeoutMs) ? args.timeoutMs : 15000;
      const res = await runCua(['request-auth', String(timeout)], timeout + 5000);
      return { content: [{ type: 'text', text: JSON.stringify(res) }], isError: res.ok === false };
    }
    case 'computer_screenshot': {
      const fmt = args.format === 'png' ? 'png' : 'jpeg';
      const quality = Number.isInteger(args.quality) ? args.quality : 85;
      const dir = getCapturesDir();
      fs.mkdirSync(dir, { recursive: true, mode: 0o700 });
      const ts = new Date().toISOString().replace(/[:.]/g, '-');
      let filePath = path.join(dir, `cua-${ts}.${fmt === 'png' ? 'png' : 'jpg'}`);
      let res = await runCua(['screenshot', filePath, fmt, String(quality)], 15000);
      if (res.ok === false) {
        const fb = await captureViaElectronBridge(filePath, fmt, quality, 15000);
        if (fb.ok !== false) {
          if (fb.path) filePath = fb.path;
          let info = null;
          try {
            info = await runCua(['info'], 5000);
          } catch {
            info = null;
          }
          res = {
            ...fb,
            ...(info && info.ok !== false
              ? {
                  logicalWidth: info.logicalWidth,
                  logicalHeight: info.logicalHeight,
                  physicalWidth: info.physicalWidth,
                  physicalHeight: info.physicalHeight,
                  virtualPixelRatio: info.virtualPixelRatio,
                }
              : {}),
            fallbackFrom: res.error || 'ark-cua screenshot failed',
          };
        } else {
          return {
            content: [{ type: 'text', text: JSON.stringify({ ok: false, error: res.error, code: res.code, bridgeError: fb.error }) }],
            isError: true,
          };
        }
      }
      const actualFmt = res.format === 'png' ? 'png' : fmt === 'png' ? 'png' : 'jpeg';
      const content = [{ type: 'text', text: JSON.stringify(res) }];
      if (fs.existsSync(filePath)) {
        const imgBuf = fs.readFileSync(filePath);
        content.push({
          type: 'image',
          mimeType: actualFmt === 'png' ? 'image/png' : 'image/jpeg',
          data: imgBuf.toString('base64'),
        });
      }
      return { content, isError: false };
    }
    case 'computer_click': {
      const auth = await ensureInputAuthorized();
      if (!auth.ok) {
        return { content: [{ type: 'text', text: JSON.stringify(auth) }], isError: true };
      }
      const c = await resolveCoords(args.x, args.y, args.coordSpace);
      const btn = args.button || 'left';
      const count = Number.isInteger(args.count) ? args.count : 1;
      const cmdArgs = ['click', String(c.x), String(c.y), btn, String(count)];
      if (c.physical) cmdArgs.push('--physical');
      const res = await runCua(cmdArgs, 10000);
      if (res.ok === false) inputAuthorized = false;
      return { content: [{ type: 'text', text: JSON.stringify(res) }], isError: res.ok === false };
    }
    case 'computer_move': {
      const auth = await ensureInputAuthorized();
      if (!auth.ok) {
        return { content: [{ type: 'text', text: JSON.stringify(auth) }], isError: true };
      }
      const c = await resolveCoords(args.x, args.y, args.coordSpace);
      const cmdArgs = ['move', String(c.x), String(c.y)];
      if (c.physical) cmdArgs.push('--physical');
      const res = await runCua(cmdArgs, 5000);
      if (res.ok === false) inputAuthorized = false;
      return { content: [{ type: 'text', text: JSON.stringify(res) }], isError: res.ok === false };
    }
    case 'computer_drag': {
      const auth = await ensureInputAuthorized();
      if (!auth.ok) {
        return { content: [{ type: 'text', text: JSON.stringify(auth) }], isError: true };
      }
      const p1 = await resolveCoords(args.x1, args.y1, args.coordSpace);
      const p2 = await resolveCoords(args.x2, args.y2, args.coordSpace);
      const steps = Number.isInteger(args.steps) ? args.steps : 12;
      const dur = Number.isInteger(args.durationMs) ? args.durationMs : 240;
      const cmdArgs = ['drag', String(p1.x), String(p1.y), String(p2.x), String(p2.y), String(steps), String(dur)];
      if (p1.physical) cmdArgs.push('--physical');
      const res = await runCua(cmdArgs, Math.max(10000, dur + 5000));
      if (res.ok === false) inputAuthorized = false;
      return { content: [{ type: 'text', text: JSON.stringify(res) }], isError: res.ok === false };
    }
    case 'computer_scroll': {
      const auth = await ensureInputAuthorized();
      if (!auth.ok) {
        return { content: [{ type: 'text', text: JSON.stringify(auth) }], isError: true };
      }
      const c = await resolveCoords(args.x, args.y, args.coordSpace);
      const axis = args.axis === 'horizontal' ? 'horizontal' : 'vertical';
      const cmdArgs = ['scroll', String(c.x), String(c.y), String(args.delta), axis];
      if (c.physical) cmdArgs.push('--physical');
      const res = await runCua(cmdArgs, 5000);
      if (res.ok === false) inputAuthorized = false;
      return { content: [{ type: 'text', text: JSON.stringify(res) }], isError: res.ok === false };
    }
    case 'computer_key': {
      const auth = await ensureInputAuthorized();
      if (!auth.ok) {
        return { content: [{ type: 'text', text: JSON.stringify(auth) }], isError: true };
      }
      const res = await runCua(['key', String(args.combo || '')], 5000);
      if (res.ok === false) inputAuthorized = false;
      return { content: [{ type: 'text', text: JSON.stringify(res) }], isError: res.ok === false };
    }
    case 'computer_type': {
      const auth = await ensureInputAuthorized();
      if (!auth.ok) {
        return { content: [{ type: 'text', text: JSON.stringify(auth) }], isError: true };
      }
      const res = await runCua(['type', String(args.text || '')], 20000);
      if (res.ok === false) inputAuthorized = false;
      return { content: [{ type: 'text', text: JSON.stringify(res) }], isError: res.ok === false };
    }
    default:
      throw new Error(`Unknown tool: ${name}`);
  }
}

let useContentLength = false;

function writeMessage(msg) {
  const json = JSON.stringify(msg);
  if (useContentLength) {
    const bytes = Buffer.from(json, 'utf8');
    process.stdout.write(`Content-Length: ${bytes.length}\r\n\r\n`);
    process.stdout.write(bytes);
  } else {
    process.stdout.write(`${json}\n`);
  }
}

async function handleRequest(msg) {
  if (!msg || typeof msg !== 'object') return;
  const { id, method, params } = msg;
  const isNotification = id === undefined || id === null;

  try {
    if (method === 'initialize') {
      if (!isNotification) {
        writeMessage({
          jsonrpc: '2.0',
          id,
          result: {
            protocolVersion: PROTOCOL_VERSION,
            capabilities: { tools: {} },
            serverInfo: { name: 'ark-cua', version: '1.0.0' },
          },
        });
      }
      return;
    }
    if (method === 'notifications/initialized' || method === 'notifications/cancelled') {
      return;
    }
    if (method === 'ping') {
      if (!isNotification) writeMessage({ jsonrpc: '2.0', id, result: {} });
      return;
    }
    if (method === 'tools/list') {
      if (!isNotification) {
        writeMessage({ jsonrpc: '2.0', id, result: { tools: TOOLS } });
      }
      return;
    }
    if (method === 'tools/call') {
      const name = params?.name;
      const toolArgs = params?.arguments || {};
      const result = await callTool(name, toolArgs);
      if (!isNotification) {
        writeMessage({ jsonrpc: '2.0', id, result });
      }
      return;
    }
    if (!isNotification) {
      writeMessage({
        jsonrpc: '2.0',
        id,
        error: { code: -32601, message: `Method not found: ${method}` },
      });
    }
  } catch (err) {
    if (!isNotification) {
      writeMessage({
        jsonrpc: '2.0',
        id,
        error: { code: -32000, message: err?.message || String(err) },
      });
    }
  }
}

let inBuf = Buffer.alloc(0);

function drainBuffer() {
  while (inBuf.length > 0) {
    // Detect Content-Length header framing vs newline-delimited JSON
    const preview = inBuf.subarray(0, Math.min(inBuf.length, 32)).toString('ascii');
    if (/^Content-Length:/i.test(preview)) {
      useContentLength = true;
      const sepIdx = inBuf.indexOf('\r\n\r\n');
      const sepLen = sepIdx >= 0 ? 4 : 2;
      const headerEnd = sepIdx >= 0 ? sepIdx : inBuf.indexOf('\n\n');
      if (headerEnd < 0) return;
      const headerText = inBuf.subarray(0, headerEnd).toString('ascii');
      const m = /Content-Length:\s*(\d+)/i.exec(headerText);
      if (!m) {
        inBuf = inBuf.subarray(headerEnd + sepLen);
        continue;
      }
      const len = parseInt(m[1], 10);
      const total = headerEnd + sepLen + len;
      if (inBuf.length < total) return;
      const bodyText = inBuf.subarray(headerEnd + sepLen, total).toString('utf8');
      inBuf = inBuf.subarray(total);
      let msg;
      try { msg = JSON.parse(bodyText); } catch { continue; }
      void handleRequest(msg);
      continue;
    }

    const nlIdx = inBuf.indexOf(0x0a);
    if (nlIdx < 0) return;
    const line = inBuf.subarray(0, nlIdx).toString('utf8').trim();
    inBuf = inBuf.subarray(nlIdx + 1);
    if (!line) continue;
    let msg;
    try { msg = JSON.parse(line); } catch { continue; }
    void handleRequest(msg);
  }
}

process.stdin.on('data', (chunk) => {
  inBuf = Buffer.concat([inBuf, chunk]);
  drainBuffer();
});

process.stdin.on('end', () => {
  process.exit(0);
});
