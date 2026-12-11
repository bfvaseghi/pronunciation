// Speak: the listener.  It runs Whisper, OpenAI’s open-source speech recognizer, in the browser through Transformers.js
// (Apache 2.0), so the recording never leaves the device.  Spanish uses Whisper base, which checks about three times faster
// (Dec 9, 2026).  French uses Whisper small, which it needs to hear French well.  Persian uses a Whisper base fine-tuned for
// Persian (armantee/whisper-base-persian-onnx, Apache 2.0).  Each model downloads once and stays cached.
import { pipeline, env } from "https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.8.1";
import { grade } from "./grade.js?v=8";
// Spanish and French now listen with the device’s own recognizer when it has one (speak.js); this worker is their fallback.

env.allowLocalModels = false;
env.useBrowserCache = true;

const MODELS = {
  es: "onnx-community/whisper-base",
  fr: "onnx-community/whisper-small",
  fa: "armantee/whisper-base-persian-onnx"
};
const LANG = { es: "spanish", fr: "french", fa: "persian" };
const CPU = { device: "wasm", dtype: { encoder_model: "q8", decoder_model_merged: "q8" } };
// French on a computer with a capable graphics chip: the encoder (fp16) runs on the GPU and the decoder (int8) stays on the
// processor.  On Bardia’s MacBook Air (Dec 9, 2026) that cut a French check from about 6.4 seconds to 2–3.  Two other GPU
// set-ups heard nonsense there (an int8 decoder on the GPU, and an int8 encoder on the GPU), so this one has to pass a
// self-test first, and anything odd sends the listener back to the processor for good on that device.
const GPU = {
  device: { encoder_model: "webgpu", decoder_model_merged: "wasm" },
  dtype: { encoder_model: "fp16", decoder_model_merged: "q8" }
};
const SELFTEST = { fr: { file: "selftest-fr.wav", text: "Le train part à huit heures demain matin." },
  fa: { file: "check-fa.wav", text: "فردا صبح با دوستم میریم کوه." } };
// Persian on a device whose graphics chip can run it (Dec 10, 2026): Whisper large-v3-turbo fine-tuned for Persian
// (givia/whisper-large-v3-turbo-persian, CC BY 4.0, in mehrshadjavid’s ONNX export), about 560 MB at 4-bit.  It hears Persian far
// better than the base model.  It has to pass the same self-test, and a device that can’t run it keeps the base model.
const BIG = { fa: { model: "mehrshadjavid/whisper-large-v3-turbo-persian-ONNX",
  set: { device: "webgpu", dtype: { encoder_model: "q4f16", decoder_model_merged: "q4f16" } } } };

const loading = {};

function load(lang, how, test) {
  const big = how === "gpu" && BIG[lang];
  const set = test || (big ? big.set : how === "gpu" ? GPU : CPU), model = big ? big.model : MODELS[lang];
  const key = model + "|" + JSON.stringify(set);
  if (!loading[key]) {
    const files = {};
    loading[key] = pipeline("automatic-speech-recognition", model, {
      device: set.device, dtype: set.dtype,
      progress_callback: (p) => {
        if (p.status !== "progress" || !p.total) return;
        files[p.file] = [p.loaded, p.total];
        let got = 0, all = 0;
        for (const k in files) { got += files[k][0]; all += files[k][1]; }
        postMessage({ type: "progress", lang, loaded: got, total: all });
        // Downloaded: setting up the big model is the step a phone short of memory may not survive (speak.js keeps a mark).
        if (big && !files.init && got >= all && Object.keys(files).length >= 2) { files.init = [0, 0]; postMessage({ type: "big-init", lang }); }
      }
    });
    loading[key].catch(() => { delete loading[key]; });
  }
  return loading[key];
}

async function gpuUsable() {
  try {
    const a = navigator.gpu && await navigator.gpu.requestAdapter();
    return !!(a && a.features && a.features.has("shader-f16"));
  } catch (e) { return false; }
}

// A 16-bit mono WAV at 16 kHz, read straight into the samples Whisper wants.
async function wavSamples(url) {
  const b = new DataView(await (await fetch(url)).arrayBuffer());
  for (let p = 12; p + 8 <= b.byteLength; p += 8 + b.getUint32(p + 4, true)) {
    if (String.fromCharCode(b.getUint8(p), b.getUint8(p + 1), b.getUint8(p + 2), b.getUint8(p + 3)) !== "data") continue;
    const n = Math.floor(b.getUint32(p + 4, true) / 2), out = new Float32Array(n);
    for (let i = 0; i < n; i++) out[i] = b.getInt16(p + 8 + 2 * i, true) / 32768;
    return out;
  }
  throw new Error("no samples");
}

const run = (asr, lang, audio) => asr(audio, { language: LANG[lang], task: "transcribe", no_repeat_ngram_size: 6, max_new_tokens: 120 });

// Loads the GPU set-up and checks that it hears a known sentence.  The check also warms the model up, so the first real
// check is fast.  Returns the recognizer, or "bad" when the GPU heard wrong or failed, or null when it could not be tried
// (no capable GPU, or the download broke off).
async function tryGPU(lang) {
  const st = SELFTEST[lang];
  if (!st || !(await gpuUsable())) return null;
  try {
    const asr = await load(lang, "gpu");
    const out = await run(asr, lang, await wavSamples(st.file + "?v=5"));
    if (grade([st.text], String(out && out.text || ""), lang).good) return asr;
    try { await asr.dispose(); } catch (e) {}
    return "bad";
  } catch (e) {
    return /fetch|network|load|404|ERR_/i.test(String(e && e.message || e)) ? null : "bad";
  }
}

// One set-up per language, chosen once: a check that arrives while the listener is loading waits for the same set-up.
const chosen = {};
function ready(lang, opts) {
  if (!chosen[lang]) {
    chosen[lang] = (async () => {
      if (opts.test) return { lang, how: "test", asr: await load(lang, "cpu", opts.test) };
      if (opts.gpu !== false && SELFTEST[lang]) {
        const asr = await tryGPU(lang);
        if (asr === "bad") postMessage({ type: "gpu-bad", lang });
        else if (asr) return { lang, how: "gpu", asr };
      }
      return { lang, how: "cpu", asr: await load(lang, "cpu") };
    })();
    chosen[lang].catch(() => { delete chosen[lang]; });
  }
  return chosen[lang];
}

onmessage = async (e) => {
  const m = e.data || {};
  try {
    if (m.type === "load") {
      const c = await ready(m.lang, m);
      postMessage({ type: "ready", lang: m.lang, device: c.how });
    } else if (m.type === "hear") {
      let c = await ready(m.lang, m), out, t = performance.now();
      try { out = await run(c.asr, m.lang, m.audio); }
      catch (err) {
        if (c.how !== "gpu") throw err;
        // The GPU failed in the middle of a check: switch to the processor and check again.
        postMessage({ type: "gpu-bad", lang: m.lang });
        c = { lang: m.lang, how: "cpu", asr: await load(m.lang, "cpu") };
        chosen[m.lang] = Promise.resolve(c);
        t = performance.now();
        out = await run(c.asr, m.lang, m.audio);
      }
      postMessage({ type: "heard", id: m.id, text: String(out && out.text || "").trim(), ms: Math.round(performance.now() - t), device: c.how });
    }
  } catch (err) {
    postMessage({ type: "error", id: m.id, lang: m.lang, message: String(err && err.message || err) });
  }
};
