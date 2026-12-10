#!/usr/bin/env python3
"""Test the word-by-word melody check in listen.py on native speech whose melody has been changed on purpose.

    python3 tools/bench_melody.py [clips per language, default all] [whisper size, default small]

No recordings exist of the same sentence said by a native speaker and by a learner, so the test makes its own.  Each
native recording in bench_clips.tsv (French) and bench_es_clips.tsv (Spanish) is resynthesized by Praat four ways:

  same:      the same melody, five semitones higher, 20% slower and with a slow wobble of up to a semitone, as another
             speaker copying it faithfully might say it
  flat:      every syllable on one pitch, the speaker's middle pitch, like a flat English-style reading
  mirror:    every rise made a fall and every fall a rise
  end:       only the last word's melody flipped, the commonest mistake at the end of a question or a statement

Then each copy is compared with the original exactly as listen.py compares the learner with the model.  “same” should
raise almost no flags and match closely; the other three should be caught.  Needs praat-parselmouth and faster-whisper.

Results on 10 Dec 2026 (25 French and 25 Spanish clips, whisper small):
  same:   shape match median +0.99 (10th percentile +0.95); flags on 5/286 words (1.7%)
  flat:   shape match median +0.00; moving words caught 106/112 (95%); moving last word caught 21/23
  mirror: shape match median -0.18; moving words caught 100/112 (89%); moving last word caught 22/23
  end:    shape match median +0.65; moving last word caught 21/23
"""
import csv, os, subprocess, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import listen


def resynth(wav, how, t_last=None):
    import parselmouth
    from parselmouth.praat import call
    snd = parselmouth.Sound(wav.astype(np.float64), sampling_frequency=listen.SR)
    man = call(snd, "To Manipulation", 0.01, 60, 500)
    pt = call(man, "Extract pitch tier")
    v = snd.to_pitch_ac(time_step=0.01, pitch_floor=60, pitch_ceiling=500).selected_array["frequency"]
    med = float(np.median(v[v > 0]))
    if how == "same":
        call(pt, "Formula", "self * 2^((5 + 0.8 * sin(2 * pi * 1.3 * x + 1)) / 12)")
        dt = call(man, "Extract duration tier"); call(dt, "Add point", 0, 1.2); call([dt, man], "Replace duration tier")
    elif how == "flat":
        call(pt, "Formula", f"{med}")
    elif how == "mirror":
        call(pt, "Formula", f"{med}^2 / self")
    elif how == "end":
        call(pt, "Formula", f"if x >= {t_last} then {med}^2 / self else self fi")
    call([pt, man], "Replace pitch tier")
    out = call(man, "Get resynthesis (overlap-add)")
    return np.asarray(out.values[0], dtype=np.float32)


class W:   # just the speech recognizer, which is all the melody check needs from listen.Ears
    def __init__(self, size, lang):
        from faster_whisper import WhisperModel
        self.whisper, self.lang = WhisperModel(size, device="cpu", compute_type="int8"), lang
    words = listen.Ears.words


def side(e, wav):
    words, track = e.words(wav), listen.pitch_st(wav)
    return {"words": words, "pitch": track, "word_melody": listen.word_melody(track, words)}


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 10 ** 6
    size = sys.argv[2] if len(sys.argv) > 2 else "small"
    here = os.path.dirname(os.path.abspath(__file__))
    cache = os.path.join(tempfile.gettempdir(), "bench_ears")
    os.makedirs(cache, exist_ok=True)
    whisper = None
    stats = {k: {"match": [], "flags": 0, "words": 0, "moving": 0, "moving_flagged": 0, "last": 0, "last_flagged": 0} for k in ("same", "flat", "mirror", "end")}
    for tsv, lang in (("bench_clips.tsv", "fr"), ("bench_es_clips.tsv", "es")):
        rows = [r for r in csv.reader(open(os.path.join(here, tsv), encoding="utf-8"), delimiter="\t") if r and not r[0].startswith("#")][:limit]
        e = W(size, lang) if whisper is None else W.__new__(W)
        if whisper is not None:
            e.whisper, e.lang = whisper, lang
        whisper = e.whisper
        for r in rows:
            path = os.path.join(cache, r[0] + ".mp3")
            if not os.path.exists(path):
                subprocess.run(["curl", "-s", "-L", "-o", path, "https://tatoeba.org/audio/download/" + r[0]], check=True)
            wav, _ = listen.trim(listen.decode(path))
            wav = wav / (np.abs(wav).max() + 1e-9) * 0.9
            model = side(e, wav)
            wm = [w for w in model["word_melody"]]
            if not model["pitch"] or not wm:
                continue
            last_w = [w for w in model["words"] if listen.word_key(w["w"])]
            t_last = last_w[-1]["t"][0] if last_w else len(wav) / listen.SR
            for how in stats:
                me = side(e, resynth(wav, how, t_last))
                flags = listen.melody_flags(me, model)
                s = stats[how]
                m = listen.shape_match(me["pitch"], model["pitch"])
                if m is not None:
                    s["match"].append(m)
                s["flags"] += len(flags); s["words"] += len(me["word_melody"])
                moving = {w["k"] for w in wm if w["move"] is not None and abs(w["move"]) >= listen.MOVE}
                s["moving"] += len(moving); s["moving_flagged"] += len({listen.word_key(f["in"]) for f in flags} & moving)
                if wm[-1]["move"] is not None and abs(wm[-1]["move"]) >= listen.MOVE:
                    s["last"] += 1; s["last_flagged"] += any(f["last"] for f in flags)
            print(f"{lang} {r[0]} done", file=sys.stderr)
    for how, s in stats.items():
        mt = np.array(s["match"])
        print(f"{how:6s}: shape match median {np.median(mt):+.2f} (10th percentile {np.percentile(mt, 10):+.2f}, 90th {np.percentile(mt, 90):+.2f}); "
              f"flags on {s['flags']}/{s['words']} words ({s['flags'] / max(1, s['words']):.1%}); "
              f"moving words caught {s['moving_flagged']}/{s['moving']} ({s['moving_flagged'] / max(1, s['moving']):.0%}); "
              f"moving last word caught {s['last_flagged']}/{s['last']}")


if __name__ == "__main__":
    main()
