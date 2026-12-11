#!/usr/bin/env python3
"""Listen to practice recordings, French, Spanish or Farsi, and report, sound by sound, how they differ from the model.

    python3 tools/listen.py pronounce-recordings-2026-12-05.zip report.json

The input is the file the app makes with “Send my recordings to Claude.” For every recording it holds the
phrase, its language, the learner's audio, and the model clip of the same phrase when the lesson has one (the
teacher's, a native speaker's from Tatoeba or Common Voice, or a computer voice).  Each language gets its own
recognizers; the instruments below are the same for all three.

Farsi is the weakest of the three.  No sound-by-sound recognizer has been trained on Persian alone, so Farsi uses the
multilingual one (facebook/wav2vec2-lv-60-espeak-cv-ft), which on native Persian often hears the deep gh as a k, an h
or an r.  The sounds a phrase should contain come from its transliteration, not from the script, because the script
leaves out most vowels.  To make up for the weak recognizer, Farsi gets a second opinion: a Persian speech recognizer
trained on native speakers (m3hrdadfi/wav2vec2-large-xlsr-persian-v3, Apache 2.0) writes down, letter by letter,
what it hears, so you can see whether a Persian ear would have caught ق, خ or ر where they belong.
tools/bench_fa.py measures the multilingual recognizer on the lesson's own native clips.

Nothing here can hear. The script gathers evidence from four instruments and prints it; a person or
Claude then decides what to tell the learner (see REVIEW.md):

  1. French speech recognition (faster-whisper): the words a French listener would probably write down,
     with a confidence for each word.
  2. A sound-by-sound recognizer trained on one language alone (Cnam-LMSSC/wav2vec2-french-phonemizer and
     Cnam-LMSSC/wav2vec2-spanish-phonemizer, MIT licence): the string of sounds it hears, and, for each sound the phrase should contain, how
     strongly the audio supports that sound and which other sound fits better.  On 76 native recordings
     from Tatoeba it wrongly flagged 5.4% of sounds, against 26.9% for the multilingual model used before
     (facebook/wav2vec2-lv-60-espeak-cv-ft), and it caught 96.8% of deliberately swapped sounds, u for ou,
     a missing nose vowel, an English r and the like (tools/bench_ears.py repeats the test).  The Spanish
     recognizer, tested the same way on 70 native recordings (tools/bench_es.py), wrongly flagged 3.3% of sounds
     (5.3% before Spanish audio got a quarter second of silence at each edge, and 15.8% for the multilingual model),
     and caught 99.5% of swapped sounds: a tap for a rolled rr and the reverse, a full d, b or g for the soft one,
     and English short vowels for Spanish ones.  The same test is run on the model clip, so a weak
     score that the model gets too is the instrument's fault and not the learner's.
  3. Pitch (Praat): the whole melody, word by word, against the model's, and whether the voice rises or falls at the end.
  4. Timing: length against the teacher's, and pauses inside the phrase.

Setup (a few minutes, about 2 GB of downloads):
    pip install --break-system-packages torch --index-url https://download.pytorch.org/whl/cpu
    pip install --break-system-packages transformers faster-whisper praat-parselmouth phonemizer espeakng-loader
ffmpeg must be on the path.
"""
import base64, json, math, os, re, subprocess, sys, tempfile
import numpy as np

SR = 16000
PHONE_MODEL = "Cnam-LMSSC/wav2vec2-french-phonemizer"
BLANK = "[PAD]"
# Each language: its sound recognizer, how the dictionary tool spells the phrase, and how speech recognition hears it.
# Spanish uses the Latin American spelling of sounds (c and z as s), with Spain's th accepted as a variant.
LANG = {"fr": {"model": PHONE_MODEL, "espeak": "fr-fr", "whisper": "fr", "rs": ("ʁ",)},
        "es": {"model": "Cnam-LMSSC/wav2vec2-spanish-phonemizer", "espeak": "es-419", "whisper": "es", "rs": ("ɾ", "r")},
        "fa": {"model": "facebook/wav2vec2-lv-60-espeak-cv-ft", "blank": "<pad>", "espeak": "fa", "whisper": "fa", "rs": ("r", "ɾ"),
               "letters": "m3hrdadfi/wav2vec2-large-xlsr-persian-v3"}}
NAME = {"fr": "French", "es": "Spanish", "fa": "Farsi"}


def lang_of(x):
    x = str(x or "fr").lower()
    return "es" if x.startswith("es") else "fa" if x.startswith("fa") else "fr"


# Farsi: the lesson's transliteration (â, kh, gh, sh, ch, zh, j, y, ' for the catch) turned into the recognizer's symbols.
FA_PH = {"â": "ɑ", "a": "a", "e": "e", "o": "o", "i": "i", "u": "uː", "kh": "x", "gh": "q", "sh": "ʃ", "ch": "tʃ", "zh": "ʒ", "j": "dʒ",
         "y": "j", "'": "ʔ", "’": "ʔ", "g": "ɡ"}


def fa_phones(say):
    """[{"p": sound, "word": word}] from a marked transliteration such as “Otâ*[gh] khâli* na*-dârim.”  A doubled consonant
    counts once: the recognizer writes one symbol for it."""
    say = re.sub(r"[\[\]*]", "", say)
    out = []
    for w in re.findall(r"[A-Za-zÂâ'’]+(?:-[A-Za-zÂâ'’]+)*", say):
        lw, k, prev = w.lower().replace("-", ""), 0, None
        while k < len(lw):
            two = lw[k:k + 2]
            u = two if two in ("kh", "gh", "sh", "ch", "zh") else lw[k]
            k += len(u)
            p = FA_PH.get(u, u)
            if p == prev and p not in ("a", "e", "o", "i", "ɑ", "uː"):
                continue
            out.append({"p": p, "word": w.replace("-", "")}); prev = p
    return out
