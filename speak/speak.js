// Speak: one line at a time.  Tap the microphone, say the line, and the page marks every word right or wrong.
// The lines arrive in the link’s fragment (the part after #), which the browser never sends to a server.
import { grade } from "./grade.js?v=8";
// Dec 9, 2026 (evening): in speaking mode the books send each set of exercises in a sitting here (v: 3), and you answer them out loud.
// Dec 9, 2026 (late): the book’s one button sends a run (v: 5), the sitting you are on and the ones after it.  At the end of each
// sitting, Keep going starts the next one here.  Stop, or the end of the run, takes every result back to the book at once.

const app = document.getElementById("app");
const NAME = { es: "Spanish", fr: "French", fa: "Persian" };
const BOOK = { es: "Gramática Abierta", fr: "Grammaire Ouverte", fa: "Hamzabân" };
const VOICE = { es: "es-ES", fr: "fr-FR", fa: "fa-IR" };
const GPU_KEY = "speak-gpu-bad-";
const gpuBad = (lang) => { try { return localStorage.getItem(GPU_KEY + lang) === "1"; } catch (e) { return false; } };
// French downloads a larger encoder when it can run on the graphics chip (see asr-worker.js).
const SIZE = { es: "80 MB", fr: navigator.gpu && !gpuBad("fr") ? "335 MB" : "250 MB", fa: navigator.gpu && !gpuBad("fa") ? "about 560 MB" : "105 MB" };
const I = {
  mic: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="2.5" width="6" height="12" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3.5"/></svg>',
  stop: '<svg viewBox="0 0 24 24" fill="currentColor"><rect x="6.5" y="6.5" width="11" height="11" rx="2.5"/></svg>',
  wait: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M12 3a9 9 0 1 0 9 9"/></svg>',
  ok: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10" stroke-width="2"/><path d="m7.5 12.3 3 3 6-6.3"/></svg>',
  no: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><circle cx="12" cy="12" r="10" stroke-width="2"/><path d="M12 7v6M12 16.6v.1"/></svg>',
  ear: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5v5h3.5L12 18.5v-13L7.5 9.5z"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/></svg>'
};
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// ---- the sitting: from the link, or the last one opened on this device ----
// #j. carries the JSON itself.  #z. carries it deflated (Dec 9, 2026), so a run of several sittings fits in one link.
async function decode(h) {
  const m = /^#?([jz])\.([A-Za-z0-9_-]+)$/.exec(h || "");
  if (!m) return null;
  try {
    const b = atob(m[2].replace(/-/g, "+").replace(/_/g, "/"));
    let bytes = Uint8Array.from(b, (c) => c.charCodeAt(0));
    if (m[1] === "z") bytes = new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate-raw"))).arrayBuffer());
    const d = JSON.parse(new TextDecoder().decode(bytes));
    // A run (v: 5): the sitting you are on and the ones after it, so you can keep going without going back to the book.
    if (d && d.v === 5 && Array.isArray(d.sits) && d.sits.length && NAME[d.book]) return d;
    if (d && d.v === 4 && Array.isArray(d.cards)) d.items = d.cards; // a whole sitting from the book (Dec 9, 2026, night)
    return d && Array.isArray(d.items) && NAME[d.book] ? d : null;
  } catch (e) { return null; }
}
function hashOf(s) { let h = 5381; for (let i = 0; i < s.length; i++) h = (h * 33 + s.charCodeAt(i)) >>> 0; return h.toString(36); }
const store = {
  get(k, d) { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} },
  del(k) { try { localStorage.removeItem(k); } catch (e) {} }
};

