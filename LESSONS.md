# Adding lessons to the app

This is the playbook for the scheduled job that turns Bardia's pronunciation lessons into app lessons. Bardia should never have to handle a file. The job decides what is worth a card.

## Where lessons come from

After each italki class, italki emails bfvaseghi@gmail.com from `noreply@italki.com` with the subject “Your lesson summary from … is ready!”. The email links to the lesson page, `https://www.italki.com/lesson/<lesson id>`. The page holds an AI summary (vocabulary, grammar) and, under **Notes**, the teacher's attachments: usually a dialogue recording (`Dialogue N.mp3`), the dialogue text (`Dialogue N.pdf`), and photos of the teacher's marked-up notes (`image.png`).

Only pronunciation lessons become app lessons: French with **Lucas** (dialogue drills) or **Gaëlle** (accent coaching), and any other lesson whose notes include a recording of the teacher reading. Grammar and conversation lessons (Eliana, Valérie, Adrián, Dr. Leila, and others) are skipped.

Lessons already handled are listed, one italki lesson id per line, in `processed.txt` in the Google Drive folder **Pronunciation app lessons** (folder id `1pFkxRl_6Rq-jp5F4FlU7VdxRiRUQJ-AG`). That folder also keeps the full text of every published lesson (`lesson-<id>.json`), which is needed to reconnect lessons when a new device is added. The repository is public, so plaintext lessons never go in it.

## Steps

1. Search Gmail for italki summary emails from the last 30 days. Keep pronunciation lessons whose lesson id is not in `processed.txt`. If none, stop quietly.
2. Open each lesson page in Bardia's Chrome (he is signed in to italki) and read the summary and the Notes section.
3. **Downloading the attachments needs Bardia's yes every time.** Ask once per run, naming each file, the lesson, and its size if shown, for example: “Lucas left Dialogue 4.mp3 and Dialogue 4.pdf on your Dec 10 lesson. OK to fetch them for the app?” Wait for the answer. If he says no or doesn't answer, build nothing from that lesson, leave it out of `processed.txt` so a later run asks again, and stop.
4. Compare the dialogue with the lessons already in the Drive folder. If its text is already in an earlier lesson, add the lesson id to `processed.txt` and move on.
5. Write the lesson (format below). Base the cards on what the teacher actually marked: underlines, curves for linking, notes in the margins, sounds the summary calls out. Add phrases from the dialogue that carry those sounds. Usually 15 to 35 cards. Skip vocabulary and grammar points that are not about sound.
6. Cut the clips: `pip install --break-system-packages faster-whisper rapidfuzz numpy` if needed, then `python3 tools/add_audio.py lesson.json "Dialogue N.mp3" lesson-with-audio.json`. Then give every card that still has no clip a computer-voice model, because the phone's own voice is unreliable in the installed app: `pip install --break-system-packages piper-tts`, run `python3 tools/voice.py --show lesson-with-audio.json`, read every line it prints, correct wrong readings in `tools/voice_fixes.json` (the tool's header explains how), and run `python3 tools/voice.py lesson-with-audio.json lesson-with-audio.json`. The tool skips any card that already has a clip, so when you add a fix for a phrase that was voiced earlier, delete that card’s `audio` and `voice` first or the old reading stays. Those cards are marked `"voice": "computer"`, and the app tells the learner that a computer voice reads them. The same step applies whenever phrases are added to `fr-more-practice` or `fr-beyond`. The teacher's clips are never replaced.
7. Upload `lesson-with-audio.json` to the Drive folder as `lesson-<lesson id>.json` and add the italki lesson id to `processed.txt`.
8. Publish: `python3 tools/publish_lesson.py lesson-with-audio.json`, then commit and push to both `main` and `gh-pages`. Bump nothing else.
9. Send Bardia one short message: the lesson title, how many phrases, and that they're in the app.

## How the app chooses what to practice

The app schedules by sound (the `tags`), with a fixed number of phrases a day. Each sound comes back on its own spaced schedule, sooner after a miss, and each time the app picks phrases that have not been said lately. So every sound needs several phrases. Lessons have a `tier`, set once at the top of the lesson file:

