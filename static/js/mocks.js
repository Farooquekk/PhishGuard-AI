/* Interactions that make the mock apps feel real: email headers, the link
   status bar, answering a call, and scanning a QR code. */
(function () {
  // email: original headers toggle
  var hdrBtn = document.getElementById('toggle-headers');
  var hdr = document.getElementById('mail-headers');
  if (hdrBtn && hdr) {
    hdrBtn.addEventListener('click', function () {
      var show = hdr.hidden;
      hdr.hidden = !show;
      hdrBtn.setAttribute('aria-expanded', show ? 'true' : 'false');
      hdrBtn.textContent = show ? 'Hide original headers' : 'Show original headers';
    });
  }

  // email / social: reveal the real address, like a status bar
  document.querySelectorAll('[data-real-url]').forEach(function (el) {
    var bar = document.getElementById(el.getAttribute('data-statusbar') || 'statusbar');
    if (!bar) return;
    function show() { bar.textContent = el.getAttribute('data-real-url'); bar.classList.add('on'); }
    function hide() { bar.classList.remove('on'); }
    el.addEventListener('mouseenter', show);
    el.addEventListener('mouseleave', hide);
    el.addEventListener('focus', show);
    el.addEventListener('blur', hide);
    el.addEventListener('click', function (e) { e.preventDefault(); show(); });   // touch: tap to inspect, never navigates
    el.addEventListener('touchstart', show, { passive: true });
  });

  // voice: answer the call
  var answer = document.getElementById('answer-call');
  var screen = document.getElementById('phone-screen');
  if (answer && screen) {
    answer.addEventListener('click', function () {
      screen.classList.add('answered');
      if (window.pgSound) window.pgSound.click();
    });
  }

  // qr: scan with the phone camera
  var scan = document.getElementById('scan-btn');
  var result = document.getElementById('scan-result');
  if (scan && result) {
    scan.addEventListener('click', function () {
      result.hidden = false;
      scan.disabled = true;
      scan.textContent = 'Scanned';
      if (window.pgSound) window.pgSound.click();
    });
  }
})();
