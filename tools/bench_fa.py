#!/usr/bin/env python3
"""How far the Farsi instruments in listen.py can be trusted, measured on the Farsi lesson's own native recordings.

    python3 tools/bench_fa.py lesson-fa-hard-sounds.json

The lesson file is the plaintext one (kept in Bardia's Drive, never in this repo).  Each phrase card holds a native
speaker from Mozilla Common Voice.  For each clip the script scores every sound the transliteration calls for, the way
listen.py scores a learner, and counts the sounds the recognizer finds weak (support under 0.35, with another sound
fitting better) even though a native said them.  Those are the sounds where a flag on Bardia means little, and the
pairs that come up most go into SHAKY_FA in listen.py as hints only.  It also runs the Persian letter recognizer on
each clip and reports how often it writes the phrase's ق/غ, خ and ر where they belong.

Results on 9 Dec 2026 are at the bottom of this file.
"""
import base64, collections, json, re, sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import listen


def main():
    lesson = json.load(open(sys.argv[1], encoding="utf-8"))
    ears = listen.Ears(lang="fa", whisper_size=None)
    weak, total, pairs = collections.Counter(), collections.Counter(), collections.Counter()
    letters = collections.Counter()
    for c in lesson["cards"]:
        if c["kind"] != "phrase":
            continue
        say = re.sub(r"<[^>]+>", "", c["prompt"])
        audio = base64.b64decode(c["audio"].split(",", 1)[1])
        wav = listen.decode(audio); wav, _ = listen.trim(wav)
        wav = wav / (abs(wav).max() + 1e-9) * 0.9
        import numpy as np
        wav = np.concatenate([np.zeros(listen.SR // 4, np.float32), wav, np.zeros(listen.SR // 4, np.float32)])
        lp = ears.posteriors(wav)
        for s in ears.score(lp, ears.expected(say)) or []:
            total[s["p"]] += 1
            best = s["best"][0][0] if s.get("best") else None
            if s["support"] < 0.35 and best and best != s["p"]:
                weak[s["p"]] += 1; pairs[(s["p"], best)] += 1
        heard = ears.persian(wav)
        for ch, name in (("قغ", "gh"), ("خ", "kh"), ("ر", "r")):
            want = sum(c["script"].count(x) for x in ch)
            if want:
                letters[name + " wanted"] += want
                letters[name + " written"] += min(want, sum(heard.count(x) for x in ch))
    n, w = sum(total.values()), sum(weak.values())
    print(f"{n} sounds on {sum(1 for c in lesson['cards'] if c['kind'] == 'phrase')} native clips; weak on a native: {w} ({100 * w / n:.1f}%)")
    for p, k in sorted(total.items(), key=lambda x: -weak[x[0]] / x[1]):
        if weak[p]:
            print(f"  {p:3} weak {weak[p]:2} of {k:3} ({100 * weak[p] / k:.0f}%)")
    print("pairs:", ", ".join(f"{a}→{b} {k}" for (a, b), k in pairs.most_common(15)))
    for name in ("gh", "kh", "r"):
        print(f"Persian recognizer wrote {name}: {letters[name + ' written']} of {letters[name + ' wanted']}")


if __name__ == "__main__":
    main()


# Results, 9 Dec 2026, on the 38 phrase clips of “Hard Farsi sounds”:
#   727 sounds; weak on a native: 123 (16.9%), against 3.3% for the Spanish recognizer and 5.4% for the French one.
#   Weakest: the catch ʔ 86%, g 75%, e 57% (mostly heard as a), l 46%, gh 38%, u 36%, o 21%, kh 19% (heard as the uvular χ).
#   The r was weak on 9%, â on 14%, a on 11%.
#   Most common pairs: e→a 14, e→i 5, m→n 4, n→m 4, â→a 4, o→u 3, d→t 3, l→n 3, e→y 3, u→short u 3, a→â 3, kh→χ 2.
#   Persian letter recognizer: wrote ق/غ 8 of 8, خ 16 of 16, ر 47 of 47.  It was trained on Common Voice, possibly on
#   some of these very clips, so this flatters it; on Bardia's voice treat a missing letter as a lead to listen for, not proof.
#   So for Farsi, trust a flag only when the model clip scored the sound well and the learner's did not, lean on the Persian
#   recognizer for gh, kh and r, on F3 for an English r, and on melody and timing.  Treat e, g, l and the catch as hints.
