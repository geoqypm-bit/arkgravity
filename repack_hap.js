'use strict';

const fs = require('fs');
const os = require('os');
const path = require('path');
const zlib = require('zlib');
const { execFileSync } = require('child_process');

const WORK_DIR = __dirname;
const INPUT_HAP = path.join(WORK_DIR, 'HAP', 'Antigravity_0.1.16.hap');
const OUTPUT_HAP = path.join(WORK_DIR, 'HAP', 'ArkGravity_2.43.1_ohos.hap');
const PATCH_SCRIPT = path.join(WORK_DIR, 'patch_full.py');
const HUB_ENTRY = 'resources/resfile/resources/app/hub.zip';
const UTILS_ENTRY = 'resources/resfile/resources/app/dist/utils.js';
const TOOL_ENV_ENTRY = 'resources/resfile/resources/app/tool-env.cjs';
const PATHS_ENTRY = 'resources/resfile/resources/app/dist/paths.js';
const HARMONY_ENTRY = 'resources/resfile/resources/app/harmony.cjs';
const LS_BIN_ENTRY = 'libs/arm64-v8a/agy.bin';
const MODULE_JSON_ENTRY = 'module.json';
const PACK_INFO_ENTRY = 'pack.info';
const RESOURCES_INDEX_ENTRY = 'resources.index';
const TRAY_ENTRY = 'resources/resfile/resources/app/dist/tray.js';
const MAIN_ENTRY = 'resources/resfile/resources/app/dist/main.js';
const PRELOAD_ENTRY = 'resources/resfile/resources/app/dist/preload.js';
const IPC_HANDLERS_ENTRY = 'resources/resfile/resources/app/dist/ipcHandlers.js';
const ARK_BRIDGE_ENTRY = 'resources/resfile/resources/app/dist/ark-ohos-bridge.cjs';
const ARK_BRIDGE_SRC = path.join(WORK_DIR, 'ark-ohos-bridge.cjs');
const ARK_CUA_MCP_ENTRY = 'resources/resfile/resources/app/dist/ark-cua-mcp.cjs';
const ARK_CUA_MCP_SRC = path.join(WORK_DIR, 'ark-cua-mcp.cjs');
const ARK_CUA_BIN_ENTRY = 'libs/arm64-v8a/ark-cua.bin';
const DEFAULT_CUA_BIN_SRC = path.join(WORK_DIR, 'native', 'ark-cua.bin');
const ARK_CUA_NAPI_ENTRY = 'libs/arm64-v8a/ark_cua_napi.node';
const DEFAULT_CUA_NAPI_SRC = path.join(WORK_DIR, 'native', 'ark_cua_napi.node');
const PC_MAIN_ENTRY = 'resources/resfile/resources/app/dist/pc-main.cjs';
const PC_PROJECTS_ENTRY = 'resources/resfile/resources/app/dist/pc-projects.cjs';
const ABC_ENTRY = 'ets/modules.abc';
const ORIG_BUNDLE_NAME = 'com.example.antigravityhmpc';
const DEFAULT_BUNDLE_NAME = 'com.geohaprr.arkgravityohos';
const BUNDLE_NAME_RE = /^[a-zA-Z][a-zA-Z0-9_]*(\.[a-zA-Z][a-zA-Z0-9_]*){2,}$/;

const RESOURCE_TEXT_OVERRIDES = {
  // app_name (base)
  '16777216:0': 'ArkGravity',
  // EntryAbility_label (base / en_US / zh_CN)
  '16777223:0': 'ArkGravity',
  '16777223:1': 'ArkGravity',
  '16777223:2': 'ArkGravity',
  // documents_dir -> used as READ_WRITE_USER_FILE reason
  '16777248:0': '用户选定本地工作区后，需持续读写已授权目录及全部子目录（含符号链接、新建/删除/重命名），并在会话恢复或应用重启后保持可用；单次授权无法覆盖完整开发与 Agent 会话，故需全盘文件访问权限。',
  '16777248:1': 'Persistently read and modify user-selected workspace directories and subdirectories (including symlinks and build outputs) across sessions.',
  '16777248:2': '用户选定本地工作区后，需持续读写已授权目录及全部子目录（含符号链接、新建/删除/重命名），并在会话恢复或应用重启后保持可用；单次授权无法覆盖完整开发与 Agent 会话，故需全盘文件访问权限。',
  // desktop_dir -> READ_WRITE_DESKTOP_DIRECTORY
  '16777244:0': '用户授权后，可将公共「桌面」目录中的项目与脚本作为工作区浏览、搜索和编辑。',
  '16777244:1': 'Browse, search, and edit projects and scripts in the public Desktop directory.',
  '16777244:2': '用户授权后，可将公共「桌面」目录中的项目与脚本作为工作区浏览、搜索和编辑。',
  // project_documents_reason -> READ_WRITE_DOCUMENTS_DIRECTORY
  '16777274:0': '用户授权后，可将公共「文档」目录中的项目作为工作区浏览、搜索和编辑文件。',
  '16777274:1': 'Browse, search, and edit projects and rules in the public Documents directory.',
  '16777274:2': '用户授权后，可将公共「文档」目录中的项目作为工作区浏览、搜索和编辑文件。',
  // project_download_reason -> READ_WRITE_DOWNLOAD_DIRECTORY
  '16777275:0': '用户授权后，可直接访问「下载」目录中的源码、压缩包与构建产物。',
  '16777275:1': 'Access source archives, build artifacts, and project files in the public Downloads directory.',
  '16777275:2': '用户授权后，可直接访问「下载」目录中的源码、压缩包与构建产物。',
  // access_pasteboard -> READ_PASTEBOARD
  '16777241:0': '用于读取系统剪贴板中的文本、代码与截图，支持无缝粘贴到对话与编辑器。',
  '16777241:1': 'Read text, code, and images from the system clipboard for seamless pasting.',
  '16777241:2': '用于读取系统剪贴板中的文本、代码与截图，支持无缝粘贴到对话与编辑器。',
  // screen_capture -> CUSTOM_SCREEN_CAPTURE
  '16777263:0': '用于读取当前屏幕画面与窗口截图，支持多模态视觉分析与辅助操作。',
  '16777263:1': 'Capture screen and window content for multimodal analysis and desktop assistance.',
  '16777263:2': '用于读取当前屏幕画面与窗口截图，支持多模态视觉分析与辅助操作。',
  // distributed_datasync -> used as CONTROL_DEVICE reason
  '16777247:0': '用于 AI 智能体在本机辅助操作时模拟鼠标与键盘输入（需在系统设置中手动开启）。',
  '16777247:1': 'Allow the AI agent to simulate mouse and keyboard input for local desktop control.',
  '16777247:2': '用于 AI 智能体在本机辅助操作时模拟鼠标与键盘输入（需在系统设置中手动开启）。',
  // camera -> CAMERA
  '16777243:0': '用于多模态视觉输入与内置浏览器的视频通话/摄像头调用。',
  '16777243:1': 'Use the camera for multimodal visual input and browser video sessions.',
  '16777243:2': '用于多模态视觉输入与内置浏览器的视频通话/摄像头调用。',
  // access_bluetooth -> ACCESS_BLUETOOTH
  '16777240:0': '用于连接蓝牙耳机等外设进行语音输入与音频交互。',
  '16777240:1': 'Use Bluetooth audio peripherals for voice input and playback.',
  '16777240:2': '用于连接蓝牙耳机等外设进行语音输入与音频交互。',
};

