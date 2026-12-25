# Adding lessons to the app

This is the playbook for the scheduled job that turns Bardia's pronunciation lessons into app lessons. Bardia should never have to handle a file. The job decides what is worth a card.

## A card is one line and one picture (Dec 19, 2026)

Bardia asked for this, and it comes before everything else in this file: “I want each card to please be very simple and explain it like I’m five. Long explanations will not do.”

So a card shows the phrase, how the whole phrase sounds, spelled out (`respelling`), what it means, **one line**, and one picture of the mouth. Nothing longer sits behind a button. Write every card that way:

- `steps` holds exactly one line of ten words or fewer. It says the one thing to do: “Hide the T. *plats* ends on “ah.”” or “Glue them: *li·run*. Hum through the R.” If a phrase has three points, choose the one he is most likely to get wrong.
- Use words a five-year-old knows. Never write vowel, consonant, syllable, nasal, stress, voiced, liaison, palate, uvula or any phonetic symbol.
- Put the fuller teaching, everything the teacher marked included, in `detail`, a list of plain sentences. The app never shows it. Claude reads it when it listens to his recordings (REVIEW.md).
- Say it a new way each time. He notices when two cards read the same.
- `mouth` is the picture. One sound makes a big picture with a word or two on each part that matters. Two sounds sit side by side. Three or four become a row of lips. Use none when the point is gluing words, a sleeping letter, claps or the tune; a card with no picture sets its line larger. The picture is a face cut down the middle, looking left, with the lips from the front beside it when they matter (redrawn Dec 22, 2026).
- **Every phrase needs its `respelling`, for the whole phrase.** Bardia, on Dec 24, 2026: “What happened also on the phonetic spellings. Those were very helpful in helping me pronounce.” They had been cut to the part in bold on Dec 19, and the extra French lessons never had any.
- The clip has to do what the line says. “Skip the e” needs a clip with no e in it. Check the sound itself, because the sound recognizer learned from a dictionary and often reports what should be there: in Dec 2026 it passed a “maintenant” with three claps.

`tools/publish_lesson.py` refuses a lesson with longer lines or with those words in them.

The words the cards and pictures share, so a new card sounds like the rest:

| the sound | what the app calls it |
|---|---|
| nose vowels | “out your nose,” “no N” |
| u, ou | whistle lips (say “ee,” say “oo”) |
| eu in peu, eu in peur, e in le | kiss lips, round lips, round lips |
| ô and on | tiny O |
| é, i, in | smile |
| a | open wide |
| the throat R | a tiny gargle that hums, or a gargle that is just air |
| Spanish r and rr | one quick tap, a little motor |
| j in Spanish, kh in Farsi | scratchy air |
| linking | glue them, jump over |
| silent letters | hide it, skip it, it’s asleep |
| syllables, stress | claps, the loud clap |
| the catch in Farsi | a tiny stop, like “uh-oh” |
| doubled letters | hold it a bit |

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
6. Cut the clips: `pip install --break-system-packages faster-whisper rapidfuzz numpy` if needed, then `python3 tools/add_audio.py lesson.json "Dialogue N.mp3" lesson-with-audio.json`. Then give every card that still has no clip a computer-voice model, because the phone's own voice is unreliable in the installed app: `pip install --break-system-packages piper-tts` (and the packages at the top of REVIEW.md, so the tool can choose the best of several takes), run `python3 tools/voice.py --show lesson-with-audio.json`, read every line it prints, correct wrong readings in `tools/voice_fixes.json` (the tool's header explains how), and run `python3 tools/voice.py lesson-with-audio.json lesson-with-audio.json`. The tool skips any card that already has a clip, so when you add a fix for a phrase that was voiced earlier, delete that card’s `audio` and `voice` first or the old reading stays. Those cards are marked `"voice": "computer"`, and the app says “Computer voice” on them. The same step applies whenever phrases are added to `fr-more-practice` or `fr-beyond`. The teacher's clips are never replaced.
7. Upload `lesson-with-audio.json` to the Drive folder as `lesson-<lesson id>.json` and add the italki lesson id to `processed.txt`.
8. Publish: `python3 tools/publish_lesson.py lesson-with-audio.json`, then commit and push to both `main` and `gh-pages`. Bump nothing else.
9. Send Bardia one short message: the lesson title, how many phrases, and that they're in the app.

