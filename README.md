# Pronunciation

A small web app for pronunciation practice in French and Spanish. It plays a model of each phrase, records you saying it, lets you play each one, and brings each sound back on a schedule.

The home screen shows the day's plan: how many phrases to practice, about how long that takes, and one Start button. Each phrase runs in three steps (listen, say it, compare), and the learner then taps "Next phrase" or asks for more practice on the sound. There is nothing to grade: Claude listens to the recordings and sends notes back. A row of seven days shows which days had practice. Phrases that gave trouble are collected under "Play for your teacher" with the latest recording of each. Settings holds the number of new phrases a day, the list of lessons, and a backup file.

French and Spanish are two separate practices in the same app, with a switch at the top of the home screen. Each has its own phrases, sound schedule, day plan, clock, row of days and notes from Claude. French comes every day and Spanish every other day, counted from Dec 10, 2026 (Hobbies counts the same days). The app opens on the one that still has phrases left today, French first, and on a Spanish day the end of the French practice leads straight into Spanish with one tap. On a Spanish day off, the Spanish side says when the next one is and offers “Practice anyway.” A link ending in `#fr` or `#es`, as Hobbies' Open links do, opens that language. Spanish sound tags start with `es-`, so the two schedules never mix. The French R warm-up and the daily R phrases are French only.

The day is sized in minutes, the way Anki's limits are: Settings holds each language's minutes a day (six for French, which matches Hobbies; six for Spanish by default), and the app fits as many phrases as his own pace over the last two weeks allows, keeping a minute for the French R warm-up. A clock at the right end of the progress bar counts today's minutes, like the clock in the grammar books. It runs only on the practice screens, pauses after 90 seconds with no touch or sound, turns green with a check at the day's minutes and says so once, and keeps counting. Two taps reset it. It starts again when the practice day turns over at 4 a.m. and keeps time on each device separately.

After each recording, phrase cards draw a melody line: the model's pitch in blue and the learner's in pink, each in semitones around the speaker's own middle pitch. It runs on the device with Pitchy (MIT licence), bundled in `vendor/pitchy.js` so it works offline (`vendor/CREDITS.md`).

Practice is scheduled by sound. Each sound returns on its own spaced schedule, and each visit uses phrases that have not been said lately, so a rule is practiced in new words instead of on one repeated card. A teacher's lessons come first, then extra phrases for the same sounds, then other common trouble spots once the lesson sounds are well learned.

After practice, “Send my recordings to Claude” bundles the new recordings, French and Spanish together, into one file, with each recording's language. `tools/listen.py` compares each one with the model clip using speech recognition and sound measurements in that language, and the notes written from that evidence are published back into the app (see `REVIEW.md`).

The app's code holds no phrases. Lessons (phrases and their recordings) sit in `packs/` in encrypted form, because this site is public, and each lesson has its own random key. No shared code or password is involved. Each device makes its own key pair and shows a device code, its public key. Registering it (`tools/add_device.py`) and publishing (`tools/publish_lesson.py`) puts a copy of each lesson key in `keys/<device id>.json` that only that device can open. The app checks `packs/index.json` each time it opens and loads anything new. Progress and the learner's own recordings stay on the device and are never uploaded.

How lessons are made from italki classes, and how the Spanish lesson was made, is in [LESSONS.md](LESSONS.md).

The app is a single page, `index.html`, with a small service worker (`sw.js`) so it opens without a connection. It is published with GitHub Pages from the `gh-pages` branch.

Raise the version in `version.json` and `APP_V` in `index.html` together when the app itself changes, so open copies reload.

## Speak

`speak/` is a separate page for the grammar books (Gramática Abierta, Grammaire Ouverte, and Hamzabân).  Each sitting in a book ends with a Speak card that opens `speak/` with that sitting’s sentences in the link’s fragment, so the folder holds no course text.  You tap the microphone, say the sentence, and the page marks every word right or wrong.  It runs Whisper in the browser, so no recording leaves the device.  Credits and licences are in `speak/CREDITS.md`.  It does not touch the pronunciation app, its service worker, or `version.json`.
