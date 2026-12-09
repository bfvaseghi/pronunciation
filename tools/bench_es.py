#!/usr/bin/env python3
"""Test the Spanish sound recognizer in listen.py on native Spanish speech, and calibrate the Spanish checks.

    python3 tools/bench_es.py [--english]

For each of the 70 recordings in bench_es_clips.tsv (two native speakers on Tatoeba, one from Spain and one from
Chile) it asks the same two questions bench_ears.py asks of the French recognizer:
  - Correct speech: how many of the sounds a native speaker said does the recognizer flag as wrong?  (Lower is better.)
  - Swapped sounds: label one sound as an English speaker's typical mistake (a tap for the rolled rr, a full d, b or g
    where Spanish has the soft one, an English short vowel for a Spanish one) and see whether the recognizer notices
    that the audio does not fit.  (Higher is better.)
A sound counts as flagged by the rule listen.py uses: support under 0.35 and another sound fits better.

It also prints, for calibration:
  - the (expected, heard) pairs flagged on native speech, which listen.py treats as hints only (SHAKY_ES);
  - the F3 ratio of every native r, which sets the English-r cut for Spanish (R_CUT["es"]).
With --english it also reads the same sentences with two American English computer voices (Piper en_US lessac and
ryan), which say them with English r's, puffed p, t and k, and gliding vowels, and reports how often each check fires.

Results on 9 Dec 2026 are in the comment at the end of this file.
"""
import collections, csv, os, subprocess, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import listen

SWAPS = {"r": ["ɾ"], "ɾ": ["r"], "ð": ["d"], "β": ["b"], "ɣ": ["ɡ"], "e": ["ɪ", "ɛ"], "o": ["ʊ"], "i": ["ɪ"], "u": ["ʊ"], "a": ["e"], "x": ["k"]}


def flagged(s):
    return s["support"] < 0.35 and s.get("best") and s["best"][0][0] != s["p"]