## How the app chooses what to practice

The app schedules by sound (the `tags`), with a fixed number of phrases a day. Each sound comes back on its own spaced schedule, sooner after a miss, and each time the app picks phrases that have not been said lately. So every sound needs several phrases. Lessons have a `tier`, set once at the top of the lesson file:

- `1`, the default: a lesson from a teacher. These come first, and a new sound is always met in the teacher's own phrases.
- `2`: new phrases for sounds the teacher has already taught. There is one such lesson, `fr-more-practice` (`lesson-fr-more-practice.json` in the Drive folder).
- `3`: common trouble spots the teacher has not covered, `fr-beyond` (`lesson-fr-beyond.json`). The app opens these only after the sounds from tier 1 are well learned.

When a new teacher lesson introduces a sound tag that `fr-more-practice` does not have yet, add five new phrases for that sound to `fr-more-practice` and publish it again in the same run. Each is an everyday phrase that uses the same rule in different words, with the target letters marked, a one-line English meaning in `hint` (meaning, then “ — ”, then the catch), `steps`, `detail`, `mouth`, and one tag. Write `tts` as plain French with normal punctuation, and give it a computer-voice clip as in step 6. Keep every existing card id. Drive files cannot be overwritten through the connector, so rename the old file to `superseded-…` and upload the new one under the original name.

## Real voices for the extra phrases

Since Dec 8, 2026, the extra lessons (`fr-more-practice`, `fr-beyond`) also hold phrases read by native speakers, marked `"voice": "real"` with a `credit` line (speaker, site, licence) and a `source` link. Settings lists every speaker with the licence under “Who reads the phrases.” They come from Tatoeba sentences with openly licensed audio (CC BY, CC BY-SA or CC BY-NC; never audio with no licence), limited to short sentences whose every word is common in film subtitles (Lexique 4, at least 5 per million). Each one was checked with the French sound recognizer from `tools/listen.py`: a clip was kept only if no sound in it was flagged against the written sentence. When the app picks extra phrases for a sound, a real voice comes before a computer voice. The teacher's phrases still come first.

Since Dec 8, 2026, at Bardia’s request, every French day has the R. Since Dec 19 a French day holds a new hard word (`r-long` or `fr-hard`); one phrase tagged both `voiced-r` and `voiceless-r`, which sets a humming R beside a breathy one; a hard word that has come round again; and then the sounds from Lucas’s lessons. Until he has met the four rule cards tagged `r-between`, `r-start`, `r-end` and `r-before`, the next of them comes on a day when no word is due, or takes turns with the new words, so a word that is due is never put off for a rule. Their phrases come on days when no word is due and the rules are done. At least six in ten phrases of the day are Lucas’s own (tier 1), so five of eight. Sounds that have a phrase of his Bardia has never said come right after the ones that are due, so a new lesson comes up quickly, and no phrase comes back within ten days unless he missed its sound or the day can’t be filled. A Spanish day has a new word, a returning one, and a phrase with the single or the rolled r; a Farsi day has a new word and a returning one, or two new ones when none is due. On a day too short for both, rules, returning words and new words take turns. When three or more words are waiting for their first return, they go before new ones, so a word really does come back about a week after he first says it. The `real-r-contrast-*` phrases in `fr-more-practice` are real recordings from Tatoeba made for this.

Lingua Libre (France-based speakers only) also has single-word recordings that would replace the computer voice on nine rule cards in `fr-beyond`. Wikimedia's file server refused downloads from the build machine on Dec 8, so those cards still use the computer voice.

## Hard words and the R (Dec 18, 2026)

Bardia asked the app to “focus also on the r in general,” beyond humming against breathy, in words like récupérer and in “those kinds of words.” Later that night he asked for “other ones that English speakers normally struggle with across all three languages,” and to “make this all tight so I don’t have a billion cards and I’m still incorporating Lucas lessons as well.” So each language has one short list of hard words, and Lucas’s lessons fill most of a French day.

**Each word has its own calendar.** It is kept on the card’s progress (`wi`, the days until it returns, `wd`, the date, and `wx`, whether he asked for more practice), not on the sounds. “Next phrase” brings a word back after 6, 15, 38 and then 90 days. “More of this” brings it back at the end of the same day and on the next day of practice. The “Hard words” screen shows every word with its phrase, four dots for how far it has come, and its next date; practicing from there moves the word’s calendar and leaves the day’s plan alone.