- `1`, the default: a lesson from a teacher. These come first, and a new sound is always met in the teacher's own phrases.
- `2`: new phrases for sounds the teacher has already taught. There is one such lesson, `fr-more-practice` (`lesson-fr-more-practice.json` in the Drive folder).
- `3`: common trouble spots the teacher has not covered, `fr-beyond` (`lesson-fr-beyond.json`). The app opens these only after the sounds from tier 1 are well learned.

When a new teacher lesson introduces a sound tag that `fr-more-practice` does not have yet, add five new phrases for that sound to `fr-more-practice` and publish it again in the same run. Each is an everyday phrase that uses the same rule in different words, with the target letters marked, a one-line English meaning in `hint` (meaning, then “ — ”, then the catch), `steps`, `mouth`, and one tag. These cards have no recording, so the phone's French voice reads `tts`: write `tts` as plain French with normal punctuation. Keep every existing card id. Drive files cannot be overwritten through the connector, so rename the old file to `superseded-…` and upload the new one under the original name.

## Real voices for the extra phrases

Since Dec 8, 2026, the extra lessons (`fr-more-practice`, `fr-beyond`) also hold phrases read by native speakers, marked `"voice": "real"` with a `credit` line (speaker, site, licence) and a `source` link. The card names the speaker, and Settings lists every speaker with the licence under Voices. They come from Tatoeba sentences with openly licensed audio (CC BY, CC BY-SA or CC BY-NC; never audio with no licence), limited to short sentences whose every word is common in film subtitles (Lexique 4, at least 5 per million). Each one was checked with the French sound recognizer from `tools/listen.py`: a clip was kept only if no sound in it was flagged against the written sentence. When the app picks extra phrases for a sound, a real voice comes before a computer voice. The teacher's phrases still come first.

Since Dec 8, 2026, at Bardia’s request, every French day has the R. Since Dec 19 a French day holds a new hard word (`r-long` or `fr-hard`); one phrase tagged both `voiced-r` and `voiceless-r`, which sets a humming R beside a breathy one; a hard word that has come round again; and then the sounds from Lucas’s lessons. Until he has met the four rule cards tagged `r-between`, `r-start`, `r-end` and `r-before`, the next of them comes on a day when no word is due, or takes turns with the new words, so a word that is due is never put off for a rule. Their phrases come on days when no word is due and the rules are done. At least six in ten phrases of the day are Lucas’s own (tier 1), so five of eight. Sounds that have a phrase of his Bardia has never said come right after the ones that are due, so a new lesson comes up quickly, and no phrase comes back within ten days unless he missed its sound or the day can’t be filled. A Spanish day has a new word, a returning one, and a phrase with the single or the rolled r; a Farsi day has a new word and a returning one, or two new ones when none is due. On a day too short for both, rules, returning words and new words take turns. When three or more words are waiting for their first return, they go before new ones, so a word really does come back about a week after he first says it. The `real-r-contrast-*` phrases in `fr-more-practice` are real recordings from Tatoeba made for this.

Lingua Libre (France-based speakers only) also has single-word recordings that would replace the computer voice on nine rule cards in `fr-beyond`. Wikimedia's file server refused downloads from the build machine on Dec 8, so those cards still use the computer voice.

## Hard words and the R (Dec 18, 2026)

Bardia asked the app to “focus also on the r in general,” beyond humming against breathy, in words like récupérer and in “those kinds of words.” Later that night he asked for “other ones that English speakers normally struggle with across all three languages,” and to “make this all tight so I don’t have a billion cards and I’m still incorporating Lucas lessons as well.” So each language has one short list of hard words, and Lucas’s lessons fill most of a French day.

**Each word has its own calendar.** It is kept on the card’s progress (`wi`, the days until it returns, `wd`, the date, and `wx`, whether he asked for more practice), not on the sounds. “Next phrase” brings a word back after 6, 15, 38 and then 90 days. “More practice on this word” brings it back at the end of the same day and on the next day of practice. The “Hard words” screen shows every word with its phrase and its next date; practicing from there moves the word’s calendar and leaves the day’s plan alone.

**Keep the lists short.** French has 24 hard words, Spanish 15 and Farsi 24. When you add a word, take one out. To retire a card, leave it out of the lesson file and publish the lesson again: devices that already have it keep it for his notes and recordings (`rest`) and never plan it again. To bring it back, put it back under the same id.

