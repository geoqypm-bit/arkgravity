'use strict';

const { execFile } = require('node:child_process');
const crypto = require('node:crypto');
const fs = require('node:fs');
const http = require('node:http');
const os = require('node:os');
const path = require('node:path');

const DEVBOX_MCP_URL = 'http://127.0.0.1:18765/mcp';
const HAITAI_CDP_URL = 'http://127.0.0.1:9222';
const HAITAI_CDP_VERSION_URL = `${HAITAI_CDP_URL}/json/version`;
const BUNDLED_BIN_DIR = '/data/storage/el1/bundle/libs/arm64';
const BUNDLED_NODE = `${BUNDLED_BIN_DIR}/node.bin`;
const BUNDLED_CUA_BIN = `${BUNDLED_BIN_DIR}/ark-cua.bin`;
const BUNDLED_CUA_NAPI = `${BUNDLED_BIN_DIR}/ark_cua_napi.node`;
const BUNDLED_CUA_MCP =
  '/data/storage/el1/bundle/electron/resources/resfile/resources/app/dist/ark-cua-mcp.cjs';
const BUNDLED_CHROME_DEVTOOLS_MCP =
  '/data/storage/el1/bundle/electron/resources/resfile/resources/app/node_modules/chrome-devtools-mcp/build/src/bin/chrome-devtools-mcp.js';

const USER_DIRS = Object.freeze({
  userRoot: '/storage/Users/currentUser',
  desktop: '/storage/Users/currentUser/Desktop',
  documents: '/storage/Users/currentUser/Documents',
  downloads: '/storage/Users/currentUser/Download',
});

const BUNDLED_TOOLS = Object.freeze([
  ['node', `${BUNDLED_BIN_DIR}/node.bin`],
  ['npm', `${BUNDLED_BIN_DIR}/npm.bin`],
  ['python3', `${BUNDLED_BIN_DIR}/python3.bin`],
  ['git', `${BUNDLED_BIN_DIR}/git.bin`],
  ['rg', `${BUNDLED_BIN_DIR}/rg.bin`],
  ['curl', `${BUNDLED_BIN_DIR}/curl.bin`],
  ['bash', `${BUNDLED_BIN_DIR}/bash.bin`],
  ['chrome-devtools-mcp', BUNDLED_CHROME_DEVTOOLS_MCP],
  ['ark-cua', BUNDLED_CUA_BIN],
  ['ark-cua-napi', BUNDLED_CUA_NAPI],
  ['ark-cua-mcp', BUNDLED_CUA_MCP],
]);

const ALLOWED_LOCAL_PERMISSIONS = new Set([
  'media',
  'audioCapture',
  'videoCapture',
  'clipboard-read',
  'clipboard-sanitized-write',
  'display-capture',
  'notifications',
  'fullscreen',
  'mediaKeySystem',
]);

function resolveHomeDir(homeDir) {
  return homeDir || process.env.HOME || os.homedir();
}

function getMcpConfigPath(homeDir) {
  return path.join(resolveHomeDir(homeDir), '.gemini', 'config', 'mcp_config.json');
}

function getCapturesDir(homeDir) {
  return path.join(resolveHomeDir(homeDir), '.gemini', 'antigravity', 'captures');
}

function getBridgeMetaPath(homeDir) {
  return path.join(resolveHomeDir(homeDir), '.gemini', 'antigravity', '.ark-bridge.json');
}

function isLocalHubOrigin(rawUrl) {
  if (typeof rawUrl !== 'string' || !rawUrl) return false;
  try {
    const u = new URL(rawUrl);
    if (u.protocol !== 'http:' && u.protocol !== 'https:') return false;
    return u.hostname === '127.0.0.1' || u.hostname === 'localhost';
  } catch {
    return false;
  }
}

function defaultAuthorizeEvent(event) {
  try {
    const wcv = require('./wcvIpcHandlers');
    if (typeof wcv?.isAuthorizedHubMainFrameEvent === 'function') {
      return Boolean(wcv.isAuthorizedHubMainFrameEvent(event));
    }
  } catch {
    // Fallback used when running in standalone unit tests without full Electron bundle
  }
  const sender = event?.sender;
  if (!sender || sender.isDestroyed?.()) return false;
  if (sender.getType?.() === 'webview') return false;
  if (event?.senderFrame?.parent) return false;
  if (event?.senderFrame && sender.mainFrame && event.senderFrame !== sender.mainFrame) {
    return false;
  }
  const url =
    (typeof event?.senderFrame?.url === 'string' && event.senderFrame.url) ||
    (typeof sender.getURL === 'function' ? sender.getURL() : '');
  return isLocalHubOrigin(url);
}

async function probeDirectory(dirPath) {
  try {
    const items = await fs.promises.readdir(dirPath);
    return { ok: true, path: dirPath, count: items.length };
  } catch (err) {
    const code = err?.code || 'ERR';
    return { ok: false, path: dirPath, code };
  }
}