const FULL_PC_PERMISSIONS = [
  // Normal system_grant permissions
  { name: 'ohos.permission.GET_WIFI_INFO' },
  { name: 'ohos.permission.KEEP_BACKGROUND_RUNNING' },
  { name: 'ohos.permission.RUNNING_LOCK' },
  { name: 'ohos.permission.FILE_ACCESS_PERSIST' },
  // User-grant / manual_settings / PC 2in1 capabilities
  {
    name: 'ohos.permission.ACCESS_USER_FULL_DISK',
    reason: '$string:documents_dir',
    usedScene: { abilities: ['EntryAbility'], when: 'inuse' },
    reasonId: 16777248,
  },
  {
    name: 'ohos.permission.READ_WRITE_USER_FILE',
    reason: '$string:documents_dir',
    usedScene: { abilities: ['EntryAbility'], when: 'inuse' },
    reasonId: 16777248,
  },
  {
    name: 'ohos.permission.READ_WRITE_DESKTOP_DIRECTORY',
    reason: '$string:desktop_dir',
    usedScene: { abilities: ['EntryAbility'], when: 'inuse' },
    reasonId: 16777244,
  },
  {
    name: 'ohos.permission.READ_PASTEBOARD',
    reason: '$string:access_pasteboard',
    usedScene: { abilities: ['EntryAbility'], when: 'inuse' },
    reasonId: 16777241,
  },
  {
    name: 'ohos.permission.CUSTOM_SCREEN_CAPTURE',
    reason: '$string:screen_capture',
    usedScene: { abilities: ['EntryAbility'], when: 'inuse' },
    reasonId: 16777263,
  },
  {
    name: 'ohos.permission.CONTROL_DEVICE',
    reason: '$string:distributed_datasync',
    usedScene: { abilities: ['EntryAbility'], when: 'inuse' },
    reasonId: 16777247,
  },
  {
    name: 'ohos.permission.CAMERA',
    reason: '$string:camera',
    usedScene: { abilities: ['EntryAbility'], when: 'inuse' },
    reasonId: 16777243,
  },
  {
    name: 'ohos.permission.ACCESS_BLUETOOTH',
    reason: '$string:access_bluetooth',
    usedScene: { abilities: ['EntryAbility'], when: 'inuse' },
    reasonId: 16777240,
  },
];
const STUDIO_CSS = 'ag-claude-studio.css';
const STUDIO_JS = 'ag-claude-studio.js';
const EXTRA_HUB_ASSETS = [
  'ark-splash-morph.mp4',
  'ark-agy-logo.png',
  'ark-gemini-star.png',
];
const COPY_CHUNK = 4 * 1024 * 1024;
const SO_ALIGN = 4096;

// Precomputed CRC32 table
const CRC_TABLE = new Uint32Array(256);
for (let i = 0; i < 256; i += 1) {
  let c = i;
  for (let k = 0; k < 8; k += 1) {
    c = (c & 1) ? (0xedb88320 ^ (c >>> 1)) : (c >>> 1);
  }
  CRC_TABLE[i] = c >>> 0;
}

function crc32(buf) {
  let c = 0xffffffff;
  for (let i = 0; i < buf.length; i += 1) {
    c = CRC_TABLE[(c ^ buf[i]) & 0xff] ^ (c >>> 8);
  }
  return (c ^ 0xffffffff) >>> 0;
}

function adler32(buf, startOffset = 0) {
  let s1 = 1;
  let s2 = 0;
  const MOD = 65521;
  for (let i = startOffset; i < buf.length; i += 1) {
    s1 = (s1 + buf[i]) % MOD;
    s2 = (s2 + s1) % MOD;
  }
  return ((s2 << 16) | s1) >>> 0;
}

function patchModulesAbc(abcBuf, oldBundle, newBundle) {
  const magic = abcBuf.subarray(0, 8).toString('hex');
  if (magic !== '50414e4441000000') {
    throw new Error(`Unexpected ets/modules.abc magic: ${magic}`);
  }
  const oldBytes = Buffer.from(oldBundle, 'utf8');
  const newBytes = Buffer.from(newBundle, 'utf8');
  if (oldBytes.length !== newBytes.length) {
    throw new Error(`bundleName byte length mismatch: ${oldBytes.length} vs ${newBytes.length}`);
  }
  const out = Buffer.from(abcBuf);
  let count = 0;
  let idx = 0;
  while ((idx = out.indexOf(oldBytes, idx)) >= 0) {
    newBytes.copy(out, idx);
    count += 1;
    idx += newBytes.length;
  }
  if (count <= 0) {
    throw new Error(`No occurrences of ${oldBundle} found in ets/modules.abc`);
  }
  // Equal-length UI brand relabels inside ets/modules.abc (hoverTips + folder prompt)
  const uiRules = [
    [
      Buffer.concat([Buffer.from([0x17]), Buffer.from('Antigravity'), Buffer.from([0x00])]),
      Buffer.concat([Buffer.from([0x17]), Buffer.from('ArkGravity '), Buffer.from([0x00])]),
      'hoverTips Antigravity',
    ],
    [
      Buffer.from('请在 Antigravity 的', 'utf8'),
      Buffer.from('请在 ArkGravity  的', 'utf8'),
      'folder prompt Antigravity',
    ],
  ];
  let uiBrandCount = 0;
  for (const [needle, repl, label] of uiRules) {
    if (needle.length !== repl.length) {
      throw new Error(`ABC UI rule length mismatch for ${label}`);
    }
    const pos = out.indexOf(needle);
    if (pos < 0 || out.indexOf(needle, pos + 1) >= 0) {
      throw new Error(`ABC UI rule not unique for ${label} (first=${pos})`);
    }
    repl.copy(out, pos);
    uiBrandCount += 1;
  }
  const checksum = adler32(out, 12);
  out.writeUInt32LE(checksum, 8);
  return { buf: out, count, uiBrandCount, checksum };
}

function patchResourcesIndex(buf, overrides = {}) {
  if (buf.length < 140 || buf.subarray(0, 9).toString('ascii') !== 'RestoolV2') {
    throw new Error('Unexpected resources.index header (expected RestoolV2)');
  }
  const fileSize = buf.readUInt32LE(128);
  const dataStart = buf.readUInt32LE(136);
  if (fileSize !== buf.length) {
    throw new Error(`resources.index size mismatch: header=${fileSize}, actual=${buf.length}`);
  }
  if (buf.subarray(dataStart, dataStart + 4).toString('ascii') !== 'DATA') {
    throw new Error(`Expected DATA block at offset ${dataStart} in resources.index`);
  }
  const dataSize = buf.readUInt32LE(dataStart + 4);
  const dataEnd = dataStart + dataSize;
  const headerAndData = Buffer.from(buf.subarray(0, dataEnd));

  // Index original string pool entries in exact byte order (uint16LE len + UTF-8 bytes)
  const poolItems = [];
  const offToPoolIdx = new Map();
  let sp = dataEnd;
  while (sp < buf.length) {
    if (sp + 2 > buf.length) throw new Error(`Truncated string pool entry at ${sp}`);
    const byteLen = buf.readUInt16LE(sp);
    if (sp + 2 + byteLen > buf.length) throw new Error(`Out-of-bounds string pool entry at ${sp}`);
    offToPoolIdx.set(sp, poolItems.length);
    poolItems.push({ origBuf: buf.subarray(sp, sp + 2 + byteLen) });
    sp += 2 + byteLen;
  }

  // Track which (id, keyIdx) records reference each pool entry
  const poolRefs = poolItems.map(() => []);
  const records = [];
  let dp = dataStart + 12;
  while (dp < dataEnd) {
    const id = headerAndData.readUInt32LE(dp);
    const recSize = headerAndData.readUInt32LE(dp + 4);
    const cnt = headerAndData.readUInt32LE(dp + 8);
    const refs = [];
    for (let i = 0; i < cnt; i += 1) {
      const pairOff = dp + 12 + i * 8;
      const keyIdx = headerAndData.readUInt32LE(pairOff);
      const valOff = headerAndData.readUInt32LE(pairOff + 4);
      const poolIdx = offToPoolIdx.get(valOff);
      if (poolIdx === undefined) {
        throw new Error(`DATA pointer ${valOff} for id=${id} key=${keyIdx} not aligned to string pool`);
      }
      const key = `${id}:${keyIdx}`;
      const hasExact = Object.prototype.hasOwnProperty.call(overrides, key);
      const hasWild = Object.prototype.hasOwnProperty.call(overrides, String(id));
      const repl = hasExact ? overrides[key] : (hasWild ? overrides[String(id)] : null);
      const ref = { id, keyIdx, pairOff, poolIdx, repl };
      refs.push(ref);
      poolRefs[poolIdx].push(ref);
    }
    records.push({ id, refs });
    dp += recSize;
  }
  if (dp !== dataEnd) {
    throw new Error(`DATA section end mismatch: parsed=${dp}, expected=${dataEnd}`);
  }

  // Rebuild string pool cleanly; split a shared pool slot only if different overrides diverge
  const newPoolChunks = [];
  let cursor = dataEnd;
  let patchedCount = 0;
  const encodePoolStr = (text) => {
    const raw = Buffer.from(text, 'utf8');
    if (raw.length > 0xffff) throw new Error(`resources.index string too long (${raw.length} bytes)`);
    const entry = Buffer.allocUnsafe(2 + raw.length);
    entry.writeUInt16LE(raw.length, 0);
    raw.copy(entry, 2);
    return entry;
  };

  for (let i = 0; i < poolItems.length; i += 1) {
    const refs = poolRefs[i];
    const hasAnyRepl = refs.some((r) => r.repl !== null);
    if (!hasAnyRepl) {
      const origChunk = poolItems[i].origBuf;
      for (const r of refs) headerAndData.writeUInt32LE(cursor, r.pairOff + 4);
      newPoolChunks.push(origChunk);
      cursor += origChunk.length;
    } else {
      const byText = new Map();
      for (const r of refs) {
        const chunk = r.repl !== null ? encodePoolStr(r.repl) : poolItems[i].origBuf;
        const cacheKey = chunk.toString('hex');
        if (!byText.has(cacheKey)) {
          byText.set(cacheKey, { offset: cursor, chunk });
          newPoolChunks.push(chunk);
          cursor += chunk.length;
        }
        headerAndData.writeUInt32LE(byText.get(cacheKey).offset, r.pairOff + 4);
        if (r.repl !== null) patchedCount += 1;
      }
    }
  }

  const out = Buffer.concat([headerAndData, ...newPoolChunks]);
  out.writeUInt32LE(out.length, 128);

  // Post-build pointer integrity verification
  for (const rec of records) {
    for (const r of rec.refs) {
      const off = out.readUInt32LE(r.pairOff + 4);
      if (off < dataEnd || off + 2 > out.length) {
        throw new Error(`Invalid rebuilt offset ${off} for id=${rec.id} key=${r.keyIdx}`);
      }
      const len = out.readUInt16LE(off);
      if (off + 2 + len > out.length) {
        throw new Error(`Rebuilt string overflows buffer for id=${rec.id} key=${r.keyIdx}`);
      }
      if (len > 0 && out[off + 2 + len - 1] === 0) {
        throw new Error(`Unexpected trailing NUL byte in resources.index for id=${rec.id} key=${r.keyIdx}`);
      }
      if (r.repl !== null) {
        const decoded = out.subarray(off + 2, off + 2 + len).toString('utf8');
        if (decoded !== r.repl) {
          throw new Error(`Round-trip mismatch for id=${rec.id} key=${r.keyIdx}: got ${JSON.stringify(decoded)}`);
        }
      }
    }
  }

  return { buf: out, patchedCount, recordCount: records.length };
}

