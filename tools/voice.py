#!/usr/bin/env python3
"""Give every card that has no recording a spoken model, read by a synthetic French voice.

  python3 tools/voice.py --show lesson.json          print how each phrase without a recording will be pronounced
  python3 tools/voice.py lesson.json out.json        add the clips (cards are marked "voice": "computer")

Needs: pip install --break-system-packages piper-tts numpy, and ffmpeg. The voice (fr_FR-siwis-medium, from
huggingface.co/rhasspy/piper-voices) is downloaded to ~/.cache/pron-voice on first use. It replaced fr_FR-tom-medium on
Dec 19, 2026, because tom blurred or dropped some of the sounds the cards teach (see LESSONS.md).

With the tools from REVIEW.md installed (torch, transformers, phonemizer, espeakng-loader, scipy), each phrase is read
a dozen times, and the take kept is the one the French sound recognizer hears best, with every R that should hum
humming. Without them the first take is used, so install them.

The voice reads from a pronouncing dictionary, and the dictionary is sometimes wrong for exactly the things
the lessons teach (a final consonant that is sounded, a liaison that is not made, gn, open and closed vowels).
Always run --show first and read every line. Fix a wrong reading in tools/voice_fixes.json, keyed by card id:
each fix is [what the dictionary produced, what French says], in the phonetic spelling that --show prints.
A fix that no longer matches stops the run, so a stale fix cannot pass silently. Cards that already carry the
teacher's recording, or a clip from an earlier run, are never touched.

A card whose line is about a sound that is not there (a skipped e, a hidden letter) or about the tune needs one more
look: the recognizer learned from a dictionary and can report what should be there instead of what is. Check the loudness
and the pitch of the clip itself at that spot.

After adding clips, transcribe each new one with faster-whisper (model "medium", language "fr") and compare it with
the phrase. The small model mishears too many short phrases to be a fair judge. When a clip comes back as different
words that do not sound the same, the voice has garbled it: delete that card's "audio" and "voice", and either
reword the phrase or leave it without a clip, in which case the app falls back to the phone's own voice.
"""
import base64, json, os, re, subprocess, sys, urllib.request
import numpy as np

VOICE = "fr_FR-siwis-medium"
BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/fr/fr_FR/siwis/medium/"
HERE = os.path.dirname(os.path.abspath(__file__))


def load():
    from piper import PiperVoice
    d = os.path.expanduser("~/.cache/pron-voice"); os.makedirs(d, exist_ok=True)
    for ext in (".onnx", ".onnx.json"):
        f = os.path.join(d, VOICE + ext)
        if not os.path.exists(f):
            urllib.request.urlretrieve(BASE + VOICE + ext, f)
    return PiperVoice.load(os.path.join(d, VOICE + ".onnx"))


def sentences(voice, cid, text, fixes):
    out, used = [], []
    for sent in voice.phonemize(text):
        s = "".join(sent)
        for a, b in fixes.get(cid, []):
            if a in s:
                s = s.replace(a, b); used.append(a)
        out.append(s)
    missing = [a for a, _ in fixes.get(cid, []) if a not in used]
    if missing:
        raise SystemExit(f"{cid}: the fix for {missing} no longer matches. Run --show and update tools/voice_fixes.json.")
    return out


def ears():
    """The French sound recognizer from tools/listen.py, or None when its packages are not installed."""
    try:
        sys.path.insert(0, HERE)
        import listen
        from scipy.signal import butter, sosfiltfilt
        return listen, listen.Ears(None, lang="fr"), butter(4, [70, 350], "band", fs=16000, output="sos"), sosfiltfilt
    except Exception as e:
        print("no recognizer, so the first take of each phrase is used:", e, file=sys.stderr)
        return None