function probeLocalHttp(urlStr, timeoutMs = 800) {
  return new Promise((resolve) => {
    let settled = false;
    const done = (result) => {
      if (settled) return;
      settled = true;
      resolve(result);
    };
    let req;
    try {
      req = http.get(urlStr, { timeout: timeoutMs }, (res) => {
        const chunks = [];
        let bytes = 0;
        res.on('data', (chunk) => {
          if (bytes < 8192) {
            chunks.push(chunk);
            bytes += chunk.length;
          }
        });
        res.on('end', () => {
          const body = Buffer.concat(chunks).toString('utf8');
          done({ online: true, status: res.statusCode || 0, body });
        });
        res.on('error', () => {
          done({ online: true, status: res.statusCode || 0, body: '' });
        });
      });
      req.on('timeout', () => {
        req.destroy();
        done({ online: false, error: 'TIMEOUT' });
      });
      req.on('error', (err) => {
        done({ online: false, error: err?.code || 'ERR' });
      });
    } catch (err) {
      done({ online: false, error: err?.code || 'ERR' });
    }
  });
}

function readMcpConfig(configPath) {
  try {
    if (!fs.existsSync(configPath)) return {};
    const raw = fs.readFileSync(configPath, 'utf8').trim();
    if (!raw) return {};
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : {};
  } catch {
    return {};
  }
}

function writeMcpConfigAtomic(configPath, doc) {
  const dir = path.dirname(configPath);
  fs.mkdirSync(dir, { recursive: true, mode: 0o700 });
  const tmpPath = `${configPath}.${process.pid}.${Date.now()}.tmp`;
  const payload = `${JSON.stringify(doc, null, 2)}\n`;
  fs.writeFileSync(tmpPath, payload, { encoding: 'utf8', mode: 0o600 });
  fs.renameSync(tmpPath, configPath);
}

function runCuaJson(cuaBin, args, timeoutMs = 1500) {
  return new Promise((resolve) => {
    if (!fs.existsSync(cuaBin)) {
      resolve({ ok: false, missing: true, error: 'ark-cua.bin not found' });
      return;
    }
    execFile(cuaBin, args, { timeout: timeoutMs, maxBuffer: 2 * 1024 * 1024 }, (err, stdout, stderr) => {
      const text = String(stdout || '').trim();
      const last = text ? text.split('\n').pop() : '';
      if (last) {
        try {
          const parsed = JSON.parse(last);
          if (parsed && typeof parsed === 'object') {
            resolve(parsed);
            return;
          }
        } catch {
          // Fall through to error return
        }
      }
      resolve({ ok: false, error: String(stderr || err?.message || 'ark-cua failed').trim() });
    });
  });
}

function loadCuaNapi(napiPath) {
  try {
    if (!napiPath || !fs.existsSync(napiPath)) return null;
    const mod = require(napiPath);
    if (mod && typeof mod.info === 'function' && typeof mod.click === 'function') {
      return mod;
    }
  } catch {
    // Fallback to ark-cua.bin subprocess
  }
  return null;
}

function parseNapiJson(raw) {
  try {
    const parsed = JSON.parse(String(raw || ''));
    return parsed && typeof parsed === 'object' ? parsed : { ok: false, error: 'Invalid N-API JSON' };
  } catch (err) {
    return { ok: false, error: err?.message || String(err) };
  }
}

async function runCuaInProcess(addon, action, params = {}, extraDeps = {}) {
  if (!addon) return { ok: false, missing: true, error: 'ark_cua_napi.node not loaded' };
  const isInjectAction =
    action === 'move' || action === 'click' || action === 'drag' ||
    action === 'scroll' || action === 'key' || action === 'type';
  const authState = extraDeps.authState || null;
  try {
    if (isInjectAction && !(authState && authState.authorized === true)) {
      const curAuth = parseNapiJson(addon.info());
      if (curAuth.injectionStatus === 'AUTHORIZED') {
        if (authState) authState.authorized = true;
      } else {
        const authRes = await runCuaInProcess(addon, 'request-auth', { timeoutMs: 15000 }, extraDeps);
        if (authRes.status !== 'AUTHORIZED') {
          if (authState) authState.authorized = false;
          return {
            ok: false,
            via: 'napi',
            status: authRes.status || 'UNAUTHORIZED',
            code: authRes.code ?? 0,
            error: 'OH_Input_RequestInjection did not reach AUTHORIZED',
          };
        }
        if (authState) authState.authorized = true;
      }
    }
    switch (action) {
      case 'info':
        return parseNapiJson(addon.info());
      case 'request-auth': {
        const timeoutMs = Math.min(60000, Math.max(500, Number(params.timeoutMs) || 15000));
        const cur = parseNapiJson(addon.info());
        if (cur.ok !== false && cur.injectionStatus === 'AUTHORIZED') {
          return { ok: true, via: 'napi', status: 'AUTHORIZED', code: 2 };
        }
        const started = parseNapiJson(addon.requestAuthStart());
        if (started.ok === false) return started;
        if (started.status === 'AUTHORIZED') {
          return { ok: true, via: 'napi', status: 'AUTHORIZED', code: 2 };
        }
        const deadline = Date.now() + timeoutMs;
        while (Date.now() < deadline) {
          await new Promise((r) => setTimeout(r, 150));
          const st = parseNapiJson(addon.info());
          if (st.injectionStatus === 'AUTHORIZED') {
            return { ok: true, via: 'napi', status: 'AUTHORIZED', code: 2 };
          }
          if (st.callbackFired && st.injectionStatus && st.injectionStatus !== 'AUTHORIZING') {
            return {
              ok: st.injectionStatus === 'AUTHORIZED',
              via: 'napi',
              status: st.injectionStatus,
              code: st.injectionCode,
            };
          }
        }
        const last = parseNapiJson(addon.info());
        return {
          ok: last.injectionStatus === 'AUTHORIZED',
          via: 'napi',
          status: last.injectionStatus || 'TIMEOUT',
          code: last.injectionCode ?? 1,
        };
      }
      case 'move':
        return parseNapiJson(addon.move(Number(params.x), Number(params.y), Boolean(params.physical)));
      case 'click':
        return parseNapiJson(
          addon.click(
            Number(params.x),
            Number(params.y),
            String(params.button || 'left'),
            Number(params.count) || 1,
            Boolean(params.physical),
          ),
        );
      case 'drag':
        return parseNapiJson(
          addon.drag(
            Number(params.x1),
            Number(params.y1),
            Number(params.x2),
            Number(params.y2),
            Number(params.steps) || 12,
            Number(params.durationMs) || 240,
            Boolean(params.physical),
          ),
        );
      case 'scroll':
        return parseNapiJson(
          addon.scroll(
            Number(params.x),
            Number(params.y),
            Number(params.delta) || 0,
            String(params.axis || 'vertical'),
            Boolean(params.physical),
          ),
        );
      case 'key':
        return parseNapiJson(addon.key(String(params.combo || '')));
      case 'type': {
        const text = String(params.text || '');
        if ((/[^\x00-\x7F]/.test(text) || text.length >= 4) && typeof extraDeps.clipboard?.writeText === 'function') {
          extraDeps.clipboard.writeText(text);
          const pasteRes = parseNapiJson(addon.key('ctrl+v'));
          if (pasteRes.ok === false) {
            if (authState) authState.authorized = false;
            return pasteRes;
          }
          return { ok: true, via: 'napi-clipboard', action: 'type', typed: text.length, skipped: 0 };
        }
        return parseNapiJson(addon.type(text));
      }
      default:
        return { ok: false, error: `Unknown CUA action: ${String(action)}` };
    }
  } catch (err) {
    return { ok: false, via: 'napi', error: err?.message || String(err) };
  }
}

