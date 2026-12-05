# Pronunciation

A small web app for pronunciation practice. It plays a model of each phrase, records you saying it, plays the two back to back, and schedules the phrase again according to the grade you give yourself.

- **Today** runs the daily session: reviews that are due plus a few new phrases.
- **Sounds** groups phrases by the sound they train, for free practice.
- **For my lesson** lists the phrases graded "Again" or "Hard", with the latest recording of each.
- **Lessons** shows the lessons on the device, checks for new ones, changes the number of new phrases a day, and saves a backup file.

The app's code holds no phrases. Lessons (phrases and their recordings) sit in `packs/` in encrypted form, because this site is public, and each lesson has its own random key. No shared code or password is involved. Each device makes its own key pair and shows a device code, its public key. Registering it (`tools/add_device.py`) and publishing (`tools/publish_lesson.py`) puts a copy of each lesson key in `keys/<device id>.json` that only that device can open. The app checks `packs/index.json` each time it opens and loads anything new. Progress and the learner's own recordings stay on the device and are never uploaded.

How lessons are made from italki classes is in [LESSONS.md](LESSONS.md).

The app is a single page, `index.html`, with a small service worker (`sw.js`) so it opens without a connection. It is published with GitHub Pages from the `gh-pages` branch.

Raise the version in `version.json` and `APP_V` in `index.html` together when the app itself changes, so open copies reload.
