// Speak: the listener.  It runs Whisper, OpenAI’s open-source speech recognizer, in the browser through Transformers.js
// (Apache 2.0), so the recording never leaves the device.  Spanish uses Whisper base, which checks about three times faster
// (Dec 9, 2026).  French uses Whisper small, which it needs to hear French well.  Persian uses a Whisper base fine-tuned for
// Persian (armantee/whisper-base-persian-onnx, Apache 2.0).  Each model downloads once and stays cached.
import { pipeline, env } from "https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.8.1";

env.allowLocalModels = false;
env.useBrowserCache = true;

const MODELS = {
  es: "onnx-community/whisper-base",
  fr: "onnx-community/whisper-small",
  fa: "armantee/whisper-base-persian-onnx"
};
const LANG = { es: "spanish", fr: "french", fa: "persian" };
const loading = {};
let device = null;

async function pickDevice() {
  if (device) return device;
  device = "wasm";
  try {
    if (self.navigator && navigator.gpu) {
      const a = await navigator.gpu.requestAdapter();
      if (a) device = "webgpu";
    }
  } catch (e) {}
  return device;
}

function load(lang) {
  const id = MODELS[lang];
  if (!loading[id]) {
    const files = {};
    loading[id] = (async () => {
      const dev = await pickDevice();
      const opts = {
        device: dev,
        dtype: { encoder_model: dev === "webgpu" ? "fp32" : "q8", decoder_model_merged: "q8" },
        progress_callback: (p) => {
          if (p.status !== "progress" || !p.total) return;
          files[p.file] = [p.loaded, p.total];
          let got = 0, all = 0;
          for (const k in files) { got += files[k][0]; all += files[k][1]; }
          postMessage({ type: "progress", lang, loaded: got, total: all });
        }
      };
      try {
        return await pipeline("automatic-speech-recognition", id, opts);
      } catch (e) {
        if (dev !== "webgpu") throw e;
        device = "wasm"; // a GPU that cannot run the model: fall back to the processor
        return await pipeline("automatic-speech-recognition", id, { ...opts, device: "wasm", dtype: { encoder_model: "q8", decoder_model_merged: "q8" } });
      }
    })();
    loading[id].catch(() => { delete loading[id]; });
  }
  return loading[id];
}

onmessage = async (e) => {
  const m = e.data || {};
  try {
    if (m.type === "load") {
      await load(m.lang);
      postMessage({ type: "ready", lang: m.lang, device });
    } else if (m.type === "hear") {
      const asr = await load(m.lang);
      const t = performance.now();
      const out = await asr(m.audio, { language: LANG[m.lang], task: "transcribe", no_repeat_ngram_size: 6, max_new_tokens: 120 });
      postMessage({ type: "heard", id: m.id, text: String(out && out.text || "").trim(), ms: Math.round(performance.now() - t), device });
    }
  } catch (err) {
    postMessage({ type: "error", id: m.id, lang: m.lang, message: String(err && err.message || err) });
  }
};