SKIP = {"[PAD]", "[UNK]", "<s>", "</s>", "<pad>", "<unk>", "|", "1"}
MARKS = "\u0303\u02d0\u02b2"   # nose tilde, length mark, palatal mark: each belongs to the letter before it


def units(phones):
    """Split a phone string into sounds the way this recognizer writes them: a letter plus any marks after it.
    “ɑ̃” stays one sound; “dʒ” becomes two."""
    out = []
    for ch in phones.replace(" ", ""):
        if ch in MARKS and out:
            out[-1] += ch
        else:
            out.append(ch)
    return out
# sounds worth naming to a learner when the recognizer prefers them over the expected one
PLAIN_ES = {"ɾ": "single r", "r": "rolled rr", "ð": "soft d", "d": "full d", "β": "soft b", "b": "full b", "ɣ": "soft g", "ɡ": "full g",
            "x": "Spanish j", "ʝ": "y sound (ll, y)", "ʎ": "ll", "ɲ": "ñ", "θ": "Spain’s th", "s": "s", "a": "a", "e": "e", "i": "i",
            "o": "o", "u": "u", "ɛ": "open e (English “bet”)", "ɪ": "English short i (“sit”)", "ʊ": "English short u (“put”)", "j": "y-glide",
            "w": "w-glide", "l": "l", "n": "n", "m": "m", "ŋ": "ng", "p": "p", "t": "t", "k": "k", "f": "f", "ʃ": "sh", "ʒ": "zh", "ː": "long"}
PLAIN = {"y": "French u", "u": "ou", "ɑ̃": "nose vowel an", "ɛ̃": "nose vowel in", "ɔ̃": "nose vowel on", "œ̃": "nose vowel un",
         "ʁ": "throat R", "ɹ": "English r", "ø": "eu (peu)", "œ": "eu (peur)", "ə": "short e (le)", "e": "é", "ɛ": "è",
         "o": "closed o", "ɔ": "open o", "ʒ": "French j", "dʒ": "English j", "ɲ": "gn", "ɥ": "u-glide (huit)", "n": "n", "m": "m",
         "ŋ": "ng", "a": "a", "ɑ": "back a", "i": "i", "w": "w", "j": "y-glide", "l": "l", "ɫ": "heavy English l"}


def decode(audio):
    """Any audio (bytes, a data: URI, or a path) → 16 kHz mono float32."""
    raw = audio if isinstance(audio, bytes) else base64.b64decode(audio.split(",", 1)[1]) if audio.startswith("data:") else None
    if raw is not None:
        with tempfile.NamedTemporaryFile(suffix=".bin", delete=False) as f:
            f.write(raw); path = f.name
    else:
        path = audio
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    if raw is not None:
        os.unlink(path)
    return np.frombuffer(out.stdout, dtype=np.float32).copy()


def trim(wav, top_db=35):
    """Cut leading and trailing silence; return audio and how much was cut at the front."""
    if len(wav) < SR // 10:
        return wav, 0.0
    frame = SR // 100
    n = len(wav) // frame
    rms = np.sqrt((wav[: n * frame].reshape(n, frame) ** 2).mean(1) + 1e-12)
    db = 20 * np.log10(rms / (rms.max() + 1e-12) + 1e-12)
    keep = np.where(db > -top_db)[0]
    if not len(keep):
        return wav, 0.0
    a, b = max(0, keep[0] - 8), min(n, keep[-1] + 12)
    return wav[a * frame: b * frame], a * frame / SR