// One sitting of the run, in the form a single sitting (v: 4) has, with its own saved place.
function loadSit() {
  const sit = RUN.sits[RS.k];
  full = { ...sit, v: 4, book: RUN.book, back: RUN.back, a: RUN.a, items: sit.cards };
  key = RK + ":" + RS.k;
  S = store.get(key, null) || { i: 0, res: [] };
  if (!S.day) S.day = dayStr();
  data = Array.isArray(S.keep) ? { ...full, items: S.keep.map((k) => full.items[k]).filter(Boolean) } : full;
}
// Results not yet back in the book wait here, one per sitting, and go with the next return: speak-pend-<book>.
const PEND = () => "speak-pend-" + (RUN ? RUN.book : "");
const sitKey = (f) => f.u + "." + (+f.s || 0) + "." + (+f.from || 0);
// A handoff is complete only when a later link from the same book acknowledges it.
// Keep each URL immutable, so navigating twice cannot create a second receipt.
function historyKey() { return "speak-returns-v1-" + RUN.book; }
function returnHistory() {
  const h = store.get(historyKey(), []);
  return Array.isArray(h) ? h.filter(b => b && typeof b.url === "string" && Array.isArray(b.rows) &&
    b.back === RUN.back && /^[a-f0-9]{24}$/.test(b.id) &&
    /^https:\/\/claude\.ai\/artifact\/[A-Za-z0-9]+(?:\?step=speak)?#sp~5~\d{8}~\d{1,5}~[-a-z0-9._]{1,4000}(?:~[a-f0-9]{24})?$/.test(b.url) && b.url.split(/[?#]/)[0] === RUN.back) : [];
}
function sameResult(a,b) { return a && b && a.seg === b.seg && a.sec === b.sec && a.t === b.t; }
function confirmReturns() {
  if (!Array.isArray(RUN.ack)) return;
  const p = store.get(PEND(), {}), history = returnHistory();
  const confirmed = history.filter(b => RUN.ack.includes(b.id));
  if (!confirmed.length) return;
  const clocks = new Set();
  for (const b of confirmed) {
    for (const row of b.rows) {
      const k = row.seg.split(".").slice(0,3).join(".");
      if (sameResult(p[k], row)) delete p[k];
      if (row.rk) clocks.add(row.rk);
    }
    if (b.rk) clocks.add(b.rk);
  }
  store.set(PEND(), p);
  if (JSON.stringify(store.get(PEND(), null)) !== JSON.stringify(p)) return;
  for (const name of clocks) {
    if (!/^speak-c[\w-]+$/.test(name) || Object.values(p).some(v => v && v.rk === name)) continue;
    const run = store.get(name, null);
    if (run) store.set(name, { ...run, sent:true });
    store.del("speak-ck-" + name);
  }
  store.set(historyKey(), history.filter(b => !confirmed.includes(b)));
}
function returnBatch() {
  const h = returnHistory(), held = h.flatMap(b => b.rows);
  const pending = Object.values(store.get(PEND(), {})).filter(x => x &&
    /^[a-z]{2}-[a-z0-9-]{1,12}\.[0-9]{1,2}\.[0-9]{1,4}\.[-012]{0,80}\.[0-9]{1,4}$/.test(x.seg) &&
    !held.some(v => sameResult(v,x))).sort((a,b) => (+a.t || 0) - (+b.t || 0));
  if (!pending.length) return h[h.length - 1] || null;
  const when = row => /^\d{4}-\d\d-\d\d$/.test(row.day) ? row.day :
    row.t && Number.isFinite(+row.t) ? new Date(+row.t).toLocaleDateString("sv-SE") : dayStr();
  const day = when(pending[0]);
  const rows = pending.filter(row => when(row) === day).slice(0,30);
  // An interrupted return may be followed by more work on the same sitting.
  // Send only the newly earned seconds for that sitting.
  const secs = rows.reduce((sum, row) => {
    const prev = held.filter(x => x.t === row.t && x.seg.split(".").slice(0,3).join(".") === row.seg.split(".").slice(0,3).join("."));
    return sum + Math.max(0, Math.round(+row.sec || 0) - Math.max(+row.base || 0,...prev.map(x => +x.sec || 0)));
  },0);
  const prefix = RUN.back + (full.a ? "" : "?step=speak") + "#sp~5~";
  return { rows, rk: RK, back: RUN.back, day, secs, url: prefix + day.replace(/-/g,"") + "~" + Math.min(14400,secs) + "~" + rows.map(x => x.seg).join("_") };
}
function saveReturn() {
  if (!/^https:\/\/claude\.ai\/artifact\/[A-Za-z0-9]+$/.test(String(RUN.back || "")) || !pend()) return "";
  const batch = returnBatch();
  if (!batch) return "";
  if (batch.id) return batch.url;
  const h = returnHistory();
  batch.id = Array.from(crypto.getRandomValues(new Uint8Array(12)), x => x.toString(16).padStart(2,"0")).join("");
  if (RUN.rc === 1) batch.url += "~" + batch.id;
  else batch.legacy = true;
  // Keep older links retryable even when their book doesn't support acknowledgments.
  const legacy = h.filter(b => b.legacy);
  if (legacy.length >= 12) h.splice(h.indexOf(legacy[0]),1);
  if (h.length >= 64) return "";
  store.set(historyKey(), h.concat(batch));
  return returnHistory().some(b => b.id === batch.id && b.url === batch.url) ? batch.url : "";
}
function retries() {
  if (!RUN) return "";
  const h=returnHistory().reverse();
  if (!h.length) return "";
  return '<details style="color:var(--muted);font-size:14px;line-height:1.5;margin:12px 0 20px"><summary style="padding:10px 0;cursor:pointer">Retry a return to the book</summary>' +
    h.map(b => '<a style="display:block;padding:10px 0;color:inherit;text-decoration:underline" href="'+esc(b.url)+'">'+esc(b.day)+' · '+b.rows.length+(b.rows.length===1?' sitting':' sittings')+' · '+clockText(+b.secs || 0)+'</a>').join("")+'</details>';
}

function pend() {
  if (!RUN || !full || !S) return;
  const o = S.orig || {}, cur = !Array.isArray(S.keep) && S.i < data.items.length ? data.items[S.i] : null;
  const to = S.to != null ? S.to : cur ? cur.id : full.to;
  let marks = "";
  full.items.forEach((it, k) => { if (askCard(it)) marks += o[k] === "1" || o[k] === "2" || o[k] === "0" ? o[k] : "-"; });
  const p = store.get(PEND(), {}), at = +to, was = p[sitKey(full)];
  if (!S.day) S.day = (was && was.day) || dayStr();
  const stamp = was && (!was.rk || was.rk === RK) ? was.t : Date.now();
  const sent = returnHistory().flatMap(b => b.rows).filter(x => x.t === stamp && x.seg.startsWith(sitKey(full)+"."));
  const base = Math.max(0, +(was && was.base || 0), ...sent.map(x => +x.sec || 0));
  p[sitKey(full)] = { seg: sitKey(full) + "." + marks.slice(0, 80) + "." + (Number.isFinite(at) ? at : 0), sec: Math.round(+S.sec || 0), t: stamp, rk: RK, day:S.day, base };
  store.set(PEND(), p);
  return sameResult(store.get(PEND(), {})[sitKey(full)],p[sitKey(full)]);
}
// A sitting this device finished but never sent is skipped when the same sittings come again.
function skipSent() {
  const p = store.get(PEND(), {});
  while (RS.k < RUN.sits.length - 1) {
    const sit = RUN.sits[RS.k], x = p[sitKey(sit)];
    if (!x || +String(x.seg).split(".").pop() < +sit.to) break;
    RS.k++;
  }
}
const save = () => { store.set(key, S); if (RUN) { store.set(RK, RS); pend(); } };
let data = null, key = "", full = null, S = null;
let RUN = null, RK = "", RS = null; // a run: the link’s sittings, where this device is in them ({ k: the sitting }), and its storage key
{
  let h = location.hash, d = await decode(h);
  if (d) store.set("speak-last", h);
  else { h = store.get("speak-last", ""); d = await decode(h); }
  // The place is kept under the sitting's content, without the day's clock that the book adds to the link (ck, ckd, min):
  // the clock changes every time the book builds the link, and keying on it started a reopened sitting over (Dec 10, 2026).
  // A place kept under the whole link, as before, is still found and moved over.
  const content = (x) => { const c = { ...x }; delete c.ck; delete c.ckd; delete c.min; delete c.ack; delete c.rc; if (Array.isArray(c.sits)) c.sits = c.sits.map(content); return c; };
  const ckey = d ? "speak-c" + hashOf(JSON.stringify(content(d))) : "", okey = "speak-" + hashOf(h);
  const move = (n) => { const v = store.get(okey + (n == null ? "" : ":" + n), null); if (v != null && store.get(ckey + (n == null ? "" : ":" + n), null) == null) store.set(ckey + (n == null ? "" : ":" + n), v); };
  if (d && d.v === 5) {
    RUN = d; RK = ckey;
    confirmReturns();
    move(null); RUN.sits.forEach((_, k) => move(k));
    RS = store.get(RK, null);
    // A run that already went back to the book starts over when the book opens it again.
    if (!RS || RS.sent || !(RS.k >= 0 && RS.k < RUN.sits.length)) { RS = { k: 0 }; RUN.sits.forEach((_, k) => store.del(RK + ":" + k)); skipSent(); }
    store.set(RK, RS);
    loadSit();
  } else if (d) {
    key = ckey; move(null); full = data = d;
    S = store.get(key, null) || { i: 0, res: [] }; // res[i]: { good, tries, heard }; keep: the lines kept for another round
    // A sitting that already went back to the book starts over when the book opens it again (Speak again).
    if (S.sent && S.i >= (Array.isArray(S.keep) ? S.keep.length : data.items.length)) S = { i: 0, res: [] };
    if (Array.isArray(S.keep)) data = { ...data, items: S.keep.map((k) => data.items[k]).filter(Boolean) };
  }
}

// ---- the device's own recognizer (Dec 10, 2026) ----
// Spanish and French listen with the recognizer built into the browser: in Safari on an iPhone or a Mac it is Apple's, the one
// dictation uses, and it hears far better than the Whisper model the page can carry.  It needs nothing downloaded.  Where it is
// missing or refuses (Siri and Dictation off, an unsupported language, no connection), the page falls back to Whisper for good on
// that device and says so once.  Persian keeps Whisper.
const SR = window.SpeechRecognition || window.webkitSpeechRecognition || null;
const APPLE_OFF = "speak-device-asr-off-";
const deviceOff = (lang) => { try { return localStorage.getItem(APPLE_OFF + lang) === "1"; } catch (e) { return false; } };
const useDevice = () => !!SR && (data.book === "es" || data.book === "fr") && !deviceOff(data.book);
// Listens once and resolves with what it heard: { texts: the recognizer's guesses, best first } or { error }.
function deviceHear(onPartial) {
  let r, stopNow = null;
  const done = new Promise((resolve) => {
    try { r = new SR(); } catch (e) { resolve({ error: "unavailable" }); return; }
    r.lang = VOICE[data.book]; r.interimResults = true; r.maxAlternatives = 5; r.continuous = false;
    let texts = [], error = "";
    r.onresult = (e) => {
      const res = [...e.results], last = res[res.length - 1], head = res.slice(0, -1).map((x) => x[0].transcript).join(" ");
      const alts = last ? [...last].map((a) => (head + " " + a.transcript).trim()) : [];
      if (alts.length) { texts = alts; onPartial(alts[0]); }
    };
    r.onerror = (e) => { error = e && e.error || "error"; };
    r.onend = () => resolve(texts.length && (!error || error === "aborted" || error === "no-speech") ? { texts } : { error: error || "no-speech" });
    stopNow = () => { try { r.stop(); } catch (e) {} };
    try { r.start(); } catch (e) { resolve({ error: "unavailable" }); }
  });
  return { done, stop: () => stopNow && stopNow() };
}

// ---- the listener (asr-worker.js) ----
let worker = null, ready = false, progress = 0, failed = "", job = 0;
const waiting = {};
// The big Persian model is set up only after it has downloaded.  If the page dies while setting it up (a phone short of memory),
// the mark below is still there next time, and the device keeps the base model from then on.
const BIG_KEY = "speak-big-setting-up-fa";
try { if (localStorage.getItem(BIG_KEY) === "1") { localStorage.setItem(GPU_KEY + "fa", "1"); localStorage.removeItem(BIG_KEY); } } catch (e) {}
function startWorker() {
  if (worker) return;
  if (useDevice()) return; // Spanish and French: the device's recognizer needs no listener download
  try { worker = new Worker("asr-worker.js?v=9", { type: "module" }); }
  catch (e) { failed = "This browser can’t run the listener."; return; }
  worker.onmessage = (e) => {
    const m = e.data;
    if (m.type === "progress") { progress = m.total ? m.loaded / m.total : 0; paintGetting(); }
    else if (m.type === "ready") { ready = true; try { if (BIG_KEY) localStorage.removeItem(BIG_KEY); } catch (e) {} paintGetting(); }
    else if (m.type === "big-init") { try { localStorage.setItem(BIG_KEY, "1"); } catch (e) {} }
    else if (m.type === "gpu-bad") { try { localStorage.setItem(GPU_KEY + m.lang, "1"); } catch (e) {} }
    else if (m.type === "heard" && waiting[m.id]) { waiting[m.id].ok(m); delete waiting[m.id]; }
    else if (m.type === "error") {
      if (m.id && waiting[m.id]) { waiting[m.id].no(m.message); delete waiting[m.id]; }
      else { failed = "The listener didn’t load.  Check the connection, then reload the page."; paintGetting(); }
    }
  };
  worker.postMessage({ type: "load", lang: data.book, gpu: !gpuBad(data.book) });
}
function hear(audio) {
  const id = ++job;
  return new Promise((ok, no) => { waiting[id] = { ok, no }; worker.postMessage({ type: "hear", id, lang: data.book, audio, gpu: !gpuBad(data.book) }, [audio.buffer]); });
}

// ---- the microphone ----
let ctx = null;
function audioCtx() {
  if (!ctx) ctx = new (window.AudioContext || window.webkitAudioContext)();
  if (ctx.state !== "running") ctx.resume().catch(() => {});
  return ctx;
}
function session(type) { try { if (navigator.audioSession) navigator.audioSession.type = type; } catch (e) {} }

// Records until you tap again, or until you stop talking for a moment.  Resolves with 16 kHz samples, or null if it heard nothing.
function record(onLevel) {
  let stopNow = null;
  const done = (async () => {
    session("play-and-record");
    const ac = audioCtx();
    const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 } });
    const src = ac.createMediaStreamSource(stream), proc = ac.createScriptProcessor(4096, 1, 1), mute = ac.createGain();
    mute.gain.value = 0;
    const chunks = [], rate = ac.sampleRate, per = 4096 / rate;
    let t = 0, floor = 0, nFloor = 0, loud = 0, quiet = 0, started = false;
    return await new Promise((resolve) => {
      const finish = () => {
        proc.onaudioprocess = null;
        try { src.disconnect(); proc.disconnect(); mute.disconnect(); } catch (e) {}
        stream.getTracks().forEach((k) => k.stop());
        session("playback");
        resolve(started ? toWhisper(chunks, rate) : null);
      };
      stopNow = finish;
      proc.onaudioprocess = (e) => {
        const d = e.inputBuffer.getChannelData(0);
        chunks.push(new Float32Array(d));
        let s = 0;
        for (let i = 0; i < d.length; i++) s += d[i] * d[i];
        const rms = Math.sqrt(s / d.length);
        t += per;
        if (t < 0.35) { floor += rms; nFloor++; onLevel(0); return; }
        const base = nFloor ? floor / nFloor : 0.005, on = Math.max(0.012, base * 3);
        onLevel(Math.min(1, rms / (on * 4)));
        if (rms > on) { loud++; quiet = 0; if (loud >= 2) started = true; }
        else { loud = 0; quiet += per; }
        if ((started && quiet > 1.3) || t > 25 || (!started && t > 8)) finish();
      };
      src.connect(proc); proc.connect(mute); mute.connect(ac.destination);
    });
  })();
  return { done, stop: () => stopNow && stopNow() };
}

