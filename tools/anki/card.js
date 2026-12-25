/* The card “Pronounce.”  It holds several phrases with the same sound and shows a different one each time it comes up, because
   seeing the same card over and over was what made Anki a poor place to practice this (Bardia, Dec 5, 2026). */
(function () {
  var D = document, W = window, root = D.getElementById('pr');
  if (!root || root.getAttribute('data-up')) return;
  root.setAttribute('data-up', '1');
  function all(q, el) { return [].slice.call((el || root).querySelectorAll(q)); }
  var back = /(^| )a( |$)/.test(root.className), es = /(^| )es( |$)/.test(root.className), ps = all('.p'), n = ps.length;
  if (!n) return;

  // Which phrase.  The question picks the next one and writes it down; the answer reads it back.  On the Mac, Anki forgets between
  // openings, so the first pick of a sitting goes by the date, among the teacher's own phrases when there are any.
  var name = 'pronounce ' + root.getAttribute('data-n'), kept = W.pronounceAt || (W.pronounceAt = {}), now = Date.now(), at = kept[name];
  var own = ps.filter(function (p) { return p.getAttribute('data-v') === 'T'; }).length || n;
  var day = Math.floor((now - new Date().getTimezoneOffset() * 6e4 - 144e5) / 864e5);
  try { at = JSON.parse(W.localStorage.getItem(name)) || at; } catch (e) {}
  var i = at ? at[0] : day % own;
  if (!back) {
    if (at && now - at[1] > 1200) i = i + 1;
    i = i % n; kept[name] = at = [i, now];
    try { W.localStorage.setItem(name, JSON.stringify(at)); } catch (e) {}
  }
  var p = ps[i % n], ct = p.querySelector('.ct'), cb = p.querySelector('.cb'), au = p.querySelector('audio');
  p.className += ' on'; root.className += ' js';
  function el(tag, cls, html) { var x = D.createElement(tag); x.className = cls; if (html) x.innerHTML = html; return x; }
  if (!back) ct.insertBefore(el('div', 'ask', 'Say it out loud'), ct.firstChild);

  // “?”: what the letters mean, only the ones in this line
  var line = ct.querySelector('.s'), says = [];
  if (line) {
    var t = line.textContent + (line.querySelector('.nz') ? 'ⁿ' : '');
    [[/·/, 'A dot starts a new clap.' + (es ? ' Bold is louder.' : '')], [/\|/, 'A bar is a tiny stop. Don’t glue.'], [/‿/, '‿ glues two words together.']]
      .concat(es ? [] : [[/é/, 'é is “ay.”'], [/è/, 'è is “eh.”'], [/ô/, 'ô is a tiny O.'], [/ü/, 'ü is whistle lips and “ee.”'], [/ø/, 'ø is kiss lips and “ay.”'], [/œ/, 'œ is round lips and “eh.”'],
        [/ⁿ/, 'A tiny <span class="nz">n</span> goes out your nose.'], [/zh/, 'zh is “shh” with a hum.'], [/R/, 'A big R gargles and hums.'], [/r/, 'A small r is just air.']])
      .forEach(function (m) { if (m[0].test(t)) says.push('<div>' + m[1] + '</div>'); });
    if (says.length) {
      var q = el('button', 'qm tappable', '?'); q.type = 'button'; q.setAttribute('aria-label', 'What these letters mean');
      line.appendChild(D.createTextNode('\u00a0')); line.appendChild(q);
      line.parentNode.insertBefore(el('div', 'key', says.join('')), line.nextSibling);
      q.onclick = function (e) { stop(e); root.classList.toggle('keyed'); };
    }
  }
  function stop(e) { if (e) { e.stopPropagation(); if (e.preventDefault) e.preventDefault(); } }

  // the voice, drawn from the recording itself
  var bars = (p.getAttribute('data-w') || '').split(''), lit = null;
  if (au) {
    var d = bars.map(function (c, k) { var h = parseInt(c, 36) / 35 * 21; return 'M' + (3 + k * 6.6).toFixed(1) + ' ' + (23 - h).toFixed(1) + 'v' + (2 * h + 0.01).toFixed(2); }).join('');
    var box = '0 0 ' + (bars.length * 6.6).toFixed(1) + ' 46', wave = el('button', 'voice tappable', '<svg class="dim" viewBox="' + box + '"><path d="' + d + '"/></svg><svg class="lit" viewBox="' + box + '"><path d="' + d + '"/></svg>');
    wave.type = 'button'; wave.setAttribute('aria-label', 'Hear it'); ct.appendChild(wave); lit = wave.querySelector('.lit');
    var play = '<svg class="solid" viewBox="0 0 24 24"><path d="M7 4.6v14.8L19 12Z"/></svg>';
    var go = el('div', 'go', back ? '<button type="button" class="tappable round" data-r="1" aria-label="Hear it again">' + play + '</button><button type="button" class="tappable" data-r="0.700">Slower</button>' : '<button type="button" class="tappable" data-r="1">' + play + 'Hear it first</button>');
    ct.appendChild(go); if (back) go.insertBefore(wave, go.lastChild); ct.appendChild(el('div', 'lost', 'This recording hasn’t reached this device yet. Sync Anki, then open the card again.'));
    var tell = function () {   // the drawing fills as the voice goes along
      if (!au.isConnected) return;
      var len = au.duration || 0, x = au.ended ? 1 : len ? Math.min(1, au.currentTime / len) : 0;
      lit.style.clipPath = lit.style.webkitClipPath = 'inset(-6px ' + ((1 - x) * 100).toFixed(1) + '% -6px -6px)';
      if (!au.paused && !au.ended) W.requestAnimationFrame(tell);
    };
    var hear = function (rate) {
      try { au.pause(); if (au.currentTime) au.currentTime = 0; } catch (e) {}
      au.defaultPlaybackRate = au.playbackRate = rate; au.preservesPitch = au.webkitPreservesPitch = true;
      var r = au.play(); if (r && r.then) r.then(function () { au.playbackRate = rate; }, function () {});
    };
    au.addEventListener('playing', tell); au.addEventListener('ended', tell);
    au.addEventListener('error', function () { root.classList.add('nosound'); });
    au.preload = 'auto'; try { au.load(); } catch (e) {}
    wave.onclick = function (e) { stop(e); hear(1); };
    all('button', go).forEach(function (b) { b.onclick = function (e) { stop(e); hear(parseFloat(b.getAttribute('data-r'))); }; });
    if (back) hear(1);
  }
  if (!back) return;

  // the mouth, and how to judge it
  var tip = cb.querySelector('.t'), pics = (p.getAttribute('data-m') || '').split('|').filter(Boolean), draw = W.pronounceMouth && pics.length && W.pronounceMouth(pics, es ? 'es' : 'fr');
  var after = tip ? tip.nextSibling : cb.firstChild;
  if (draw) cb.insertBefore(el('div', 'look', draw), after); else cb.className += ' bare';
  cb.insertBefore(el('div', 'grade', 'Close to the voice? Press <b>Good</b>. Not yet? Press <b>Again</b>, and you’ll get a new phrase.'), after);
})();