function patchHubMainJs(srcText) {
  let out = srcText;
  const rules = [
    ['hD("app.name","Antigravity")', 'hD("app.name","ArkGravity")', 1],
    ['hD("app.description","Google Antigravity - Experience liftoff")', 'hD("app.description","ArkGravity - Experience liftoff")', 1],
    ['b.product?.nameShort??"Antigravity"', 'b.product?.nameShort??"ArkGravity"', 2],
    ['c?"Jetski":"Antigravity"', 'c?"Jetski":"ArkGravity"', 1],
    ['b.startsWith("antigravity")?"Antigravity"', 'b.startsWith("antigravity")?"ArkGravity"', 1],
    ['H.appName="Antigravity"', 'H.appName="ArkGravity"', 1],
  ];
  let total = 0;
  for (const [needle, repl, expected] of rules) {
    const parts = out.split(needle);
    const found = parts.length - 1;
    if (found !== expected) {
      throw new Error(`hub.zip/main.js anchor mismatch for ${JSON.stringify(needle)}: expected ${expected}, found ${found}`);
    }
    out = parts.join(repl);
    total += found;
  }
  return { text: out, count: total };
}

function patchExactText(buf, label, rules) {
  let text = buf.toString('utf8');
  let total = 0;
  for (const [needle, repl, expected] of rules) {
    const parts = text.split(needle);
    const found = parts.length - 1;
    if (found !== expected) {
      throw new Error(`${label} anchor mismatch for ${JSON.stringify(needle)}: expected ${expected}, found ${found}`);
    }
    text = parts.join(repl);
    total += found;
  }
  const out = Buffer.from(text, 'utf8');
  return { buf: out, crc: crc32(out), count: total };
}

function findEocd(fd, fileSize) {
  const readLen = Math.min(fileSize, 65557);
  const start = fileSize - readLen;
  const tail = Buffer.allocUnsafe(readLen);
  fs.readSync(fd, tail, 0, readLen, start);
  for (let i = readLen - 22; i >= 0; i -= 1) {
    if (tail.readUInt32LE(i) === 0x06054b50) {
      return {
        offset: start + i,
        totalEntries: tail.readUInt16LE(i + 10),
        cdSize: tail.readUInt32LE(i + 12),
        cdOffset: tail.readUInt32LE(i + 16),
      };
    }
  }
  throw new Error('Could not locate EOCD in .hap archive');
}

function readZipEntriesFromFd(fd, fileSize) {
  const eocd = findEocd(fd, fileSize);
  const cdBuf = Buffer.allocUnsafe(eocd.cdSize);
  fs.readSync(fd, cdBuf, 0, eocd.cdSize, eocd.cdOffset);
  const entries = [];
  let off = 0;
  for (let i = 0; i < eocd.totalEntries; i += 1) {
    if (cdBuf.readUInt32LE(off) !== 0x02014b50) {
      throw new Error(`Invalid Central Directory signature at offset ${off}`);
    }
    const versionMadeBy = cdBuf.readUInt16LE(off + 4);
    const versionNeeded = cdBuf.readUInt16LE(off + 6);
    const flags = cdBuf.readUInt16LE(off + 8);
    const method = cdBuf.readUInt16LE(off + 10);
    const modTime = cdBuf.readUInt16LE(off + 12);
    const modDate = cdBuf.readUInt16LE(off + 14);
    const crc = cdBuf.readUInt32LE(off + 16);
    const compSize = cdBuf.readUInt32LE(off + 20);
    const uncompSize = cdBuf.readUInt32LE(off + 24);
    const nameLen = cdBuf.readUInt16LE(off + 28);
    const extraLen = cdBuf.readUInt16LE(off + 30);
    const commentLen = cdBuf.readUInt16LE(off + 32);
    const diskStart = cdBuf.readUInt16LE(off + 34);
    const internalAttr = cdBuf.readUInt16LE(off + 36);
    const externalAttr = cdBuf.readUInt32LE(off + 38);
    const lfhOffset = cdBuf.readUInt32LE(off + 42);
    const nameBuf = cdBuf.subarray(off + 46, off + 46 + nameLen);
    const commentBuf = cdBuf.subarray(off + 46 + nameLen + extraLen, off + 46 + nameLen + extraLen + commentLen);

    const lfhHdr = Buffer.allocUnsafe(30);
    fs.readSync(fd, lfhHdr, 0, 30, lfhOffset);
    if (lfhHdr.readUInt32LE(0) !== 0x04034b50) {
      throw new Error(`Invalid LFH signature at offset ${lfhOffset}`);
    }
    const lfhNameLen = lfhHdr.readUInt16LE(26);
    const lfhExtraLen = lfhHdr.readUInt16LE(28);
    const dataOffset = lfhOffset + 30 + lfhNameLen + lfhExtraLen;

    entries.push({
      name: nameBuf.toString('utf8'),
      nameBuf: Buffer.from(nameBuf),
      commentBuf: Buffer.from(commentBuf),
      versionMadeBy,
      versionNeeded,
      flags,
      method,
      modTime,
      modDate,
      crc,
      compSize,
      uncompSize,
      diskStart,
      internalAttr,
      externalAttr,
      lfhOffset,
      dataOffset,
    });
    off += 46 + nameLen + extraLen + commentLen;
  }
  return entries;
}