**Keep the lists short.** French has 24 hard words, Spanish 15 and Farsi 24. When you add a word, take one out. To retire a card, leave it out of the lesson file and publish the lesson again: devices that already have it keep it for his notes and recordings (`rest`) and never plan it again. To bring it back, put it back under the same id.

- `fr-r-everywhere` (“Hard French words and the R,” `lesson-fr-r-everywhere.json` in the Drive folder, tier 2, 36 cards). Twelve hard words with the R (tag `r-long`: récupérer, réparer, restaurant, rencontrer, rembourser, ordinateur, propriétaire, procureur, mourir de rire, rafraîchir, remercier, serrurier) alternate with twelve others (tag `fr-hard`: écureuil, feuille, chirurgien, pluie, fauteuil, jurisprudence, grenouille, œil, pneu, brouillard, arbre, gueule de bois). The others also carry the tag of a sound Lucas marked (`eu-contrasts`, `u-ou-ui`, `ien` …), so they count as practice of it. Four rule cards and eight short phrases sort the R by where it sits (`r-between`, `r-start`, `r-end`, `r-before`). The first version, with 75 cards, is in the Drive folder as `superseded-v1-lesson-fr-r-everywhere.json`.
- `es-r-words` (“Hard Spanish words,” `lesson-es-r-words.json`, tier 1, tag `es-long-r`): one rule card and 15 words, all with an r in them, from recuperar and aeropuerto to murciélago, vergüenza and desafortunadamente.
- Farsi’s list is in `fa-more-practice`: eighteen of the long words from Dec 10 and six new ones (ghahve, taghriban, shoghl, khoshhâlam, vahshatnâk, mostaghim), tagged `fa-long`, `fa-long-clusters` or `fa-long-catch`.

Most of the French and Spanish words come from published lists of words English speakers find hard (French Today, Connexion, BaseLang, FluentU). The rest, and nearly all of the Farsi ones, were chosen for the same kinds of sounds. A word was kept only when an openly licensed native recording in a short, ordinary sentence passed the checks. French clips come from Tatoeba and Mozilla Common Voice 17 (CC0), trimmed and loudness-matched; speech recognition and the French sound recognizer had to hear them as written, and the F3 measurement had to put their R’s at the back of the mouth. Spanish clips are arh’s from Tatoeba, used exactly as recorded because of their licence. Farsi clips are from Common Voice 17, and the Persian letter recognizer had to write each one down exactly.

**The French computer voice is siwis (Dec 19, 2026).** Every phrase that a computer reads was read again by the Piper voice fr_FR-siwis-medium. On about twenty of the 220 clips the voice before it, tom, missed the very thing the card teaches: R’s that should hum and didn’t, “plein” with no nose in it, “chose” with no z, “en fait” with no t, a third clap in “maintenant,” and questions that went down at the end. `tools/voice.py` now reads each phrase many times and keeps the take the recognizer hears best and whose R’s hum where they should. Two clips by people were replaced for the same reason: a Tatoeba speaker who glued “les haricots,” and one line of the Paris dialogue where the recording says “château” and the text says “tableau.”

Long words build up from the end. The French pieces are read by siwis too. Each piece was generated several times and the take the recognizer heard correctly was kept, so two pieces of one word can sound a little different. The Spanish pieces are read by es_ES-sharvard-medium. That voice misreads single words, so it says “se dice” and then the word; a take was kept only when the Spanish recognizer heard the whole phrase as written, and every piece of the word was cut from that one take. The Farsi pieces are cut from the native recording. None of this was checked by ear: if Bardia says a piece sounds wrong, redo that word.

Spanish came back with this lesson, after its pause on Dec 12. The Spanish r comes easier to him than the French one, so it gets about two minutes every other day from Dec 20, 2026, and practices only the r: the planner uses the tags `es-long-r`, `es-tap` and `es-trill` and leaves the other Spanish sounds out. “All the Spanish sounds,” in Settings, brings them back. A new Spanish lesson whose tags are not about the r stays out of his days until that switch is on, so tell him if you publish one.

## The Spanish lesson

