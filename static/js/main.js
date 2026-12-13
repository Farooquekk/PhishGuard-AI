/* Site-wide behaviour: mobile menu, theme, sound and music toggles, the
   "preparing your incident" overlay, and double-submit protection. */
(function () {
  var root = document.documentElement;

  // mobile menu
  var menuBtn = document.getElementById('btn-menu');
  if (menuBtn) {
    menuBtn.addEventListener('click', function () {
      var open = document.body.classList.toggle('nav-open');
      menuBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { document.body.classList.remove('nav-open'); menuBtn.setAttribute('aria-expanded', 'false'); }
    });
  }

  // theme (the choice survives reloads)
  var themeBtn = document.getElementById('btn-theme');
  if (themeBtn) {
    themeBtn.addEventListener('click', function () {
      var next = root.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
      root.setAttribute('data-theme', next);
      try { localStorage.setItem('pg-theme', next); } catch (e) {}
      if (window.pgSound) window.pgSound.toggle();
    });
  }

  // sound effects and music (choices survive reloads)
  var soundBtn = document.getElementById('btn-sound');
  if (soundBtn && window.pgSound) {
    var syncSound = function () { soundBtn.setAttribute('aria-pressed', window.pgSound.isMuted() ? 'false' : 'true'); };
    syncSound();
    soundBtn.addEventListener('click', function () { window.pgSound.toggleMute(); syncSound(); window.pgSound.toggle(); });
  }
  var musicBtn = document.getElementById('btn-music');
  if (musicBtn && window.pgMusic) {
    musicBtn.addEventListener('click', function () {
      var playing = window.pgMusic.toggle();
      musicBtn.setAttribute('aria-pressed', playing ? 'true' : 'false');
    });
  }

  // starting an incident can take a while: show progress and stop double clicks
  document.querySelectorAll('form[data-start-form]').forEach(function (form) {
    form.addEventListener('submit', function () {
      var overlay = document.getElementById('overlay');
      if (overlay) overlay.classList.add('on');
      form.querySelectorAll('button').forEach(function (b) { b.classList.add('is-busy'); });
      if (window.pgSound) window.pgSound.click();
    });
  });

  // generic: disable a submit button after the first click
  document.querySelectorAll('form[data-once]').forEach(function (form) {
    form.addEventListener('submit', function () {
      form.querySelectorAll('button[type=submit]').forEach(function (b) {
        setTimeout(function () { b.disabled = true; b.classList.add('is-busy'); }, 0);
      });
    });
  });

  // celebration on a strong result
  var cele = document.querySelector('[data-celebrate="true"]');
  if (cele) {
    setTimeout(function () {
      if (window.pgConfetti) window.pgConfetti.burst();
      if (window.pgSound) window.pgSound.success();
    }, 300);
  } else if (document.querySelector('[data-result="bad"]') && window.pgSound) {
    setTimeout(function () { window.pgSound.wrong(); }, 200);
  }
})();