function readZipEntriesFromBuffer(buf) {
  let eocdOff = -1;
  for (let i = buf.length - 22; i >= Math.max(0, buf.length - 65557); i -= 1) {
    if (buf.readUInt32LE(i) === 0x06054b50) {
      eocdOff = i;
      break;
    }
  }
  if (eocdOff < 0) throw new Error('Could not locate EOCD in hub.zip');
  const totalEntries = buf.readUInt16LE(eocdOff + 10);
  const cdOffset = buf.readUInt32LE(eocdOff + 16);
  const entries = [];
  let off = cdOffset;
  for (let i = 0; i < totalEntries; i += 1) {
    if (buf.readUInt32LE(off) !== 0x02014b50) {
      throw new Error(`Invalid hub.zip CD signature at offset ${off}`);
    }
    const versionMadeBy = buf.readUInt16LE(off + 4);
    const versionNeeded = buf.readUInt16LE(off + 6);
    const flags = buf.readUInt16LE(off + 8);
    const method = buf.readUInt16LE(off + 10);
    const modTime = buf.readUInt16LE(off + 12);
    const modDate = buf.readUInt16LE(off + 14);
    const crc = buf.readUInt32LE(off + 16);
    const compSize = buf.readUInt32LE(off + 20);
    const uncompSize = buf.readUInt32LE(off + 24);
    const nameLen = buf.readUInt16LE(off + 28);
    const extraLen = buf.readUInt16LE(off + 30);
    const commentLen = buf.readUInt16LE(off + 32);
    const internalAttr = buf.readUInt16LE(off + 36);
    const externalAttr = buf.readUInt32LE(off + 38);
    const lfhOffset = buf.readUInt32LE(off + 42);
    const nameBuf = buf.subarray(off + 46, off + 46 + nameLen);
    const commentBuf = buf.subarray(off + 46 + nameLen + extraLen, off + 46 + nameLen + extraLen + commentLen);
    const lfhNameLen = buf.readUInt16LE(lfhOffset + 26);
    const lfhExtraLen = buf.readUInt16LE(lfhOffset + 28);
    const dataOffset = lfhOffset + 30 + lfhNameLen + lfhExtraLen;
    entries.push({
      name: nameBuf.toString('utf8'),
      nameBuf: Buffer.from(nameBuf),
      commentBuf: Buffer.from(commentBuf),
      versionMadeBy,
      versionNeeded,
      flags,
      method,
      modTime,
      modDate,
      crc,
      compSize,
      uncompSize,
      internalAttr,
      externalAttr,
      dataOffset,
    });
    off += 46 + nameLen + extraLen + commentLen;
  }
  return entries;
}

function buildLfh({ versionNeeded, flags, method, modTime, modDate, crc, compSize, uncompSize, nameBuf, extraBuf }) {
  const hdr = Buffer.alloc(30 + nameBuf.length + extraBuf.length);
  hdr.writeUInt32LE(0x04034b50, 0);
  hdr.writeUInt16LE(versionNeeded, 4);
  hdr.writeUInt16LE(flags, 6);
  hdr.writeUInt16LE(method, 8);
  hdr.writeUInt16LE(modTime, 10);
  hdr.writeUInt16LE(modDate, 12);
  hdr.writeUInt32LE(crc >>> 0, 14);
  hdr.writeUInt32LE(compSize >>> 0, 18);
  hdr.writeUInt32LE(uncompSize >>> 0, 22);
  hdr.writeUInt16LE(nameBuf.length, 26);
  hdr.writeUInt16LE(extraBuf.length, 28);
  nameBuf.copy(hdr, 30);
  if (extraBuf.length > 0) extraBuf.copy(hdr, 30 + nameBuf.length);
  return hdr;
}

function buildCdh({
  versionMadeBy, versionNeeded, flags, method, modTime, modDate,
  crc, compSize, uncompSize, internalAttr, externalAttr, lfhOffset,
  nameBuf, commentBuf,
}) {
  const cBuf = commentBuf || Buffer.alloc(0);
  const hdr = Buffer.alloc(46 + nameBuf.length + cBuf.length);
  hdr.writeUInt32LE(0x02014b50, 0);
  hdr.writeUInt16LE(versionMadeBy, 4);
  hdr.writeUInt16LE(versionNeeded, 6);
  hdr.writeUInt16LE(flags, 8);
  hdr.writeUInt16LE(method, 10);
  hdr.writeUInt16LE(modTime, 12);
  hdr.writeUInt16LE(modDate, 14);
  hdr.writeUInt32LE(crc >>> 0, 16);
  hdr.writeUInt32LE(compSize >>> 0, 20);
  hdr.writeUInt32LE(uncompSize >>> 0, 24);
  hdr.writeUInt16LE(nameBuf.length, 28);
  hdr.writeUInt16LE(0, 30);
  hdr.writeUInt16LE(cBuf.length, 32);
  hdr.writeUInt16LE(0, 34);
  hdr.writeUInt16LE(internalAttr, 36);
  hdr.writeUInt32LE(externalAttr >>> 0, 38);
  hdr.writeUInt32LE(lfhOffset >>> 0, 42);
  nameBuf.copy(hdr, 46);
  if (cBuf.length > 0) cBuf.copy(hdr, 46 + nameBuf.length);
  return hdr;
}

function buildEocd(totalEntries, cdSize, cdOffset) {
  const buf = Buffer.alloc(22);
  buf.writeUInt32LE(0x06054b50, 0);
  buf.writeUInt16LE(0, 4);
  buf.writeUInt16LE(0, 6);
  buf.writeUInt16LE(totalEntries, 8);
  buf.writeUInt16LE(totalEntries, 10);
  buf.writeUInt32LE(cdSize >>> 0, 12);
  buf.writeUInt32LE(cdOffset >>> 0, 16);
  buf.writeUInt16LE(0, 20);
  return buf;
}

function buildPatchedHubZip(origHubBuf, patchedHtmlBuf, studioCssBuf, studioJsBuf) {
  const entries = readZipEntriesFromBuffer(origHubBuf);
  const chunks = [];
  const cdChunks = [];
  let offset = 0;

  const pushEntry = (meta, compData) => {
    const lfhOffset = offset;
    const cleanFlags = meta.flags & ~0x0008;
    const lfh = buildLfh({
      versionNeeded: meta.versionNeeded,
      flags: cleanFlags,
      method: meta.method,
      modTime: meta.modTime,
      modDate: meta.modDate,
      crc: meta.crc,
      compSize: compData.length,
      uncompSize: meta.uncompSize,
      nameBuf: meta.nameBuf,
      extraBuf: Buffer.alloc(0),
    });
    chunks.push(lfh, compData);
    offset += lfh.length + compData.length;
    cdChunks.push(buildCdh({
      versionMadeBy: meta.versionMadeBy,
      versionNeeded: meta.versionNeeded,
      flags: cleanFlags,
      method: meta.method,
      modTime: meta.modTime,
      modDate: meta.modDate,
      crc: meta.crc,
      compSize: compData.length,
      uncompSize: meta.uncompSize,
      internalAttr: meta.internalAttr,
      externalAttr: meta.externalAttr,
      lfhOffset,
      nameBuf: meta.nameBuf,
      commentBuf: meta.commentBuf,
    }));
  };

  const extraAssetSet = new Set(EXTRA_HUB_ASSETS);
  for (const e of entries) {
    if (e.name === STUDIO_CSS || e.name === STUDIO_JS || extraAssetSet.has(e.name)) continue;
    if (e.name === 'index.html') {
      const compData = zlib.deflateRawSync(patchedHtmlBuf);
      pushEntry({
        ...e,
        method: 8,
        crc: crc32(patchedHtmlBuf),
        uncompSize: patchedHtmlBuf.length,
      }, compData);
    } else if (e.name === 'main.js') {
      const rawComp = origHubBuf.subarray(e.dataOffset, e.dataOffset + e.compSize);
      const rawData = (e.method === 0 ? rawComp : zlib.inflateRawSync(rawComp)).toString('utf8');
      const { text: patchedMainText, count: mainPatchCount } = patchHubMainJs(rawData);
      const patchedMainBuf = Buffer.from(patchedMainText, 'utf8');
      const compData = zlib.deflateRawSync(patchedMainBuf);
      console.log(`Patched hub.zip/main.js (${mainPatchCount} UI brand replacements)`);
      pushEntry({
        ...e,
        method: 8,
        crc: crc32(patchedMainBuf),
        uncompSize: patchedMainBuf.length,
      }, compData);
    } else {
      const rawComp = origHubBuf.subarray(e.dataOffset, e.dataOffset + e.compSize);
      pushEntry(e, rawComp);
    }
  }

  for (const [name, rawBuf] of [[STUDIO_CSS, studioCssBuf], [STUDIO_JS, studioJsBuf]]) {
    const compData = zlib.deflateRawSync(rawBuf);
    const nameBuf = Buffer.from(name, 'utf8');
    pushEntry({
      name,
      nameBuf,
      commentBuf: Buffer.alloc(0),
      versionMadeBy: 0x0014,
      versionNeeded: 20,
      flags: 0,
      method: 8,
      modTime: 0,
      modDate: 0x0021,
      crc: crc32(rawBuf),
      uncompSize: rawBuf.length,
      internalAttr: 0,
      externalAttr: 0,
    }, compData);
  }

  for (const assetName of EXTRA_HUB_ASSETS) {
    const assetPath = path.join(WORK_DIR, 'assets', assetName);
    if (!fs.existsSync(assetPath)) continue;
    const rawBuf = fs.readFileSync(assetPath);
    const nameBuf = Buffer.from(assetName, 'utf8');
    console.log(`Will bundle hub.zip/${assetName} (${rawBuf.length} bytes, stored)`);
    pushEntry({
      name: assetName,
      nameBuf,
      commentBuf: Buffer.alloc(0),
      versionMadeBy: 0x0014,
      versionNeeded: 20,
      flags: 0,
      method: 0,
      modTime: 0,
      modDate: 0x0021,
      crc: crc32(rawBuf),
      uncompSize: rawBuf.length,
      internalAttr: 0,
      externalAttr: 0,
    }, rawBuf);
  }

  const cdOffset = offset;
  const cdBuf = Buffer.concat(cdChunks);
  const eocd = buildEocd(cdChunks.length, cdBuf.length, cdOffset);
  return {
    buf: Buffer.concat([...chunks, cdBuf, eocd]),
    entryCount: cdChunks.length,
  };
}