function getConfiguredPresets(configPath) {
  const doc = readMcpConfig(configPath);
  const servers = doc && typeof doc.mcpServers === 'object' && !Array.isArray(doc.mcpServers)
    ? doc.mcpServers
    : {};
  return {
    devbox: Boolean(servers.devbox),
    haitaiCdp: Boolean(servers['haitai-browser']),
    arkCua: Boolean(servers['ark-cua']),
  };
}

function toggleMcpPreset(preset, enabled, homeDir) {
  if (preset !== 'devbox' && preset !== 'haitai-cdp' && preset !== 'ark-cua') {
    throw new Error(`Unknown MCP preset: ${String(preset)}`);
  }
  const configPath = getMcpConfigPath(homeDir);
  const doc = readMcpConfig(configPath);
  if (!doc.mcpServers || typeof doc.mcpServers !== 'object' || Array.isArray(doc.mcpServers)) {
    doc.mcpServers = {};
  }
  if (preset === 'devbox') {
    if (enabled) {
      doc.mcpServers.devbox = { url: DEVBOX_MCP_URL };
    } else {
      delete doc.mcpServers.devbox;
    }
  } else if (preset === 'haitai-cdp') {
    if (enabled) {
      doc.mcpServers['haitai-browser'] = {
        command: BUNDLED_NODE,
        args: [
          '--jitless',
          BUNDLED_CHROME_DEVTOOLS_MCP,
          `--browserUrl=${HAITAI_CDP_URL}`,
        ],
      };
    } else {
      delete doc.mcpServers['haitai-browser'];
    }
  } else if (preset === 'ark-cua') {
    if (enabled) {
      doc.mcpServers['ark-cua'] = {
        command: BUNDLED_NODE,
        args: ['--jitless', BUNDLED_CUA_MCP],
      };
    } else {
      delete doc.mcpServers['ark-cua'];
    }
  }
  writeMcpConfigAtomic(configPath, doc);
  return {
    ok: true,
    configPath,
    configured: getConfiguredPresets(configPath),
  };
}

function safeMediaStatus(systemPreferences, kind) {
  try {
    if (typeof systemPreferences?.getMediaAccessStatus === 'function') {
      const val = systemPreferences.getMediaAccessStatus(kind);
      if (typeof val === 'string' && val) return val;
    }
  } catch {
    // Ignore unsupported platform/kind
  }
  return 'unknown';
}

