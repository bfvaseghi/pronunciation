#!/usr/bin/env python3
"""Test the sound recognizer in listen.py against the one it replaced, on native French speech.

    python3 tools/bench_ears.py

For each of the 76 recordings in bench_clips.tsv it asks two questions of each recognizer:
  - Correct speech: how many of the sounds a native speaker said does the recognizer flag as wrong?  (Lower is better.)
  - Swapped sounds: label one sound as a learner's typical mistake (u for ou, a plain vowel for a nose vowel,
    an English r, and so on) and see whether the recognizer notices that the audio does not fit.  (Higher is better.)
A sound counts as flagged by the same rule listen.py uses: support under 0.35 and another sound fits better.

Results on 8 Dec 2026:
  multilingual (facebook/wav2vec2-lv-60-espeak-cv-ft): flagged 26.9% of correct sounds, caught 95.4% of swaps
  French (Cnam-LMSSC/wav2vec2-french-phonemizer):      flagged  5.4% of correct sounds, caught 96.8% of swaps
"""
import csv, os, subprocess, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import listen

SWAPS = {"y": ["u"], "u": ["y"], "ɑ̃": ["a"], "ɔ̃": ["o"], "ɛ̃": ["ɛ"], "ʁ": ["ɹ"], "ø": ["o", "y"], "œ": ["ɛ"], "e": ["i"],
         "ɛ": ["a", "ɛ̃"], "o": ["u", "ɔ̃"], "ɔ": ["a", "ɔ̃"], "a": ["ɑ̃"], "ʒ": ["dʒ"], "i": ["ɪ", "y"]}


def flagged(s):
    return s["support"] < 0.35 and s.get("best") and s["best"][0][0] != s["p"]


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    rows = [r for r in csv.reader(open(os.path.join(here, "bench_clips.tsv"), encoding="utf-8"), delimiter="\t") if r and not r[0].startswith("#")]
    cache = os.path.join(tempfile.gettempdir(), "bench_ears")
    os.makedirs(cache, exist_ok=True)
    ears = {"multilingual": listen.Ears(None, "facebook/wav2vec2-lv-60-espeak-cv-ft", "<pad>"), "French": listen.Ears(None)}
    st = {k: {"fa": 0, "n": 0, "caught": 0, "tries": 0} for k in ears}
    for r in rows:
        path = os.path.join(cache, r[0] + ".mp3")
        if not os.path.exists(path):
            subprocess.run(["curl", "-s", "-L", "-o", path, "https://tatoeba.org/audio/download/" + r[0]], check=True)
        wav, _ = listen.trim(listen.decode(path))
        wav = wav / (np.abs(wav).max() + 1e-9) * 0.9
        for name, e in ears.items():
            lp, seq = e.posteriors(wav), e.expected(r[4])
            sc = e.score(lp, seq) or []
            st[name]["n"] += len(sc); st[name]["fa"] += sum(1 for s in sc if flagged(s))
            for j, s in enumerate(seq):
                for alt in SWAPS.get(s["p"], []):
                    if not e.toks(alt) or e.toks(alt) == e.toks(s["p"]):
                        continue
                    sc2 = e.score(lp, seq[:j] + [{**s, "p": alt}] + seq[j + 1:])
                    if sc2:
                        st[name]["tries"] += 1; st[name]["caught"] += bool(flagged(sc2[j]))
    for name, s in st.items():
        print(f"{name}: flagged {s['fa']}/{s['n']} correct sounds ({s['fa'] / max(1, s['n']):.1%}), caught {s['caught']}/{s['tries']} swaps ({s['caught'] / max(1, s['tries']):.1%})")


if __name__ == "__main__":
    main()
