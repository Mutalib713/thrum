import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { readFileSync, writeFileSync, existsSync, statSync } from 'node:fs';
import { resolve, dirname, join, extname } from 'node:path';
import { tmpdir } from 'node:os';
import { setTimeout as wait } from 'node:timers/promises';

const ROOT = resolve('C:/Users/USER/MyClaudeProjects/thrum/marketing/ad-3d');
const OUT_DIR = resolve('C:/Users/USER/MyClaudeProjects/thrum/marketing/ad-3d/storyboard/img');

const TYPES = {
  '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript',
  '.css': 'text/css', '.png': 'image/png', '.jpg': 'image/jpeg',
  '.json': 'application/json', '.glb': 'model/gltf-binary', '.gltf': 'model/gltf+json'
};

const server = createServer((req, res) => {
  const p = join(ROOT, decodeURIComponent(req.url.split('?')[0]));
  if (!p.startsWith(ROOT) || !existsSync(p) || statSync(p).isDirectory()) {
    res.writeHead(404);
    return res.end('Not found');
  }
  res.writeHead(200, { 'Content-Type': TYPES[extname(p).toLowerCase()] || 'application/octet-stream' });
  res.end(readFileSync(p));
});

await new Promise(r => server.listen(0, '127.0.0.1', r));
const HTTP = `http://127.0.0.1:${server.address().port}`;
console.log('HTTP server running on:', HTTP);

const CHROME = 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const port = 9520;
const prof = join(tmpdir(), `shot-chrome-${port}`);

const chrome = spawn(CHROME, [
  '--headless=new',
  '--enable-gpu',
  '--hide-scrollbars',
  `--remote-debugging-port=${port}`,
  `--user-data-dir=${prof}`,
  '--window-size=1280,720',
  'about:blank'
], { stdio: 'ignore' });

let tg;
for (let i = 0; i < 80; i++) {
  try {
    tg = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page');
    if (tg) break;
  } catch {}
  await wait(100);
}

if (!tg) {
  console.error('Chrome failed to start');
  chrome.kill();
  server.close();
  process.exit(1);
}

const ws = new WebSocket(tg.webSocketDebuggerUrl);
await new Promise(r => ws.onopen = r);

let id = 0;
const pend = new Map();
ws.onmessage = e => {
  const m = JSON.parse(e.data);
  if (pend.has(m.id)) {
    pend.get(m.id)(m);
    pend.delete(m.id);
  }
};

const send = (method, params = {}) => new Promise(r => {
  const i = ++id;
  pend.set(i, r);
  ws.send(JSON.stringify({ id: i, method, params }));
});

const ev = async x => {
  const m = await send('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true });
  if (m.result?.exceptionDetails) throw new Error(JSON.stringify(m.result.exceptionDetails));
  return m.result?.result?.value;
};

await send('Page.enable');
console.log('Navigating to shots.html...');
await send('Page.navigate', { url: `${HTTP}/storyboard/shots.html` });

// Wait until window.ready and models loaded
for (let i = 0; i < 100; i++) {
  await wait(300);
  const ready = await ev('window.ready === true && window.models && typeof window.models.headset !== "undefined"');
  if (ready) {
    console.log('Page & models ready!');
    break;
  }
}

for (let shot = 1; shot <= 8; shot++) {
  console.log(`Rendering shot ${shot}...`);
  const dataUrl = await ev(`window.renderShot(${shot})`);
  const base64 = dataUrl.split(',')[1];
  const outPath = join(OUT_DIR, `shot${shot}.png`);
  writeFileSync(outPath, Buffer.from(base64, 'base64'));
  console.log(`Saved shot${shot}.png (${base64.length} bytes)`);
}

console.log('All 8 shots rendered and saved!');
ws.close();
chrome.kill();
server.close();
process.exit(0);
