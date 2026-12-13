/* The decision panel: verdict first, then flags (only for Phishing), reasons,
   confidence, and a live timer. Everything is also validated on the server. */
(function () {
  var form = document.getElementById('decision-form');
  if (!form) return;

  var flagsBox = document.getElementById('flags-box');
  var legitBox = document.getElementById('legit-box');
  var confBox = document.getElementById('conf-box');
  var submit = document.getElementById('submit-btn');
  var hint = document.getElementById('submit-hint');

  function currentVerdict() {
    var r = form.querySelector('input[name=verdict]:checked');
    return r ? r.value : '';
  }

  function refresh() {
    var v = currentVerdict();
    flagsBox.hidden = v !== 'phishing';
    legitBox.hidden = v !== 'legitimate';
    confBox.hidden = !v;
    submit.disabled = !v;
    hint.textContent = v ? '' : 'Choose Phishing or Legitimate to continue.';
    form.querySelectorAll('.flag-item').forEach(function (item) {
      var box = item.querySelector('input[type=checkbox]');
      item.classList.toggle('on', box.checked);
    });
  }

  form.addEventListener('change', function (e) {
    if (e.target.name === 'verdict' && window.pgSound) window.pgSound.click();
    refresh();
  });
  form.addEventListener('submit', function () {
    submit.disabled = true;
    submit.classList.add('is-busy');
    // disabled fields are not posted, so keep the verdict radios enabled
  });
  refresh();

  var timer = document.getElementById('timer');
  if (timer) {
    var started = Date.now();
    setInterval(function () {
      var s = Math.floor((Date.now() - started) / 1000);
      timer.textContent = String(Math.floor(s / 60)).padStart(2, '0') + ':' + String(s % 60).padStart(2, '0');
    }, 1000);
  }
})();
