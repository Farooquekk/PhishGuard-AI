/* Login/landing stage: boot lines type out, then the sample phishing email is
   marked up flag by flag. Plain timers, no libraries; skipped for reduced motion. */
(function () {
  var boot = document.getElementById('boot');
  var marks = document.querySelectorAll('.flagmark');
  var legend = document.querySelectorAll('.flag-legend li');
  if (!boot && !marks.length) return;
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  function showAll() {
    marks.forEach(function (m) { m.classList.add('on'); });
    legend.forEach(function (l) { l.classList.add('on'); });
  }
  if (reduce) { showAll(); return; }

  var lines = ['Opening inbox', 'Checking sender domain', 'Hovering over the link', 'Three red flags found'];
  var i = 0;
  function typeLine() {
    if (!boot || i >= lines.length) { markNext(0); return; }
    var div = document.createElement('div');
    boot.appendChild(div);
    var text = '> ' + lines[i], n = 0;
    (function tick() {
      n += 1;
      div.textContent = text.slice(0, n);
      if (n < text.length) return setTimeout(tick, 22);
      if (i === lines.length - 1) div.className = 'ok';
      i += 1;
      setTimeout(typeLine, 160);
    })();
  }
  function markNext(k) {
    if (k >= marks.length) return;
    setTimeout(function () {
      marks[k].classList.add('on');
      if (legend[k]) legend[k].classList.add('on');
      markNext(k + 1);
    }, 650);
  }
  typeLine();
})();
