# Pronunciation

A small web app for pronunciation practice. It plays a model of each phrase, records you saying it, plays the two back to back, and schedules the phrase again according to the grade you give yourself.

- **Today** runs the daily session: reviews that are due plus a few new phrases.
- **Sounds** groups phrases by the sound they train, for free practice.
- **For my lesson** lists the phrases graded "Again" or "Hard", with the latest recording of each.
- **Lessons** shows the lessons on the device, checks for new ones, changes the number of new phrases a day, and saves a backup file.

The app's code holds no phrases. Lessons (phrases and their recordings) sit in `packs/` in encrypted form, because this site is public. Each device unlocks them with a setup code entered once, which is never stored in this repository. After that, the app checks `packs/index.json` each time it opens and loads anything new. Progress and the learner's own recordings stay in the browser's storage on the device and are never uploaded.

To publish a lesson, encrypt its JSON file with `tools/encrypt_pack.py`, add it to `packs/index.json`, and push. Raising a file's `rev` makes devices fetch it again; progress on existing phrases is kept.

The app is a single page, `index.html`, with a small service worker (`sw.js`) so it opens without a connection. It is published with GitHub Pages from the `gh-pages` branch.
