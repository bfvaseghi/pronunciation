#!/usr/bin/env python3
"""Cut a clip for each card of a lesson out of the teacher's recording.

    python3 tools/add_audio.py lesson.json recording.mp3 out.json [--model medium]

lesson.json is a lesson in the app's format ("pron-pack-1") whose cards have no audio
yet. Each card's "tts" field is what the clip should say:
  - a phrase card ("kind": "phrase") gets one clip of that whole phrase;
  - a sound-rule card ("kind": "rule") lists several words or short phrases separated by
    commas, and gets one clip that plays each of them in turn, with a short pause between.
The script transcribes the recording with word timings (faster-whisper), finds each item,
cuts it at natural pauses, levels it, and writes the clip into the card as "audio", with
"heard" set to the words the clip actually contains (a very short word is cut together
with a neighbor so it doesn't sound clipped). Cards it can't find are left without audio;
the app then uses the phone's French voice for them. A summary prints at the end.

Needs: ffmpeg, and pip install faster-whisper rapidfuzz numpy (with --break-system-packages).
"""
import argparse, base64, json, os, re, subprocess, sys, tempfile, unicodedata, wave
import numpy as np


def run(*cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def norm(s):
    s = s.lower().replace("œ", "oe").replace("æ", "ae")
    s = "".join(ch for ch in unicodedata.normalize("NFD", s) if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z]", "", s)


def tidy(s):
    return re.sub(r"\s+([’'])\s*", r"\1", re.sub(r"\s+-", "-", s)).replace("'", "’").strip(" .,")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lesson"); ap.add_argument("recording"); ap.add_argument("out")
    ap.add_argument("--model", default="medium")
    ap.add_argument("--lang", default=None)
    args = ap.parse_args()
    from faster_whisper import WhisperModel
    from rapidfuzz import fuzz

    lesson = json.load(open(args.lesson, encoding="utf-8"))
    lang = args.lang or lesson.get("lang", "fr")
    work = tempfile.mkdtemp(prefix="clips-")
    norm_wav, asr_wav = os.path.join(work, "norm.wav"), os.path.join(work, "asr.wav")
    # Teachers often record quietly: bring the whole file up to a steady loudness first.
    run("ffmpeg", "-y", "-i", args.recording, "-af", "highpass=f=70,loudnorm=I=-18:TP=-1.5:LRA=11", "-ac", "1", "-ar", "44100", norm_wav)
    run("ffmpeg", "-y", "-i", norm_wav, "-ac", "1", "-ar", "16000", asr_wav)

    w = wave.open(asr_wav); a16 = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    print("transcribing…", file=sys.stderr)
    model = WhisperModel(args.model, device="cpu", compute_type="int8")
    segs, _ = model.transcribe(a16, language=lang, vad_filter=True, vad_parameters=dict(min_silence_duration_ms=400),
                               condition_on_previous_text=False, word_timestamps=True, beam_size=5)
    words = [{"s": x.start, "e": x.end, "w": x.word.strip()} for sg in segs for x in sg.words]
    words = [x for x in words if re.search(r"\w", x["w"])]
    if not words:
        raise SystemExit("no speech found in the recording")

    w = wave.open(norm_wav); SR = w.getframerate()
    AUD = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    HOP, WIN = int(SR * 0.005), int(SR * 0.02)
    cs = np.cumsum(np.pad(AUD ** 2, (WIN // 2, WIN // 2)))
    ENERGY = (cs[WIN::HOP] - cs[:-WIN:HOP]) / WIN
    quiet = ENERGY < max(ENERGY.max() * 10 ** (-38 / 10), 1e-9)

    # Pull word edges in to the pauses around them, so a cut never carries the previous word's tail.
    for x in words:
        i0, i1 = int(x["s"] * SR / HOP), int(x["e"] * SR / HOP)
        while i0 < i1 and i0 < len(quiet) and quiet[i0]:
            i0 += 1
        while i1 > i0 and i1 < len(quiet) and quiet[i1]:
            i1 -= 1
        x["s"], x["e"] = max(x["s"], i0 * HOP / SR - 0.04), min(x["e"], i1 * HOP / SR + 0.04)
        if x["e"] - x["s"] < 0.06:
            x["e"] = x["s"] + 0.06

    S, idx = "", []
    for i, x in enumerate(words):
        n = norm(x["w"]); S += n; idx += [i] * len(n)

    def find(item):
        t = norm(item)
        if len(t) < 2:
            return None
        best = None
        for m in re.finditer(re.escape(t), S):
            a, b = m.start(), m.end(); wa, wb = idx[a], idx[b - 1]
            if (a == 0 or idx[a - 1] != wa) and (b == len(S) or idx[b] != wb):
                return (wa, wb)
            if best is None and len(t) >= 8:
                best = (wa, wb)
        if best:
            return best
        if len(t) < 8:
            return None
        al = fuzz.partial_ratio_alignment(t, S)
        if al and al.score >= 88:
            return (idx[al.dest_start], idx[min(al.dest_end, len(S)) - 1])
        return None

    def valley(t, lo, hi):
        a = max(0, int((t - lo) * SR / HOP)); b = min(len(ENERGY) - 1, int((t + hi) * SR / HOP))
        return t if b <= a else (a + int(np.argmin(ENERGY[a:b + 1]))) * HOP / SR

    def widen(wa, wb):
        for _ in range(3):
            if words[wb]["e"] - words[wa]["s"] >= 0.72:
                break
            gb = words[wa]["s"] - words[wa - 1]["e"] if wa > 0 else 9
            ga = words[wb + 1]["s"] - words[wb]["e"] if wb + 1 < len(words) else 9
            if gb <= 0.12: wa -= 1
            elif ga <= 0.12: wb += 1
            else: break
        return wa, wb

    def segment(wa, wb):
        s, e = words[wa]["s"], words[wb]["e"]
        pe = words[wa - 1]["e"] if wa > 0 else 0
        ns = words[wb + 1]["s"] if wb + 1 < len(words) else e + 1
        s2 = s - min(0.12, (s - pe) * 0.6) if s - pe > 0.12 else valley(s, 0.07, 0.06)
        e2 = e + min(0.18, (ns - e) * 0.6) if ns - e > 0.12 else valley(e, 0.06, 0.07)
        x = AUD[int(s2 * SR):int(e2 * SR)].copy()
        f = int(SR * 0.012)
        if len(x) > 2 * f:
            x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
        pk = float(np.max(np.abs(x))) if len(x) else 0
        if pk > 0:
            x *= min(0.85 / pk, 4.0)
        return x

    done = missing = 0
    for c in lesson["cards"]:
        c.pop("audio", None); c.pop("heard", None)
        tts = c.get("tts", "")
        if c.get("kind") == "rule":
            items = []
            for sent in [x.strip() for x in re.split(r"[.?!]\s*", tts) if x.strip()]:
                items += [sent] if ("," in sent and find(sent)) else [x.strip() for x in sent.split(",") if x.strip()]
        else:
            items = [tts]
        spans, miss = [], []
        for it in items:
            r = find(it)
            if r is None and c.get("kind") != "rule":
                sub = [x.strip() for x in re.split(r"[,.?!|…]\s*|\s+(?=et\s)", it) if x.strip()]
                rs = [find(x) for x in sub]
                if sub and all(rs):
                    spans += rs; continue
            (spans.append(r) if r else miss.append(it))
        ok = bool(spans) and (not miss or (c.get("kind") == "rule" and len(spans) >= max(1, len(items) / 2)))
        if not ok:
            missing += 1
            print("no clip:", c.get("id"), "|", tts, file=sys.stderr)
            continue
        spans = [widen(*sp) for sp in spans]
        parts = [np.zeros(int(SR * 0.08), dtype=np.float32)]
        for i, sp in enumerate(spans):
            parts.append(segment(*sp))
            parts.append(np.zeros(int(SR * (0.5 if i < len(spans) - 1 else 0.08)), dtype=np.float32))
        y = np.concatenate(parts)
        tmp_wav, tmp_mp3 = os.path.join(work, "c.wav"), os.path.join(work, "c.mp3")
        ww = wave.open(tmp_wav, "w"); ww.setnchannels(1); ww.setsampwidth(2); ww.setframerate(SR)
        ww.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes()); ww.close()
        run("ffmpeg", "-y", "-i", tmp_wav, "-c:a", "libmp3lame", "-b:a", "64k", tmp_mp3)
        c["audio"] = "data:audio/mpeg;base64," + base64.b64encode(open(tmp_mp3, "rb").read()).decode()
        c["heard"] = " · ".join(tidy(" ".join(x["w"] for x in words[a:b + 1])) for a, b in spans)
        done += 1
    json.dump(lesson, open(args.out, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"{done} of {done + missing} cards have a clip; the rest use the phone's voice.")


if __name__ == "__main__":
    main()
