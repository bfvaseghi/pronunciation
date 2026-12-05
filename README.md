# Pronunciation

A small web app for pronunciation practice. It plays a model of each phrase, records you saying it, plays the two back to back, and schedules the phrase again according to the grade you give yourself.

- **Today** runs the daily session: reviews that are due plus a few new phrases.
- **Sounds** groups phrases by the sound they train, for free practice.
- **For my lesson** lists the phrases graded "Again" or "Hard", with the latest recording of each.
- **Lessons** shows the lessons on the device, checks for new ones, changes the number of new phrases a day, and saves a backup file.

The app's code holds no phrases. Lessons (phrases and their recordings) sit in `packs/` in encrypted form, because this site is public. No shared code or password is involved. Each device makes its own key pair and shows a device code, which is its public key and is not a secret. Registering that code with `tools/add_device.py` writes `keys/<device id>.json`, a copy of the lesson keys that only that device can open. From then on the app checks `packs/index.json` each time it opens and loads anything new. Progress and the learner's own recordings stay in the browser's storage on the device and are never uploaded.

To publish a new lesson: make a new 16-byte lesson key, encrypt the lesson's JSON with `tools/encrypt_pack.py`, wrap the new key for every device in `keys/devices.json` (append it to each `keys/<device id>.json`), list the file in `packs/index.json` with that key's id, and push to `main` and `gh-pages`. Raising a file's `rev` makes devices fetch it again; progress on existing phrases is kept. Raise the version in `version.json` and `APP_V` in `index.html` together when the app itself changes, so open copies reload.

The app is a single page, `index.html`, with a small service worker (`sw.js`) so it opens without a connection. It is published with GitHub Pages from the `gh-pages` branch.
