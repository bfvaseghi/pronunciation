# Pronunciation

A small web app for pronunciation practice. It plays a model of each phrase, records you saying it, lets you play each one, and brings each sound back on a schedule.

The home screen shows the day's plan: how many phrases to practice, about how long that takes, and one Start button. Each phrase runs in three steps (listen, say it, compare), and the learner then taps "Next phrase" or asks for more practice on the sound. There is nothing to grade: Claude listens to the recordings and sends notes back. A row of seven days shows which days had practice. Phrases that gave trouble are collected under "Play for your teacher" with the latest recording of each. Settings holds the number of new phrases a day, the list of lessons, and a backup file.

Practice is scheduled by sound. Each sound returns on its own spaced schedule, and each visit uses phrases that have not been said lately, so a rule is practiced in new words instead of on one repeated card. A teacher's lessons come first, then extra phrases for the same sounds, then other common trouble spots once the lesson sounds are well learned.

After practice, “Send my recordings to Claude” bundles the new recordings into one file. `tools/listen.py` compares each one with the teacher's clip using speech recognition and sound measurements, and the notes written from that evidence are published back into the app (see `REVIEW.md`).

The app's code holds no phrases. Lessons (phrases and their recordings) sit in `packs/` in encrypted form, because this site is public, and each lesson has its own random key. No shared code or password is involved. Each device makes its own key pair and shows a device code, its public key. Registering it (`tools/add_device.py`) and publishing (`tools/publish_lesson.py`) puts a copy of each lesson key in `keys/<device id>.json` that only that device can open. The app checks `packs/index.json` each time it opens and loads anything new. Progress and the learner's own recordings stay on the device and are never uploaded.

How lessons are made from italki classes is in [LESSONS.md](LESSONS.md).

The app is a single page, `index.html`, with a small service worker (`sw.js`) so it opens without a connection. It is published with GitHub Pages from the `gh-pages` branch.

Raise the version in `version.json` and `APP_V` in `index.html` together when the app itself changes, so open copies reload.

## Speak

`speak/` is a separate page for the grammar books (Gramática Abierta, Grammaire Ouverte, and Hamzabân).  Each sitting in a book ends with a Speak card that opens `speak/` with that sitting’s sentences in the link’s fragment, so the folder holds no course text.  You tap the microphone, say the sentence, and the page marks every word right or wrong.  It runs Whisper in the browser, so no recording leaves the device.  Credits and licences are in `speak/CREDITS.md`.  It does not touch the pronunciation app, its service worker, or `version.json`.
