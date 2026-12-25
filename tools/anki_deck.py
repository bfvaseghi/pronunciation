#!/usr/bin/env python3
"""Builds the Anki deck "Pronounce" from the lesson files.

    python3 tools/anki_deck.py LESSONS_DIR Pronounce.apkg

LESSONS_DIR holds the lesson-*.json files, the anki-only-*.json files (phrases the app doesn't have) and anki-sounds.json.
All are private and live in Drive, never in this repo.
Needs ffmpeg and `pip install anki` (the same engine the Anki app runs on).

One card is one sound, not one phrase.  It holds several phrases with that sound, the teacher's own first, and shows a different one
each time it comes up.  Opening a newer file in Anki updates the cards he has and keeps their review dates, because every
note, the card type and the media keep the same names from one build to the next.
"""
import argparse, base64, glob, html, json, os, re, subprocess, sys, tempfile
from array import array

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DECK, TYPE_NAME, TYPE_ID = '🎙️ Pronounce', 'Pronounce', 1798171200000   # the id never changes, or Anki would make a second card type
FIELDS = ['Sound', 'Phrases', 'Language', 'Key']
NAMES = {'fr': 'French', 'es': 'Spanish'}
BARS = 46


def read(*path):
    with open(os.path.join(ROOT, *path), encoding='utf-8') as f:
        return f.read()


def plain(text):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', str(text or '')))).strip()


def bold(text):
    """Only <b> is kept from a lesson's own markup; the marked letters of a phrase become <b> too."""
    out = re.sub(r"<span class=['\"]focus['\"]>(.*?)</span>", r'<b>\1</b>', str(text or ''))
    out = re.sub(r'<(?!/?b>)[^>]*>', '', out)
    out = html.unescape(out).replace('<b></b>', '')
    parts = re.split(r'(</?b>)', out)
    return ''.join(p if p in ('<b>', '</b>') else html.escape(p, quote=False) for p in parts)


def tidy(text):
    """French punctuation and a lone last word stay with the word before; a hyphenated word stays whole."""
    text = text.replace("'", '’')
    text = re.sub(r'[ \u00a0]+([|·/→])[ \u00a0]+', '\u00a0\\1 ', text)
    text = re.sub(r'[ \u00a0]+((?:</?b>)*[?!;:»])', '\u00a0\\1', text).replace('« ', '«\u00a0')
    text = re.sub(r'-(?=[^\s.,;:!?)”’<]|<)', '-\ufeff', text)
    head, space, last = text.rpartition(' ')
    return head + '\u00a0' + last if space and len(plain(last)) <= 6 else text


def beats(text):
    """Claps in a one-line tip become tiles in a chain: <b>dan·zun·no</b>."""
    return re.sub(r'<b>([^<]*·[^<]*)</b>(\.?)', lambda m: '<b class="beats">%s</b>' % (''.join('<i>%s</i>' % x.strip() for x in m.group(1).split('·'))), text)


ARROW = {'↗': ('voice up', 'M3.4 12.6l8.8-8.8M5.2 3.4h7.4v7.4'), '↘': ('voice down', 'M3.4 3.4l8.8 8.8M12.6 5.2v7.4H5.2')}


def spelling(text):
    """The sound-it-out line: the little n is drawn, an arrow stays with its word, and a long chain may break at a dot."""
    text = tidy(bold(text)).replace('·\u200b', '·')
    def chain(m):   # it moves to the next line whole, and breaks at a dot only when it is wider than the screen
        word = m.group(0)
        if len(plain(word)) <= 14 or word.count('<b>') != word.count('</b>'):
            return word
        return '<span class="ch">%s</span>' % word.replace('·', '·<wbr>')
    text = re.sub(r'[^\s\u00a0]+', chain, text).replace('ⁿ', '<span class="nz">n</span>')
    for a, (label, path) in ARROW.items():
        svg = '<svg class="ar" viewBox="0 0 16 16" role="img" aria-label="%s"><path d="%s"/></svg>' % (label, path)
        text = re.sub(r'([^\s\u00a0<>]+)[ \u00a0]%s\ufe0e?' % a, lambda m: '<span class="nb">%s\u00a0%s</span>' % (m.group(1), svg), text).replace(a, svg)
    return text


def size(phrase):
    """A longer phrase is set smaller, and so is one with a word too long for a phone's line."""
    n, word = len(phrase), max(len(w) for w in re.split(r'[\s\u00a0]+', phrase))
    k = max(1 if n <= 13 else 2 if n <= 23 else 3 if n <= 40 else 4, 1 if word <= 11 else 2 if word <= 13 else 3 if word <= 16 else 4)
    return 'w' if k == 1 else 'w z%d' % k


