// Takes the report screenshots from the simulation server with headless Edge.
// Started by simulate.py, which passes the throwaway credentials in SIM_CREDS.
import { spawn } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';

const { demo, mfaUser, mfaPass, newUser, newPass, totp, base } = JSON.parse(process.env.SIM_CREDS);
const root = path.resolve(import.meta.dirname, '..');
const out = path.join(root, 'report', 'evidence');
const profile = fs.mkdtempSync(path.join(root, 'run', 'edge-'));
const W = 1400, H = 860;
const edge = spawn('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  ['--headless=new', '--remote-debugging-port=9334', '--user-data-dir=' + profile, '--no-first-run', 'about:blank'],
  { stdio: 'ignore' });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// Same 6-digit code that Aegis would show (RFC 6238, SHA-1, 30 seconds).
const totpCode = (secret) => {
  const bits = [...secret].map((c) => 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'.indexOf(c).toString(2).padStart(5, '0')).join('');
  const key = Buffer.from(bits.match(/.{8}/g).map((b) => parseInt(b, 2)));
  const step = Buffer.alloc(8); step.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000)));
  const h = crypto.createHmac('sha1', key).update(step).digest(), o = h[19] & 15;
  return String((h.readUInt32BE(o) & 0x7fffffff) % 1e6).padStart(6, '0');
};
let target;
for (let i = 0; i < 60 && !target; i++) {
  await sleep(500);
  try { target = (await (await fetch('http://127.0.0.1:9334/json')).json()).find((x) => x.type === 'page'); } catch {}
}
if (!target) { edge.kill(); throw new Error('Edge did not start'); }
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((r) => (ws.onopen = r));
let id = 0; const waiting = {};
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id) { waiting[m.id]?.(m); delete waiting[m.id]; } };
const cdp = (method, params = {}) => new Promise((res, rej) => {
  waiting[++id] = (m) => (m.error ? rej(new Error(method + ': ' + m.error.message)) : res(m.result));
  ws.send(JSON.stringify({ id, method, params }));
});
const js = async (expression) => {
  const r = await cdp('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result.value;
};
const shot = async (name, clip) => {
  const p = { format: 'png' };
  if (clip) { p.clip = { ...clip, scale: 1 }; p.captureBeyondViewport = true; }
  fs.writeFileSync(path.join(out, name + '.png'), Buffer.from((await cdp('Page.captureScreenshot', p)).data, 'base64'));
  console.log('captured', name);
};
const open = async (url) => { await cdp('Page.navigate', { url }); await sleep(2500); };
const tab = async (name, wait = 1200) => { await js(`document.querySelector('[data-tab=${name}]').click()`); await js('scrollTo(0,0)'); await sleep(wait); };
const fill = (u, p) => js(`(()=>{document.querySelector('#username').value=${JSON.stringify(u)};document.querySelector('#password').value=${JSON.stringify(p)};document.querySelector('#login-form').requestSubmit()})()`);
const signIn = async (u) => { await js('localStorage.clear()'); await open(base + '/ui'); await fill(u, demo[u]); await sleep(1500);
  await js(`document.querySelector('#mfa_code').value='${totpCode(totp[u])}';document.querySelector('#login-form').requestSubmit()`);
  await sleep(2500);
  if (!(await js(`!!localStorage.getItem('darktisp_token')`))) throw new Error('sign-in failed for ' + u);
};
const ioc = (v, d, t, tlp, c) => js(`(()=>{const s=(i,x)=>{document.querySelector(i).value=x};s('#ioc-value',${JSON.stringify(v)});s('#ioc-desc',${JSON.stringify(d)});s('#ioc-tags',${JSON.stringify(t)});s('#ioc-tlp',${JSON.stringify(tlp)});s('#ioc-conf',${c});document.querySelector('#conf-val').textContent=${c}})()`);

try {
  await cdp('Page.enable');
  await cdp('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1.5, mobile: false });

  await open(base + '/ui'); await shot('01-login');

  // First sign-in: MFA setup page, then turn it on through the page like a real user
  await fill(newUser, newPass); await sleep(1800); await shot('14-mfa-setup');
  const setupBox = await js(`(()=>{const r=document.querySelector('.login-card').getBoundingClientRect();return [r.x,r.y,r.width,r.height].map(Math.round)})()`);
  console.log('setup card', setupBox.join(','));
  await js(`document.querySelector('#mfa-setup-code').value='000000';document.querySelector('#mfa-setup').requestSubmit()`); await sleep(900);
  console.log('wrong code message:', await js(`document.querySelector('#mfa-setup-error').textContent`));
  const key = (await js(`document.querySelector('#mfa-key').textContent`)).replaceAll(' ', '');
  await js(`document.querySelector('#mfa-setup-code').value='${totpCode(key)}';document.querySelector('#mfa-setup').requestSubmit()`); await sleep(2500);
  console.log('signed in after setup:', await js(`document.querySelector('#whoami').textContent`));
  await js(`document.querySelector('#logout').click()`); await sleep(500);
  console.log('fields cleared on logout:', await js(`['#password','#mfa_code','#mfa-setup-code'].every(s=>document.querySelector(s).value==='')&&document.querySelector('#mfa-key').textContent===''`));

  // MFA prompt for an enrolled account
  await fill(mfaUser, mfaPass); await sleep(1500); await shot('02-mfa-prompt');

  // Brute-force lockout, using a user name that does not exist
  for (let i = 0; i < 6; i++) { await fill('intruder', 'wrong-' + i); await sleep(700); }
  await shot('03-lockout');

  // Viewer is refused
  await signIn('viewer'); await tab('indicators');
  await ioc('blocked-test.example', 'Viewer trying to submit', 'test', 'green', 50);
  await js(`document.querySelector('#ioc-form').requestSubmit()`); await sleep(1200); await shot('04-viewer-denied');

  // Contributor submits a defanged URL
  await signIn('contributor'); await tab('indicators');
  await ioc('hxxp://invoice-portal[.]example/login', 'Credential phishing page', 'phishing,critical', 'green', 80);
  await shot('05-submit-before');
  await js(`document.querySelector('#ioc-form').requestSubmit()`); await sleep(1500);
  await js(`(()=>{const s=document.querySelector('#ioc-search');s.value='invoice-portal';s.dispatchEvent(new Event('input'))})()`);
  await sleep(1200); await shot('06-submit-after');

  await signIn('admin'); await sleep(1500); await shot('07-overview');
  await tab('indicators'); await shot('08-indicators');
  await tab('analysis'); await js(`document.querySelector('#run-analysis').click()`); await sleep(1800); await shot('09-analysis');
  await tab('sharing'); await shot('10-sharing');
  await tab('admin'); await shot('11-admin');

  // API documentation and a real STIX export response
  const token = await js(`localStorage.getItem('darktisp_token')`);
  await open(base + '/docs'); await sleep(3000); await shot('12-api-docs');
  await js(`ui.preauthorizeApiKey('HTTPBearer', ${JSON.stringify(token)})`);
  await js(`[...document.querySelectorAll('.opblock-summary-path')].find(e=>e.dataset.path==='/share/stix').closest('.opblock').querySelector('.opblock-summary-control').click()`);
  await sleep(1200);
  const op = `[...document.querySelectorAll('.opblock')].find(e=>e.querySelector('.opblock-summary-path')?.dataset.path==='/share/stix')`;
  await js(`${op}.querySelector('.try-out__btn').click()`); await sleep(600);
  await js(`${op}.querySelector('.execute').click()`); await sleep(2500);
  const box = await js(`(()=>{const r=${op}.querySelector('.live-responses-table').getBoundingClientRect();return {x:r.x+scrollX,y:r.y+scrollY,width:r.width,height:Math.min(r.height,560)}})()`);
  await shot('13-stix-response', box);
} finally {
  try { await cdp('Browser.close'); } catch {}
  await sleep(1500); edge.kill();
  try { fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 500 }); } catch {}
}
process.exit(0);
