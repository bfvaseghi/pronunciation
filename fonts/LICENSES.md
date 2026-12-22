# Typefaces

These three typefaces are kept in the app so it looks the same without a connection. Each is licensed under the SIL Open Font License, Version 1.1 (https://openfontlicense.org).

- `jost.woff2`: Jost, Copyright 2020 The Jost Project Authors (https://github.com/indestructible-type/Jost). The app's own words. Daily and Stopwatch use it too.
- `newsreader.woff2`: Newsreader, Copyright 2020 The Newsreader Project Authors (https://github.com/productiontype/Newsreader). The phrases.
- `vazirmatn.woff2`: Vazirmatn, Copyright 2015 The Vazirmatn Project Authors (https://github.com/rastikerdar/vazirmatn). The Persian script.

## How they were made

They come from the npm packages `@fontsource-variable/jost`, `@fontsource-variable/newsreader` and `@fontsource-variable/vazirmatn`, version 5.3.1, cut down with fontTools (`fontTools.subset`, and `fontTools.varLib.instancer` to keep weights 400 to 700 and drop the other axes).

- Jost and Newsreader keep U+0020–007E, U+00A0–00FF, ı Œ œ, the dashes – —, the curly quotes, • … ‹ › and −. Newsreader also has ʼ.
- Vazirmatn is one weight and keeps the Arabic and Persian letters, digits and marks, U+0600–06FF, with U+200C and U+200D.

A letter outside those sets still shows, in one of the phone's own typefaces. If a new language or lesson needs one often, cut the typeface again from the same package with that letter added, and raise `CACHE` in `sw.js`.