- `fr-r-everywhere` (“Hard French words and the R,” `lesson-fr-r-everywhere.json` in the Drive folder, tier 2, 36 cards). Twelve hard words with the R (tag `r-long`: récupérer, réparer, restaurant, rencontrer, rembourser, ordinateur, propriétaire, procureur, mourir de rire, rafraîchir, remercier, serrurier) alternate with twelve others (tag `fr-hard`: écureuil, feuille, chirurgien, pluie, fauteuil, jurisprudence, grenouille, œil, pneu, brouillard, arbre, gueule de bois). The others also carry the tag of a sound Lucas marked (`eu-contrasts`, `u-ou-ui`, `ien` …), so they count as practice of it. Four rule cards and eight short phrases sort the R by where it sits (`r-between`, `r-start`, `r-end`, `r-before`). The first version, with 75 cards, is in the Drive folder as `superseded-v1-lesson-fr-r-everywhere.json`.
- `es-r-words` (“Hard Spanish words,” `lesson-es-r-words.json`, tier 1, tag `es-long-r`): one rule card and 15 words, all with an r in them, from recuperar and aeropuerto to murciélago, vergüenza and desafortunadamente.
- Farsi’s list is in `fa-more-practice`: eighteen of the long words from Dec 10 and six new ones (ghahve, taghriban, shoghl, khoshhâlam, vahshatnâk, mostaghim), tagged `fa-long`, `fa-long-clusters` or `fa-long-catch`.

Most of the French and Spanish words come from published lists of words English speakers find hard (French Today, Connexion, BaseLang, FluentU). The rest, and nearly all of the Farsi ones, were chosen for the same kinds of sounds. A word was kept only when an openly licensed native recording in a short, ordinary sentence passed the checks. French clips come from Tatoeba and Mozilla Common Voice 17 (CC0), trimmed and loudness-matched; speech recognition and the French sound recognizer had to hear them as written, and the F3 measurement had to put their R’s at the back of the mouth. Spanish clips are arh’s from Tatoeba, used exactly as recorded because of their licence. Farsi clips are from Common Voice 17, and the Persian letter recognizer had to write each one down exactly.

Long words build up from the end. The French pieces are read by the Piper voice fr_FR-siwis-medium. The app's usual French voice, tom, says the R between vowels without voice about two times in three, which is the wrong model for these cards; siwis hums it nine times in ten. Each piece was generated several times and the take the recognizer heard correctly was kept, so two pieces of one word can sound a little different. The Spanish pieces are read by es_ES-sharvard-medium. That voice misreads single words, so it says “se dice” and then the word; a take was kept only when the Spanish recognizer heard the whole phrase as written, and every piece of the word was cut from that one take. The Farsi pieces are cut from the native recording. None of this was checked by ear: if Bardia says a piece sounds wrong, redo that word.

Spanish came back with this lesson, after its pause on Dec 12. The Spanish r comes easier to him than the French one, so it gets about two minutes every other day from Dec 20, 2026, and practices only the r: the planner uses the tags `es-long-r`, `es-tap` and `es-trill` and leaves the other Spanish sounds out. “Practice all the Spanish sounds instead,” in the Spanish settings, brings them back. A new Spanish lesson whose tags are not about the r stays out of his days until that switch is on, so tell him if you publish one.

## The Spanish lesson

Spanish has no teacher's lessons yet. Its practice is one lesson, `es-hard-sounds` (“Hard Spanish sounds,” `lesson-es-hard-sounds.json` in the Drive folder), with `"lang": "es"`. It was written on Dec 9, 2026 around the sounds English speakers find hardest. Tier 1, the first wave, covers clean vowels, the single r, the rolled rr, the soft d, b and g, p, t and k without a puff, the Spanish j, stress, linking, two vowels in one beat, and the clear l. Each sound has a rule card and four phrases, and tier 2 adds three more phrases per sound. Tier 3 opens once those are solid and covers the silent h, que, qui, gue and gui, ñ with ll and y, n before b, p and m, question melody, and c, z and s.