def to16k(a, sr):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", "-ar", "16000", "-f", "f32le", "-"],
                         input=a.astype(np.float32).tobytes(), capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def rate(tools, phones, wav):
    """How good a take is, smallest first: sounds not heard, dull R's (an R that should hum and doesn't), average support."""
    listen, ear, low, filt = tools
    seq = [{"p": u, "word": ""} for u in listen.units(re.sub(r"[ˈˌ\-ʲː?.,!:; ]", "", phones)) if ear.toks(u)]
    sc = ear.score(ear.posteriors(wav), seq) or []
    if not sc:
        return (99, 99.0, 0.0)
    y, hop = filt(low, wav), 80
    hum = np.array([20 * np.log10(np.sqrt(np.mean(y[max(0, i - 160):i + 160] ** 2)) + 1e-7) for i in range(0, len(y), hop)])
    dull = 0.0
    for k, s in enumerate(sc):
        before, after = sc[k - 1]["p"] if k else "#", sc[k + 1]["p"] if k + 1 < len(sc) else "#"
        if s["p"] != "ʁ" or not s.get("t") or before in "ptkf" or after in "ptkfsʃ":   # beside these the R is meant to be air
            continue
        a, b = int((s["t"][0] - 0.015) / 0.005), int((s["t"][1] + 0.02) / 0.005)
        near, here = hum[max(0, a - 28):b + 28], hum[max(0, a):b]
        if len(here):
            dull += max(0.0, float(near.max() - np.median(here)) - (15 if after == "#" else 11.5))
    return (sum(s["support"] < 0.35 for s in sc), round(dull, 1), -round(float(np.mean([s["support"] for s in sc])), 3))


def say(voice, cid, text, fixes, tools=None, tries=14):
    from piper import SynthesisConfig
    sr, parts = voice.config.sample_rate, []
    for s in sentences(voice, cid, text, fixes):
        best = None
        for t in range(tries if tools else 1):
            cfg = SynthesisConfig(length_scale=[1.25, 1.35, 1.3, 1.4][t % 4], noise_scale=[0.5, 0.667, 0.35, 0.8][(t // 2) % 4], noise_w_scale=[0.5, 0.7][(t // 4) % 2])
            audio = np.asarray(voice.phoneme_ids_to_audio(voice.phonemes_to_ids(list(s)), cfg), dtype=np.float32).reshape(-1)
            audio = audio / (np.abs(audio).max() + 1e-9) * 0.9
            key = rate(tools, s, to16k(audio, sr)) if tools else (0, 0.0, 0.0)
            if best is None or key < best[0]:
                best = (key, audio)
            if t >= 4 and best[0][0] == 0 and best[0][1] == 0 and -best[0][2] > 0.93:
                break
        if best[0][0] or best[0][1]:
            print(f"  check {cid}: {best[0][0]} sounds not heard, dull R {best[0][1]}: {s}", file=sys.stderr)
        parts += [best[1], np.zeros(int(sr * 0.28), dtype=np.float32)]
    wav = np.concatenate(parts[:-1]) if parts else np.zeros(1, dtype=np.float32)
    wav = wav / (np.abs(wav).max() + 1e-9) * 0.89
    pad = np.zeros(int(sr * 0.12), dtype=np.float32)
    pcm = (np.concatenate([pad, wav, pad]) * 32767).astype("<i2").tobytes()
    return subprocess.run(["ffmpeg", "-v", "error", "-f", "s16le", "-ar", str(sr), "-ac", "1", "-i", "-", "-ar", "22050", "-b:a", "48k", "-f", "mp3", "-"],
                          input=pcm, capture_output=True, check=True).stdout


def main():
    args = [a for a in sys.argv[1:] if a != "--show"]
    show = "--show" in sys.argv
    if len(args) < (1 if show else 2):
        raise SystemExit(__doc__)
    fixes = json.load(open(os.path.join(HERE, "voice_fixes.json"), encoding="utf-8"))
    pack = json.load(open(args[0], encoding="utf-8"))
    voice, n, tools = load(), 0, None if show else ears()
    for c in pack["cards"]:
        if c.get("audio"):   # the teacher's clip, or a computer clip that was already made and checked
            continue
        if show:
            print(c["id"], "|", c["tts"], "|", " / ".join(sentences(voice, c["id"], c["tts"], fixes)))
            continue
        c["audio"] = "data:audio/mpeg;base64," + base64.b64encode(say(voice, c["id"], c["tts"], fixes, tools)).decode()
        c["voice"] = "computer"; n += 1
    if not show:
        json.dump(pack, open(args[1], "w", encoding="utf-8"), ensure_ascii=False)
        print(f"{n} clips added; {sum(1 for c in pack['cards'] if c.get('audio'))} of {len(pack['cards'])} cards now have a clip")


if __name__ == "__main__":
    main()