def drawing(clip):
    """The loudness of the recording as a row of letters, 0 to z, with a little quiet on each side."""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', 'pipe:0', '-ac', '1', '-ar', '8000', '-f', 'f32le', 'pipe:1'], input=clip, capture_output=True, check=True).stdout
    x = array('f'); x.frombytes(raw[:len(raw) // 4 * 4])
    if not x:
        sys.exit('a recording came out empty')
    step = len(x) / BARS
    loud = [(sum(v * v for v in x[int(i * step):max(int(i * step) + 1, int((i + 1) * step))]) / max(1, int((i + 1) * step) - int(i * step))) ** .5 for i in range(BARS)]
    top = sorted(loud)[int(BARS * .95)] or 1
    digits = '0123456789abcdefghijklmnopqrstuvwxyz'
    bars = [min(1, v / top) ** .8 for v in loud]
    return '00' + ''.join(digits[0 if b < .07 else max(3, round(b * 35))] for b in bars) + '00'


def pictures(used):
    """The mouth pictures, taken from the app itself so the two never drift apart, with only the ones this deck shows."""
    page = read('index.html')
    code = page[page.index('// ---------- mouth pictures ----------'):page.index('// ---------- views ----------')]
    lines = []
    for line in code.split('\n'):
        m = re.match(r'  "([a-z]+)": \{', line)
        if (m and m.group(1) not in used) or line.lstrip().startswith('//'):
            continue
        lines.append(re.sub(r'\s+// .*$', '', line))
    code = re.sub(r',\n\};', '\n};', '\n'.join(lines))
    code = re.sub(r', (?:rx: [\d.]+|at: \[[^\]]*\])', '', code)
    return ('window.pronounceMouth || (window.pronounceMouth = (function () {\n'
            'function esc(s) { return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/"/g, "&quot;"); }\n'
            'function tidy(s) { return s; }\n' + code.strip() + '\nreturn picsHtml;\n})());')


def templates(used):
    js = read('tools', 'anki', 'card.js').strip()
    front = '<div class="pr q {{Language}}" id="pr" data-n="{{Key}}">\n{{Phrases}}\n</div>\n<script>\n' + js + '\n</script>'
    back = '<div class="pr a {{Language}}" id="pr" data-n="{{Key}}">\n{{Phrases}}\n</div>\n<script>\n' + pictures(used) + '\n' + js + '\n</script>'
    for t in (front, back):
        braces = set(re.findall(r'\{\{[^}]*\}\}', t))
        assert braces == {'{{Language}}', '{{Key}}', '{{Phrases}}'} and t.count('{{') == 3, braces   # Anki reads any other {{ as a field
    return front, back


def entry(pack, card, teacher):
    lang = card['_lang']
    kind = card.get('voice') or 'teacher'
    clip = card.get('audio')
    if not (isinstance(clip, str) and clip.startswith('data:')):
        sys.exit('%s/%s has no recording' % (pack, card['id']))
    clip = base64.b64decode(clip.split(',', 1)[1])
    name = 'pronounce-%s-%s.mp3' % (re.sub(r'^(fr|es)-', r'\1-', pack), card['id'])
    if not re.fullmatch(r'[a-z0-9-]+\.mp3', name):
        sys.exit('odd file name ' + name)
    hint = card.get('hint') or ''
    meaning = hint.split(' — ')[0] if ' — ' in hint else hint
    voice = '%s’s voice' % teacher if kind == 'teacher' else 'A computer voice' if kind == 'computer' else 'Voice: ' + card['credit']
    phrase, line, tip = tidy(bold(card['prompt'])), card.get('respelling'), (card.get('steps') or [''])[0]
    if not (line and tip and meaning):
        sys.exit('%s/%s needs a spelling, a line and a meaning' % (pack, card['id']))
    mouth = '|'.join(card.get('mouth') or [])
    out = ('<div class="p" data-i="%s" data-v="%s" data-w="%s"%s>' % (html.escape(pack + '/' + card['id']), {'teacher': 'T', 'real': 'R'}.get(kind, 'C'), drawing(clip), ' data-m="%s"' % html.escape(mouth) if mouth else '')
           + '<div class="ct"><div class="%s" lang="%s">%s</div>' % (size(plain(card['prompt'])), lang, phrase)
           + '<div class="s%s">%s</div>' % (' long' if len(plain(line)) > 34 else '', spelling(line))
           + '<div class="e">%s</div></div>' % tidy(html.escape(plain(meaning), quote=False))
           + '<div class="cb"><div class="t">%s</div><div class="c">%s</div></div>' % (beats(tidy(bold(tip))), html.escape(voice, quote=False))
           + '<audio preload="none" src="%s"></audio></div>' % name)
    return out, name, clip, [m.split(':')[0] for m in card.get('mouth') or []]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('lessons'); ap.add_argument('out'); ap.add_argument('--new', type=int, default=3, help='new sounds a day')
    a = ap.parse_args()
    from anki.collection import Collection, DeckIdLimit, ExportAnkiPackageOptions

    plan = json.load(open(os.path.join(a.lessons, 'anki-sounds.json'), encoding='utf-8'))
    cards = {}
    for path in glob.glob(os.path.join(a.lessons, 'lesson-*.json')) + glob.glob(os.path.join(a.lessons, 'anki-only-*.json')):
        pack = re.sub(r'^(lesson|anki-only)-|\.json$', '', os.path.basename(path))
        for c in json.load(open(path, encoding='utf-8'))['cards']:
            c['_lang'] = pack[:2]; cards[pack + '/' + c['id']] = c

    notes, media, used = [], {}, set()
    for s in plan['sounds']:
        parts = []
        for ref in s['phrases']:
            if ref not in cards:
                sys.exit('no such phrase: ' + ref)
            pack = ref.split('/')[0]
            text, name, clip, poses = entry(pack, cards[ref], plan['teachers'].get(pack))
            parts.append(text); media[name] = clip; used.update(poses)
        notes.append((s, '\n'.join(parts)))

    out = os.path.abspath(a.out)
    col = Collection(os.path.join(tempfile.mkdtemp(), 'collection.anki2'))
    for name, clip in media.items():
        assert col.media.write_data(name, clip) == name, name
    for name, font in (('_pronounce-say.woff2', 'newsreader.woff2'), ('_pronounce-ui.woff2', 'jost.woff2')):
        with open(os.path.join(ROOT, 'fonts', font), 'rb') as f:
            assert col.media.write_data(name, f.read()) == name

    front, back = templates(used)
    kind = col.models.new(TYPE_NAME)
    for k, name in enumerate(FIELDS):   # Anki matches fields and templates by a hidden id, random unless given: a new one each build would double his cards
        f = col.models.new_field(name); f['id'] = TYPE_ID * 1000 + k + 1
        col.models.add_field(kind, f)
    t = col.models.new_template('Say it')
    t.update(qfmt=front, afmt=back, bqfmt='{{Sound}}', bafmt='{{Language}}', id=TYPE_ID * 1000 + 101)
    col.models.add_template(kind, t)
    kind['css'] = read('tools', 'anki', 'card.css')
    made = col.models.add_dict(kind).id
    for table, column in (('notetypes', 'id'), ('fields', 'ntid'), ('templates', 'ntid')):   # Anki numbers a new card type by the clock; this one keeps its number
        col.db.execute('update %s set %s = ? where %s = ?' % (table, column, column), TYPE_ID, made)
    path = col.path; col.close(); col = Collection(path)
    kind = col.models.get(TYPE_ID)
    assert kind and kind['name'] == TYPE_NAME and len(kind['flds']) == len(FIELDS) and len(kind['tmpls']) == 1
    assert [f['id'] for f in kind['flds']] == [TYPE_ID * 1000 + k + 1 for k in range(len(FIELDS))] and kind['tmpls'][0]['id'] == TYPE_ID * 1000 + 101

    did = col.decks.id(DECK)
    conf = col.decks.add_config(TYPE_NAME)
    conf['new']['perDay'] = a.new; conf['new']['delays'] = [1.0, 10.0]
    conf.update(autoplay=True, secondsToShowQuestion=0.0, secondsToShowAnswer=0.0)   # nothing turns the card over by itself
    col.decks.update_config(conf)
    deck = col.decks.get(did)
    deck.update(conf=conf['id'], md=True, desc='Say the phrase out loud, then turn the card and hear it.  **Good** if you were close.  **Again** if you weren’t, and the sound comes back with a new phrase.')
    col.decks.save(deck)

    for s, text in notes:
        n = col.new_note(kind)
        n.guid = 'pronounce-' + s['key']
        n['Sound'] = '%s: %s' % (NAMES[s['lang']], s['title']); n['Phrases'] = text; n['Language'] = s['lang']; n['Key'] = s['key']
        n.tags = ['pronounce', 'pronounce::' + s['lang']]
        col.add_note(n, did)
    count = col.export_anki_package(out_path=out, options=ExportAnkiPackageOptions(with_scheduling=False, with_deck_configs=True, with_media=True, legacy=True), limit=DeckIdLimit(did))
    col.close()
    print('%s: %d cards, %d phrases, %d recordings, %.1f MB' % (os.path.basename(out), count, sum(len(s['phrases']) for s, _ in notes), len(media), os.path.getsize(out) / 1e6))


if __name__ == '__main__':
    main()
