#!/usr/bin/env python3
"""Give every card that has no recording a spoken model, read by a synthetic French voice.

  python3 tools/voice.py --show lesson.json          print how each phrase without a recording will be pronounced
  python3 tools/voice.py lesson.json out.json        add the clips (cards are marked "voice": "computer")

Needs: pip install --break-system-packages piper-tts numpy, and ffmpeg. The voice (fr_FR-tom-medium, from
huggingface.co/rhasspy/piper-voices) is downloaded to ~/.cache/pron-voice on first use.

The voice reads from a pronouncing dictionary, and the dictionary is sometimes wrong for exactly the things
the lessons teach (a final consonant that is sounded, a liaison that is not made, gn, open and closed vowels).
Always run --show first and read every line. Fix a wrong reading in tools/voice_fixes.json, keyed by card id:
each fix is [what the dictionary produced, what French says], in the phonetic spelling that --show prints.
A fix that no longer matches stops the run, so a stale fix cannot pass silently. Cards that already carry the
teacher's recording, or a clip from an earlier run, are never touched.

After adding clips, transcribe each new one with faster-whisper (model "medium", language "fr") and compare it with
the phrase. The small model mishears too many short phrases to be a fair judge. When a clip comes back as different
words that do not sound the same, the voice has garbled it: delete that card's "audio" and "voice", and either
reword the phrase or leave it without a clip, in which case the app falls back to the phone's own voice.
"""
import base64, json, os, subprocess, sys, urllib.request
import numpy as np

VOICE = "fr_FR-tom-medium"
BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/fr/fr_FR/tom/medium/"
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


def say(voice, cid, text, fixes):
    from piper import SynthesisConfig
    cfg = SynthesisConfig(length_scale=1.12, noise_scale=0.5, noise_w_scale=0.6)
    sr, parts = voice.config.sample_rate, []
    for s in sentences(voice, cid, text, fixes):
        audio = np.asarray(voice.phoneme_ids_to_audio(voice.phonemes_to_ids(list(s)), cfg), dtype=np.float32).reshape(-1)
        parts += [audio, np.zeros(int(sr * 0.28), dtype=np.float32)]
    wav = np.concatenate(parts[:-1]) if parts else np.zeros(1, dtype=np.float32)
    if np.abs(wav).max() > 1.5:
        wav = wav / 32768.0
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
    voice, n = load(), 0
    for c in pack["cards"]:
        if c.get("audio"):   # the teacher's clip, or a computer clip that was already made and checked
            continue
        if show:
            print(c["id"], "|", c["tts"], "|", " / ".join(sentences(voice, c["id"], c["tts"], fixes)))
            continue
        c["audio"] = "data:audio/mpeg;base64," + base64.b64encode(say(voice, c["id"], c["tts"], fixes)).decode()
        c["voice"] = "computer"; n += 1
    if not show:
        json.dump(pack, open(args[1], "w", encoding="utf-8"), ensure_ascii=False)
        print(f"{n} clips added; {sum(1 for c in pack['cards'] if c.get('audio'))} of {len(pack['cards'])} cards now have a clip")


if __name__ == "__main__":
    main()