function writeAll(fd, buf) {
  let written = 0;
  while (written < buf.length) {
    written += fs.writeSync(fd, buf, written, buf.length - written);
  }
}

function main() {
  const args = process.argv.slice(2);
  let inputHap = INPUT_HAP;
  let outputHap = OUTPUT_HAP;
  let preExportedDir = null;
  let fullPerms = true;
  let extractArgs = null;
  let versionName = '2.43.1';
  let versionCode = 2043020;
  let bundleName = DEFAULT_BUNDLE_NAME;
  let replaceLsPath = null;
  let replaceHubPath = null;
  let cuaBinPath = DEFAULT_CUA_BIN_SRC;
  let cuaNapiPath = DEFAULT_CUA_NAPI_SRC;

  for (let i = 0; i < args.length; i += 1) {
    const arg = args[i];
    if (arg === '--extract-index') {
      extractArgs = args.slice(i + 1).filter((a) => !a.startsWith('--'));
      break;
    } else if (arg === '--input' && args[i + 1]) {
      inputHap = path.resolve(args[++i]);
    } else if (arg === '--output' && args[i + 1]) {
      outputHap = path.resolve(args[++i]);
    } else if (arg === '--assets-dir' && args[i + 1]) {
      preExportedDir = path.resolve(args[++i]);
    } else if (arg === '--version-name' && args[i + 1]) {
      versionName = args[++i];
    } else if (arg === '--version-code' && args[i + 1]) {
      versionCode = parseInt(args[++i], 10);
      if (!Number.isInteger(versionCode) || versionCode <= 0) {
        throw new Error(`Invalid --version-code: ${args[i]}`);
      }
    } else if (arg === '--bundle-name' && args[i + 1]) {
      bundleName = args[++i];
    } else if (arg === '--replace-ls' && args[i + 1]) {
      replaceLsPath = path.resolve(args[++i]);
    } else if (arg === '--replace-hub' && args[i + 1]) {
      replaceHubPath = path.resolve(args[++i]);
    } else if (arg === '--cua-bin' && args[i + 1]) {
      cuaBinPath = path.resolve(args[++i]);
    } else if (arg === '--cua-napi' && args[i + 1]) {
      cuaNapiPath = path.resolve(args[++i]);
    } else if (arg === '--extra-perms') {
      fullPerms = true;
    } else if (arg === '--minimal-perms') {
      fullPerms = false;
    }
  }

  if (!BUNDLE_NAME_RE.test(bundleName)) {
    throw new Error(`Invalid HarmonyOS bundleName: ${bundleName}`);
  }
  if (bundleName !== ORIG_BUNDLE_NAME && Buffer.byteLength(bundleName, 'utf8') !== Buffer.byteLength(ORIG_BUNDLE_NAME, 'utf8')) {
    throw new Error(
      `--bundle-name must be exact ${Buffer.byteLength(ORIG_BUNDLE_NAME, 'utf8')} bytes to keep ets/modules.abc offsets intact (got ${Buffer.byteLength(bundleName, 'utf8')})`
    );
  }

  if (extractArgs && extractArgs[0]) {
    const stat = fs.statSync(inputHap);
    const fd = fs.openSync(inputHap, 'r');
    try {
      const hapEntries = readZipEntriesFromFd(fd, stat.size);
      const hubEntry = hapEntries.find((e) => e.name === HUB_ENTRY);
      if (!hubEntry) throw new Error(`${HUB_ENTRY} not found in ${inputHap}`);
      const origHubBuf = Buffer.allocUnsafe(hubEntry.compSize);
      fs.readSync(fd, origHubBuf, 0, hubEntry.compSize, hubEntry.dataOffset);
      const hubEntries = readZipEntriesFromBuffer(origHubBuf);
      const idxEntry = hubEntries.find((e) => e.name === 'index.html');
      if (!idxEntry) throw new Error('index.html not found inside hub.zip');
      const idxRaw = origHubBuf.subarray(idxEntry.dataOffset, idxEntry.dataOffset + idxEntry.compSize);
      const origIndexHtml = idxEntry.method === 0 ? idxRaw : zlib.inflateRawSync(idxRaw);
      fs.writeFileSync(extractArgs[0], origIndexHtml);
      console.log(`Extracted index.html (${origIndexHtml.length} bytes) -> ${extractArgs[0]}`);
      const extras = [
        [extractArgs[1], UTILS_ENTRY, 'dist/utils.js'],
        [extractArgs[2], TOOL_ENV_ENTRY, 'tool-env.cjs'],
        [extractArgs[3], PATHS_ENTRY, 'dist/paths.js'],
        [extractArgs[4], HARMONY_ENTRY, 'harmony.cjs'],
      ];
      for (const [outPath, entryName, label] of extras) {
        if (!outPath) continue;
        const entry = hapEntries.find((e) => e.name === entryName);
        if (!entry) throw new Error(`${entryName} not found in ${inputHap}`);
        const buf = Buffer.allocUnsafe(entry.compSize);
        fs.readSync(fd, buf, 0, entry.compSize, entry.dataOffset);
        fs.writeFileSync(outPath, buf);
        console.log(`Extracted ${label} (${buf.length} bytes) -> ${outPath}`);
      }
      return;
    } finally {
      fs.closeSync(fd);
    }
  }

  if (!fs.existsSync(inputHap)) {
    throw new Error(`Input HAP not found: ${inputHap}`);
  }
  const tmpDir = preExportedDir ? null : fs.mkdtempSync(path.join(os.tmpdir(), 'hap-repack-'));
  const tmpHap = `${outputHap}.tmp`;
  let inFd = -1;
  let outFd = -1;

  try {
    const stat = fs.statSync(inputHap);
    inFd = fs.openSync(inputHap, 'r');
    const hapEntries = readZipEntriesFromFd(inFd, stat.size);
    const hubEntry = hapEntries.find((e) => e.name === HUB_ENTRY);
    if (!hubEntry) throw new Error(`${HUB_ENTRY} not found in ${inputHap}`);
    if (hubEntry.method !== 0) {
      throw new Error(`Expected ${HUB_ENTRY} to be ZIP_STORED (method=0), got ${hubEntry.method}`);
    }

    const origHubBuf = replaceHubPath
      ? fs.readFileSync(replaceHubPath)
      : (() => {
          const b = Buffer.allocUnsafe(hubEntry.compSize);
          fs.readSync(inFd, b, 0, hubEntry.compSize, hubEntry.dataOffset);
          return b;
        })();
    if (replaceHubPath) {
      console.log(`Using replacement hub.zip base: ${replaceHubPath} (${origHubBuf.length} bytes)`);
    }

    let assetsDir = preExportedDir;
    if (!assetsDir) {
      const hubEntries = readZipEntriesFromBuffer(origHubBuf);
      const idxEntry = hubEntries.find((e) => e.name === 'index.html');
      if (!idxEntry) throw new Error('index.html not found inside hub.zip');
      const idxRaw = origHubBuf.subarray(idxEntry.dataOffset, idxEntry.dataOffset + idxEntry.compSize);
      const origIndexHtml = idxEntry.method === 0 ? idxRaw : zlib.inflateRawSync(idxRaw);

      const origIndexPath = path.join(tmpDir, 'orig_index.html');
      fs.writeFileSync(origIndexPath, origIndexHtml);

      const exportArgs = [PATCH_SCRIPT, '--export-dir', tmpDir, origIndexPath];
      const fileSpecs = [
        [UTILS_ENTRY, 'orig_utils.js'],
        [TOOL_ENV_ENTRY, 'orig_tool_env.cjs'],
        [PATHS_ENTRY, 'orig_paths.js'],
        [HARMONY_ENTRY, 'orig_harmony.cjs'],
      ];
      for (const [entryName, tmpName] of fileSpecs) {
        const entry = hapEntries.find((e) => e.name === entryName);
        if (!entry) break;
        const outP = path.join(tmpDir, tmpName);
        const b = Buffer.allocUnsafe(entry.compSize);
        fs.readSync(inFd, b, 0, entry.compSize, entry.dataOffset);
        fs.writeFileSync(outP, b);
        exportArgs.push(outP);
      }

      const exportOut = execFileSync('python3', exportArgs, {
        encoding: 'utf8',
      }).trim();
      const exported = JSON.parse(exportOut);
      console.log('Exported assets:', exported);
      assetsDir = tmpDir;
    }

    const studioCssBuf = fs.readFileSync(path.join(assetsDir, STUDIO_CSS));
    const studioJsBuf = fs.readFileSync(path.join(assetsDir, STUDIO_JS));
    const patchedHtmlBuf = fs.readFileSync(path.join(assetsDir, 'index.html'));
    const loadOptional = (fileName, label) => {
      const p = path.join(assetsDir, fileName);
      if (!fs.existsSync(p)) return null;
      const buf = fs.readFileSync(p);
      console.log(`Will replace ${label} (${buf.length} bytes)`);
      return { buf, crc: crc32(buf) };
    };
    const patchedUtils = loadOptional('utils.js', UTILS_ENTRY);
    const patchedToolEnv = loadOptional('tool-env.cjs', TOOL_ENV_ENTRY);
    const patchedPaths = loadOptional('paths.js', PATHS_ENTRY);
    const patchedHarmony = loadOptional('harmony.cjs', HARMONY_ENTRY);
    let patchedLs = null;
    if (replaceLsPath) {
      const buf = fs.readFileSync(replaceLsPath);
      patchedLs = { buf, crc: crc32(buf) };
      console.log(`Will replace ${LS_BIN_ENTRY} (${buf.length} bytes)`);
    }

    const moduleJsonEntry = hapEntries.find((e) => e.name === MODULE_JSON_ENTRY);
    if (!moduleJsonEntry) throw new Error(`${MODULE_JSON_ENTRY} not found in ${inputHap}`);
    const origModuleJsonBuf = Buffer.allocUnsafe(moduleJsonEntry.compSize);
    fs.readSync(inFd, origModuleJsonBuf, 0, moduleJsonEntry.compSize, moduleJsonEntry.dataOffset);
    const moduleDoc = JSON.parse(origModuleJsonBuf.toString('utf8'));
    if (moduleDoc && moduleDoc.app) {
      moduleDoc.app.bundleName = bundleName;
      moduleDoc.app.versionName = versionName;
      moduleDoc.app.versionCode = versionCode;
    }
    const entryAbility = moduleDoc?.module?.abilities?.find((a) => a.name === 'EntryAbility');
    if (!entryAbility) throw new Error('EntryAbility not found in module.json');
    if (!Array.isArray(entryAbility.metadata)) entryAbility.metadata = [];
    const maxMeta = entryAbility.metadata.find((m) => m && m.name === 'ohos.ability.window.isMaximize');
    if (maxMeta) {
      maxMeta.value = 'true';
    } else {
      entryAbility.metadata.push({ name: 'ohos.ability.window.isMaximize', value: 'true' });
    }
    if (fullPerms) {
      if (!Array.isArray(moduleDoc.module.requestPermissions)) moduleDoc.module.requestPermissions = [];
      const existingNames = new Set(moduleDoc.module.requestPermissions.map((p) => p && p.name));
      let addedCount = 0;
      for (const permObj of FULL_PC_PERMISSIONS) {
        if (!existingNames.has(permObj.name)) {
          moduleDoc.module.requestPermissions.push(JSON.parse(JSON.stringify(permObj)));
          existingNames.add(permObj.name);
          addedCount += 1;
          console.log(`Added PC permission: ${permObj.name}`);
        }
      }
      console.log(`Full PC permissions enabled: added ${addedCount}, total ${moduleDoc.module.requestPermissions.length}`);
    }
    const hasCuaBin = fs.existsSync(cuaBinPath);
    if (hasCuaBin) {
      if (!Array.isArray(moduleDoc.module.executableBinaryPaths)) {
        moduleDoc.module.executableBinaryPaths = [];
      }
      if (!moduleDoc.module.executableBinaryPaths.some((item) => item && item.path === ARK_CUA_BIN_ENTRY)) {
        moduleDoc.module.executableBinaryPaths.push({ path: ARK_CUA_BIN_ENTRY });
        console.log(`Registered executableBinaryPaths: ${ARK_CUA_BIN_ENTRY}`);
      }
    }
    const patchedModuleJsonBuf = Buffer.from(JSON.stringify(moduleDoc), 'utf8');
    const patchedModuleJsonCrc = crc32(patchedModuleJsonBuf);
    console.log(`Will patch ${MODULE_JSON_ENTRY} (${origModuleJsonBuf.length} -> ${patchedModuleJsonBuf.length} bytes, version=${versionName}/${versionCode}, isMaximize=true, fullPerms=${fullPerms})`);

    const resIdxEntry = hapEntries.find((e) => e.name === RESOURCES_INDEX_ENTRY);
    if (!resIdxEntry) throw new Error(`${RESOURCES_INDEX_ENTRY} not found in ${inputHap}`);
    const origResIdxBuf = Buffer.allocUnsafe(resIdxEntry.compSize);
    fs.readSync(inFd, origResIdxBuf, 0, resIdxEntry.compSize, resIdxEntry.dataOffset);
    const resIdxPatched = patchResourcesIndex(origResIdxBuf, RESOURCE_TEXT_OVERRIDES);
    const patchedResIdx = { buf: resIdxPatched.buf, crc: crc32(resIdxPatched.buf) };
    console.log(`Will patch ${RESOURCES_INDEX_ENTRY} (${origResIdxBuf.length} -> ${resIdxPatched.buf.length} bytes, ${resIdxPatched.patchedCount} string slots updated across ${resIdxPatched.recordCount} records)`);

    const readEntryBuf = (entryName) => {
      const ent = hapEntries.find((e) => e.name === entryName);
      if (!ent) throw new Error(`${entryName} not found in ${inputHap}`);
      const b = Buffer.allocUnsafe(ent.compSize);
      fs.readSync(inFd, b, 0, ent.compSize, ent.dataOffset);
      return b;
    };
    const patchedTray = patchExactText(readEntryBuf(TRAY_ENTRY), TRAY_ENTRY, [
      ['const base = electron_1.app.getName();', "const base = 'ArkGravity';", 1],
      [': electron_1.app.getName());', ": 'ArkGravity');", 1],
    ]);
    console.log(`Will patch ${TRAY_ENTRY} (${patchedTray.count} replacements)`);

    const patchedMain = patchExactText(readEntryBuf(MAIN_ENTRY), MAIN_ENTRY, [
      ['label: `Open ${electron_1.app.getName()}`,', "label: 'Open ArkGravity',", 1],
      [
        '(0, webauthn_1.configureSessionWebAuthn)(electron_1.session.defaultSession);',
        "(0, webauthn_1.configureSessionWebAuthn)(electron_1.session.defaultSession);\n" +
        "    require('./ark-ohos-bridge.cjs').install({\n" +
        "        app: electron_1.app,\n" +
        "        ipcMain: electron_1.ipcMain,\n" +
        "        session: electron_1.session,\n" +
        "        dialog: electron_1.dialog,\n" +
        "        shell: electron_1.shell,\n" +
        "        clipboard: electron_1.clipboard,\n" +
        "        desktopCapturer: electron_1.desktopCapturer,\n" +
        "        powerSaveBlocker: electron_1.powerSaveBlocker,\n" +
        "        systemPreferences: electron_1.systemPreferences,\n" +
        "        nativeImage: electron_1.nativeImage,\n" +
        "        BrowserWindow: electron_1.BrowserWindow,\n" +
        "    });",
        1,
      ],
    ]);
    console.log(`Will patch ${MAIN_ENTRY} (${patchedMain.count} replacements)`);

    const patchedPreload = patchExactText(readEntryBuf(PRELOAD_ENTRY), PRELOAD_ENTRY, [
      [
        "electron_1.contextBridge.exposeInMainWorld('agyComputerPreview', computerPreviewAPI);",
        "electron_1.contextBridge.exposeInMainWorld('agyComputerPreview', computerPreviewAPI);\n" +
        "    electron_1.contextBridge.exposeInMainWorld('arkHarmony', {\n" +
        "        probeCapabilities: () => electron_1.ipcRenderer.invoke('ark:probe-capabilities'),\n" +
        "        openSystemSettings: () => electron_1.ipcRenderer.invoke('ark:open-system-settings'),\n" +
        "        reauthorizeFolders: () => electron_1.ipcRenderer.invoke('ark:reauthorize-folders'),\n" +
        "        requestMediaAccess: (kind) => electron_1.ipcRenderer.invoke('ark:request-media-access', kind),\n" +
        "        setKeepAwake: (enabled) => electron_1.ipcRenderer.invoke('ark:set-keep-awake', enabled),\n" +
        "        captureScreen: (opts) => electron_1.ipcRenderer.invoke('ark:capture-screen', opts),\n" +
        "        toggleMcpPreset: (preset, enabled) => electron_1.ipcRenderer.invoke('ark:toggle-mcp-preset', preset, enabled),\n" +
        "        openLocalPath: (target) => electron_1.ipcRenderer.invoke('ark:open-local-path', target),\n" +
        "        requestCuaAuth: () => electron_1.ipcRenderer.invoke('ark:request-cua-auth'),\n" +
        "        notifySplashComplete: () => electron_1.ipcRenderer.invoke('ark:splash-complete'),\n" +
        "        relaunchApp: () => electron_1.ipcRenderer.invoke('ark:relaunch-app'),\n" +
        "    });",
        1,
      ],
    ]);
    console.log(`Will patch ${PRELOAD_ENTRY} (${patchedPreload.count} replacements)`);

    const patchedIpcHandlers = patchExactText(readEntryBuf(IPC_HANDLERS_ENTRY), IPC_HANDLERS_ENTRY, [
      [
        "dialog.showMessageBox({type:'info',title:'Antigravity',\n            message:'请在系统设置的应用管理中打开 Antigravity，查看通知和麦克风权限。'});",
        "dialog.showMessageBox({type:'info',title:'ArkGravity',\n            message:'请在系统设置的应用管理中打开 ArkGravity，按需开启全盘文件、剪贴板、截屏、辅助操作、麦克风与相机等权限。'});",
        1,
      ],
    ]);
    console.log(`Will patch ${IPC_HANDLERS_ENTRY} (${patchedIpcHandlers.count} replacements)`);

    if (!fs.existsSync(ARK_BRIDGE_SRC)) {
      throw new Error(`Missing HarmonyOS bridge file: ${ARK_BRIDGE_SRC}`);
    }
    const arkBridgeBuf = fs.readFileSync(ARK_BRIDGE_SRC);
    const patchedArkBridge = { buf: arkBridgeBuf, crc: crc32(arkBridgeBuf) };
    console.log(`Will bundle ${ARK_BRIDGE_ENTRY} (${arkBridgeBuf.length} bytes)`);

    if (!fs.existsSync(ARK_CUA_MCP_SRC)) {
      throw new Error(`Missing HarmonyOS CUA MCP file: ${ARK_CUA_MCP_SRC}`);
    }
    const arkCuaMcpBuf = fs.readFileSync(ARK_CUA_MCP_SRC);
    const patchedArkCuaMcp = { buf: arkCuaMcpBuf, crc: crc32(arkCuaMcpBuf) };
    console.log(`Will bundle ${ARK_CUA_MCP_ENTRY} (${arkCuaMcpBuf.length} bytes)`);

    let patchedArkCuaBin = null;
    if (hasCuaBin) {
      const cuaBuf = fs.readFileSync(cuaBinPath);
      patchedArkCuaBin = { buf: cuaBuf, crc: crc32(cuaBuf), externalAttr: 0x81ed0000 };
      console.log(`Will bundle executable ${ARK_CUA_BIN_ENTRY} (${cuaBuf.length} bytes)`);
    } else {
      console.log(`Note: ${cuaBinPath} not found; packaging ark-cua-mcp.cjs without compiled native executor.`);
    }

    let patchedArkCuaNapi = null;
    if (fs.existsSync(cuaNapiPath)) {
      const napiBuf = fs.readFileSync(cuaNapiPath);
      patchedArkCuaNapi = { buf: napiBuf, crc: crc32(napiBuf), externalAttr: 0x81ed0000, align: SO_ALIGN };
      console.log(`Will bundle in-process N-API addon ${ARK_CUA_NAPI_ENTRY} (${napiBuf.length} bytes, align=${SO_ALIGN})`);
    } else {
      console.log(`Note: ${cuaNapiPath} not found; packaging without in-process N-API addon.`);
    }

    const patchedPcMain = patchExactText(readEntryBuf(PC_MAIN_ENTRY), PC_MAIN_ENTRY, [
      ["'关于 Antigravity'", "'关于 ArkGravity'", 1],
    ]);
    console.log(`Will patch ${PC_MAIN_ENTRY} (${patchedPcMain.count} replacements)`);

    const patchedPcProjects = patchExactText(readEntryBuf(PC_PROJECTS_ENTRY), PC_PROJECTS_ENTRY, [
      ["title:'Antigravity'", "title:'ArkGravity'", 2],
    ]);
    console.log(`Will patch ${PC_PROJECTS_ENTRY} (${patchedPcProjects.count} replacements)`);

    let patchedPackInfo = null;
    const packInfoEntry = hapEntries.find((e) => e.name === PACK_INFO_ENTRY);
    if (packInfoEntry) {
      const origPackInfoBuf = Buffer.allocUnsafe(packInfoEntry.compSize);
      fs.readSync(inFd, origPackInfoBuf, 0, packInfoEntry.compSize, packInfoEntry.dataOffset);
      const packDoc = JSON.parse(origPackInfoBuf.toString('utf8'));
      if (packDoc?.summary?.app) {
        packDoc.summary.app.bundleName = bundleName;
        if (packDoc.summary.app.version) {
          packDoc.summary.app.version.code = versionCode;
          packDoc.summary.app.version.name = versionName;
        }
      }
      const buf = Buffer.from(JSON.stringify(packDoc), 'utf8');
      patchedPackInfo = { buf, crc: crc32(buf) };
      console.log(`Will patch ${PACK_INFO_ENTRY} (${origPackInfoBuf.length} -> ${buf.length} bytes, bundle=${bundleName}, version=${versionName}/${versionCode})`);
    }

    let patchedAbc = null;
    if (bundleName !== ORIG_BUNDLE_NAME) {
      const abcEntry = hapEntries.find((e) => e.name === ABC_ENTRY);
      if (!abcEntry) throw new Error(`${ABC_ENTRY} not found in ${inputHap}`);
      const origAbcBuf = Buffer.allocUnsafe(abcEntry.compSize);
      fs.readSync(inFd, origAbcBuf, 0, abcEntry.compSize, abcEntry.dataOffset);
      const res = patchModulesAbc(origAbcBuf, ORIG_BUNDLE_NAME, bundleName);
      patchedAbc = { buf: res.buf, crc: crc32(res.buf) };
      console.log(`Will patch ${ABC_ENTRY} (${res.count} bundle refs + ${res.uiBrandCount} UI brand refs, adler32=0x${res.checksum.toString(16)})`);
    }

    const { buf: newHubBuf, entryCount: newHubEntries } = buildPatchedHubZip(
      origHubBuf,
      patchedHtmlBuf,
      studioCssBuf,
      studioJsBuf
    );
    const newHubCrc = crc32(newHubBuf);
    console.log(`Rebuilt hub.zip: ${origHubBuf.length} -> ${newHubBuf.length} bytes (${newHubEntries} entries)`);

    fs.mkdirSync(path.dirname(outputHap), { recursive: true });
    outFd = fs.openSync(tmpHap, 'w');
    const cdChunks = [];
    const copyBuf = Buffer.allocUnsafe(COPY_CHUNK);
    let offset = 0;
    let soAlignedCount = 0;

    const replacements = new Map();
    replacements.set(HUB_ENTRY, { buf: newHubBuf, crc: newHubCrc });
    replacements.set(MODULE_JSON_ENTRY, { buf: patchedModuleJsonBuf, crc: patchedModuleJsonCrc });
    replacements.set(RESOURCES_INDEX_ENTRY, patchedResIdx);
    replacements.set(TRAY_ENTRY, { buf: patchedTray.buf, crc: patchedTray.crc });
    replacements.set(MAIN_ENTRY, { buf: patchedMain.buf, crc: patchedMain.crc });
    replacements.set(PRELOAD_ENTRY, { buf: patchedPreload.buf, crc: patchedPreload.crc });
    replacements.set(IPC_HANDLERS_ENTRY, { buf: patchedIpcHandlers.buf, crc: patchedIpcHandlers.crc });
    replacements.set(ARK_BRIDGE_ENTRY, patchedArkBridge);
    replacements.set(ARK_CUA_MCP_ENTRY, patchedArkCuaMcp);
    if (patchedArkCuaBin) replacements.set(ARK_CUA_BIN_ENTRY, patchedArkCuaBin);
    if (patchedArkCuaNapi) replacements.set(ARK_CUA_NAPI_ENTRY, patchedArkCuaNapi);
    replacements.set(PC_MAIN_ENTRY, { buf: patchedPcMain.buf, crc: patchedPcMain.crc });
    replacements.set(PC_PROJECTS_ENTRY, { buf: patchedPcProjects.buf, crc: patchedPcProjects.crc });
    if (patchedPackInfo) replacements.set(PACK_INFO_ENTRY, patchedPackInfo);
    if (patchedAbc) replacements.set(ABC_ENTRY, patchedAbc);
    if (patchedUtils) replacements.set(UTILS_ENTRY, patchedUtils);
    if (patchedToolEnv) replacements.set(TOOL_ENV_ENTRY, patchedToolEnv);
    if (patchedPaths) replacements.set(PATHS_ENTRY, patchedPaths);
    if (patchedHarmony) replacements.set(HARMONY_ENTRY, patchedHarmony);
    if (patchedLs) replacements.set(LS_BIN_ENTRY, patchedLs);

    for (const e of hapEntries) {
      const repl = replacements.get(e.name) || null;
      const isSo = e.name.endsWith('.so');
      const lfhOffset = offset;
      const baseEnd = lfhOffset + 30 + e.nameBuf.length;
      const padLen = isSo ? ((SO_ALIGN - (baseEnd % SO_ALIGN)) % SO_ALIGN) : 0;
      const extraBuf = padLen > 0 ? Buffer.alloc(padLen, 0) : Buffer.alloc(0);

      const cleanFlags = e.flags & ~0x0008;
      const crc = repl ? repl.crc : e.crc;
      const size = repl ? repl.buf.length : e.compSize;

      const lfh = buildLfh({
        versionNeeded: e.versionNeeded,
        flags: cleanFlags,
        method: 0, // Strictly ZIP_STORED
        modTime: e.modTime,
        modDate: e.modDate,
        crc,
        compSize: size,
        uncompSize: size,
        nameBuf: e.nameBuf,
        extraBuf,
      });
      writeAll(outFd, lfh);
      offset += lfh.length;

      if (isSo) {
        if (offset % SO_ALIGN !== 0) {
          throw new Error(`.so alignment failed for ${e.name}: dataOffset=${offset}`);
        }
        soAlignedCount += 1;
      }

      if (repl) {
        writeAll(outFd, repl.buf);
        offset += repl.buf.length;
      } else {
        let remaining = e.compSize;
        let readPos = e.dataOffset;
        while (remaining > 0) {
          const toRead = Math.min(remaining, COPY_CHUNK);
          const n = fs.readSync(inFd, copyBuf, 0, toRead, readPos);
          if (n <= 0) throw new Error(`Unexpected EOF reading ${e.name}`);
          writeAll(outFd, n === COPY_CHUNK ? copyBuf : copyBuf.subarray(0, n));
          readPos += n;
          offset += n;
          remaining -= n;
        }
      }

      cdChunks.push(buildCdh({
        versionMadeBy: e.versionMadeBy,
        versionNeeded: e.versionNeeded,
        flags: cleanFlags,
        method: 0,
        modTime: e.modTime,
        modDate: e.modDate,
        crc,
        compSize: size,
        uncompSize: size,
        internalAttr: e.internalAttr,
        externalAttr: e.externalAttr,
        lfhOffset,
        nameBuf: e.nameBuf,
        commentBuf: e.commentBuf,
      }));
    }

    // Append new bundled entries that did not exist in the input HAP (keeps all .so offsets untouched)
    const existingEntryNames = new Set(hapEntries.map((e) => e.name));
    let addedEntriesCount = 0;
    for (const [name, item] of replacements.entries()) {
      if (existingEntryNames.has(name)) continue;
      const nameBuf = Buffer.from(name, 'utf8');
      const lfhOffset = offset;
      const needAlign = item.align || (name.endsWith('.so') || name.endsWith('.node') ? SO_ALIGN : 0);
      let extraBuf = Buffer.alloc(0);
      if (needAlign > 0) {
        const dataOffset = lfhOffset + 30 + nameBuf.length;
        const pad = (needAlign - (dataOffset % needAlign)) % needAlign;
        if (pad > 0) extraBuf = Buffer.alloc(pad);
        soAlignedCount += 1;
      }
      const lfh = buildLfh({
        versionNeeded: 20,
        flags: 0,
        method: 0,
        modTime: 0,
        modDate: 0x0021,
        crc: item.crc,
        compSize: item.buf.length,
        uncompSize: item.buf.length,
        nameBuf,
        extraBuf,
      });
      writeAll(outFd, lfh);
      offset += lfh.length;
      writeAll(outFd, item.buf);
      offset += item.buf.length;
      cdChunks.push(buildCdh({
        versionMadeBy: 0x0314,
        versionNeeded: 20,
        flags: 0,
        method: 0,
        modTime: 0,
        modDate: 0x0021,
        crc: item.crc,
        compSize: item.buf.length,
        uncompSize: item.buf.length,
        internalAttr: 0,
        externalAttr: item.externalAttr !== undefined ? item.externalAttr : 0x81a40000,
        lfhOffset,
        nameBuf,
        commentBuf: Buffer.alloc(0),
      }));
      addedEntriesCount += 1;
      console.log(`Appended new HAP entry: ${name} (${item.buf.length} bytes)`);
    }

    const cdOffset = offset;
    const cdBuf = Buffer.concat(cdChunks);
    const eocd = buildEocd(cdChunks.length, cdBuf.length, cdOffset);
    writeAll(outFd, cdBuf);
    writeAll(outFd, eocd);

    fs.closeSync(outFd);
    outFd = -1;
    fs.closeSync(inFd);
    inFd = -1;

    fs.renameSync(tmpHap, outputHap);
    const finalSize = fs.statSync(outputHap).size;
    console.log(`Done: ${outputHap}`);
    console.log(`Size: ${finalSize} bytes (${(finalSize / (1024 * 1024)).toFixed(2)} MB)`);
    console.log(`Total entries: ${hapEntries.length + addedEntriesCount}, SO aligned (4096): ${soAlignedCount}`);
  } catch (err) {
    if (outFd >= 0) fs.closeSync(outFd);
    if (inFd >= 0) fs.closeSync(inFd);
    if (fs.existsSync(tmpHap)) fs.unlinkSync(tmpHap);
    throw err;
  } finally {
    if (tmpDir) fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

main();
