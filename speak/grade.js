// Speak: checks what the recognizer heard against the line, word by word.
// A word counts as said when it sounds the same as the line's word.  Spelling that the ear cannot hear does not count against
// you: French silent endings (allé, allée, allés), Spanish h, b and v, and Persian letters that share a sound (س ص ث, ز ذ ض ظ).

const MARKS = /[\u0300-\u036f]/g;
const FA_MARKS = /[\u064b-\u065f\u0670\u0640]/g; // short vowels, shadda, sukun, dagger alef, tatweel
const FA_LETTERS = { "ي": "ی", "ى": "ی", "ئ": "ی", "ك": "ک", "ة": "ه", "ۀ": "ه", "أ": "ا", "إ": "ا", "ٱ": "ا", "ؤ": "و" };
const DIGITS = { "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4", "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9",
  "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4", "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9" };

// Numbers the recognizer may write as digits.
const NUM = {
  es: ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce", "trece", "catorce", "quince",
    "dieciséis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiuno", "veintidós", "veintitrés", "veinticuatro", "veinticinco",
    "veintiséis", "veintisiete", "veintiocho", "veintinueve", "treinta"],
  fr: ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix", "onze", "douze", "treize", "quatorze", "quinze",
    "seize", "dix-sept", "dix-huit", "dix-neuf", "vingt", "vingt et un", "vingt-deux", "vingt-trois", "vingt-quatre", "vingt-cinq",
    "vingt-six", "vingt-sept", "vingt-huit", "vingt-neuf", "trente"],
  fa: ["صفر", "یک", "دو", "سه", "چهار", "پنج", "شش", "هفت", "هشت", "نه", "ده", "یازده", "دوازده", "سیزده", "چهارده", "پانزده",
    "شانزده", "هفده", "هجده", "نوزده", "بیست"]
};
const TENS = {
  es: { 40: "cuarenta", 50: "cincuenta", 60: "sesenta", 70: "setenta", 80: "ochenta", 90: "noventa", 100: "cien", 1000: "mil" },
  fr: { 40: "quarante", 50: "cinquante", 60: "soixante", 70: "soixante-dix", 80: "quatre-vingts", 90: "quatre-vingt-dix", 100: "cent", 1000: "mille" },
  fa: { 30: "سی", 40: "چهل", 50: "پنجاه", 60: "شصت", 70: "هفتاد", 80: "هشتاد", 90: "نود", 100: "صد", 1000: "هزار" }
};
function numberWords(n, lang) {
  if (n < NUM[lang].length) return NUM[lang][n];
  return TENS[lang][n] || String(n);
}

