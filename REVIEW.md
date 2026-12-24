# Listening to Bardia's recordings

Bardia practices French, Spanish and Farsi pronunciation in this app. When he taps “Send my recordings to Claude,” the app makes a file named `pronounce-recordings-YYYY-MM-DD.zip` (or, from one language's own page, `pronounce-recordings-french-YYYY-MM-DD.zip` with only that language in it) and he shares or attaches it to a chat. This is how to listen to it and send notes back into the app. He asked for this, so do the whole job without asking him to approve each step.

Be honest with him about what this is. Claude cannot hear. `tools/listen.py` runs each recording through speech recognition in its own language (French, Spanish or Farsi), a sound-by-sound recognizer, pitch tracking, timing and a measurement that tells a French R from an English one, next to his teacher's clip of the same phrase when there is one. You read that evidence and judge. His teacher's ear comes first: never contradict something the teacher marked, and say so when you are unsure.

## Steps

1. Attach and clone `bfvaseghi/pronunciation` (push access), then install the tools. This takes a few minutes and about 2 GB of downloads:

   ```
   pip install --break-system-packages torch --index-url https://download.pytorch.org/whl/cpu
   pip install --break-system-packages transformers faster-whisper praat-parselmouth phonemizer espeakng-loader
   ```

   If the downloads are blocked in the session, say so plainly and stop. Do not guess at how he sounded.

2. Run `python3 tools/listen.py <the zip> report.json`. It prints one block per phrase and writes the full numbers to `report.json`.

3. Read each block with the lesson card beside it. The cards are in the private Drive folder “Pronunciation app lessons” (id `1pFkxRl_6Rq-jp5F4FlU7VdxRiRUQJ-AG`): `lesson-*.json`. Each card's `detail` and `tags` say what the phrase is practicing, and that is what the note should be about. (`steps` is the one short line he sees.)

4. Write the notes (format below) and publish them with `python3 tools/publish_lesson.py notes.json`, commit, and push to both `main` and `gh-pages`. Each language's notes are a separate file: French notes have `"id": "notes"`, Spanish notes `"id": "notes-es"` and Farsi notes `"id": "notes-fa"`, so a file of one language never replaces another's. When one zip holds several languages, write one file for each and publish them all. The notes then appear in the app on each phrase and under “Claude's notes” in that language.

5. Reply to him in the chat with the short version: how many recordings, the two or three things that matter most, and what sounded right. Plain English, full sentences, curly quotes.

## Reading the evidence

- **“speech recognition heard”** is what a French listener would probably write down, with a confidence per word. A wrong word (for example “où” where the phrase has “une”) is strong evidence. A correct transcript is weak evidence, because the recognizer repairs accents. On silence or noise it invents sentences such as “Sous-titres réalisés par la communauté d'Amara.org”; the script drops those recordings as “little or no speech.”
- **“sounds expected / heard”** compares the sounds the phrase should have with the string the sound recognizer heard. The expected string comes from a dictionary tool that gets some things wrong: linking and its absence, the h that blocks linking, “plus,” borrowed words. Trust the lesson card over it.
- **Lines starting with `!`** are sounds his audio supports much less than the teacher's clip does, with the sound that fits better. These are the main findings. Typical ones: French u heard as ou, a nose vowel heard as a mouth vowel, a throat R heard as an English r.
- **The sound recognizer** is trained on French alone. On native speakers it wrongly flags about one sound in twenty, so a single `!` can still be noise; a sound flagged across several recordings is not. `tools/bench_ears.py` repeats the test that chose it. It learned from the same dictionary tool, so it copies a few of its mistakes even on a native speaker: it writes “rythme” with an English r and th, misses the s of “plus” in a sum, and hears the eu of “jeune” as closed. A flag on one of those spots says nothing about him.
- **Lines starting with `?`** involve pairs the recognizer mixes up even on a native speaker (in and an, é and è, the two o's, the two eu's). Mention one only if the same pair is flagged across several recordings, and say it is a hint.
- **Lines starting with `+`** are extra sounds the teacher's clip does not have. An extra n or m right after a nose vowel means he closed the vowel with a consonant. An extra short e at the end means he added “uh.”
- **“English-sounding R”** comes from a direct measurement, separate from the recognizer. An English r pulls the third resonance of the voice (F3) far below its usual level; the French throat R leaves it close. The line gives the lowest F3 around the R as a share of his own usual F3. Native French R’s sit near 100% and fell below 80% on 8 of 234 in testing; English r’s read by English voices measured about 60–85% and fell below 80% on 138 of 152. The recognizer often writes an English r down as a French R, so trust this line over the sound strings for the R. One flagged R can be noise. When the same R, or R’s in several phrases, are flagged, tell him plainly that his R came out English and give the fix in the app’s words: tip down behind the bottom teeth, and a tiny gargle at the back. Bardia asked for this check, so mention a clear pattern even on a card that practices another sound. The “French R’s by F3” line lists the R’s that measured French. On cards tagged `r-between`, `r-start`, `r-end`, `r-before` and `r-long` this line is the main finding, because those cards practice the R itself: was it there, and was it made at the back of the mouth? Name the word and the R that slipped (“the second R of récupérer”). Lead with the R’s he got right. Leave humming against breathy to the cards tagged `voiced-r` and `voiceless-r`. On the other hard words (tag `fr-hard`) the card’s `detail` says what makes the word hard, so check that first: the open eu and the quick “y” of écureuil, the French u of pluie, the p of pneu.
- **F2 for u and ou** is a direct measurement. French u is usually above 1600 Hz and ou below 1100 Hz. A value in between means the tongue was partway.
- **Melody** now covers the whole phrase. Bardia asked for this on Dec 10, 2026, because the old check measured only the end and missed most of his rises and falls.
  - **“melody word by word”** gives each word's height in semitones from the speaker's own middle pitch, his line above the model's, with ↗ or ↘ where the voice moves 2 or more semitones inside the word. Heights are measured from each speaker's own middle, so a man copying a woman lines up. Compare shapes, not exact numbers.
  - **“melody shape”** is the correlation of the two melodies after lining them up in time: 1 is the same shape, 0 unrelated, below 0 a mirror image.
  - **Lines starting with `! melody inside`** mark a word where the model rises or falls by 2+ semitones and he goes less than a third of the way with it, or the other way. **`! … sits higher/lower`** marks a word 4+ semitones off the model's height. A flag on the last word matters most: a question should rise there and a statement fall.
  - `tools/bench_melody.py` tested this on Dec 10, 2026, on 50 native Tatoeba clips (25 French, 25 Spanish) resynthesized by Praat. A faithful copy (same melody, five semitones higher, 20% slower, a slow wobble of up to a semitone) matched at a median of 0.99 and got a false flag on 1.7% of words. A flattened melody scored 0.00 and was caught on 95% of the words that moved; a mirrored one on 89%; a flipped last word on 21 of 23 phrases. A real learner who copies the melody well will vary more than that resynthesized copy, so read one flag as a hint, a flag on the last word or a match under about 0.5 as a finding, and the same word flagged across several recordings as a pattern.
  - In the note, describe the melody in plain words (“Your voice stayed flat. Climb at the end.”). No numbers.
- **Melody at the end** is the older pair of numbers for the last stretch of the phrase. It agrees with the last word's flag and can be ignored when that is present.
- **Length and pauses**: a pause where the teacher has none usually means a link was broken.
- **“the model clip is a computer voice”** means the phrase is one the teacher has not recorded. The computer voice calibrates the instrument for individual sounds, but its melody and timing are not a standard, so do not compare those. **“no teacher clip”** (older exports) means there was no model at all: only report clear findings there (wrong word, u versus ou by F2, a pause that breaks a link).
- **“learner: asked for more practice on this sound”** is the only self-report the app collects now. The learner no longer grades himself, so your notes are what tell him which sounds need work. Say so plainly when a sound he moved past needs more work.
- **“Playback problems”** at the end of the output lists times the app could not play a clip on his device. Mention them to him in chat, since they point to a bug in the app and not to his pronunciation.

## Spanish recordings

Each recording in the zip carries `lang`, and the report heads each block with “French” or “Spanish.” Spanish recordings use the Spanish sound recognizer (`Cnam-LMSSC/wav2vec2-spanish-phonemizer`, MIT) and Spanish speech recognition. The expected sounds use the Latin American spelling of sounds, so c and z are expected as s; Spain's “th” is accepted. The model clips are native speakers from Tatoeba (arh, from Spain, and marcelostockle, from Chile) or, on rule cards, a computer voice from Spain.

On Dec 9, 2026, `tools/bench_es.py` tested the Spanish recognizer on 70 native recordings: it wrongly flagged 3.3% of correct sounds and caught 99.5% of swapped sounds, including a tap for a rolled rr (6 of 6) and a rolled rr for a tap (84 of 84), a full d, b or g where Spanish has the soft one (101 of 101), and English short vowels for Spanish ones. What it is good at, then, is the core of the Spanish lesson: the two r’s, the soft d, b and g, and vowels that glide or shrink. Since Dec 20, 2026 Spanish practices only the r, so most Spanish recordings will be about the single r, the rolled r, and long words such as recuperar (tag `es-long-r`).

- **Lines starting with `!`** are the main findings, as in French. Typical ones for an English speaker: a single r heard as a rolled one or the reverse, a soft d heard as a full d, an e heard as the open English e of “bet” or the i of “sit,” an o heard as the u of “put.”
- **Lines starting with `?`** are pairs it confuses even on native speech: s and Spain's th, the y sounds of ll and y, a vowel and its glide (i and y, u and w), and an n that has become m or ng before the next sound (which is correct Spanish).
- **“English-sounding R”** uses the same F3 measurement as French, with a cut of 75% instead of 80%, because Spanish r’s are shorter and the measurement is noisier: 4 of 89 native r’s fell below 75%, against 133 of 174 read by two American English computer voices. One flag can be noise; a pattern across phrases is not. The fix, in the app's words: one quick tap, like the “tt” in “butter,” lips relaxed.
- **No puff on p, t and k** is not measured. Don't comment on it.
- **A flag on the c of cinco or the z of azul** says nothing about him: both the s and the th are right.

## Farsi recordings

Farsi blocks say “Farsi” and show the transliteration beside the script. Bardia understands Farsi and grew up hearing it, so the notes should be about the sounds an English-dominant mouth gets wrong, not about meaning or grammar. The model clips are native speakers from Mozilla Common Voice.

The Farsi instruments are the weakest of the three, and the notes must say less as a result:

- **The sound recognizer** is the multilingual one, because none is trained on Persian alone. On the lesson's 38 native clips (`tools/bench_fa.py`, Dec 9, 2026) it found 16.9% of correct sounds weak, against 3.3% for Spanish. It misses the catch of ع (86% on natives), g (75%), e (57%, mostly heard as a) and l (46%); flags on those come out as `?` hints. It hears gh as gh only about 60% of the time on natives and kh partly as the uvular χ. So a `!` on gh, kh, â or a counts only when the model clip scored the same sound well, and only as a pattern across phrases.
- **“Persian recognizer wrote”** is the better check for gh, kh and r: a Persian speech recognizer trained on native speakers writes down the letters it hears, beside what it wrote for the model clip and the phrase itself. On the native clips it wrote every ق/غ, خ and ر. If it writes ک or گ where the phrase has ق or غ, or ه where it has خ, his gh or kh probably came out English. It may have been trained on some of the same clips, so treat its perfect native score as flattering.
- **“English-sounding R”** works as in Spanish, with the same 75% cut; the Farsi r is a tap like the Spanish one. The fix, in the app's words: one quick tap, lips relaxed.
- **Melody and length** compare with the native clip as in the other languages. Common Voice speakers read sentences aloud, so their melody is a reading melody: compare direction only.
- **Stress** is not measured. Don't comment on it unless the melody line makes it obvious.

When the evidence is thin or mixed, say the recording sounded right as far as the tools can tell, or say nothing about that sound. A wrong correction costs him more than a missed one.

## Writing the notes

`notes.json`:

```json
{
  "format": "pron-notes-1",
  "id": "notes",
  "made": "2026-12-06",
  "notes": [
    { "id": "fr-julien-et-sophie:drill-pour-enfants", "date": "2026-12-06", "verdict": "work",
      "sounds": ["nasals"],
      "text": "Your <b>en</b> ended in an N. Let it go out your nose." }
  ]
}
```

- `id` is the recording's `id` from the report, unchanged. One note per recording.
- `verdict` is `good` (nothing to fix), `close` (one small thing), or `work` (the target sound of the card was off). Use `work` only on clear evidence about the sound the card is practicing.
- `sounds` lists the sound tags to bring back sooner. Give it only with `work`.
- `text` is one or two very short sentences, twenty words at most, that a five-year-old could follow: what happened, then the one thing to do. Bardia asked for this on Dec 19, 2026: “Long explanations will not do.” `tools/publish_lesson.py` refuses longer ones. Use the app’s words (the table at the top of LESSONS.md): “out your nose,” “whistle lips,” “a tiny gargle,” “hum,” “glue them,” “hide the T,” “one quick tap,” “a little motor,” “the loud clap.” No vowel, consonant, syllable, stress or voiced, no phonetic symbols, no scores, no hedging. `<b>` may mark the letters in question. Examples: “That R was English. Tip down, and gargle at the back.” “Your voice stayed flat. Climb at the end.” “All three R’s were there.” Say what was right when the verdict is `good`.
- On the phrase’s card, a `close` or `work` note takes the place of the tip until a later note says `good`, so write it as the one thing to do next time. After a `good` one the tip is back, and a small label says when it sounded right (since 2.0, Dec 22, 2026).
- Each published notes file replaces the previous one. The app keeps the latest note per phrase, so include only the recordings from this file.
