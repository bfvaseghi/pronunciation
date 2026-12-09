# Speak

Speak checks spoken sentences from Bardia’s language books.  The book opens it with a sitting’s sentences in the link’s fragment (the part after `#`), which the browser keeps on the device.  This folder holds no course text.  The page records in the browser, recognizes the speech in the browser, and sends no audio anywhere.

Open-source parts:

- Whisper, OpenAI’s speech recognizer (MIT).  Spanish uses `onnx-community/whisper-base`, and French uses `onnx-community/whisper-small`.  Persian uses `armantee/whisper-base-persian-onnx` (Apache 2.0), an ONNX export of `C1Tech/whisper_base_persian`.  Both download from Hugging Face the first time and stay in the browser’s cache.
- Transformers.js 3.8.1 by Hugging Face (Apache 2.0), loaded from jsDelivr, which runs the models with ONNX Runtime Web.
- coi-serviceworker 0.1.7 by Guido Zuidhof (MIT), which makes the page cross-origin isolated on GitHub Pages so the recognizer can use several threads.
- Fraunces, Hanken Grotesk, Source Serif 4, and Vazirmatn from Google Fonts (SIL Open Font License).

`grade.js` lines up the recognized words with the sentence.  A word counts when it sounds the same, so French silent endings, Spanish h, b, and v, and Persian letters that share a sound are not held against the speaker.  A Persian line may lose one word in eight to the recognizer and still pass.