def clip(wav):   # as listen.analyse prepares Spanish audio: trimmed, levelled, with a quarter second of silence each side
    wav, _ = listen.trim(wav)
    wav = wav / (np.abs(wav).max() + 1e-9) * 0.9
    return np.concatenate([np.zeros(listen.SR // 4, np.float32), wav, np.zeros(listen.SR // 4, np.float32)])


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    rows = [r for r in csv.reader(open(os.path.join(here, "bench_es_clips.tsv"), encoding="utf-8"), delimiter="\t") if r and not r[0].startswith("#")]
    cache = os.path.join(tempfile.gettempdir(), "bench_es")
    os.makedirs(cache, exist_ok=True)
    ears = {"Spanish": listen.Ears(None, lang="es")}
    if "--multi" in sys.argv:
        ears["multilingual"] = listen.Ears(None, "facebook/wav2vec2-lv-60-espeak-cv-ft", "<pad>", lang="es")
    st = {k: {"fa": 0, "n": 0, "caught": 0, "tries": 0, "by": collections.Counter(), "pairs": collections.Counter()} for k in ears}
    ratios = []
    for r in rows:
        path = os.path.join(cache, r[0] + ".mp3")
        if not os.path.exists(path):
            subprocess.run(["curl", "-s", "-L", "-o", path, "https://tatoeba.org/audio/download/" + r[0]], check=True)
        wav = clip(listen.decode(path))
        spain = r[2] == "arh"
        for name, e in ears.items():
            e.espeak = "es" if spain else "es-419"   # Spain says c and z as th; Chile says them as s
            lp, seq = e.posteriors(wav), e.expected(r[4])
            sc = e.score(lp, seq) or []
            st[name]["n"] += len(sc)
            for s in sc:
                if flagged(s):
                    st[name]["fa"] += 1; st[name]["pairs"][(s["p"], s["best"][0][0])] += 1
            for j, s in enumerate(seq):
                for alt in SWAPS.get(s["p"], []):
                    if not e.toks(alt) or e.toks(alt) == e.toks(s["p"]):
                        continue
                    sc2 = e.score(lp, seq[:j] + [{**s, "p": alt}] + seq[j + 1:])
                    if sc2:
                        st[name]["tries"] += 1; got = bool(flagged(sc2[j])); st[name]["caught"] += got
                        st[name]["by"][(s["p"], alt, got)] += 1
            if name == "Spanish":
                ratios += [x["ratio"] for x in listen.r_check(wav, sc, rsyms=("ɾ", "r"), cut=0)]
    for name, s in st.items():
        print(f"{name}: flagged {s['fa']}/{s['n']} correct sounds ({s['fa'] / max(1, s['n']):.1%}), caught {s['caught']}/{s['tries']} swaps ({s['caught'] / max(1, s['tries']):.1%})")
        print("   flagged on native speech (expected → fits better):", ", ".join(f"{a}→{b} {n}" for (a, b), n in s["pairs"].most_common(20)))
        by = collections.defaultdict(lambda: [0, 0])
        for (a, b, got), n in s["by"].items():
            by[(a, b)][0] += n if got else 0; by[(a, b)][1] += n
        print("   swaps caught:", ", ".join(f"{a}→{b} {c}/{t}" for (a, b), (c, t) in sorted(by.items())))
    ratios = np.array(ratios)
    if len(ratios):
        print(f"native r F3 ratio: n={len(ratios)}, 1st percentile {np.percentile(ratios, 1):.2f}, 5th {np.percentile(ratios, 5):.2f}, median {np.median(ratios):.2f}; below 0.80: {int((ratios < 0.80).sum())}, below 0.75: {int((ratios < 0.75).sum())}")
    if "--english" in sys.argv:
        english(rows, ears["Spanish"])


def english(rows, e):
    """The same sentences read by American English computer voices: how often does each check fire?"""
    from piper import PiperVoice, SynthesisConfig
    d = os.path.expanduser("~/.cache/pron-voice")
    out = {}
    for vname in ("en_US-lessac-medium", "en_US-ryan-medium"):
        v = PiperVoice.load(os.path.join(d, vname + ".onnx"))
        c = {"r": 0, "eng_r": 0, "flags": 0, "sounds": 0, "ratios": []}
        for r in rows:
            audio = np.concatenate([np.asarray(ch.audio_float_array, dtype=np.float32).reshape(-1) for ch in v.synthesize(r[4], SynthesisConfig(length_scale=1.0))])
            sr = v.config.sample_rate
            tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False).name
            import wave
            with wave.open(tmp, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
            wav = clip(listen.decode(tmp)); os.unlink(tmp)
            e.espeak = "es-419"
            lp, seq = e.posteriors(wav), e.expected(r[4])
            sc = e.score(lp, seq) or []
            c["sounds"] += len(sc); c["flags"] += sum(1 for s in sc if flagged(s))
            rr = listen.r_check(wav, sc, rsyms=("ɾ", "r"), cut=listen.R_CUT["es"])
            c["r"] += len(rr); c["eng_r"] += sum(1 for x in rr if x["english"]); c["ratios"] += [x["ratio"] for x in rr]
        out[vname] = c
        q = np.array(c["ratios"])
        print(f"{vname}: flagged {c['flags']}/{c['sounds']} sounds ({c['flags'] / max(1, c['sounds']):.1%}); English-r check fired on {c['eng_r']}/{c['r']} r’s" +
              (f" (below 0.80: {int((q < 0.80).sum())}, below 0.75: {int((q < 0.75).sum())})" if len(q) else ""))


if __name__ == "__main__":
    main()


# Results on 9 Dec 2026, with Spanish audio padded as listen.py pads it:
#   Spanish (Cnam-LMSSC/wav2vec2-spanish-phonemizer): flagged 50/1511 correct sounds (3.3%), caught 1085/1090 swaps (99.5%)
#     swaps caught: r→ɾ 6/6, ɾ→r 84/84, ð→d 45/45, β→b 40/40, ɣ→ɡ 16/16, e→ɛ 237/237, e→ɪ 236/237, o→ʊ 148/148, a→e 175/179
#   Without the padding: 80/1511 (5.3%) and 99.2%.  Multilingual (facebook/wav2vec2-lv-60-espeak-cv-ft): 15.8% and 95.2%,
#     and it caught none of the 6 rolled rr's read as a tap.
#   Native r F3 ratio: 8 of 89 below 0.80, 4 below 0.75 (median 0.93).
#   English computer voices reading the same Spanish: r's below 0.75 on 72/86 (lessac) and 61/88 (ryan);
#     40.0% and 48.0% of their sounds flagged.