// Joins the chunks, trims the silence at both ends, and resamples to the 16 kHz that Whisper expects.
function toWhisper(chunks, rate) {
  let n = 0;
  for (const c of chunks) n += c.length;
  const all = new Float32Array(n);
  let o = 0;
  for (const c of chunks) { all.set(c, o); o += c.length; }
  const f = Math.round(rate * 0.02), frames = Math.floor(n / f), e = new Float32Array(frames);
  let peak = 0;
  for (let k = 0; k < frames; k++) { let s = 0; for (let i = k * f; i < (k + 1) * f; i++) s += all[i] * all[i]; e[k] = Math.sqrt(s / f); if (e[k] > peak) peak = e[k]; }
  let a = 0, b = frames - 1;
  while (a < frames && e[a] < peak * 0.08) a++;
  while (b > a && e[b] < peak * 0.08) b--;
  const from = Math.max(0, (a - 15) * f), to = Math.min(n, (b + 16) * f), clip = all.subarray(from, to);
  const ratio = rate / 16000, len = Math.floor(clip.length / ratio), out = new Float32Array(len), w = Math.max(1, Math.round(ratio));
  for (let i = 0; i < len; i++) {
    const c = Math.floor(i * ratio);
    let s = 0, k = 0;
    for (let j = c; j < c + w && j < clip.length; j++) { s += clip[j]; k++; }
    out[i] = k ? s / k : 0;
  }
  let max = 0;
  for (let i = 0; i < len; i++) max = Math.max(max, Math.abs(out[i]));
  if (max > 0 && max < 0.5) for (let i = 0; i < len; i++) out[i] *= 0.5 / max; // a quiet phone mic, brought up to a steady level
  return out;
}

// ---- listening to the line, with the device’s best voice ----
function voiceFor(lang) {
  const ss = window.speechSynthesis;
  if (!ss) return null;
  const base = lang.split("-")[0];
  const pool = (ss.getVoices() || []).filter((v) => String(v.lang).toLowerCase().replace("_", "-").split("-")[0] === base);
  const score = (v) => { const id = v.name + " " + v.voiceURI; return (/premium/i.test(id) ? 4 : /enhanced/i.test(id) ? 2 : 0) + (v.lang.replace("_", "-") === lang ? 3 : 0) + (v.localService ? 1 : 0); };
  pool.sort((x, y) => score(y) - score(x));
  return pool[0] || null;
}
function canHear() { return !!voiceFor(VOICE[data.book]); }
function say(text) {
  const ss = window.speechSynthesis;
  if (!ss) return;
  session("playback");
  try { if (ss.speaking || ss.pending) ss.cancel(); } catch (e) {}
  const u = new SpeechSynthesisUtterance(text);
  u.lang = VOICE[data.book];
  const v = voiceFor(u.lang);
  if (v) u.voice = v;
  u.rate = 0.92;
  ss.speak(u);
}
try { speechSynthesis.onvoiceschanged = () => { if (view === "card" && !R) draw(); }; } catch (e) {}