Every phrase is a Tatoeba sentence with a native recording: arh, from Spain (CC BY-NC-ND 3.0, so his clips are used exactly as recorded, never trimmed or levelled), and marcelostockle, from Chile (CC BY-NC 4.0, trimmed and loudness-matched). Each card names its speaker and place, and the licence is under Voices in Settings. The sentences are short and use only common words (wordfreq Zipf 4 or higher), and each clip was checked with the Spanish sound recognizer and speech recognition; six clips the recognizer doubted on the card's own sound were replaced. Rule cards are read by the Piper voice es_ES-sharvard-medium, which misread the fewest isolated words of the five Spanish Piper voices tested. It is from Spain, like arh, so c and z come out as “th”; the c, z and s card says so and uses the speaker from Chile for its phrases.

Spanish tags start with `es-`. Spanish mouth poses: vowels `sa`, `se`, `si`, `so`, `su`; `tap` (single r), `trill` (rolled rr), `dh` (soft d), `sd` (full d), `bh` (soft b and v), `gh` (soft g), `jota`, `ny` (ñ), `sy` (ll and y), `sl` (clear l), `st`, `sp`, `sk` (t, p and k without a puff); `b`, `g`, `m` and `z` are shared with French. Phrase cards carry a sound-it-out line made of the Spanish spelling split into syllables, with the stressed one in bold.

New Spanish lessons, for example from a Spanish teacher's notes, use the same format with `"lang": "es"` and `es-` tags. To add phrases to `es-hard-sounds`, keep every existing card id and publish it again.

## The Farsi lesson

Bardia grew up hearing Farsi and understands it, but speaks it less easily and can't read the script. The Farsi practice is one lesson, `fa-hard-sounds` (“Hard Farsi sounds,” `lesson-fa-hard-sounds.json` in the Drive folder), with `"lang": "fa"`, written on Dec 9, 2026. Tier 1 covers gh (ق and غ), kh (خ), the tapped r, the deep â against the bright a, still e and o, stress, the linking -e (ezâfe) and everyday Tehrani spoken forms. Tier 3 opens once those are solid and covers the catch of ع and ء and doubled consonants. Each sound has a rule card and three to five phrases.

Every phrase is a native recording from Mozilla Common Voice, Persian, version 13 (CC0), trimmed and loudness-matched. No computer voice reads Farsi well enough: the three Piper Farsi voices were tested first and Whisper understood at most 3 of 13 of their phrases. The phrases were picked from the short, everyday sentences in Common Voice so that each shows its sound, and each clip was kept only if two speech recognizers trained on Persian heard it as written. A rule card plays two of its own phrases.