class Ears:
    def __init__(self, whisper_size="medium", phone_model=None, blank=BLANK, lang="fr", whisper=None, espeak=None):
        import torch
        from transformers import Wav2Vec2ForCTC, Wav2Vec2FeatureExtractor
        from huggingface_hub import hf_hub_download
        from faster_whisper import WhisperModel
        self.torch = torch
        self.lang = lang
        self.espeak = espeak or LANG[lang]["espeak"]
        phone_model = phone_model or LANG[lang]["model"]
        blank = LANG[lang].get("blank", blank)
        self.letters = None
        self.fe = Wav2Vec2FeatureExtractor.from_pretrained(phone_model)
        self.model = Wav2Vec2ForCTC.from_pretrained(phone_model).eval()
        vocab = json.load(open(hf_hub_download(phone_model, "vocab.json"), encoding="utf-8"))
        self.vocab = vocab
        self.inv = {v: k for k, v in vocab.items()}
        self.blank = vocab[blank]
        self.whisper = whisper or (WhisperModel(whisper_size, device="cpu", compute_type="int8") if whisper_size else None)
        import espeakng_loader
        from phonemizer.backend.espeak.wrapper import EspeakWrapper
        EspeakWrapper.set_library(espeakng_loader.get_library_path())
        try:
            EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
        except Exception:
            os.environ["ESPEAK_DATA_PATH"] = espeakng_loader.get_data_path()

    # ---- what the phrase should contain
    def expected(self, text):
        if self.lang == "fa":   # from the transliteration
            return [s for s in fa_phones(text) if self.toks(s["p"])]
        from phonemizer import phonemize
        from phonemizer.separator import Separator
        text = re.sub(r"[‿|]", " ", text)
        out = phonemize(text, language=self.espeak, backend="espeak", separator=Separator(phone=" ", word=" | "), strip=True,
                        preserve_punctuation=False, with_stress=False, language_switch="remove-flags")
        words = [units("".join(w.split())) for w in out.split("|")]
        src = re.findall(r"[^\s,.;:!?«»“”\"()]+", text)
        seq = []
        for wi, ph in enumerate(words):
            for p in ph:
                if self.toks(p):
                    seq.append({"p": p, "word": src[wi] if wi < len(src) and len(src) == len(words) else ""})
        return seq

    def toks(self, p):
        """The recognizer's symbols for one sound: its letter, then each mark it knows."""
        if p in self.vocab and p not in SKIP:   # a model that writes whole sounds
            return [p]
        return [c for c in p if c in self.vocab and c not in SKIP]

    # ---- frame-by-frame evidence
    def posteriors(self, wav):
        x = self.fe(wav, sampling_rate=SR, return_tensors="pt")
        with self.torch.no_grad():
            lg = self.model(x.input_values).logits[0]
        return self.torch.log_softmax(lg, -1).numpy()

    def heard(self, lp):
        ids = lp.argmax(-1)
        chars, prev = [], None
        for t, i in enumerate(ids):
            if i != prev and self.inv[int(i)] not in SKIP:
                chars.append(self.inv[int(i)])
            prev = i
        return units("".join(chars))

    def align(self, lp, seq):
        """Viterbi alignment of the expected sounds to the audio (CTC with blanks). Returns frame spans."""
        ids = [self.vocab[s["p"]] for s in seq]
        T, S = lp.shape[0], 2 * len(ids) + 1
        if not ids or T < len(ids):
            return None
        ext = [self.blank if k % 2 == 0 else ids[k // 2] for k in range(S)]
        NEG = -1e9
        dp = np.full((T, S), NEG); bp = np.zeros((T, S), dtype=np.int8)
        dp[0, 0] = lp[0, ext[0]]; dp[0, 1] = lp[0, ext[1]]
        for t in range(1, T):
            for k in range(S):
                best, arg = dp[t - 1, k], 0
                if k >= 1 and dp[t - 1, k - 1] > best:
                    best, arg = dp[t - 1, k - 1], 1
                if k >= 2 and ext[k] != self.blank and ext[k] != ext[k - 2] and dp[t - 1, k - 2] > best:
                    best, arg = dp[t - 1, k - 2], 2
                dp[t, k] = best + lp[t, ext[k]]; bp[t, k] = arg
        k = S - 1 if dp[T - 1, S - 1] >= dp[T - 1, S - 2] else S - 2
        path = []
        for t in range(T - 1, -1, -1):
            path.append(k); k -= bp[t, k]
        path.reverse()
        spans = [None] * len(ids)
        for t, k in enumerate(path):
            if k % 2 == 1:
                j = k // 2
                spans[j] = [t, t + 1] if spans[j] is None else [spans[j][0], t + 1]
        return spans

    def score(self, lp, seq):
        """For each expected sound: support for it, and the sound that fits its stretch of audio best.
        A sound may take more than one symbol (a nose vowel is a vowel plus a tilde).  Its letter is measured
        against everything else in its stretch; a mark is measured against the strength of its own letter, so a
        faint tilde after a strong plain vowel counts as missing."""
        flat, owner = [], []
        for j, s in enumerate(seq):
            for t in self.toks(s["p"]):
                flat.append({"p": t}); owner.append(j)
        spans = self.align(lp, flat) if flat else None
        if spans is None:
            return None
        groups = {}
        for k, j in enumerate(owner):
            groups.setdefault(j, []).append(k)
        order = sorted(groups)
        prob = np.exp(lp)
        hide = [self.blank] + [self.vocab[t] for t in SKIP if t in self.vocab]
        tilde = self.vocab.get("\u0303")
        out = []
        for gi, j in enumerate(order):
            s, ks = seq[j], groups[j]
            sp = [spans[k] for k in ks if spans[k]]
            if not sp:
                out.append({**s, "support": 0.0, "best": None, "t": None}); continue
            a, b = sp[0][0], sp[-1][1]
            prev = [spans[k] for k in groups[order[gi - 1]] if spans[k]] if gi else []
            nxt = [spans[k] for k in groups[order[gi + 1]] if spans[k]] if gi + 1 < len(order) else []
            # widen to the neighbouring blanks: CTC puts each symbol on very few frames
            lo = prev[-1][1] if prev else max(0, a - 3)
            hi = nxt[0][0] if nxt else min(len(lp), b + 3)
            seg = prob[max(lo, a - 3): min(hi, b + 3)].copy()
            seg[:, hide] = 0
            mass = seg.sum(0)
            total = mass.sum() + 1e-9
            mine = [self.vocab[flat[k]["p"]] for k in ks]
            head, marks = mine[0], mine[1:]
            sup = [mass[head] / max(total - sum(mass[m] for m in marks), 1e-9)]
            sup += [min(1.0, mass[m] / max(mass[head], 1e-9)) for m in marks]
            # the sounds that fit this stretch best, with a strong tilde joined to its vowel
            best, seen = [], set()
            for i in np.argsort(-mass)[:4]:
                i = int(i)
                if i == tilde or mass[i] <= 0:
                    continue
                name = self.inv[i]
                if tilde is not None and mass[tilde] > 0.5 * mass[i] and mass[tilde] / total > 0.15 and name in "aɑɛeœɔo":
                    name += "\u0303"
                if name not in seen:
                    seen.add(name); best.append((name, round(float(mass[i] / total), 2)))
            out.append({**s, "support": round(float(min(sup)), 2), "best": best[:3],
                        "t": [round(a * 0.02, 2), round(b * 0.02, 2)]})
        return out

    def persian(self, wav):
        """What a Persian speech recognizer trained on native speakers writes down, letter by letter."""
        if self.letters is None:
            from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
            name = LANG["fa"]["letters"]
            self.letters = (Wav2Vec2Processor.from_pretrained(name), Wav2Vec2ForCTC.from_pretrained(name).eval())
        proc, model = self.letters
        with self.torch.no_grad():
            lg = model(proc(wav, sampling_rate=SR, return_tensors="pt").input_values).logits
        return proc.batch_decode(lg.argmax(-1))[0].strip()

    def words(self, wav):
        segs, _ = self.whisper.transcribe(wav, language=LANG[self.lang]["whisper"], word_timestamps=True, beam_size=5, vad_filter=False,
                                          condition_on_previous_text=False)
        out = []
        for s in segs:
            for w in (s.words or []):
                out.append({"w": w.word.strip(), "p": round(float(w.probability), 2), "t": [round(w.start, 2), round(w.end, 2)]})
        return out


def melody(wav):
    """Pitch movement over the last part of the phrase, in semitones (+ rises, − falls)."""
    import parselmouth
    snd = parselmouth.Sound(wav.astype(np.float64), sampling_frequency=SR)
    f0 = snd.to_pitch(time_step=0.01, pitch_floor=65, pitch_ceiling=400).selected_array["frequency"]
    v = f0[f0 > 0]
    if len(v) < 12:
        return None
    k = max(4, len(v) // 5)
    end, before = np.median(v[-k:]), np.median(v[-3 * k: -k]) if len(v) >= 3 * k else np.median(v[:-k])
    # the last unbroken voiced stretch (roughly the last syllable): where it starts against where it ends
    idx = np.where(f0 > 0)[0]
    j = len(idx) - 1
    while j > 0 and idx[j] - idx[j - 1] <= 3:
        j -= 1
    run = f0[idx[j]: idx[-1] + 1]; run = run[run > 0]
    last = None
    if len(run) >= 9:
        third = max(3, len(run) // 3)
        last = round(float(12 * math.log2(np.median(run[-third:]) / np.median(run[:third]))), 1)
    return {"end_move_semitones": round(float(12 * math.log2(end / before)), 1), "last_syllable_semitones": last, "median_hz": round(float(np.median(v)))}


def pitch_st(wav):
    """Praat's pitch every 10 ms as semitones from the speaker's own middle pitch (nan where there is no voice).

    A creaky stretch often measures an octave low.  A stretch sitting a whole octave under the speaker's middle pitch is
    that, not melody, so it moves up an octave, as in the app's melody line (stretches end at pauses and at jumps of more
    than seven semitones)."""
    import parselmouth
    pit = parselmouth.Sound(wav.astype(np.float64), sampling_frequency=SR).to_pitch_ac(time_step=0.01, pitch_floor=60, pitch_ceiling=500)
    f0, ts = pit.selected_array["frequency"].copy(), pit.xs()
    v = f0[f0 > 0]
    if len(v) < 12:
        return None
    med = float(np.median(v))
    i, n = 0, len(f0)
    while i < n:
        if f0[i] <= 0:
            i += 1; continue
        j = i + 1
        while j < n and f0[j] > 0 and abs(12 * math.log2(f0[j] / f0[j - 1])) < 7:
            j += 1
        pm = float(np.median(f0[i:j]))
        if pm < med / 1.75 and abs(12 * math.log2(2 * pm / med)) < 5:
            f0[i:j] *= 2
        i = j
    med = float(np.median(f0[f0 > 0]))
    st = np.where(f0 > 0, 12 * np.log2(np.maximum(f0, 1e-9) / med), np.nan)
    return {"t": ts, "st": st, "median_hz": round(med)}


def word_key(w):
    return re.sub(r"[^\w]", "", str(w).lower())


def word_melody(track, words):
    """For each word speech recognition found: how high it sits against the speaker's middle pitch, and how far the
    voice moves inside it (last third against first third), both in semitones."""
    out = []
    if not track:
        return out
    t, st = track["t"], track["st"]
    merged = []   # speech recognition gives “?” or “!” its own stretch of time, which belongs to the word before it
    for w in words or []:
        if word_key(w["w"]):
            merged.append({"w": w["w"], "t": list(w["t"])})
        elif merged:
            merged[-1]["t"][1] = max(merged[-1]["t"][1], w["t"][1])
    for w in merged:
        k = word_key(w["w"])
        sel = st[(t >= w["t"][0]) & (t <= w["t"][1])]
        sel = sel[~np.isnan(sel)]
        if len(sel) < 3:
            out.append({"w": w["w"].strip(), "k": k, "level": None, "move": None}); continue
        move = None
        if len(sel) >= 6:
            third = max(2, len(sel) // 3)
            move = round(float(np.median(sel[-third:]) - np.median(sel[:third])), 1)
        out.append({"w": w["w"].strip(), "k": k, "level": round(float(np.median(sel)), 1), "move": move})
    return out


def shape_match(a, b):
    """How alike two melodies are in shape, after lining them up in time (dynamic time warping): the correlation of the
    lined-up pitches, from 1 (same shape) through 0 (unrelated) to −1 (mirror image).  Register does not count, because
    each melody is measured from its own speaker's middle pitch."""
    if not a or not b:
        return None
    x, y = a["st"][~np.isnan(a["st"])][::2], b["st"][~np.isnan(b["st"])][::2]   # every 20 ms of voice
    if len(x) < 8 or len(y) < 8:
        return None
    n, m = len(x), len(y)
    D = np.full((n + 1, m + 1), np.inf); D[0, 0] = 0
    band = max(abs(n - m) + 5, int(0.25 * max(n, m)))
    for i in range(1, n + 1):
        lo, hi = max(1, int(i * m / n) - band), min(m, int(i * m / n) + band)
        for j in range(lo, hi + 1):
            D[i, j] = abs(x[i - 1] - y[j - 1]) + min(D[i - 1, j], D[i, j - 1], D[i - 1, j - 1])
    i, j, px, py = n, m, [], []
    while i > 0 and j > 0:
        px.append(x[i - 1]); py.append(y[j - 1])
        k = int(np.argmin([D[i - 1, j - 1], D[i - 1, j], D[i, j - 1]]))
        i, j = (i - 1, j - 1) if k == 0 else (i - 1, j) if k == 1 else (i, j - 1)
    px, py = np.array(px), np.array(py)
    if px.std() < 0.3 or py.std() < 0.3:   # a flat line has no shape to correlate
        return 0.0
    return round(float(np.corrcoef(px, py)[0, 1]), 2)


MOVE = 2.0    # semitones inside a word that count as a rise or a fall
LEVEL = 4.0   # semitones between his level and the model's (each from its own speaker's middle) that count as a different height


def melody_flags(me, model):
    """Words whose melody goes the other way from the model's, or sits at a clearly different height."""
    import difflib
    a, b = me.get("word_melody") or [], (model or {}).get("word_melody") or []
    out = []
    sm = difflib.SequenceMatcher(a=[w["k"] for w in a], b=[w["k"] for w in b], autojunk=False)
    for blk in sm.get_matching_blocks():
        for d in range(blk.size):
            x, y = a[blk.a + d], b[blk.b + d]
            # the model moves 2+ semitones inside the word, and he goes less than a third of the way with it (or the other way)
            if x["move"] is not None and y["move"] is not None and abs(y["move"]) >= MOVE and abs(x["move"] - y["move"]) >= MOVE and \
                    x["move"] * np.sign(y["move"]) < abs(y["move"]) / 3:
                out.append({"in": x["w"], "kind": "move", "you": x["move"], "model": y["move"], "last": blk.a + d == len(a) - 1})
            elif x["level"] is not None and y["level"] is not None and abs(x["level"] - y["level"]) >= LEVEL:
                out.append({"in": x["w"], "kind": "level", "you": x["level"], "model": y["level"], "last": blk.a + d == len(a) - 1})
    return out


def formants(wav, t0, t1):
    import parselmouth
    snd = parselmouth.Sound(wav.astype(np.float64), sampling_frequency=SR)
    fm = snd.to_formant_burg(time_step=0.005, max_number_of_formants=5, maximum_formant=5000)
    ts = np.arange(max(0.0, t0 - 0.02), t1 + 0.04, 0.005)
    f1 = [fm.get_value_at_time(1, t) for t in ts]; f2 = [fm.get_value_at_time(2, t) for t in ts]
    f1 = [x for x in f1 if x == x]; f2 = [x for x in f2 if x == x]
    return (round(float(np.median(f1))) if f1 else None, round(float(np.median(f2))) if f2 else None)


R_ENGLISH = 0.80   # an R whose F3 falls below this share of the speaker's usual F3 sounds English
# Spanish r's are shorter than the French R, so the measurement is noisier: 8 of 89 native r's fell below 0.80 and 4
# below 0.75, against 133 of 174 r's read by two American English computer voices (tools/bench_es.py, 9 Dec 2026).
R_CUT = {"fr": R_ENGLISH, "es": 0.75, "fa": 0.75}


def r_check(wav, scored, top=5000, rsyms=("ʁ",), cut=None):
    """An English r pulls the third formant (F3) far down; the French R leaves it near the speaker's usual level.
    For each French R, compare the lowest F3 around it with his median F3 over the rest of the recording.
    Calibrated in Dec 2026 on 234 R's from five native speakers on Tatoeba (8 fell below 0.80) and on the same French
    sentences read by two English computer voices, one male and one female (138 of 152 fell below it).  So a single
    flag can still be a native-sounding R; the same R flagged across several recordings is not."""
    import parselmouth
    cut = cut or R_ENGLISH
    rs = [s for s in scored if s["p"] in rsyms and s.get("t")]
    if not rs:
        return []
    snd = parselmouth.Sound(wav.astype(np.float64), sampling_frequency=SR)
    fm = snd.to_formant_burg(time_step=0.005, max_number_of_formants=5, maximum_formant=top)
    pit = snd.to_pitch_ac(time_step=0.005, pitch_floor=60, pitch_ceiling=400)
    ts = np.arange(0.01, len(wav) / SR - 0.01, 0.005)
    f2 = np.array([fm.get_value_at_time(2, t) for t in ts]); f3 = np.array([fm.get_value_at_time(3, t) for t in ts])
    v = np.array([pit.get_value_at_time(t) for t in ts]); voiced = np.isfinite(v) & (v > 0)
    near = np.zeros(len(ts), bool)
    for s in rs:
        near |= (ts >= s["t"][0] - 0.04) & (ts <= s["t"][1] + 0.04)
    base = voiced & ~near & np.isfinite(f3)
    if base.sum() < 10:
        return []
    ref = float(np.median(f3[base]))
    out = []
    for s in rs:
        w = (ts >= s["t"][0] - 0.03) & (ts <= s["t"][1] + 0.03) & np.isfinite(f3) & np.isfinite(f2) & voiced
        if w.sum() < 2:   # a breathy R has no voice to measure, and an English r is never breathy
            continue
        low = float(np.percentile(f3[w], 20))
        out.append({"in": s.get("word", ""), "r": s["p"], "F3": round(low), "usual_F3": round(ref), "ratio": round(low / ref, 2), "english": low / ref < cut})
    return out


def pauses(wav, min_len=0.18):
    frame = SR // 100
    n = len(wav) // frame
    if n < 10:
        return []
    rms = np.sqrt((wav[: n * frame].reshape(n, frame) ** 2).mean(1) + 1e-12)
    quiet = 20 * np.log10(rms / (rms.max() + 1e-12) + 1e-12) < -32
    out, start = [], None
    for i, q in enumerate(quiet):
        if q and start is None:
            start = i
        if not q and start is not None:
            if (i - start) / 100 >= min_len and start > 5 and i < n - 5:
                out.append([round(start / 100, 2), round(i / 100, 2)])
            start = None
    return out


def voiced_seconds(wav):
    """How much of the recording has a voice in it (Praat's pitch tracker), to tell a strong accent from silence or noise."""
    import parselmouth
    f0 = parselmouth.Sound(wav.astype(np.float64), sampling_frequency=SR).to_pitch(time_step=0.01, pitch_floor=65, pitch_ceiling=400).selected_array["frequency"]
    return float((f0 > 0).sum()) * 0.01


def analyse(ears, audio, text):
    wav = decode(audio)
    if len(wav) < SR * 0.3 or float(np.abs(wav).max()) < 0.01:
        return {"problem": "too short or too quiet to analyse", "seconds": round(len(wav) / SR, 2)}
    wav, _ = trim(wav)
    wav = wav / (np.abs(wav).max() + 1e-9) * 0.9
    if ears.lang in ("es", "fa"):   # these recognizers drop a first or last sound that touches the edge of the audio
        wav = np.concatenate([np.zeros(SR // 4, np.float32), wav, np.zeros(SR // 4, np.float32)])
    lp = ears.posteriors(wav)
    seq = ears.expected(text)
    scored = ears.score(lp, seq) or []
    for s in scored:   # tell French u from ou by the second formant as well
        if ears.lang == "fr" and s["p"] in ("y", "u") and s.get("t"):
            f1, f2 = formants(wav, s["t"][0], s["t"][1]); s["F1"], s["F2"] = f1, f2
    heard = ears.heard(lp)
    if len(heard) < max(2, 0.3 * len(seq)) and voiced_seconds(wav) < 0.25:   # speech recognition invents words on silence or noise, so stop here
        return {"problem": "little or no speech was found in this recording", "seconds": round(len(wav) / SR, 2), "sounds_heard": " ".join(heard)}
    try:
        rr = r_check(wav, scored, rsyms=LANG[ears.lang]["rs"], cut=R_CUT.get(ears.lang))
    except Exception:
        rr = []
    extra = {"persian_heard": ears.persian(wav)} if ears.lang == "fa" else {}
    words, track = ears.words(wav), pitch_st(wav)
    return {**extra, "seconds": round(len(wav) / SR, 2), "words": words, "sounds_heard": " ".join(heard),
            "sounds_expected": " ".join(s["p"] for s in seq), "sounds": scored, "melody": melody(wav), "word_melody": word_melody(track, words),
            "pitch": track, "pauses": pauses(wav), "r_check": rr}


# pairs this recognizer mixes up even on a native speaker: treat a flag on one of them as a hint only
# Spanish: Spain's th against Latin America's s, the y sounds of ll and y, a vowel against its glide (i and y, u and w),
# and an n that has taken the place of the next sound (un poco → um poco).  Set from tools/bench_es.py on 9 Dec 2026.
SHAKY_ES = {("s", "θ"), ("θ", "s"), ("j", "ʎ"), ("ʎ", "ʝ"), ("ʝ", "ʎ"), ("ʝ", "j"), ("j", "ʝ"), ("j", "e"), ("j", "i"), ("i", "j"), ("u", "w"), ("w", "u"),
            ("n", "m"), ("m", "n"), ("n", "ŋ"), ("ŋ", "n")}
SHAKY = {("œ̃", "ɛ̃"), ("ɛ̃", "œ̃"), ("ɛ̃", "ɑ̃"), ("œ̃", "ɑ̃"), ("œ̃", "a"), ("e", "ɛ"), ("ɛ", "e"), ("ɛ", "a"), ("o", "ɔ"), ("ɔ", "o"), ("ø", "œ"), ("œ", "ø"),
         ("ə", "ø"), ("ə", "œ"), ("a", "ɑ"), ("ɑ", "a"), ("ɒ", "o"), ("ɪ", "i"), ("ŋ", "n")}


PLAIN_FA = {"q": "gh (ق غ)", "x": "kh (خ)", "r": "Farsi r", "ɑ": "deep â", "a": "bright a", "e": "e", "o": "o", "i": "i", "uː": "u", "ʔ": "catch (ع)",
            "ʃ": "sh", "tʃ": "ch", "dʒ": "j", "ʒ": "zh", "j": "y", "h": "h", "k": "k", "ɡ": "g"}
# Farsi pairs this recognizer mixes up even on native speakers (tools/bench_fa.py, 38 Common Voice clips, 9 Dec 2026),
# and sounds it misses so often on natives (the catch 86% of the time, e 57%, g 75%, l 46%) that any flag on them is a hint.
SHAKY_FA = {("e", "a"), ("e", "i"), ("e", "j"), ("e", "h"), ("m", "n"), ("n", "m"), ("ɑ", "a"), ("a", "ɑ"), ("o", "u"), ("uː", "u"),
            ("d", "t"), ("l", "n"), ("l", "r"), ("i", "j"), ("x", "χ"), ("q", "ɢ"), ("q", "χ")}
SHAKY_FA_SOUNDS = {"ʔ", "e", "ɡ", "l"}


def extra_sounds(expected, heard):
    """Sounds in the heard string that have no place in the expected one (edit-distance alignment)."""
    a, b = expected.split(), heard.split()
    n, m = len(a), len(b)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1): dp[i][0] = i
    for j in range(m + 1): dp[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
    out, i, j = [], n, m
    while i > 0 or j > 0:
        if i > 0 and j > 0 and dp[i][j] == dp[i - 1][j - 1] + (a[i - 1] != b[j - 1]):
            i, j = i - 1, j - 1
        elif j > 0 and dp[i][j] == dp[i][j - 1] + 1:
            out.append({"sound": b[j - 1], "after": a[i - 1] if i > 0 else "(start)", "pos": i}); j -= 1
        else:
            i -= 1
    return out[::-1]


def compare(me, model, lang="fr"):
    """Flag expected sounds the learner's audio supports clearly less than the model's does."""
    flags = []
    PLAIN, SHAKY = {"es": (PLAIN_ES, SHAKY_ES), "fa": (PLAIN_FA, SHAKY_FA)}.get(lang, (globals()["PLAIN"], globals()["SHAKY"]))
    ms = (model or {}).get("sounds") or []
    for j, s in enumerate(me.get("sounds") or []):
        ref = ms[j]["support"] if j < len(ms) and ms[j]["p"] == s["p"] else None
        best = s["best"][0] if s.get("best") else None
        weak = s["support"] < 0.35 and best and best[0] != s["p"]
        if weak and (ref is None or ref - s["support"] > 0.3):
            flags.append({"sound": s["p"], "name": PLAIN.get(s["p"], s["p"]), "in": s.get("word", ""), "support": s["support"],
                          "teacher_support": ref, "fits_better": best[0], "fits_better_name": PLAIN.get(best[0], best[0]),
                          "hint_only": (s["p"], best[0]) in SHAKY or (lang == "fa" and s["p"] in SHAKY_FA_SOUNDS), **({"F2": s["F2"]} if "F2" in s else {})})
    mine = extra_sounds(me.get("sounds_expected", ""), me.get("sounds_heard", ""))
    theirs = {(x["sound"], x["pos"]) for x in extra_sounds(model.get("sounds_expected", ""), model.get("sounds_heard", ""))} if model and not model.get("problem") else set()
    for x in mine:
        if (x["sound"], x["pos"]) not in theirs:
            flags.append({"added": x["sound"], "name": PLAIN.get(x["sound"], x["sound"]), "after": x["after"], "after_name": PLAIN.get(x["after"], x["after"])})
    return flags


def summary(item, me, model, flags):
    lang = item.get("lang") or "fr"
    asked = {"again": "asked for more practice on this sound", "good": "moved on without asking for more"}.get(item.get("grade"), item.get("grade") or "none")
    lines = [f"## {item.get('text', '')}" + (f"  ({item['say']})" if item.get("say") else ""), f"id {item['id']} | {NAME.get(lang, 'French')} | learner: {asked} | recorded {item.get('date', '')}"]
    if item.get("version"):
        lines.append("Recording version " + str(item["version"]))
    who = "teacher" if item.get("modelVoice") == "teacher" or (item.get("model") and not item.get("modelVoice")) else "model"
    if item.get("modelVoice") == "speaker":
        lines.append("  (the model clip is a native speaker from Tatoeba, Lingua Libre or Common Voice" + (": a fair standard for sounds, melody and timing)" if lang != "fr" else ", not the teacher: a fair standard for sounds, melody and timing, but the teacher's own phrases come first)"))
    if item.get("modelVoice") == "computer":
        lines.append("  (the model clip is a computer voice" + ("" if lang != "fr" else ", not the teacher") + ": use it to calibrate the instrument, and do not compare melody or timing with it)")
    if me.get("problem"):
        return "\n".join(lines + ["  " + me["problem"], ""])
    said = " ".join(f"{w['w']}({w['p']})" for w in me["words"])
    lines.append(f"  speech recognition heard: {said}")
    if model and not model.get("problem"):
        lines.append(f"  on the {who}'s clip:" + " " * max(1, 9 - len(who)) + " ".join(f"{w['w']}({w['p']})" for w in model["words"]))
    if me.get("persian_heard") is not None:
        lines.append(f"  Persian recognizer wrote: {me['persian_heard']}" + (f"   (on the {who}'s clip: {model['persian_heard']})" if model and model.get("persian_heard") is not None else "") + f"   (the phrase: {item.get('text', '')})")
    lines.append(f"  sounds expected: {me['sounds_expected']}")
    lines.append(f"  sounds heard:    {me['sounds_heard']}")
    if model and not model.get("problem"):
        lines.append(f"  {who} heard as: {model['sounds_heard']}")
    if not model:
        lines.append(f"  (no model clip for this phrase: scores are not calibrated, so read them with care)")
    for f in flags:
        if "added" in f:
            lines.append(f"  + extra sound {f['name']} [{f['added']}] after {f['after_name']} [{f['after']}]")
            continue
        lines.append(f"  {'?' if f['hint_only'] else '!'} {f['name']} [{f['sound']}]" + (f" in “{f['in']}”" if f["in"] else "") + f": support {f['support']}" +
                     (f" ({who} {f['teacher_support']})" if f["teacher_support"] is not None else "") +
                     f", fits better: {f['fits_better_name']} [{f['fits_better']}]" + (f", F2 {f['F2']} Hz" if f.get("F2") else "") +
                     (" (the recognizer often mixes these two up)" if f["hint_only"] else ""))
    native = {"es": "a Spanish r stays near 100%", "fa": "a Farsi r stays near 100%"}.get(lang, "a French R stays near 100%")
    for r in me.get("r_check") or []:
        if r["english"]:
            lines.append(f"  ! English-sounding R" + (f" in “{r['in']}”" if r["in"] else "") + f": F3 fell to {r['F3']} Hz, {round(100 * r['ratio'])}% of his usual {r['usual_F3']} Hz ({native}; English r’s measured about 60–85%)")
    rs = [r for r in me.get("r_check") or [] if not r["english"]]
    if rs:
        lines.append(({"es": "  Spanish r’s by F3: ", "fa": "  Farsi r’s by F3: "}.get(lang, "  French R’s by F3: ")) + ", ".join(f"“{r['in']}” {round(100 * r['ratio'])}%" for r in rs))
    for s in me["sounds"]:
        if lang == "fr" and s["p"] in ("y", "u") and s.get("F2"):
            lines.append(f"  {PLAIN[s['p']]} in “{s.get('word', '')}”: F2 {s['F2']} Hz (French u is usually above 1600, ou below 1100)")
    def wm_line(ws):
        def one(w):
            if w["level"] is None:
                return f"{w['w']} ·"
            arrow = "↗" if (w["move"] or 0) >= MOVE else "↘" if (w["move"] or 0) <= -MOVE else ""
            lv = round(w["level"])
            return f"{w['w']} {lv:+d}{arrow}" if lv else f"{w['w']} 0{arrow}"
        return "  ".join(one(w) for w in ws)
    if me.get("word_melody"):
        lines.append("  melody word by word (semitones from the speaker's own middle pitch; ↗ ↘ = a rise or fall of 2+ inside the word; · = too little voice to measure):")
        lines.append(f"    you:{' ' * max(1, len(who) - 2)}  {wm_line(me['word_melody'])}")
        if model and model.get("word_melody") and item.get("modelVoice") != "computer":
            lines.append(f"    {who}:  {wm_line(model['word_melody'])}")
    if model and item.get("modelVoice") != "computer" and not model.get("problem"):
        m = shape_match(me.get("pitch"), model.get("pitch"))
        if m is not None:
            lines.append(f"  melody shape against the {who}'s: {m:+.2f} (1 = same shape, 0 = unrelated, below 0 = mirror image)")
        for f in me.get("melody_flags") or []:
            if f["kind"] == "move":
                lines.append(f"  ! melody inside “{f['in']}”{' (the last word)' if f['last'] else ''}: the {who} " +
                             ("rises" if f["model"] > 0 else "falls") + f" ({f['model']:+}), you " + ("rise" if f["you"] >= MOVE else "fall" if f["you"] <= -MOVE else "stay level") + f" ({f['you']:+})")
            else:
                lines.append(f"  ! “{f['in']}”{' (the last word)' if f['last'] else ''} sits " + ("higher" if f["you"] > f["model"] else "lower") +
                             f" in your voice than in the {who}'s ({f['you']:+} against {f['model']:+} semitones from each speaker's middle)")
    mm, tm = me.get("melody"), (model or {}).get("melody")
    if mm:
        lines.append(f"  melody at the end: {mm['end_move_semitones']:+} semitones" + (f" ({who} {tm['end_move_semitones']:+})" if tm else "") +
                     (f"; within the last syllable {mm['last_syllable_semitones']:+}" + (f" ({who} {tm['last_syllable_semitones']:+})" if tm and tm.get('last_syllable_semitones') is not None else "") if mm.get('last_syllable_semitones') is not None else ""))
    lines.append(f"  length {me['seconds']} s" + (f" ({who} {model['seconds']} s)" if model and model.get("seconds") else "") +
                 (f", pauses inside the phrase at {me['pauses']}" if me["pauses"] else ", no pauses inside the phrase"))
    return "\n".join(lines + [""])


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    if sys.argv[1].lower().endswith(".zip"):   # the app's file: manifest.json plus one audio file per recording
        import zipfile
        z = zipfile.ZipFile(sys.argv[1])
        data = json.loads(z.read("manifest.json").decode("utf-8"))
        for item in data.get("recordings", []):
            item["audio"] = z.read(item["audio"])
            item["model"] = z.read(item["model"]) if item.get("model") else None
    else:
        data = json.load(open(sys.argv[1], encoding="utf-8"))
    if data.get("format") != "pron-recordings-1":
        raise SystemExit("not a recordings file from the app")
    ears, whisper = {}, None
    report, text = [], []
    for item in data["recordings"]:
        lang = lang_of(item.get("lang"))
        item["lang"] = lang
        if lang not in ears:   # each language's recognizer loads once, and they share one speech recognizer
            ears[lang] = Ears(lang=lang, whisper=whisper)
            whisper = ears[lang].whisper
        e = ears[lang]
        said = item.get("say") or item.get("text", "") if lang == "fa" else item.get("text", "")   # Farsi: the transliteration
        me = analyse(e, item["audio"], said)
        model = analyse(e, item["model"], said) if item.get("model") else None
        flags = [] if me.get("problem") else compare(me, model, lang)
        if not me.get("problem") and model and not model.get("problem") and item.get("modelVoice") != "computer":
            me["melody_flags"] = melody_flags(me, model)
        report.append({"id": item["id"], "version": item.get("version"), "lang": lang, "text": item.get("text"), "tags": item.get("tags"), "grade": item.get("grade"),
                       "date": item.get("date"), "learner": me, "teacher": model, "flags": flags})
        text.append(summary(item, me, model, flags))
    for r in report:   # the 10 ms pitch tracks served the comparison; the report keeps the word-by-word numbers
        for side in ("learner", "teacher"):
            if r[side]:
                r[side].pop("pitch", None)
    json.dump({"format": "pron-listen-1", "made": data.get("made"), "items": report}, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n".join(text))
    if data.get("playbackProblems"):
        print("\n## Playback problems the app recorded on this device")
        for x in data["playbackProblems"]:
            print(f"  {x.get('at', '')} | {x.get('id', '')} | {x.get('why', '')}")

if __name__ == "__main__":
    main()
