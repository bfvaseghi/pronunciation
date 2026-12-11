# Speak

Speak checks spoken sentences from Bardia’s language books.  The book opens it with a sitting’s sentences in the link’s fragment (the part after `#`), which the browser keeps on the device.  This folder holds no course text.  Whisper recognizes the speech in the browser and sends no audio anywhere; the browser’s own recognizer, used for Spanish and French, works like the device’s dictation.

Open-source parts:

- Spanish and French listen with the browser’s own speech recognizer where it has one (Apple’s, in Safari on an iPhone or a Mac).  That recognizer belongs to the device’s maker and may send the audio to them, as dictation does.  Where it is missing or refuses, Speak falls back to Whisper.
- Whisper, OpenAI’s speech recognizer (MIT).  Spanish uses `onnx-community/whisper-base`, and French uses `onnx-community/whisper-small`, as the fallback.  Persian uses `mehrshadjavid/whisper-large-v3-turbo-persian-ONNX`, an ONNX export of `givia/whisper-large-v3-turbo-persian` (CC BY 4.0), on a device whose graphics chip can run it, and `armantee/whisper-base-persian-onnx` (Apache 2.0), an ONNX export of `C1Tech/whisper_base_persian`, elsewhere.  They download from Hugging Face the first time and stay in the browser’s cache.
- Transformers.js 3.8.1 by Hugging Face (Apache 2.0), loaded from jsDelivr, which runs the models with ONNX Runtime Web.
- coi-serviceworker 0.1.7 by Guido Zuidhof (MIT), which makes the page cross-origin isolated on GitHub Pages so the recognizer can use several threads.
- Fraunces, Hanken Grotesk, Source Serif 4, and Vazirmatn from Google Fonts (SIL Open Font License).

`grade.js` lines up the recognized words with the sentence.  A word counts when it sounds the same, so French silent endings, Spanish h, b, and v, and Persian letters that share a sound are not held against the speaker.  A Persian line passes with about seven words in ten heard right.  A Spanish or French line of four words or more may lose one dropped or misheard word, but never a wrong form of the right word.