// ---- drawing ----
let view = "card", mic = "idle", R = null, rec = null, hint = "", shown = false, drawnAt = -1, drawnR = null;
const item = () => data.items[S.i];
const answers = (it) => [].concat(it.t || []);
// A whole sitting mixes cards you read (html), spoken ones (say, echo), taps (pick), ones you mark yourself (self), the
// writing that happens in the book (write), and the end of a unit (end).
const spokenCard = (it) => !!it && (it.k === "say" || it.k === "echo");
const askCard = (it) => !!it && (spokenCard(it) || it.k === "pick" || it.k === "self" || it.k === "type");
// Written answers, checked the way the books check them (their grade.js): case, punctuation and spacing do not count, the other
// form of you (tú or vos) counts as right, and a miss only in the accents says so.
const ACCENTS = { es: ["á", "é", "í", "ó", "ú", "ñ", "ü", "¿", "¡"], fr: ["é", "è", "ê", "à", "â", "ç", "î", "ô", "ù", "û", "œ", "’"] };
function norm(x) {
  return String(x).toLowerCase().replace(/œ/g, "oe").replace(/æ/g, "ae").replace(/[\u00a0\u202f]/g, " ").replace(/[’'`]/g, "").replace(/[-‐‑–—]/g, " ")
    .replace(/[¿?¡!.,;:"“”«»()]/g, "").replace(/\s+/g, " ").trim();
}
function bare(x) { let y = norm(x); try { y = y.normalize("NFD").replace(/[\u0300-\u036f]/g, ""); } catch (e) {} return y; }
function gradeTyped(input, it) {
  const x = norm(input), a = [].concat(it.a || []), alt = [].concat(it.alt || []);
  if (!x) return "empty";
  if (a.some((y) => norm(y) === x)) return "ok";
  if (alt.some((y) => norm(y) === x)) return "other";
  if (a.concat(alt).some((y) => bare(y) === bare(input))) return "accent";
  return "no";
}
const origOf = (i) => (Array.isArray(S.keep) ? S.keep[i] : i);
// The book’s own card markup, kept to text, tables, lists and listen buttons.  It arrives in the link, so nothing else of it runs.
const KEEP = new Set(["DIV", "P", "H2", "H3", "H4", "B", "I", "EM", "STRONG", "SPAN", "SMALL", "MARK", "UL", "OL", "LI", "TABLE", "CAPTION", "THEAD", "TBODY", "TR", "TH", "TD", "DETAILS", "SUMMARY", "Q", "BR"]);
const DROP = new Set(["SCRIPT", "STYLE", "AUDIO", "VIDEO", "IFRAME", "OBJECT", "EMBED", "INPUT", "TEXTAREA", "SELECT", "SVG", "IMG", "FORM", "LINK", "META", "TEMPLATE", "NOSCRIPT"]);
function cleanInto(host, html) {
  const src = new DOMParser().parseFromString("<body>" + String(html || "") + "</body>", "text/html").body;
  const copy = (node, out) => {
    node.childNodes.forEach((n) => {
      if (n.nodeType === 3) { out.appendChild(document.createTextNode(n.nodeValue)); return; }
      if (n.nodeType !== 1 || DROP.has(n.tagName)) return;
      if (n.tagName === "BUTTON") {
        const one = n.getAttribute("data-say"), all = n.getAttribute("data-say-all");
        if ((!one && !all) || !canHear()) return; // no voice for this language here, so no listen button
        const b = document.createElement("button");
        b.type = "button"; b.className = all ? "listen" : "spk"; b.setAttribute("aria-label", n.getAttribute("aria-label") || "Listen");
        if (one) b.dataset.say = one.slice(0, 3000); else b.dataset.sayAll = all.slice(0, 20000);
        b.innerHTML = I.ear + (all ? "<span>" + esc(n.textContent.trim() || "Listen") + "</span>" : "");
        out.appendChild(b);
        return;
      }
      if (!KEEP.has(n.tagName)) { copy(n, out); return; }
      const el = document.createElement(n.tagName);
      const cls = n.getAttribute("class"), lang = n.getAttribute("lang"), dir = n.getAttribute("dir"), span = n.getAttribute("colspan"), scope = n.getAttribute("scope");
      if (cls && /^[\w -]{1,80}$/.test(cls)) el.className = cls;
      if (lang && /^[a-z]{2,3}(-[A-Za-z]{2,4})?$/.test(lang)) el.lang = lang;
      if (dir === "rtl" || dir === "ltr" || dir === "auto") el.dir = dir;
      if (span && /^[0-9]{1,2}$/.test(span)) el.setAttribute("colspan", span);
      if (scope === "row" || scope === "col") el.setAttribute("scope", scope);
      copy(n, el);
      out.appendChild(el);
    });
  };
  host.textContent = "";
  copy(src, host);
}
// Reads a whole conversation, one line after another.
function sayAll(json) {
  let lines = [];
  try { lines = JSON.parse(json).map((x) => String(Array.isArray(x) ? x[1] : x)).filter(Boolean).slice(0, 60); } catch (e) { return; }
  const ss = window.speechSynthesis;
  if (!ss || !lines.length) return;
  session("playback");
  try { ss.cancel(); } catch (e) {}
  lines.forEach((t) => { const u = new SpeechSynthesisUtterance(t); u.lang = VOICE[data.book]; const v = voiceFor(u.lang); if (v) u.voice = v; u.rate = 0.92; ss.speak(u); });
}

function top() {
  const n = data.items.length, at = Math.min(S.i, n);
  const bars = data.items.map((_, k) => {
    const r = S.res[k];
    const it = data.items[k];
    return '<i class="' + (r ? (r.good ? "good" : "miss") : k === at && view === "card" ? "now" : k < at && !askCard(it) ? "read" : "") + '"></i>';
  }).join("");
  const stop = RUN && view === "card" && backHref() ? '<button type="button" class="stop" data-act="send">Stop</button>' : "";
  return '<div class="top"><div class="mark" aria-hidden="true">' + I.mic + '</div><div class="where"><b>Speak · ' + NAME[data.book] + "</b><span>" +
    esc(data.title || BOOK[data.book]) + '</span></div><div class="count">' + (view === "end" ? n : at + 1) + " of " + n + "</div>" + clockHTML() + stop + "</div>" +
    '<div class="bar" aria-hidden="true">' + bars + "</div>" + '<div class="getting" id="getting" hidden></div>';
}
function paintGetting() {
  const g = document.getElementById("getting");
  if (!g) return;
  if (!worker && !failed) { g.hidden = true; return; } // nothing to say on this card set, so no listener to get
  if (failed) { g.hidden = false; g.textContent = failed; return; }
  if (ready) { g.hidden = true; return; }
  const pct = Math.round(progress * 100);
  g.hidden = false;
  g.innerHTML = "Getting the " + NAME[data.book] + " listener ready.  This happens once on each device (" + SIZE[data.book] + ")." +
    '<div class="meter"><i style="width:' + pct + '%"></i></div>';
}

function lineHTML(text, cls) {
  return '<p class="' + cls + '" lang="' + data.book + '"' + (data.book === "fa" ? ' dir="rtl"' : "") + ">" + esc(text) + "</p>";
}
function promptHTML(q) {
  return '<p class="prompt" lang="' + data.book + '"' + (data.book === "fa" ? ' dir="rtl"' : "") + ">" + esc(q).replace(/_{2,}/g, '<span class="blank"></span>') + "</p>";
}
function cardHTML(it) {
  const lang = NAME[data.book];
  let h = "";
  const enter = drawnAt !== S.i ? " enter" : "";
  const label = (x) => x.set ? '<div class="kind">' + esc(x.set) + (x.of ? '<span class="of">' + esc(x.of) + "</span>" : "") + "</div>" : "";
  if (it.k === "html") return '<section class="card read' + enter + '"><div class="rb" id="rb"></div></section>';
  if (it.k === "pick") {
    const p = S.pick || {}, solved = S.res[S.i] && S.res[S.i].good;
    return '<section class="card' + enter + '">' + (label(it) || '<div class="kind">Pick one</div>') + promptHTML(it.q) +
      '<div class="opts">' + (it.o || []).map((o, k) => '<button type="button" class="opt' + (solved && k === it.a ? " ok" : p[k] ? " no" : "") + '" data-act="pick" data-o="' + k + '"' +
        (solved || p[k] ? " disabled" : "") + ' lang="' + data.book + '">' + esc(o) + "</button>").join("") + "</div>" +
      (solved ? '<p class="fb ok">' + (S.res[S.i].tries === 1 ? "Right." : "Right this time.") + (it.why ? "  " + esc(it.why) : "") + "</p>" : Object.keys(p).length ? '<p class="fb no">Not that one.  Try again.</p>' : "") + "</section>";
  }
  if (it.k === "self") {
    return '<section class="card' + enter + '">' + (label(it) || "") + '<div class="sub">' + esc(it.sub || "Say it out loud, then check") + "</div>" +
      (it.cue ? '<p class="cue small">' + esc(it.cue) + "</p>" : "") + promptHTML(it.q) +
      (shown ? '<div class="model"><div class="kind">' + (it.cue ? "How Bardia answered" : "The answer") + "</div>" + lineHTML(it.a, "line") + (it.tr ? '<p class="tr">' + esc(it.tr) + "</p>" : "") + "</div>" : "") + "</section>";
  }
  if (it.k === "type") {
    const T = S.typed || {}, done = S.res[S.i] && (S.res[S.i].good || T.shown);
    const fa = it.lang === "fa", keys = !fa && !done && ACCENTS[it.lang] ? '<div class="keys" aria-label="Accented letters">' + ACCENTS[it.lang].map((ch) => '<button type="button" data-act="key" data-ch="' + ch + '">' + ch + "</button>").join("") + "</div>" : "";
    const fb = T.fb ? '<p class="fb ' + (T.fb.ok ? "ok" : "no") + '">' + esc(T.fb.text) + "</p>" : "";
    const answer = (it.self && T.shown) || (!it.self && T.shown) ? '<div class="model"><div class="kind">' + (fa ? "In Persian" : "The answer") + "</div>" + lineHTML(fa ? it.a : [].concat(it.a)[0], "line") + (it.tr ? '<p class="tr">' + esc(it.tr) + "</p>" : "") + "</div>" : "";
    return '<section class="card' + enter + '">' + (label(it) || "") + '<div class="sub">' + esc(it.intro || (fa ? "Write it in Persian or in Latin letters" : "Write your answer")) + "</div>" +
      (it.cue ? '<p class="cue small">' + esc(it.cue) + "</p>" : "") + (it.q ? promptHTML(it.q) : "") +
      '<div class="typed"><input id="typed" type="text" lang="' + esc(it.lang || data.book) + '"' + (fa ? ' dir="auto"' : "") + ' autocapitalize="off" autocomplete="off" autocorrect="off" spellcheck="false" placeholder="' +
      (fa ? "Type it here" : "Your answer") + '"' + (done ? " disabled" : "") + ' value="' + esc(T.v || "") + '"></div>' + keys + fb + answer + "</section>";
  }
  if (it.k === "write") {
    return '<section class="card' + enter + '"><div class="kind">Writing, when you have time</div><p class="cue small">' + esc(it.q) + "</p>" +
      '<p class="tr">The writing happens in the book.  Speak saves your place, and when you’re done, Back to speaking brings you back here.</p></section>';
  }
  if (it.k === "end") {
    return '<section class="card' + enter + '"><div class="kind">The end of the unit</div><h2 class="big">That is the whole unit</h2><p class="tr">Tap Finish, and the book marks this unit done.</p></section>';
  }
  if (it.k === "echo") {
    h += '<div class="kind">Say this line</div>' + lineHTML(answers(it)[0], "line") + (it.tr ? '<p class="tr">' + esc(it.tr) + "</p>" : "") +
      (it.cue ? '<p class="tr">' + esc(it.cue) + "</p>" : "");
  } else {
    h += label(it) + (it.set ? '<div class="sub">' : '<div class="kind">') + esc(it.label || (it.q ? "Say the whole sentence" : "Say it in " + lang)) + "</div>";
    if (it.cue) h += '<p class="cue">' + esc(it.cue) + "</p>";
    if (it.q) h += promptHTML(it.q);
    if (shown && !R) h += lineHTML(answers(it)[0], "line") + (it.tr ? '<p class="tr">' + esc(it.tr) + "</p>" : "");
  }
  if (canHear() && (it.k === "echo" || shown || R)) h += '<button type="button" class="listen" data-act="listen">' + I.ear + "Listen</button>";
  return '<section class="card' + (drawnAt !== S.i ? " enter" : "") + '">' + h + "</section>";
}
function micHTML() {
  if (R && mic === "idle") return ""; // with a verdict on the card, Try again and Again sit at the bottom
  const label = mic === "listening" ? "Stop" : mic === "checking" ? "Checking" : "Speak";
  const icon = mic === "listening" ? I.stop : mic === "checking" ? I.wait : I.mic;
  const text = hint || (mic === "listening" ? "Listening.  It stops when you do." : mic === "checking" ? (ready || useDevice() ? "Checking what you said…" : "Checking as soon as the listener is ready…") :
    "Tap and say it out loud.");
  return '<div class="mic-area"><button type="button" class="mic" data-act="mic" data-state="' + mic + '" aria-label="' + label + '"' + (mic === "checking" ? " disabled" : "") +
    '><span class="ring" id="ring"></span>' + icon + '</button><div class="hint" role="status">' + esc(text) + "</div>" +
    (!R && !shown && item().k !== "echo" && mic === "idle" ? '<button type="button" class="btn quiet" data-act="show" style="min-height:40px;margin-top:6px;border:0;background:none">Show the answer</button>' : "") +
    "</div>";
}
function resultHTML(it) {
  if (!R) return "";
  const words = R.words.map((w) => '<span class="w ' + (w.ok ? "ok" : "no") + '">' + esc(w.shown) + "</span>").join(" ");
  const missed = R.words.filter((w) => !w.ok).length;
  const N = ["no", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"], num = (k) => N[k] || String(k);
  const head = R.good ? (!missed ? "Good.  Every word was right." : missed === 1 ? "Good.  One word was hard to hear." : "Good.  " + num(missed) + " words were hard to hear.") :
    missed === 1 ? "Not quite.  One word is off." : "Not quite.  " + num(missed) + " words are off.";
  return '<div class="result ' + (R.good ? "good" : "miss") + (drawnR !== R ? " enter" : "") + '" role="status"><div class="verdict">' + (R.good ? I.ok : I.no) + esc(head) + "</div>" +
    '<p class="said" lang="' + data.book + '"' + (data.book === "fa" ? ' dir="rtl"' : "") + ">" + words + "</p>" + (it.tr ? '<p class="tr">' + esc(it.tr) + "</p>" : "") +
    '<p class="heard">It heard: <q lang="' + data.book + '">' + esc(R.heard) + "</q></p></div>";
}
function footHTML() {
  const it = item(), last = S.i >= data.items.length - 1, nx = '<button type="button" class="btn go" data-act="next">' + (last ? "Finish" : "Next") + "</button>";
  if (it.k === "html" || it.k === "end") return '<div class="foot">' + nx + "</div>";
  if (it.k === "pick") return '<div class="foot">' + (S.res[S.i] && S.res[S.i].good ? nx : '<button type="button" class="btn quiet" data-act="skip">Skip</button>') + "</div>";
  if (it.k === "self") return '<div class="foot">' + (shown ? '<button type="button" class="btn" data-act="self-no">Not quite</button><button type="button" class="btn go" data-act="self-yes">I had it</button>'
    : '<button type="button" class="btn quiet" data-act="skip">Skip</button><button type="button" class="btn go" data-act="show">Show the answer</button>') + "</div>";
  if (it.k === "type") {
    const T = S.typed || {}, done = S.res[S.i] && S.res[S.i].good;
    if (it.self) return '<div class="foot">' + (T.shown ? '<button type="button" class="btn" data-act="self-no">Again</button><button type="button" class="btn go" data-act="self-yes">Got it</button>'
      : '<button type="button" class="btn quiet" data-act="skip">Skip</button><button type="button" class="btn go" data-act="type-show">Show the Persian</button>') + "</div>";
    if (done || T.shown) return '<div class="foot">' + nx + "</div>";
    return '<div class="foot">' + ((T.miss || 0) >= 2 ? '<button type="button" class="btn" data-act="type-show">Show the answer</button>' : '<button type="button" class="btn quiet" data-act="skip">Skip</button>') +
      '<button type="button" class="btn go" data-act="check">Check</button></div>';
  }
  if (it.k === "write") return '<div class="foot"><button type="button" class="btn" data-act="next">Skip for today</button><button type="button" class="btn go" data-act="write">Write it in the book</button></div>';
  if (!R) return '<div class="foot"><button type="button" class="btn quiet" data-act="skip">Skip</button></div>';
  return R.good ? '<div class="foot"><button type="button" class="btn" data-act="again">Again</button><button type="button" class="btn go" data-act="next">' + (last ? "Finish" : "Next") + "</button></div>"
    : '<div class="foot"><button type="button" class="btn" data-act="mic">Try again</button><button type="button" class="btn go" data-act="count">I said it right</button></div>' +
      '<div class="foot" style="margin-top:0"><button type="button" class="btn quiet" data-act="next" style="border:0;background:none;min-height:40px">' + (last ? "Finish" : "Skip it") + "</button></div>";
}
// What goes back to the book: for each sentence, 1 right the first time, 2 right later, 0 not right yet.  A round from the
// Speak button (v: 2) sends each sentence’s id with its digit and the seconds spent here; a sitting’s Speak card (v: 1, until
// Dec 9, 2026) sent the unit, the sitting, and one digit per sentence.
function backHref() {
  if (!full || !/^https:\/\/claude\.ai\/artifact\/[A-Za-z0-9]+$/.test(String(full.back || ""))) return "";
  const o = S.orig || {}, t = new Date(), d = t.getFullYear() + String(t.getMonth() + 1).padStart(2, "0") + String(t.getDate()).padStart(2, "0");
  let tail = "";
  if (RUN) {
    const b = returnBatch();
    return b ? b.url : full.back;
  } else if (full.v === 4) {
    // A whole sitting: the unit, the sitting, the card it began on, one mark per question (1 right the first time, 2 right later,
    // 0 missed, - not reached), the day, the seconds spent, and the card it stopped before.
    if (!/^[a-z]{2}-[a-z0-9-]{1,12}$/.test(String(full.u || ""))) return "";
    let marks = "";
    full.items.forEach((it, k) => { if (askCard(it)) marks += o[k] === "1" || o[k] === "2" || o[k] === "0" ? o[k] : "-"; });
    const to = S.to != null ? +S.to : +full.to;
    tail = "sp~4~" + full.u + "~" + (+full.s || 0) + "~" + (+full.from || 0) + "~" + marks.slice(0, 80) + "~" + d + "~" + Math.min(3600, Math.round(+S.sec || 0)) + "~" + (Number.isFinite(to) ? to : 0);
  } else if (full.v === 3) {
    // A set of exercises from a sitting: the unit, the card’s place, one digit per exercise, the day, the seconds spent here.
    if (!/^[a-z]{2}-[a-z0-9-]{1,12}$/.test(String(full.u || ""))) return "";
    let digits = "";
    for (let k = 0; k < Math.min(40, full.items.length); k++) digits += o[k] === "1" || o[k] === "2" ? o[k] : "0";
    tail = "sp~3~" + full.u + "~" + Math.max(0, Math.min(9999, +full.c || 0)) + "~" + digits + "~" + d + "~" + Math.min(3600, Math.round(+S.sec || 0));
  } else if (full.v === 2) {
    const parts = [];
    full.items.slice(0, 40).forEach((it, k) => { if (/^[0-9a-z]{1,8}$/.test(String(it.id || ""))) parts.push(it.id + "." + (o[k] === "1" || o[k] === "2" ? o[k] : "0")); });
    if (!parts.length) return "";
    tail = "sp~2~" + data.book + "~" + d + "~" + Math.min(3600, Math.round(+S.sec || 0)) + "~" + parts.join("_");
  } else {
    if (!/^[a-z]{2}-[a-z0-9-]{1,12}$/.test(String(full.u || ""))) return "";
    let digits = "";
    for (let k = 0; k < Math.min(24, full.items.length); k++) digits += o[k] === "1" || o[k] === "2" ? o[k] : "0";
    tail = "sp~" + full.u + "~" + (+full.s || 0) + "~" + digits + "~" + d;
  }
  // On an iPhone, a claude.ai/artifact address normally opens the Claude app.  When the book was opened in a browser, the
  // results go back to that browser instead: claude.ai’s list of app links leaves out addresses with a ?step= query, so
  // Safari keeps the page.  When the book was opened in the Claude app (a: 1), the plain address takes them back to the app.
  return full.back + (full.a ? "" : "?step=speak") + "#" + tail;
}
function endHTML() {
  if (full && full.v === 4) {
    const o = S.orig || {}, asks = full.items.map((it, k) => [it, k]).filter((x) => askCard(x[0]));
    const right = asks.filter((x) => o[x[1]] === "1" || o[x[1]] === "2").length, first = asks.filter((x) => o[x[1]] === "1").length;
    const missedSay = full.items.filter((it, k) => spokenCard(it) && !(o[k] === "1" || o[k] === "2")).length;
    const list = asks.filter((x) => spokenCard(x[0])).map((x) => { const g = o[x[1]] === "1" || o[x[1]] === "2"; return '<li class="' + (g ? "good" : "miss") + '"><b>' + (g ? "✓" : o[x[1]] === "0" ? "✗" : "–") + '</b><span lang="' + data.book + '"' + (data.book === "fa" ? ' dir="rtl"' : "") + ">" + esc(answers(x[0])[0]) + "</span></li>"; }).join("");
    const fin = full.last && full.items.some((it) => it.k === "end");
    const back = backHref(), where = data.book === "fa" ? "course" : "book", nx = moreTo();
    const missBtn = missedSay ? '<button type="button" class="btn" data-act="misses">' + (missedSay === 1 ? "Try the one you missed" : "Try the " + missedSay + " you missed") + "</button>" : "";
    return '<section class="card end"><div class="kind">' + esc(fin ? "The unit is done" : (full.title || "").replace(/^.*· /, "") + " is done") + "</div><h1>" + right + " of " + asks.length + " right</h1><p>" +
      (right ? first + " on the first try." : "") + "</p><ol>" + list + "</ol></section>" +
      (nx ? '<p class="note">Next: ' + esc(nx.title) + ".  Your results are saved, and they go to the " + where + " when you stop." +
        (missedSay ? '  <button type="button" class="linkish" data-act="misses">' + (missedSay === 1 ? "Try the one you missed" : "Try the " + missedSay + " you missed") + "</button>" : "") + "</p>" +
        '<div class="foot">' + (back ? '<button type="button" class="btn" data-act="send">Stop here</button>' : "") + '<button type="button" class="btn go" data-act="more">Keep going</button></div>'
      : '<p class="note">' + (back ? (RUN && returnBatch()?.id ? "Saved here. You can retry the return below." : "Taking your results back to the " + where + "…") : "Switch back to your " + where + " to keep going.") + "</p>" + (back ? '<div class="autosave" aria-hidden="true"><i></i></div>' : "") +
        '<div class="foot">' + missBtn + (back ? '<button type="button" class="btn go" data-act="send">Back to the ' + where + " now</button>" : "") + "</div>");
  }
  const n = data.items.length, good = S.res.filter((r) => r && r.good).length, first = S.res.filter((r) => r && r.good && r.tries === 1).length;
  const list = data.items.map((it, k) => {
    const r = S.res[k];
    return '<li class="' + (r && r.good ? "good" : "miss") + '"><b>' + (r && r.good ? "✓" : "✗") + '</b><span lang="' + data.book + '">' + esc(answers(it)[0]) + "</span></li>";
  }).join("");
  const missed = n - good;
  const back = backHref(), where = data.book === "fa" ? "course" : "book";
  return '<section class="card end"><div class="kind">Done</div><h1>' + good + " of " + n + " right</h1><p>" +
    (!good ? "" : first === good ? "All on the first try." : first + " on the first try.") + "</p><ol>" + list + "</ol></section>" +
    '<p class="note">' + (back ? "Taking these results back to the " + where + "…" : "Your book is where you left it.  Switch back to it to keep going.") + "</p>" +
    (back ? '<div class="autosave" aria-hidden="true"><i></i></div>' : "") +
    '<div class="foot">' + (missed ? '<button type="button" class="btn" data-act="misses">' + (missed === 1 ? "Try the one you missed" : "Try the " + missed + " you missed") + "</button>" : "") +
    (back ? '<button type="button" class="btn go" data-act="send">Back to the ' + where + " now</button>"
      : '<button type="button" class="btn go" data-act="close">Back to the book</button>') + "</div>";
}
// At the end of a sitting opened from a book, Speak goes back to the book on its own after a moment, carrying the results
// in the address.  location.replace keeps this tab’s history to one page, which lets the book close the tab once the
// results are stored.  Saying the missed lines again waits, and the results go back after that round.
let sendTimer = 0;
// The next sitting in a run, if there is one.
const moreTo = () => (RUN && RS.k < RUN.sits.length - 1 ? RUN.sits[RS.k + 1] : null);
function sendSoon() {
  if (RUN && returnBatch()?.id) return;
  if (sendTimer || moreTo() || !backHref()) return;
  sendTimer = setTimeout(send, 2500);
}
function send() {
  clearTimeout(sendTimer); sendTimer = 0;
  const back = RUN ? saveReturn() : backHref();
  if (!back) {
    window.alert("I couldn’t save this return. Leave this tab open, check storage and try again.");
    return;
  }
  if (RUN) { store.set(key,S); store.set(RK,RS); }
  else { S.sent = true; store.set(key,S); }
  const notice = document.querySelector(".note"), bar = document.querySelector(".autosave");
  if (bar) bar.remove();
  if (notice && RUN) notice.textContent = "Saved on this device. If the book didn’t open, tap Back to the book again.";
  try { location.replace(back); }
  catch (error) { if (RUN) draw(); else { S.sent=false; store.set(key,S); } }
}
function draw() {
  if (!data) return;
  document.documentElement.dataset.book = data.book;
  document.documentElement.lang = "en";
  if (S.i >= data.items.length) view = "end";
  const it = view === "end" ? null : item(), talk = it && spokenCard(it);
  app.innerHTML = top() + (view === "end" ? endHTML() : cardHTML(it) + (talk ? micHTML() + resultHTML(it) : "") + footHTML()) + retries();
  if (it && it.k === "html") { const rb = document.getElementById("rb"); if (rb) cleanInto(rb, it.h); }
  if (it && it.k === "type" && drawnAt !== S.i && matchMedia("(pointer: fine)").matches) { const f = document.getElementById("typed"); if (f && !f.disabled) setTimeout(() => { try { f.focus(); } catch (e) {} }, 50); }
  if (view === "end") sendSoon();
  drawnAt = S.i; drawnR = R;
  paintGetting();
}

// ---- what the buttons do ----
async function toggleMic() {
  if (mic === "checking") return;
  if (mic === "listening") { rec && rec.stop(); return; }
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { hint = "This browser has no microphone access here.  Open the page in Safari or Chrome."; draw(); return; }
  try { window.speechSynthesis && window.speechSynthesis.cancel(); } catch (e) {}
  if (useDevice()) return deviceMic();
  audioCtx(); // inside the tap, so the browser lets sound start
  R = null; hint = ""; mic = "listening"; draw();
  const ring = () => document.getElementById("ring");
  let audio;
  try {
    rec = record((lvl) => { const r = ring(); if (r) r.style.transform = "scale(" + (1 + lvl * 0.32).toFixed(3) + ")"; });
    audio = await rec.done;
  } catch (e) {
    mic = "idle"; rec = null;
    hint = /NotAllowed|denied|Permission/i.test(String(e && (e.name || e.message))) ?
      "The microphone is blocked.  Allow it for this page in the browser’s settings, then tap again." : "The microphone didn’t start here.  Tap to try again, or open the page in Safari.";
    draw(); return;
  }
  rec = null; lastAct = Date.now();
  if (!audio || audio.length < 16000 * 0.25) { mic = "idle"; hint = "It didn’t hear anything.  Tap and speak a little louder."; draw(); return; }
  mic = "checking"; draw();
  let m;
  try { m = await hear(audio); console.debug("speak: heard in " + m.ms + " ms on " + m.device + (self.crossOriginIsolated ? ", threads" : "")); }
  catch (e) { mic = "idle"; hint = "Checking didn’t work.  Tap to try again."; draw(); return; }
  settleHeard([m.text]);
}
// The device's recognizer: listen, then check every guess it offers and keep the best.
async function deviceMic() {
  R = null; hint = ""; mic = "listening"; draw();
  rec = deviceHear((t) => { const h = document.querySelector(".mic-area .hint"); if (h) h.textContent = "“" + t + "”"; });
  const out = await rec.done;
  rec = null; lastAct = Date.now();
  if (out.error) {
    mic = "idle";
    if (out.error === "not-allowed") hint = "The microphone is blocked.  Allow it for this page in the browser’s settings, then tap again.";
    else if (out.error === "no-speech" || out.error === "aborted") hint = "It didn’t hear anything.  Tap and speak a little louder.";
    else {
      // service-not-allowed (Siri and Dictation off), language-not-supported, network, audio-capture: use Whisper from now on.
      try { localStorage.setItem(APPLE_OFF + data.book, "1"); } catch (e) {}
      startWorker();
      hint = "This device’s recognizer isn’t available here, so Speak will use its own listener.  Tap and say it again.";
    }
    draw(); return;
  }
  settleHeard(out.texts);
}
// A verdict from what was heard: the guess that matches the line best wins.
function settleHeard(texts) {
  const it = item();
  let best = null, heardText = "";
  for (const t of texts) {
    const g = grade(answers(it), t, data.book);
    const score = (x) => (x.good ? 0 : 1000) + x.missed;
    if (!best || score(g) < score(best)) { best = g; heardText = t; }
  }
  R = best;
  if (!R || R.nothing) { R = null; mic = "idle"; hint = "It didn’t catch any words.  Tap and try again."; draw(); return; }
  const prev = S.res[S.i] || { good: false, tries: 0 };
  S.res[S.i] = { good: prev.good || R.good, tries: prev.tries + 1, heard: heardText };
  const k = Array.isArray(S.keep) ? S.keep[S.i] : S.i;
  S.orig = S.orig || {};
  if (R.good && S.orig[k] !== "1") S.orig[k] = prev.tries === 0 && !Array.isArray(S.keep) ? "1" : "2";
  else if (!R.good && S.orig[k] !== "1" && S.orig[k] !== "2") S.orig[k] = "0";
  save();
  mic = "idle"; draw();
}
// A written answer: right moves on, the other form of you counts, accents get a second look, two misses offer the answer.
function checkTyped() {
  const it = item(), f = document.getElementById("typed"), k = origOf(S.i);
  if (!f) return;
  const g = gradeTyped(f.value, it), T = S.typed || {};
  if (g === "empty") { f.focus(); return; }
  S.orig = S.orig || {};
  if (g === "ok" || g === "other") {
    S.res[S.i] = { good: true, tries: (T.miss || 0) + 1 };
    if (S.orig[k] !== "1" && S.orig[k] !== "2") S.orig[k] = T.miss ? "2" : "1";
    const other = data.book === "es" ? "That is the other form of you, and it counts." : "";
    S.typed = { v: f.value, fb: { ok: true, text: g === "other" && other ? "Right.  " + other : "Right." } };
  } else {
    S.typed = { v: f.value, miss: (T.miss || 0) + 1, fb: { ok: false, text: g === "accent" ? "Almost.  Check the accents." : "Not yet.  Look again and try once more." } };
    if (S.orig[k] !== "1" && S.orig[k] !== "2") S.orig[k] = "0";
  }
  save(); draw();
  const f2 = document.getElementById("typed");
  if (f2 && !f2.disabled) { try { f2.focus(); f2.select(); } catch (e) {} }
}
function next() {
  S.i++; R = null; hint = ""; shown = false; mic = "idle"; S.pick = {}; S.typed = null; save();
  if (S.i >= data.items.length) view = "end";
  draw(); window.scrollTo(0, 0);
}
app.addEventListener("click", (e) => {
  const lb = e.target.closest("[data-say], [data-say-all]");
  if (lb && !lb.closest("[data-act]")) { if (lb.dataset.sayAll) sayAll(lb.dataset.sayAll); else say(lb.dataset.say); return; }
  const b = e.target.closest("[data-act]");
  if (!b) return;
  const act = b.dataset.act, it = data && item();
  if (act === "mic") toggleMic();
  else if (act === "listen") say(answers(it)[0]);
  else if (act === "show") { shown = true; const p = S.res[S.i] || { good: false, tries: 0 }; S.res[S.i] = p; save(); draw(); }
  else if (act === "again") { R = null; hint = ""; draw(); toggleMic(); }
  else if (act === "next") next();
  // The recognizer misheard: Bardia's word decides (Dec 10, 2026).  It counts the way a right answer on that try would.
  else if (act === "count") {
    const k = Array.isArray(S.keep) ? S.keep[S.i] : S.i, prev = S.res[S.i] || { good: false, tries: 1 };
    S.orig = S.orig || {};
    S.orig[k] = prev.tries <= 1 && !Array.isArray(S.keep) ? "1" : "2";
    S.res[S.i] = { good: true, tries: prev.tries || 1, heard: prev.heard, own: true };
    next();
  }
  else if (act === "skip") { if (!S.res[S.i]) S.res[S.i] = { good: false, tries: 0 }; next(); }
  else if (act === "send") send();
  else if (act === "more" && moreTo()) {
    clearTimeout(sendTimer); sendTimer = 0;
    pend(); RS.k++; store.set(RK, RS); loadSit();
    view = "card"; R = null; hint = ""; shown = false; mic = "idle"; drawnAt = -1; drawnR = null;
    if (!worker && full.items.some(spokenCard)) startWorker();
    draw(); window.scrollTo(0, 0);
  }
  else if (act === "pick") {
    const o = +b.dataset.o, it2 = item(), k = origOf(S.i);
    S.orig = S.orig || {}; S.pick = S.pick || {};
    const tries = Object.keys(S.pick).length + 1;
    if (o === it2.a) { S.res[S.i] = { good: true, tries }; if (S.orig[k] !== "1" && S.orig[k] !== "2") S.orig[k] = tries === 1 ? "1" : "2"; }
    else { S.pick[o] = 1; S.orig[k] = S.orig[k] === "1" || S.orig[k] === "2" ? S.orig[k] : "0"; }
    save(); draw();
  } else if (act === "self-yes" || act === "self-no") {
    const k = origOf(S.i); S.orig = S.orig || {};
    S.orig[k] = act === "self-yes" ? "1" : "0"; S.res[S.i] = { good: act === "self-yes", tries: 1 };
    next();
  } else if (act === "write") { S.to = item().id; send(); }
  else if (act === "key") { const f = document.getElementById("typed"); if (f) { const a = f.selectionStart ?? f.value.length, z = f.selectionEnd ?? a; f.value = f.value.slice(0, a) + b.dataset.ch + f.value.slice(z); f.focus(); f.setSelectionRange(a + 1, a + 1); } }
  else if (act === "check") checkTyped();
  else if (act === "type-show") {
    const f = document.getElementById("typed"), k = origOf(S.i);
    S.typed = { ...(S.typed || {}), v: f ? f.value : "", shown: true };
    if (!item().self) { S.orig = S.orig || {}; if (S.orig[k] !== "1" && S.orig[k] !== "2") S.orig[k] = "0"; S.res[S.i] = S.res[S.i] || { good: false, tries: S.typed.miss || 0 }; }
    save(); draw();
  }
  else if (act === "misses") {
    clearTimeout(sendTimer); sendTimer = 0;
    const base = Array.isArray(S.keep) ? S.keep : data.items.map((_, k) => k);
    const keep = full.v === 4 ? full.items.map((it, k) => k).filter((k) => spokenCard(full.items[k]) && !(S.orig && (S.orig[k] === "1" || S.orig[k] === "2")))
      : base.filter((_, k) => !(S.res[k] && S.res[k].good));
    data = { ...data, items: keep.map((k) => full.items[k]) }; S.keep = keep; S.i = 0; S.res = []; view = "card"; save(); draw();
  } else if (act === "close") { window.close(); setTimeout(() => { hint = ""; const n = document.querySelector(".note"); if (n) n.textContent = "You can close this tab now."; }, 300); }
});
document.addEventListener("keydown", (e) => {
  if (!data || view !== "card" || e.metaKey || e.ctrlKey || e.altKey) return;
  const cur = item();
  if (cur && cur.k === "type" && e.key === "Enter") {
    e.preventDefault();
    if (cur.self) return;
    if ((S.res[S.i] && S.res[S.i].good) || (S.typed && S.typed.shown)) next(); else checkTyped();
    return;
  }
  if (cur && !spokenCard(cur)) {
    if (e.key === "Enter" && e.target === document.body && (cur.k === "html" || cur.k === "end" || (cur.k === "pick" && S.res[S.i] && S.res[S.i].good))) { e.preventDefault(); next(); }
    return;
  }
  if (e.key === " " || (e.key === "Enter" && !R)) { e.preventDefault(); toggleMic(); }
  else if ((e.key === "Enter" || e.key === "ArrowRight") && R && mic === "idle") { e.preventDefault(); next(); }
});
window.addEventListener("hashchange", () => location.reload());
// ---- the day's clock (Dec 10, 2026) ----
// The book sends today's time with the link (ck, for the day ckd, and the day's minutes in min).  Speak adds the seconds spent
// on this link, which the book adds to its own clock when the results come back, so nothing is counted twice.  The clock turns
// green once the day's minutes are in.  Resetting it stays in the book.
const SRC = () => RUN || full || {};
const CKK = () => "speak-ck-" + (RUN ? RK : key);
let CKS = null;
function ckSecs() { if (!CKS) CKS = store.get(CKK(), { s: 0 }); return +CKS.s || 0; }
function dayStr() { const t = new Date(); return t.getFullYear() + "-" + String(t.getMonth() + 1).padStart(2, "0") + "-" + String(t.getDate()).padStart(2, "0"); }
function clockNow() { const src = SRC(); return (src.ckd === dayStr() ? Math.max(0, +src.ck || 0) : 0) + ckSecs(); }
function clockText(x) { const m = Math.floor(x / 60), r = x % 60; return m + ":" + (r < 10 ? "0" : "") + r; }
function clockHTML() {
  const x = clockNow(), min = +SRC().min || 0, met = min > 0 && x >= min * 60;
  return '<div class="clock' + (met ? " met" : "") + '" role="timer" aria-live="off" title="' + (min ? (met ? "Today’s " + min + " minutes are in" : "Time today, of " + min + " minutes") : "Time today") + '">' +
    (met ? "✓ " : "") + clockText(x) + "</div>";
}
function paintClock() {
  const el = document.querySelector(".top .clock");
  if (!el) return;
  const fresh = document.createElement("div"); fresh.innerHTML = clockHTML();
  el.replaceWith(fresh.firstChild);
}
let lastAct = Date.now();
["pointerdown", "keydown", "touchstart"].forEach((n) => window.addEventListener(n, () => { lastAct = Date.now(); }, { capture: true, passive: true }));
setInterval(() => {
  if (!data || !S || view !== "card" || document.visibilityState !== "visible" || (Date.now() - lastAct > 90000 && mic === "idle")) return;
  S.sec = (+S.sec || 0) + 1;
  ckSecs(); CKS.s = (+CKS.s || 0) + 1;
  if (S.sec % 10 === 0) { save(); store.set(CKK(), CKS); }
  paintClock();
}, 1000);

if (data) { if (data.items.some(spokenCard) || (full && full.items.some(spokenCard)) || (RUN && RUN.sits.some((x) => x.cards.some(spokenCard)))) startWorker(); draw(); }
