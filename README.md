# Pronunciation

A small web app for pronunciation practice. It plays a model of each phrase, records you saying it, plays the two back to back, and schedules the phrase again according to the grade you give yourself.

- **Today** runs the daily session: reviews that are due plus a few new phrases.
- **Sounds** groups phrases by the sound they train, for free practice.
- **For my lesson** lists the phrases graded "Again" or "Hard", with the latest recording of each.
- **Lessons** adds lesson packs, changes the number of new phrases a day, and saves a backup file.

The app holds no phrases of its own. Phrases and their recordings arrive in a lesson pack, a JSON file chosen on the device. Phrases, progress, and recordings stay in the browser's storage on that device and are never uploaded.

The app is a single page, `index.html`, with a small service worker (`sw.js`) so it opens without a connection. It is published with GitHub Pages from the `gh-pages` branch.