Farsi cards show the phrase in Latin letters (â, kh, gh, sh, ch, zh, ' for the catch), with the Persian script under it and a sound-it-out line with the stressed syllable in bold. The transliteration follows what the speaker says, so a sentence read in the written style keeps ast and râ. The build scripts and the list of chosen clips are kept outside this public repo, like the lessons themselves.

Farsi tags start with `fa-`. Farsi mouth poses: `fgh` (gh), `fkh` (kh), `faa` (â), `fae` (a); the tap, e and o poses are shared with Spanish. To add phrases, keep every existing card id and publish it again.

## Long words (Dec 10, 2026)

Bardia said the hard part in Spanish and Farsi is the long word that has to come out in one go. Two lessons hold build-up cards for those words (see `build` below). Each piece of the word starts at a syllable boundary and runs to the end of the word, and the last piece is the whole word.

- `es-long-words` (“Long Spanish verbs,” `lesson-es-long-words.json` in the Drive folder, tier 1): 25 phrases with conditional -ríamos, imperfect -ábamos and -íamos, -áramos, future -remos, and verbs with pronouns on the end (explicármelo), each with a rule card. The phrases are arh's Tatoeba recordings, used exactly as recorded because their licence (CC BY-NC-ND 3.0) forbids changes. The pieces are read by the Piper voice es_ES-sharvard-medium from the whole word's phonemes, so a piece keeps the sounds it has inside the word: the tapped r of -ríamos, the soft b of -ábamos. The cards say so (`"buildVoice": "computer"`). Each whole word was kept only when faster-whisper (medium) heard it as written.
- `fa-more-practice` (“More Farsi phrases and long words,” `lesson-fa-more-practice.json`, tier 2 with tier-1 long-word cards): 26 new everyday phrases on the existing Farsi sounds, written because the 38 phrases of `fa-hard-sounds` came around too often, plus 23 long words (maskhare, mota’assefâne, dastshuyi …) under three new sounds, `fa-long-clusters`, `fa-long-catch` and `fa-long`. Everything is Mozilla Common Voice, Persian, version 17 (CC0, from the Hugging Face mirror fsicoli/common_voice_17_0), and each clip was kept only if the Persian letter recognizer and Whisper heard it as written. The pieces of each long word are cut from the same native recording at the letter boundaries that forced alignment with m3hrdadfi/wav2vec2-large-xlsr-persian-v3 finds, and a piece that started almost where the next one did was dropped. The cuts are machine-made and were not checked by ear: if Bardia says a piece sounds clipped, recut that word or drop the piece.

Adverbs in -an (ehtemâlan, ma’mulan, fowran, lotfan) are written with the stress on the first syllable, as Tehrani speakers say them. `fa-hard-sounds` marks lotfan with final stress; fix that card the next time the lesson is published.

The build scripts are outside this repo with the lessons.

## Lesson format

```json
{
  "format": "pron-pack-1",
  "id": "fr-italki-1940530818",
  "title": "Luca et Hugo, un voyage à Paris",
  "lang": "fr",
  "tier": 1,
  "created": "2026-12-10",
  "tagLabels": { "voiced-r": "Voiced R" },
  "cards": [ … ]
}
```

Each card:

| field | what it holds |
|---|---|
| `id` | short, stable, unique within the lesson (`drill-cest-une`, `rule-nasal-on`). Never change an id once published: progress is keyed to it. |
| `kind` | `phrase` for a line to say, `rule` for a sound rule shown with several examples |
| `order` | the order new cards are introduced (1, 2, 3 …); put rules before the phrases that use them |
| `category` | the sound, in a few words (“Linking words”) |
| `prompt` | what's shown large: the phrase, or the rule's headline in plain words (“une has an n, un doesn’t”). A full sentence starts with a capital and ends with a period. Mark the target letters with `<span class="focus">…</span>`; on a hard word, mark the whole word, because the home screen and the list take it from there |
| `examples` | rules only: the example words, with the same focus marks |
| `tts` | exactly what should be heard. Phrases: the phrase. Rules: the example words separated by commas. This is also what `add_audio.py` looks for in the recording. |
| `respelling` | an English-reader respelling with the stressed or target part in `<b>`: `bRa·vô, <b>sè·tün</b> trè bèl pro·fè·syohⁿ`. In French, spell every sound the same way in every lesson: `uh` the e of le, `œ` the eu of peur, `ø` the eu of peu, `ü` the u of tu, `oo` ou, `zh` j, `é è ô` as in French, and `ehⁿ ahⁿ ohⁿ uhⁿ` the nose vowels. A capital `R` hums; a small `r` is the breathy one, after p, t, k or f. The app explains each mark the first five times it comes up and then keeps the explanation behind a small “?” |
| `ipa` | IPA between slashes |
| `hint` | one line: what the sentence means, and the one thing to listen for |
| `steps` | what the learner reads first: two or three plain, full sentences on what to watch for in this phrase (what links, what is silent, the English habit to avoid). Say what to do with the mouth or voice, in everyday words: “nose vowel,” “throat R,” “the tip of your tongue,” “hum.” No phonetic symbols. Show linking with the French spelling split by dots, as in `<b>pou·ren·fants</b>`. |
| `mouth` | up to four sounds to explain, each `"pose"` or `"pose:label"`. The label is the word or letters the sound comes from, taken from this phrase and different for each diagram: `["u:une", "un:un"]`. For each one the app shows a large side view of the mouth, the lips as seen in a mirror, a numbered list of placements (tongue tip, front or back of the tongue, lips, jaw, air, voice), the closest English sound, and a way to check yourself. Leave it empty when the point is linking, silent letters, or melody. Poses are listed below. |
| `cue` | the full explanation, in two to four sentences. The app shows it only when asked. |
| `contrast` | optional: the sound it's easy to confuse it with |
| `note` | optional: what the teacher marked (“curve over c'est une, red underline under une”) |
| `tags` | one or more sound tags from the list below |
| `build` | optional, phrases only: a long word built up from its end, as a list of pieces `{ "t": plain text, "r": the piece split into syllables with the stressed one in `<b>`, "audio": a data URI }`, shortest first and ending with the whole word. The card then opens with a build-up step before Listen. The last piece is also what “Just the word” plays. |
| `buildVoice` | optional: `"computer"` when the pieces are read by a computer voice and the phrase by a person; the card says so. |

At the top of a lesson file, `teacher` (optional) names who gave it, for the home screen (“Five are from Lucas’s lessons”). A teacher’s lesson without it counts as Lucas’s.

Allowed markup in text fields: `<b> <i> <u> <em> <strong> <br>` and `<span class="focus">`. Anything else is dropped by the app.

Sound tags (the app uses these names when it offers extra practice on a sound): `nasals` Nasal vowels, `oral-nasal-contrast` Mouth or nose vowels, `voiced-r` Humming R, `voiceless-r` Breathy R, `clusters` Consonant clusters, `u-ou-ui` U, OU and UI, `e-contrasts` É, È and E, `closed-e` Closed É, `eu-contrasts` EU sounds, `o-contrasts` Open and closed O, `au-o` AU and O, `oral-a` Bright A, `liaison` Liaison, `linking` Linking words, `forbidden-liaison` Where not to link, `mute-h` Silent H, `silent-letters` Silent letters, `silent-e` Silent E, `zh-sh-dj` J, CH and DJ, `hard-g` Hard G, `gn` GN, `ien` The -IEN ending, `ille-exception` The -ILLE ending, `careful-consonants` Final consonants, `fait-t` The T in “fait”, `rhythm` Rhythm, `intonation` Intonation, `r-between` R between vowels, `r-start` R at the start of a word, `r-end` R at the end of a word, `r-before` R before a consonant, `r-long` Hard words with the R, `fr-hard` Hard words. A new tag is fine when none fits: give it a label in `tagLabels`.

Mouth poses (the app draws a side view of the mouth for each, with its own short caption): vowels `a` (bright a), `i`, `y` (the quick “y” sound at the end of famille and travail), `e` (é), `eh` (è), `le` (the e of le, je), `eu` (peu), `eur` (peur), `u` (French u), `ou`, `o` (closed ô, au, eau), `oh` (open o, as in sport, comme); nose vowels `an` (an, en), `in` (in, ain, -ien), `on`, `un`; consonants `r` (voiced R), `rx` (breathy r after p, t, f), `l`, `n`, `d`, `t`, `zh` (French j), `z`, `gn`, `g` (hard g), `v`, `b`, `m`. An unknown pose is ignored.

Write English in American spelling with curly quotes. Look at `lesson-fr-julien-et-sophie.json` in the Drive folder for the house style.

## Adding a device

Bardia shows the device's screen; the app prints a device code. Run `python3 tools/add_device.py "<code>" "<label>"`, then re-run `tools/publish_lesson.py` on every `lesson-*.json` from the Drive folder so the new device can open them, and push to `main` and `gh-pages`.

## The R listening warm-up

Each day starts with a short listening round before the phrases: eight clips of French speakers, each with one R, and Bardia taps whether the R hums or is only a breath. A miss brings one more of the same kind in another voice, and missed clips come back first the next day. The clips are in `ear/` (public, from Tatoeba, credited in `ear/CREDITS.md`) and listed in `ear/r.json`. They were chosen in Dec 2026 from five French speakers on Tatoeba whose recordings carry a licence: one-R sentences of six words or fewer, where the R comes before a vowel and either right after p, t, k or f (breathy) or after a vowel or a voiced sound (humming). Each clip passed the French recognizer with no flag, and Praat confirmed the R was clearly voiced (humming) or clearly voiceless (breathy). New clips, for example from Lingua Libre, should pass the same checks.

Since Dec 10, 2026 (app 1.14.0), at Bardia’s request, because he kept mixing the two up: each day’s first round opens with a short guide, “Two French R’s.” It says the mouth does the same thing for both and only the voice differs, describes what each sounds like (a gargle with a note against a hiss with no note) and how to make each, links them to Persian غ and خ, and plays three matched pairs, each said by one speaker (`EAR_PAIRS` in `index.html`). He can turn the guide off from its own screen and open it from any question with “How do I tell them apart?” After each answer, the card offers the other kind of R in the same voice.