Spanish has no teacher's lessons yet. Its practice is one lesson, `es-hard-sounds` (“Hard Spanish sounds,” `lesson-es-hard-sounds.json` in the Drive folder), with `"lang": "es"`. It was written on Dec 9, 2026 around the sounds English speakers find hardest. Tier 1, the first wave, covers clean vowels, the single r, the rolled rr, the soft d, b and g, p, t and k without a puff, the Spanish j, stress, linking, two vowels in one beat, and the clear l. Each sound has a rule card and four phrases, and tier 2 adds three more phrases per sound. Tier 3 opens once those are solid and covers the silent h, que, qui, gue and gui, ñ with ll and y, n before b, p and m, question melody, and c, z and s.

Every phrase is a Tatoeba sentence with a native recording: arh, from Spain (CC BY-NC-ND 3.0, so his clips are used exactly as recorded, never trimmed or levelled), and marcelostockle, from Chile (CC BY-NC 4.0, trimmed and loudness-matched). The speakers and the licence are in Settings, under “Who reads the phrases.” The sentences are short and use only common words (wordfreq Zipf 4 or higher), and each clip was checked with the Spanish sound recognizer and speech recognition; six clips the recognizer doubted on the card's own sound were replaced. Rule cards are read by the Piper voice es_ES-sharvard-medium, which misread the fewest isolated words of the five Spanish Piper voices tested. It is from Spain, like arh, so c and z come out as “th”; the c, z and s card says so and uses the speaker from Chile for its phrases. Since Dec 19 the rule card about question tunes is read by es_MX-ald-medium and “¿Cómo va?” by es_MX-claude-high, because the old clips went the wrong way at the end.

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
| `examples` | rules only: the example words, with the same focus marks, split by “ · ”, and by “vs.” between two groups the rule sets against each other. `respelling` has to follow them word for word with the same splits, because the new practice screen puts each word over its own sounds (`pairsOf`). If the two don't line up it falls back to one long line |
| `tts` | exactly what should be heard. Phrases: the phrase. Rules: the example words separated by commas. This is also what `add_audio.py` looks for in the recording. |
| `respelling` | how the whole phrase sounds, spelled for an English reader. The app shows all of it, with the part in `<b>` in the language’s color. A “?” after it puts what the letters mean in place of the picture until he taps it again. Write it with the target part (French) or the loud claps (Spanish) in `<b>`: `bRa·vô, <b>sè·tün</b> trè bèl pro·fè·syohⁿ`. In French, spell every sound the same way in every lesson: `uh` the e of le, `œ` the eu of peur, `ø` the eu of peu, `ü` the u of tu, `oo` ou, `zh` j, `é è ô` as in French, and `ehⁿ ahⁿ ohⁿ uhⁿ` the nose vowels. A capital `R` hums; a small `r` is the breathy one, after p, t, k or f. The app writes those meanings itself. It draws `↗` and `↘`, voice up and voice down, as small arrows |
| `ipa` | optional: IPA between slashes. Not shown |
| `hint` | one line: what the sentence means, and the one thing to listen for |
| `steps` | a list with exactly one line, ten words at most: the one thing to do, in words a five-year-old knows (see the top of this file). Mark French, Spanish or Farsi words with `<b>`, and show gluing with the spelling split by dots, as in `<b>pou·ren·fants</b>` |
| `detail` | the fuller teaching, as a list of plain sentences: what links, what is silent, what the teacher marked, the English habit to avoid. The app never shows it; Claude uses it when it listens |
| `mouth` | the picture: one to four sounds, each `"pose:label"`. The label is the word or letters the sound comes from, taken from this phrase and 17 characters at most: `["u:une", "un:un"]`. Leave it empty when the point is gluing, a sleeping letter, claps or the tune. Poses are listed below |
| `cue`, `contrast`, `note` | optional notes for Claude. Not shown |
| `tags` | one or more sound tags from the list below |
| `build` | optional, phrases only: a long word built up from its end, as a list of pieces `{ "t": plain text, "r": the piece split into syllables with the stressed one in `<b>`, "audio": a data URI }`, shortest first and ending with the whole word. The card then opens with a build-up step before Listen. The last piece is also what “Hear just the word” plays. |
| `buildVoice` | optional: `"computer"` when the pieces are read by a computer voice and the phrase by a person; the card says so. |