// The words of a text, as they are written (for showing) and as they sound (for comparing).
export function words(text, lang) {
  let s = String(text || "").normalize("NFC");
  if (lang === "fa") {
    s = s.replace(/[\u06f0-\u06f9\u0660-\u0669]/g, (d) => DIGITS[d]).replace(/[يىئكةۀأإٱؤ]/g, (c) => FA_LETTERS[c]);
  }
  s = s.replace(/(\d+)/g, (m) => " " + numberWords(+m, lang) + " ");
  const out = [];
  // A word is a run of letters, with ’ and - inside it; French elisions (j’, l’, qu’) stay with their word.
  const re = lang === "fa" ? /[\u0621-\u063a\u0641-\u065f\u0670-\u06d3\u06d5\u200c\u200d]+|[A-Za-zÀ-ÿ]+/g : /[\p{L}\p{M}]+(?:[’'][\p{L}\p{M}]+)*(?:-[\p{L}\p{M}]+)*/gu;
  let m;
  while ((m = re.exec(s))) {
    const shown = m[0];
    const parts = lang === "fa" ? [shown] : shown.split("-");
    for (const p of parts) if (key(p, lang)) out.push({ shown: parts.length > 1 ? p : shown, key: key(p, lang) });
  }
  return out;
}

// Keys (after the letter folding below) of short spoken words that the 70% rule cannot match to their written forms.
const FA_SPOKEN = { "\u06cc\u0647": "\u06cc\u06a9", "\u0627\u0648\u0646": "\u0627\u0646", "\u0627\u0648\u0646\u0627": "\u0627\u0646\u0647\u0627",
  "\u0627\u06cc\u0646\u0627": "\u0627\u06cc\u0646\u0647\u0627", "\u0631\u0648": "\u0631\u0627", "\u0686\u06cc": "\u0686\u0647" };

// French words that sound the same and that the recognizer mixes up: et and est, ces and ses and c’est, son and sont, on and ont.
// Keys are the word without accents or apostrophes.
const FR_SAME = { et: "e", est: "e", es: "e", ai: "e", ces: "se", ses: "se", cest: "se", sest: "se", sait: "se", sais: "se",
  son: "son", sont: "son", on: "on", ont: "on", mes: "me", mais: "me", met: "me", mets: "me", tes: "te", tait: "te", ou: "ou",
  a: "a", as: "a", la: "la", las: "la", peu: "pe", peut: "pe", peux: "pe", sans: "san", sang: "san", cent: "san", sent: "san" };

// How a word sounds, roughly: enough to tell different words apart, and to forgive spelling the ear cannot hear.
export function key(w, lang) {
  let s = String(w).toLowerCase();
  if (lang === "fa") {
    s = s.replace(FA_MARKS, "").replace(/[\u200c\u200d\s]/g, "").replace(/آ/g, "ا")
      .replace(/[ثص]/g, "س").replace(/[ذضظ]/g, "ز").replace(/ط/g, "ت").replace(/ح/g, "ه").replace(/غ/g, "ق").replace(/[عء]/g, "ا");
    // Short spoken words and their written forms: یه and یک, اون and آن.
    if (FA_SPOKEN[s]) return FA_SPOKEN[s];
    // Spoken and written verb endings: میکنه and میکند, دارن and دارند.
    if (/^(ن?می|ن?دار|هست|نیست|باش|بود)/.test(s)) s = s.replace(/ند$/, "ن").replace(/د$/, "ه");
    // Spoken and written forms that differ by a vowel (Dec 10, 2026): خونه and خانه, نون and نان, میخوام and میخواهم.
    s = s.replace(/خواه/g, "خوا").replace(/خوا/g, "خا").replace(/ون/g, "ان");
    return s;
  }
  s = s.normalize("NFD").replace(MARKS, "").replace(/œ/g, "oe").replace(/æ/g, "ae").replace(/[’']/g, "");
  if (lang === "es") {
    s = s.replace(/^h/, "").replace(/([^c])h/g, "$1").replace(/v/g, "b").replace(/ll/g, "y").replace(/z/g, "s").replace(/c([ei])/g, "s$1");
    s = s.replace(/y$/, "i"); // hay and ahí, muy and mui (Dec 10, 2026)
  } else if (lang === "fr" && FR_SAME[s]) {
    return FR_SAME[s]; // words that sound alike, which the recognizer writes either way (Dec 10, 2026)
  } else if (lang === "fr") {
    // Silent endings: parle, parles, parlent; allé, allée, allés; était, étaient; -er, -ez, -é all sound alike.
    if (s.length > 3) s = s.replace(/ent$/, "");
    s = s.replace(/(ais|ait|aient|ai)$/, "e").replace(/(er|ez|ee|ees|es|e|s|x|t|d|z)$/, "").replace(/e$/, "");
    s = s.replace(/^h/, "").replace(/ph/g, "f").replace(/qu/g, "k").replace(/c([ei])/g, "s$1").replace(/[cq]/g, "k");
    if (!s) s = "e"; // le, ne, de, que keep a trace
  }
  return s;
}

function lev(a, b) {
  if (a === b) return 0;
  const m = a.length, n = b.length;
  if (!m || !n) return m || n;
  let prev = new Array(n + 1), cur = new Array(n + 1);
  for (let j = 0; j <= n; j++) prev[j] = j;
  for (let i = 1; i <= m; i++) {
    cur[0] = i;
    for (let j = 1; j <= n; j++) cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    [prev, cur] = [cur, prev];
  }
  return prev[n];
}
// A Persian word's consonants: the recognizer often writes the long vowels (ا و ی) and a final ه differently from the course.
const bones = (w) => w.replace(/(.)ه$/, "$1").replace(/[اوی]/g, "");
function close(a, b, lang) {
  if (a === b) return true;
  if (lang !== "fa") return false; // Spanish and French: a different sound is a different word
  // Persian spelling varies between colloquial and written forms, and the Persian recognizer is rough, so a word counts when
  // its consonants match, or when it is about two-thirds the same (Dec 10, 2026; it was 70% before).
  const A = bones(a), B = bones(b), L = Math.max(a.length, b.length), LB = Math.max(A.length, B.length);
  if (A && A === B) return true;
  if (L >= 3 && 1 - lev(a, b) / L >= 0.6) return true;
  return LB >= 3 && 1 - lev(A, B) / LB >= 0.67;
}
// Small Persian words that speech swallows or that the recognizer drops: است (often just ـه on the word before), را and رو.
const FA_LIGHT = new Set(["است", "ast", "را", "ra", "ro"]);

// Lines up the line's words with what was heard.  One line word may match two heard words run together or split apart.
// Returns each line word with ok true or false, plus the heard words left over.
export function align(target, heard, lang) {
  const T = target, H = heard, n = T.length, m = H.length;
  const INF = 1e9, cost = [], from = [];
  for (let i = 0; i <= n; i++) { cost.push(new Array(m + 1).fill(INF)); from.push(new Array(m + 1).fill(null)); }
  cost[0][0] = 0;
  for (let i = 0; i <= n; i++) for (let j = 0; j <= m; j++) {
    const c = cost[i][j];
    if (c >= INF) continue;
    const step = (di, dj, add, how) => { if (i + di <= n && j + dj <= m && c + add < cost[i + di][j + dj]) { cost[i + di][j + dj] = c + add; from[i + di][j + dj] = how; } };
    if (i < n && j < m) step(1, 1, close(T[i].key, H[j].key, lang) ? 0 : 1, "pair"); // said, or said wrong
    if (i < n) step(1, 0, lang === "fa" && FA_LIGHT.has(T[i].key) ? 0.1 : 1, "skip"); // a line word not said
    if (j < m) step(0, 1, 0.4, "extra"); // a word said that is not in the line
    if (i < n && j + 1 < m && close(T[i].key, H[j].key + H[j + 1].key, lang)) step(1, 2, 0, "split");
    if (i + 1 < n && j < m && close(T[i].key + T[i + 1].key, H[j].key, lang)) step(2, 1, 0, "joined");
  }
  const out = T.map((w) => ({ shown: w.shown, ok: false })), extra = [];
  let i = n, j = m;
  while (i > 0 || j > 0) {
    const how = from[i][j];
    if (how === "pair") { i--; j--; out[i].ok = close(T[i].key, H[j].key, lang); if (!out[i].ok) out[i].heard = H[j].shown; }
    else if (how === "skip") { i--; if (lang === "fa" && FA_LIGHT.has(T[i].key)) out[i].ok = true; }
    else if (how === "extra") { j--; extra.unshift(H[j].shown); }
    else if (how === "split") { i--; j -= 2; out[i].ok = true; }
    else if (how === "joined") { i -= 2; j--; out[i].ok = out[i + 1].ok = true; }
    else break;
  }
  return { words: out, extra };
}

// The verdict for one try.  answers: the accepted ways to say the line; the best match wins.
export function grade(answers, heardText, lang) {
  const heard = words(heardText, lang);
  let best = null;
  for (const a of [].concat(answers)) {
    const t = words(a, lang);
    if (!t.length) continue;
    const r = align(t, heard, lang);
    const missed = r.words.filter((w) => !w.ok).length;
    const res = { answer: a, words: r.words, extra: r.extra, missed, total: t.length };
    if (!best || missed / t.length < best.missed / best.total) best = res;
  }
  if (!best) return { good: false, words: [], missed: 0, total: 0, heard: heardText };
  if (lang === "fa") {
    // Persian recognition is much rougher, so a Persian line passes with about seven words in ten heard right, and a line of
    // three words or more may always lose one (Dec 10, 2026; it was one word in eight before).
    best.good = best.missed <= Math.max(best.total >= 3 ? 1 : 0, Math.floor(best.total * 0.3));
  } else {
    // Spanish and French (Dec 10, 2026; every word had to be heard before).  The recognizer drops a word now and then, or
    // hears something unrelated, so a line of four words or more may lose one such word, and a line of ten or more two.  A missed
    // short word (de, la, le, en, que) counts half, so a short line may lose one of those.  A wrong form of the right word is
    // never forgiven: hablo for habla, viajaba for viajaría, allons for avons share a beginning or an ending, and that is the
    // grammar the books teach.
    let lost = 0, form = false;
    best.words.forEach((w) => {
      if (w.ok) return;
      if (w.heard) {
        const plainOf = (x) => String(x).toLowerCase().normalize("NFD").replace(MARKS, "").replace(/[^a-z]/g, "");
        const a = plainOf(w.shown), b = plainOf(w.heard);
        const L = Math.max(a.length, b.length);
        if (a.length >= 3 && b.length >= 3 && (a.slice(0, 3) === b.slice(0, 3) || a.slice(-3) === b.slice(-3) || (L >= 4 && 1 - lev(a, b) / L >= 0.5))) { form = true; w.form = true; }
      }
      lost += w.shown.replace(/[’'-]/g, "").length <= 3 ? 0.5 : 1;
    });
    best.good = !form && lost <= (best.total >= 10 ? 2 : best.total >= 4 ? 1 : 0.5);
  }
  best.heard = heardText;
  best.nothing = !heard.length;
  return best;
}