function installSessionCapabilities(deps, authorizeEvent = defaultAuthorizeEvent) {
  const { session, desktopCapturer } = deps;
  const defaultSession = session?.defaultSession;
  if (!defaultSession) return;

  // NOTE: Intentionally do NOT install setPermissionCheckHandler so Electron's
  // default File System Access checks remain completely untouched.
  if (typeof defaultSession.setPermissionRequestHandler === 'function') {
    defaultSession.setPermissionRequestHandler((webContents, permission, callback, details) => {
      try {
        const senderFrame = webContents?.mainFrame || null;
        const requestingUrl =
          (typeof details?.requestingUrl === 'string' && details.requestingUrl) ||
          (typeof details?.securityOrigin === 'string' && details.securityOrigin) ||
          (typeof webContents?.getURL === 'function' ? webContents.getURL() : '');
        const isLocal =
          isLocalHubOrigin(requestingUrl) &&
          authorizeEvent({ sender: webContents, senderFrame });
        if (isLocal && ALLOWED_LOCAL_PERMISSIONS.has(permission)) {
          callback(true);
          return;
        }
      } catch {
        // Fall through to deny
      }
      callback(false);
    });
  }

  if (
    typeof defaultSession.setDisplayMediaRequestHandler === 'function' &&
    typeof desktopCapturer?.getSources === 'function'
  ) {
    defaultSession.setDisplayMediaRequestHandler((request, callback) => {
      const frame = request?.frame || null;
      const reqUrl =
        (typeof frame?.url === 'string' && frame.url) ||
        (typeof request?.securityOrigin === 'string' && request.securityOrigin) ||
        '';
      if (!isLocalHubOrigin(reqUrl) || frame?.parent) {
        callback({});
        return;
      }
      Promise.resolve(desktopCapturer.getSources({ types: ['screen', 'window'] }))
        .then((sources) => {
          if (Array.isArray(sources) && sources.length > 0) {
            callback({ video: sources[0] });
          } else {
            callback({});
          }
        })
        .catch(() => {
          callback({});
        });
    });
  }
}

let installed = false;

