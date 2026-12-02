// 全页截图工具：ego lite headless + 原生 CDP（Node 24 原生 WebSocket，无 puppeteer 依赖）
// 用法: node scripts/capture_fullpage.mjs <url> <out.png> [width]
// 代理/浏览器路径沿用渲染管线约定（config assets.proxy / render EGO_BROWSER）
import { spawn } from "node:child_process";
import { writeFileSync } from "node:fs";

const URL_ = process.argv[2];
const OUT = process.argv[3];
const WIDTH = parseInt(process.argv[4] || "1100", 10);
const PROXY = "http://127.0.0.1:7890";
const EGO = "/Applications/ego lite.app/Contents/MacOS/ego lite";
const PORT = 9333;

if (!URL_ || !OUT) { console.error("用法: node capture_fullpage.mjs <url> <out.png> [width]"); process.exit(1); }

const sleep = (ms) => new Promise(r => setTimeout(r, ms));

// 1. 启动 ego lite headless（带代理）
const chrome = spawn(EGO, [
  "--headless=new",
  `--remote-debugging-port=${PORT}`,
  `--proxy-server=${PROXY}`,
  `--window-size=${WIDTH},1080`,
  "--disable-gpu", "--no-first-run", "--no-default-browser-check",
  "--user-data-dir=/tmp/ego-capture-profile",
  "about:blank",
], { stdio: "ignore" });
process.on("exit", () => { try { chrome.kill(); } catch {} });

// 2. 等调试端口就绪
let version = null;
for (let i = 0; i < 30; i++) {
  await sleep(500);
  try {
    const r = await fetch(`http://127.0.0.1:${PORT}/json/version`);
    if (r.ok) { version = await r.json(); break; }
  } catch {}
}
if (!version) { console.error("调试端口未就绪"); process.exit(1); }

// 3. 新建 target（新版 Chrome 用 PUT）
let target = null;
for (let i = 0; i < 5; i++) {
  const r = await fetch(`http://127.0.0.1:${PORT}/json/new?about:blank`, { method: "PUT" });
  if (r.ok) { target = await r.json(); break; }
  await sleep(500);
}
if (!target) { console.error("无法创建 target"); process.exit(1); }

const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

let seq = 0;
const pending = new Map();
const events = [];
ws.onmessage = (m) => {
  const msg = JSON.parse(m.data);
  if (msg.id && pending.has(msg.id)) { pending.get(msg.id)(msg); pending.delete(msg.id); }
  else if (msg.method) events.push(msg);
};
const send = (method, params = {}) => new Promise((res, rej) => {
  const id = ++seq;
  pending.set(id, (msg) => msg.error ? rej(new Error(method + ": " + JSON.stringify(msg.error))) : res(msg.result));
  ws.send(JSON.stringify({ id, method, params }));
});
const waitEvent = (name, timeoutMs = 30000) => new Promise((res, rej) => {
  const t0 = Date.now();
  const iv = setInterval(() => {
    const i = events.findIndex(e => e.method === name);
    if (i >= 0) { events.splice(i, 1); clearInterval(iv); res(); }
    else if (Date.now() - t0 > timeoutMs) { clearInterval(iv); rej(new Error("event timeout: " + name)); }
  }, 100);
});

await send("Page.enable");
await send("Runtime.enable");

// 4. 导航并等待加载
await send("Page.navigate", { url: URL_ });
await waitEvent("Page.loadEventFired", 45000).catch(() => console.error("loadEventFired 超时，继续尝试"));
await sleep(3000);

// 5. 滚到底触发懒加载，再回顶部
for (let i = 0; i < 10; i++) {
  await send("Runtime.evaluate", { expression: `window.scrollTo(0, document.body.scrollHeight)`, awaitPromise: false });
  await sleep(700);
}
await sleep(1500);
await send("Runtime.evaluate", { expression: `window.scrollTo(0, 0)` });
await sleep(800);

// 6. 定位正文容器矩形（优先 article 正文栏，兜底整页）
const probe = await send("Runtime.evaluate", {
  expression: `(() => {
    const cands = [
      ['article .article-content', null],
      ['div.article-content', null],
      ['article', null],
      ['main', null],
    ];
    for (const [sel] of cands) {
      const el = document.querySelector(sel);
      if (el && el.getBoundingClientRect().height > 800) {
        const r = el.getBoundingClientRect();
        return JSON.stringify({ sel, x: r.x + window.scrollX, y: r.y + window.scrollY,
          w: r.width, h: r.height });
      }
    }
    return JSON.stringify({ sel: 'body', x: 0, y: 0,
      w: Math.min(document.body.scrollWidth, ${WIDTH}),
      h: document.body.scrollHeight });
  })()`,
  returnByValue: true,
});
const rect = JSON.parse(probe.result.value);
console.log(`正文容器: ${rect.sel} @ (${rect.x},${rect.y}) ${rect.w}x${rect.h}`);
const height = Math.min(Math.round(rect.y + rect.h), 30000);
const x0 = Math.max(Math.round(rect.x), 0);
const w0 = Math.min(Math.round(rect.w), WIDTH - x0);

// 7. 全页截图（captureBeyondViewport，裁正文容器）
const shot = await send("Page.captureScreenshot", {
  format: "png",
  captureBeyondViewport: true,
  clip: { x: x0, y: 0, width: w0, height, scale: 1 },
});
writeFileSync(OUT, Buffer.from(shot.data, "base64"));
console.log(`已保存: ${OUT}`);

ws.close();
chrome.kill();
process.exit(0);