At the top of a lesson file, `teacher` (optional) names who gave it, for the Today screen (“From Lucas: 5 phrases”). A teacher’s lesson without it counts as Lucas’s.

Allowed markup in text fields: `<b> <i> <u> <em> <strong> <br>` and `<span class="focus">`. Anything else is dropped by the app.

Sound tags, with the names the app gives them when it offers extra practice: `nasals` Nose sounds, `oral-nasal-contrast` Nose or mouth sounds, `voiced-r` The R that hums, `voiceless-r` The airy R, `clusters` R stuck to another letter, `u-ou-ui` U and OU, `e-contrasts` É, È and E, `closed-e` É that stays still, `eu-contrasts` EU, `o-contrasts` Big O and tiny O, `au-o` AU and EAU, `oral-a` Big open A, `liaison` Gluing words, `linking` Running words together, `forbidden-liaison` Where not to glue, `mute-h` The sleepy H, `silent-letters` Sleepy letters, `silent-e` The E that disappears, `zh-sh-dj` J and CH, `hard-g` Hard G, `gn` GN, `ien` The -IEN ending, `ille-exception` The -ILLE ending, `careful-consonants` Last letters you say, `fait-t` The T in “fait”, `rhythm` Even claps, `intonation` Voice up, voice down, `r-between` R in the middle, `r-start` R at the start, `r-end` R at the end, `r-before` R before another letter, `r-long` Hard words with the R, `fr-hard` Hard words. A new tag is fine when none fits: give it a label in `tagLabels`, in the same plain words. The tune drawing after a recording shows only on cards tagged `intonation` (or `es-intonation`).

Mouth poses (the app draws the picture for each from `POSES` in `index.html`, where each sound has its jaw, lips and tongue and its own few words; the `rx` and `at` numbers there are left from the old drawing and do nothing now): vowels `a` (bright a), `i`, `y` (the quick “y” sound at the end of famille and travail), `e` (é), `eh` (è), `le` (the e of le, je), `eu` (peu), `eur` (peur), `u` (French u), `ou`, `o` (closed ô, au, eau), `oh` (open o, as in sport, comme); nose vowels `an` (an, en), `in` (in, ain, -ien), `on`, `un`; consonants `r` (the R that hums), `rx` (the airy r after p, t, f), `rg` (an R on a card where humming isn’t the point, so the picture doesn’t say), `l`, `n`, `d`, `t`, `zh` (French j), `sh` (French ch), `z`, `gn`, `g` (hard g), `v`, `b`, `m`. An unknown pose is ignored.

Write English in American spelling with curly quotes. Look at `lesson-fr-julien-et-sophie.json` in the Drive folder for the house style.

## The Anki deck (Dec 24, 2026)

Bardia, that evening: “Make the focus on French with a little Spanish. And integrate it into Anki please.” Claude built a deck of the same phrases, 🎙️ Pronounce, and when he saw it he said: “no the app is better.” **So the app is the home of his pronunciation practice, Daily's step keeps pointing at it, and the deck is a spare.** Don't rebuild it after a lesson and don't send it again unless he asks. What follows is for that day.

`python3 tools/anki_deck.py LESSONS_DIR Pronounce.apkg` builds it. LESSONS_DIR is a private folder holding the `lesson-*.json` files, `anki-only-fr-r-more.json` and `anki-sounds.json`, all kept in the Drive folder above. The card’s look and script are in `tools/anki/`, and the mouth pictures come straight out of `index.html`.

- **A card is a sound, not a phrase.** It shows a different phrase each time it comes up. He had left Anki for this on Dec 5 because it kept repeating the same card, so never make a card with one phrase in it.
- **`anki-sounds.json` says which phrases a sound goes through,** the teacher’s own first, then real voices, then the computer’s. A phrase belongs to one sound only, the one its line is about. The order of the sounds is the order they first come up: an R sound every day, a sound from Lucas’s lessons beside it, Spanish every other day, and the sounds no lesson has touched last.
- **After a new lesson,** put each of its phrases at the front of the sound it belongs to, add a sound only if none fits, build the file again and test it by opening it in a clean collection. A `key` never changes, because it is how Anki knows a card it already has: opening the new file updates the cards and keeps their review dates.
- He doesn’t like handling files. Send a new one when a whole lesson has been added, not for a small change.
- **The deck’s name matters.** His Anki timer counts a deck as French or Spanish minutes when its name has that word in it or “pronunci,” so the name has none of them.
- The file carries its own settings: three new sounds a day, and nothing that turns a card over by itself. Anki takes them only if “Import any deck presets” is on when the file is opened.
- `anki-only-fr-r-more.json` in Drive is only for this deck, so never publish it to the app: 45 more phrases with the French R, cut from the app on Dec 19 to keep its list short. Here they add variety without adding cards.