function install(deps = {}, options = {}) {
  const forceForTest = options.forceForTest === true;
  if (installed && !forceForTest) return;
  if (!forceForTest) installed = true;

  const {
    app,
    ipcMain,
    dialog,
    shell,
    clipboard,
    desktopCapturer,
    powerSaveBlocker,
    systemPreferences,
    nativeImage,
    BrowserWindow,
  } = deps;
  const authorizeEvent = options.authorizeEvent || defaultAuthorizeEvent;
  const homeDir = resolveHomeDir(options.homeDir);
  const dirs = options.dirs || USER_DIRS;
  const devboxUrl = options.devboxUrl || DEVBOX_MCP_URL;
  const haitaiVersionUrl = options.haitaiVersionUrl || HAITAI_CDP_VERSION_URL;
  const cuaBinPath = options.cuaBinPath || BUNDLED_CUA_BIN;
  const cuaNapiPath = options.cuaNapiPath || BUNDLED_CUA_NAPI;
  const cuaMcpPath = options.cuaMcpPath || BUNDLED_CUA_MCP;
  const toolsList = options.toolsList || BUNDLED_TOOLS;
  let cachedCuaNapi = options.cuaNapiAddon !== undefined ? options.cuaNapiAddon : undefined;
  const cuaAuthState = { authorized: false };
  const getCuaNapi = () => {
    if (cachedCuaNapi === undefined) {
      cachedCuaNapi = loadCuaNapi(cuaNapiPath);
    }
    return cachedCuaNapi;
  };
  if (options.prewarm !== false) {
    const warmTimer = setTimeout(() => {
      try {
        const addon = getCuaNapi();
        if (addon && typeof addon.info === 'function') {
          const st = parseNapiJson(addon.info());
          if (st.injectionStatus === 'AUTHORIZED') cuaAuthState.authorized = true;
        }
      } catch {
        // Non-fatal prewarm
      }
    }, 1500);
    if (typeof warmTimer.unref === 'function') warmTimer.unref();
  }

  let startupAuditDone = false;
  let startupAuditTimer = null;
  let startupFallbackTimer = null;
  const clearStartupAuditTimers = () => {
    if (startupAuditTimer) { clearTimeout(startupAuditTimer); startupAuditTimer = null; }
    if (startupFallbackTimer) { clearTimeout(startupFallbackTimer); startupFallbackTimer = null; }
  };
  const runStartupPermissionAudit = async () => {
    if (startupAuditDone) return;
    startupAuditDone = true;
    clearStartupAuditTimers();
    try {
      for (const kind of ['microphone', 'camera']) {
        const st = safeMediaStatus(systemPreferences, kind);
        if (st !== 'granted' && typeof systemPreferences?.askForMediaAccess === 'function') {
          try {
            await systemPreferences.askForMediaAccess(kind);
          } catch {
            // Non-fatal: user may decline individual prompt
          }
        }
      }
      const addon = getCuaNapi();
      if (addon && typeof addon.info === 'function' && typeof addon.requestAuthStart === 'function') {
        const cur = parseNapiJson(addon.info());
        if (cur.injectionStatus === 'AUTHORIZED') {
          cuaAuthState.authorized = true;
        } else {
          addon.requestAuthStart();
        }
      }
    } catch {
      // Non-fatal startup permission sweep
    }
  };
  const scheduleStartupPermissionAudit = (delayMs) => {
    if (options.skipStartupPermPrompt === true || startupAuditDone) return false;
    clearStartupAuditTimers();
    startupAuditTimer = setTimeout(() => {
      startupAuditTimer = null;
      void runStartupPermissionAudit();
    }, delayMs);
    if (typeof startupAuditTimer.unref === 'function') startupAuditTimer.unref();
    return true;
  };
  if (options.skipStartupPermPrompt !== true) {
    startupFallbackTimer = setTimeout(() => {
      startupFallbackTimer = null;
      void runStartupPermissionAudit();
    }, options.startupPermFallbackMs ?? 15000);
    if (typeof startupFallbackTimer.unref === 'function') startupFallbackTimer.unref();
  }
  const reauthorizeFn =
    options.reauthorizeFn ||
    ((win) => require('./pc-projects.cjs').reauthorize(win));

  installSessionCapabilities(deps, authorizeEvent);

  let keepAwakeBlockerId = null;
  let bridgeServer = null;
  const bridgeMetaPath = getBridgeMetaPath(homeDir);
  const bridgeToken = crypto.randomBytes(32).toString('hex');

  const stopKeepAwake = () => {
    if (keepAwakeBlockerId !== null) {
      try {
        powerSaveBlocker?.stop?.(keepAwakeBlockerId);
      } catch {
        // Ignore stop errors during shutdown
      }
      keepAwakeBlockerId = null;
    }
  };

  const stopBridgeServer = () => {
    if (bridgeServer) {
      try {
        bridgeServer.close();
      } catch {
        // Ignore close errors during shutdown
      }
      bridgeServer = null;
    }
    try {
      if (fs.existsSync(bridgeMetaPath)) {
        const meta = JSON.parse(fs.readFileSync(bridgeMetaPath, 'utf8'));
        if (meta && meta.pid === process.pid) {
          fs.unlinkSync(bridgeMetaPath);
        }
      }
    } catch {
      // Ignore cleanup errors during shutdown
    }
  };

  const verifyBearerToken = (authHeader) => {
    if (typeof authHeader !== 'string' || !authHeader.startsWith('Bearer ')) return false;
    const supplied = Buffer.from(authHeader.slice(7).trim(), 'utf8');
    const expected = Buffer.from(bridgeToken, 'utf8');
    if (supplied.length !== expected.length) return false;
    return crypto.timingSafeEqual(supplied, expected);
  };

  const resolveSafeCapturePath = (requestedPath, ext) => {
    const capturesDir = getCapturesDir(homeDir);
    fs.mkdirSync(capturesDir, { recursive: true, mode: 0o700 });
    const realBase = path.resolve(capturesDir);
    if (typeof requestedPath === 'string' && requestedPath.trim()) {
      const candidate = path.resolve(requestedPath.trim());
      if (candidate === realBase || candidate.startsWith(`${realBase}${path.sep}`)) {
        return candidate;
      }
    }
    const ts = new Date().toISOString().replace(/[:.]/g, '-');
    return path.join(realBase, `cua-${ts}.${ext}`);
  };

  if (typeof desktopCapturer?.getSources === 'function' || fs.existsSync(cuaNapiPath) || getCuaNapi()) {
    const server = http.createServer((req, res) => {
      const sendJson = (statusCode, payload) => {
        const body = JSON.stringify(payload);
        res.writeHead(statusCode, {
          'Content-Type': 'application/json; charset=utf-8',
          'Content-Length': Buffer.byteLength(body),
        });
        res.end(body);
      };

      if (req.method !== 'POST' || (req.url !== '/capture' && req.url !== '/cua')) {
        sendJson(404, { ok: false, error: 'Not found' });
        return;
      }
      if (!verifyBearerToken(req.headers.authorization)) {
        sendJson(401, { ok: false, error: 'Unauthorized' });
        return;
      }

      const chunks = [];
      let totalBytes = 0;
      req.on('data', (chunk) => {
        totalBytes += chunk.length;
        if (totalBytes <= 65536) {
          chunks.push(chunk);
        }
      });
      req.on('end', async () => {
        let reqBody = {};
        if (chunks.length > 0) {
          try {
            const parsed = JSON.parse(Buffer.concat(chunks).toString('utf8'));
            if (parsed && typeof parsed === 'object') reqBody = parsed;
          } catch {
            sendJson(400, { ok: false, error: 'Invalid JSON body' });
            return;
          }
        }
        if (req.url === '/cua') {
          const addon = getCuaNapi();
          if (!addon) {
            sendJson(503, { ok: false, missing: true, error: 'ark_cua_napi.node unavailable in EntryAbility' });
            return;
          }
          const result = await runCuaInProcess(addon, reqBody.action, reqBody, {
            clipboard,
            authState: cuaAuthState,
          });
          if (result.ok === false && (result.code === 201 || result.status === 'UNAUTHORIZED')) {
            cuaAuthState.authorized = false;
          }
          sendJson(result.ok === false ? 500 : 200, result);
          return;
        }
        const wantJpeg = String(reqBody.format || 'jpeg').toLowerCase() === 'jpeg';
        const wantInline = reqBody.inline === true;
        const saveToDisk = !(wantInline && reqBody.saveToDisk === false);
        const rawW = Number(reqBody.width);
        const rawH = Number(reqBody.height);
        const capW = Number.isFinite(rawW) ? Math.min(2880, Math.max(640, Math.round(rawW))) : 1440;
        const capH = Number.isFinite(rawH) ? Math.min(1920, Math.max(400, Math.round(rawH))) : 960;
        const rawQuality = Number(reqBody.quality);
        const quality = Number.isFinite(rawQuality)
          ? Math.min(100, Math.max(40, Math.round(rawQuality)))
          : 78;
        try {
          const sources = await desktopCapturer.getSources({
            types: ['screen'],
            thumbnailSize: { width: capW, height: capH },
          });
          if (!Array.isArray(sources) || sources.length === 0 || !sources[0]?.thumbnail) {
            sendJson(500, { ok: false, error: 'No screen source available from desktopCapturer' });
            return;
          }
          const thumb = sources[0].thumbnail;
          let imgBuf = null;
          let actualFmt = 'png';
          if (wantJpeg && typeof thumb.toJPEG === 'function') {
            imgBuf = thumb.toJPEG(quality);
            actualFmt = 'jpeg';
          } else if (typeof thumb.toPNG === 'function') {
            imgBuf = thumb.toPNG();
            actualFmt = 'png';
          }
          if (!imgBuf || !imgBuf.length) {
            sendJson(500, { ok: false, error: 'Captured image buffer is empty' });
            return;
          }
          let filePath = null;
          if (saveToDisk) {
            const ext = actualFmt === 'png' ? 'png' : 'jpg';
            filePath = resolveSafeCapturePath(reqBody.outputPath, ext);
            fs.writeFileSync(filePath, imgBuf, { mode: 0o600 });
          }
          const size = typeof thumb.getSize === 'function' ? thumb.getSize() : { width: 0, height: 0 };
          const payload = {
            ok: true,
            ...(filePath ? { path: filePath } : {}),
            format: actualFmt,
            width: size.width || 0,
            height: size.height || 0,
            bytes: imgBuf.length,
            via: 'desktopCapturer',
          };
          if (wantInline) {
            payload.base64 = imgBuf.toString('base64');
          }
          sendJson(200, payload);
        } catch (err) {
          sendJson(500, { ok: false, error: err?.message || String(err) });
        }
      });
    });

    server.on('error', () => {
      // Non-fatal: bridge loopback fallback stays unavailable
      bridgeServer = null;
    });
    server.listen(0, '127.0.0.1', () => {
      try {
        const addr = server.address();
        if (addr && typeof addr === 'object' && addr.port) {
          const metaDir = path.dirname(bridgeMetaPath);
          fs.mkdirSync(metaDir, { recursive: true, mode: 0o700 });
          const tmpMeta = `${bridgeMetaPath}.${process.pid}.${Date.now()}.tmp`;
          fs.writeFileSync(
            tmpMeta,
            `${JSON.stringify({ port: addr.port, token: bridgeToken, pid: process.pid })}\n`,
            { encoding: 'utf8', mode: 0o600 },
          );
          fs.renameSync(tmpMeta, bridgeMetaPath);
        }
      } catch {
        // Ignore metadata write failure
      }
    });
    if (typeof server.unref === 'function') {
      server.unref();
    }
    bridgeServer = server;
  }

  if (typeof app?.once === 'function') {
    app.once('will-quit', () => {
      stopKeepAwake();
      stopBridgeServer();
    });
  }

  const assertAuthorized = (event, channel) => {
    if (!authorizeEvent(event)) {
      throw new Error(`Unauthorized ${channel} caller`);
    }
  };

  const handle = (channel, fn) => {
    ipcMain.removeHandler?.(channel);
    ipcMain.handle(channel, async (event, ...args) => {
      assertAuthorized(event, channel);
      return await fn(event, ...args);
    });
  };

  handle('ark:probe-capabilities', async () => {
    const configPath = getMcpConfigPath(homeDir);
    const [userRoot, desktop, documents, downloads, devboxProbe, haitaiProbe] =
      await Promise.all([
        probeDirectory(dirs.userRoot),
        probeDirectory(dirs.desktop),
        probeDirectory(dirs.documents),
        probeDirectory(dirs.downloads),
        probeLocalHttp(devboxUrl, 800),
        probeLocalHttp(haitaiVersionUrl, 800),
      ]);

    let haitaiBrowser = null;
    let haitaiProtocol = null;
    if (haitaiProbe.online && haitaiProbe.body) {
      try {
        const meta = JSON.parse(haitaiProbe.body);
        if (meta && typeof meta === 'object') {
          haitaiBrowser = typeof meta.Browser === 'string' ? meta.Browser : null;
          haitaiProtocol =
            typeof meta['Protocol-Version'] === 'string' ? meta['Protocol-Version'] : null;
        }
      } catch {
        // Non-JSON response still counts as reachable HTTP endpoint
      }
    }

    let clipboardFormats = [];
    let clipboardOk = false;
    try {
      if (typeof clipboard?.availableFormats === 'function') {
        const f = clipboard.availableFormats();
        clipboardFormats = Array.isArray(f) ? f.slice(0, 12) : [];
        clipboardOk = true;
      }
    } catch {
      clipboardOk = false;
    }

    let keepAwake = false;
    if (keepAwakeBlockerId !== null) {
      keepAwake =
        typeof powerSaveBlocker?.isStarted === 'function'
          ? Boolean(powerSaveBlocker.isStarted(keepAwakeBlockerId))
          : true;
    }

    const configured = getConfiguredPresets(configPath);
    const cuaBinExists = fs.existsSync(cuaBinPath);
    const cuaNapiAddon = getCuaNapi();
    const cuaNapiExists = Boolean(cuaNapiAddon) || fs.existsSync(cuaNapiPath);
    const cuaMcpExists = fs.existsSync(cuaMcpPath);
    const cuaInfo = cuaNapiAddon
      ? await runCuaInProcess(cuaNapiAddon, 'info')
      : (cuaBinExists ? await runCuaJson(cuaBinPath, ['info'], 1500) : null);
    const tools = toolsList.map(([name, binPath]) => ({
      name,
      path: binPath,
      ok: fs.existsSync(binPath),
    }));

    return {
      ok: true,
      timestamp: Date.now(),
      dirs: { userRoot, desktop, documents, downloads },
      media: {
        microphone: safeMediaStatus(systemPreferences, 'microphone'),
        camera: safeMediaStatus(systemPreferences, 'camera'),
        screen: safeMediaStatus(systemPreferences, 'screen'),
      },
      clipboard: {
        ok: clipboardOk,
        formats: clipboardFormats,
      },
      keepAwake: {
        active: keepAwake,
        blockerId: keepAwakeBlockerId,
      },
      cua: {
        available: (cuaNapiExists || cuaBinExists) && cuaMcpExists,
        binaryPresent: cuaBinExists,
        napiPresent: cuaNapiExists,
        mcpPresent: cuaMcpExists,
        configured: configured.arkCua,
        injectionStatus: cuaInfo?.injectionStatus || ((cuaNapiExists || cuaBinExists) ? 'UNKNOWN' : 'UNCOMPILED'),
        logicalWidth: cuaInfo?.logicalWidth || 0,
        logicalHeight: cuaInfo?.logicalHeight || 0,
        physicalWidth: cuaInfo?.physicalWidth || 0,
        physicalHeight: cuaInfo?.physicalHeight || 0,
        virtualPixelRatio: cuaInfo?.virtualPixelRatio || 0,
        error: cuaInfo && cuaInfo.ok === false ? cuaInfo.error : null,
      },
      services: {
        devbox: {
          url: devboxUrl,
          online: devboxProbe.online,
          status: devboxProbe.status || 0,
          configured: configured.devbox,
        },
        haitaiCdp: {
          url: HAITAI_CDP_URL,
          online: haitaiProbe.online,
          status: haitaiProbe.status || 0,
          browser: haitaiBrowser,
          protocolVersion: haitaiProtocol,
          configured: configured.haitaiCdp,
        },
      },
      mcpConfigPath: configPath,
      tools,
    };
  });

  handle('ark:open-system-settings', async () => {
    try {
      if (typeof app?.openApplicationInfoEntry === 'function') {
        await app.openApplicationInfoEntry();
        return { ok: true, method: 'native' };
      }
    } catch {
      // Fallback to instructional dialog below
    }
    if (typeof dialog?.showMessageBox === 'function') {
      await dialog.showMessageBox({
        type: 'info',
        title: 'ArkGravity',
        message: '请在「系统设置 → 应用和元服务 → ArkGravity → 文件和文件夹」中开启「允许访问全盘文件」（manual_settings ACL 权限，需用户手动开关），并按需开启剪贴板、截屏、辅助操作、麦克风与相机权限。',
        buttons: ['知道了'],
      });
    }
    return { ok: true, method: 'dialog' };
  });

  handle('ark:reauthorize-folders', async (event) => {
    const win =
      (typeof BrowserWindow?.fromWebContents === 'function' &&
        BrowserWindow.fromWebContents(event?.sender)) ||
      null;
    await reauthorizeFn(win);
    return { ok: true };
  });

  handle('ark:request-media-access', async (_event, kind) => {
    if (kind !== 'microphone' && kind !== 'camera') {
      return { ok: false, kind: String(kind || ''), status: 'invalid' };
    }
    try {
      if (typeof systemPreferences?.askForMediaAccess === 'function') {
        const granted = await systemPreferences.askForMediaAccess(kind);
        const status = granted ? 'granted' : safeMediaStatus(systemPreferences, kind);
        return { ok: Boolean(granted), kind, status: status === 'unknown' ? 'denied' : status };
      }
    } catch (err) {
      return { ok: false, kind, status: 'error', error: err?.message || String(err) };
    }
    return { ok: false, kind, status: safeMediaStatus(systemPreferences, kind) };
  });

  handle('ark:set-keep-awake', async (_event, enabled) => {
    const want = Boolean(enabled);
    if (want) {
      if (keepAwakeBlockerId === null && typeof powerSaveBlocker?.start === 'function') {
        keepAwakeBlockerId = powerSaveBlocker.start('prevent-app-suspension');
      }
      return {
        ok: true,
        keepAwake: keepAwakeBlockerId !== null,
        blockerId: keepAwakeBlockerId,
      };
    }
    stopKeepAwake();
    return { ok: true, keepAwake: false, blockerId: null };
  });

  handle('ark:request-cua-auth', async () => {
    const addon = getCuaNapi();
    if (addon) {
      return await runCuaInProcess(addon, 'request-auth', { timeoutMs: 15000 });
    }
    if (!fs.existsSync(cuaBinPath)) {
      return {
        ok: false,
        status: 'UNCOMPILED',
        error: '未检测到 ark_cua_napi.node / ark-cua.bin 原生执行器，请先在 HiShell 运行 bash build_cua.sh 编译并重新打包。',
      };
    }
    return await runCuaJson(cuaBinPath, ['request-auth', '15000'], 20000);
  });

  handle('ark:capture-screen', async (_event, opts) => {
    const capturesDir = getCapturesDir(homeDir);
    const ts = new Date().toISOString().replace(/[:.]/g, '-');
    const filePath = path.join(capturesDir, `screen-${ts}.png`);
    const tryNativeFallback = async (reason) => {
      if (!fs.existsSync(cuaBinPath)) {
        return { ok: false, error: reason };
      }
      fs.mkdirSync(capturesDir, { recursive: true, mode: 0o700 });
      const res = await runCuaJson(cuaBinPath, ['screenshot', filePath, 'png', '90'], 15000);
      if (res && res.ok !== false && fs.existsSync(filePath)) {
        let copiedToClipboard = false;
        if (
          opts?.copy !== false &&
          typeof nativeImage?.createFromPath === 'function' &&
          typeof clipboard?.writeImage === 'function'
        ) {
          try {
            const img = nativeImage.createFromPath(filePath);
            if (img && !img.isEmpty?.()) {
              clipboard.writeImage(img);
              copiedToClipboard = true;
            }
          } catch {
            copiedToClipboard = false;
          }
        }
        return {
          ok: true,
          path: filePath,
          width: res.physicalWidth || 0,
          height: res.physicalHeight || 0,
          bytes: res.bytes || 0,
          copiedToClipboard,
          via: 'ark-cua',
        };
      }
      return { ok: false, error: res?.error || reason };
    };

    if (typeof desktopCapturer?.getSources !== 'function') {
      return await tryNativeFallback('当前环境不支持 desktopCapturer 截屏接口');
    }
    try {
      const sources = await desktopCapturer.getSources({
        types: ['screen'],
        thumbnailSize: { width: 1920, height: 1080 },
      });
      if (!Array.isArray(sources) || sources.length === 0 || !sources[0]?.thumbnail) {
        return await tryNativeFallback('未获取到屏幕画面，请先在系统设置中开启「截屏」权限');
      }
      const thumb = sources[0].thumbnail;
      const png = thumb.toPNG();
      if (!png || !png.length) {
        return await tryNativeFallback('截屏图像为空，请确认「截屏」权限已授予');
      }
      fs.mkdirSync(capturesDir, { recursive: true, mode: 0o700 });
      fs.writeFileSync(filePath, png, { mode: 0o600 });

      let copiedToClipboard = false;
      if (opts?.copy !== false && typeof clipboard?.writeImage === 'function') {
        try {
          clipboard.writeImage(thumb);
          copiedToClipboard = true;
        } catch {
          copiedToClipboard = false;
        }
      }

      const size = typeof thumb.getSize === 'function' ? thumb.getSize() : { width: 0, height: 0 };
      return {
        ok: true,
        path: filePath,
        width: size.width || 0,
        height: size.height || 0,
        bytes: png.length,
        copiedToClipboard,
        via: 'desktopCapturer',
      };
    } catch (err) {
      return await tryNativeFallback(err?.message || String(err));
    }
  });

  handle('ark:toggle-mcp-preset', async (_event, preset, enabled) => {
    try {
      return toggleMcpPreset(preset, Boolean(enabled), homeDir);
    } catch (err) {
      return { ok: false, error: err?.message || String(err) };
    }
  });

  handle('ark:open-local-path', async (_event, target) => {
    const allowedMap = {
      home: homeDir,
      gemini: path.join(homeDir, '.gemini'),
      desktop: dirs.desktop,
      documents: dirs.documents,
      downloads: dirs.downloads,
      captures: getCapturesDir(homeDir),
    };
    const resolved = allowedMap[target];
    if (!resolved) {
      return { ok: false, error: `Unknown path target: ${String(target)}` };
    }
    if (target === 'captures') {
      fs.mkdirSync(resolved, { recursive: true, mode: 0o700 });
    }
    if (typeof shell?.openPath !== 'function') {
      return { ok: false, path: resolved, error: 'shell.openPath unavailable' };
    }
    const errText = await shell.openPath(resolved);
    if (errText) {
      return { ok: false, path: resolved, error: errText };
    }
    return { ok: true, path: resolved };
  });

  handle('ark:splash-complete', async () => {
    const delayMs = options.startupPermPostSplashDelayMs ?? 900;
    const scheduled = scheduleStartupPermissionAudit(delayMs);
    return { ok: true, scheduled, delayMs, alreadyDone: startupAuditDone };
  });

  handle('ark:relaunch-app', async () => {
    if (typeof app?.relaunch === 'function' && typeof app?.exit === 'function') {
      app.relaunch();
      app.exit(0);
      return { ok: true };
    }
    return { ok: false, error: 'app.relaunch unavailable' };
  });

  return {
    stopKeepAwake,
    stopBridgeServer,
    runStartupPermissionAudit,
    getMcpConfigPath: () => getMcpConfigPath(homeDir),
    getBridgeMetaPath: () => bridgeMetaPath,
  };
}

module.exports = {
  install,
  installSessionCapabilities,
  isLocalHubOrigin,
  probeDirectory,
  probeLocalHttp,
  toggleMcpPreset,
  getConfiguredPresets,
  getBridgeMetaPath,
  DEVBOX_MCP_URL,
  HAITAI_CDP_URL,
  BUNDLED_CUA_BIN,
  BUNDLED_CUA_NAPI,
  BUNDLED_CUA_MCP,
  BUNDLED_CHROME_DEVTOOLS_MCP,
  runCuaInProcess,
};