## Adding a device

Bardia shows the device's screen; the app prints a device code. Run `python3 tools/add_device.py "<code>" "<label>"`, then re-run `tools/publish_lesson.py` on every `lesson-*.json` from the Drive folder so the new device can open them, and push to `main` and `gh-pages`.

## The R listening warm-up

Each day starts with a short listening round before the phrases: eight clips of French speakers, each with one R, and Bardia taps whether the R hums or is only a breath. A miss brings one more of the same kind in another voice, and missed clips come back first the next day. The clips are in `ear/` (public, from Tatoeba, credited in `ear/CREDITS.md`) and listed in `ear/r.json`. They were chosen in Dec 2026 from five French speakers on Tatoeba whose recordings carry a licence: one-R sentences of six words or fewer, where the R comes before a vowel and either right after p, t, k or f (breathy) or after a vowel or a voiced sound (humming). Each clip passed the French recognizer with no flag, and Praat confirmed the R was clearly voiced (humming) or clearly voiceless (breathy). New clips, for example from Lingua Libre, should pass the same checks.

### The two R's, explained (Dec 25, 2026, app 2.6)

Bardia, that afternoon: “I still don't understand the difference between hummed and airy r.” It was the third time. A guide from Dec 10 and a shorter one from Dec 19 had described each R in words and played six words that had nothing in common, so he couldn't tell what to listen for. The lesson that replaced them (`vEarGuide` in `index.html`) goes one step at a time:

1. **Two sounds he already makes.** V hums and F is just air, with the same mouth. He holds each one with a hand on his throat.
2. **The French R does both.** *vrai* and *frais*, said by one speaker, each whole and then from the R on. Farsi has the same pair, gh in ghazâ and kh in khub, and he grew up hearing it.
3. **The R copies the letter before it.** P, T, C or F before it: just air. Anything else: it hums. Three rhyming pairs, one speaker each: vrai and frais, droit and trois, gris and prix.
4. **Now he tries.** He holds vvvv, ffff, an R that hums and an R that's air, and the screen draws a wave for a hum and scratches for air as he makes them. It listens for a voice and nothing else, so it can't say whether an R was a good one. Nothing is recorded.

The first round after 2.6 opens the whole lesson. Later rounds open on step 3 alone, until he turns that off. “Show me the two R’s,” on every question, and “What’s the difference?” on the French R page open it from the start. Keep the words the same everywhere: an R **hums** or is **just air**.

When he saw it he said: “I’m just very confused bc they sound the same.” They nearly do, and French treats them as one R: no word depends on the difference, because the letter before it already tells the words apart. So the second step says so and sends him to his throat, and nothing in the app should suggest that he has to hear it in order to speak well.

**From the R on.** An R lasts less than a tenth of a second, and in a whole sentence he couldn't find it. So each clip of the round also has a cut that starts right at the R and is said twice (`cut` in `ear/r.json`, files in `ear/cut/`). It is the same recording with the front taken off, never stretched or made up; versions with a stretched R were tried, and the recognizer stopped hearing an R in them. A clip got a cut only when the French recognizer still heard an R at its start and the first 45 ms measured as voiced (humming) or voiceless (just air). That left 149 of 169, and rounds use only those. The other 20 stay in the file for his past answers. None of this was checked by ear.

**The rule holds in his lessons.** In his teacher's own clips, all 26 R's right after p, t, k or f have no voice. An R that comes *before* p, t, k, f or s can go either way: it hums in the clips of carte and merci, and it is just air in Lucas's parfois and in one of the clips of université. Never write a card that claims one or the other for such an R without measuring its clip. The card for parfois used to spell a humming R beside a picture that said “no hum”; since Dec 25 all of it says just air, as on the recording.
