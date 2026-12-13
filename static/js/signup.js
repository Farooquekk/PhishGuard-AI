/* Live username check on the signup form. Uses textContent only (never innerHTML). */
(function () {
  var input = document.getElementById('id_username');
  var out = document.getElementById('username-status');
  if (!input || !out) return;
  var timer = null;
  var url = input.getAttribute('data-check-url');

  function say(text, cls) { out.className = cls; out.textContent = text; }

  input.addEventListener('input', function () {
    clearTimeout(timer);
    var value = input.value.trim();
    if (value.length < 3) { out.textContent = ''; return; }
    timer = setTimeout(function () {
      fetch(url + '?username=' + encodeURIComponent(value), { headers: { 'Accept': 'application/json' } })
        .then(function (r) { return r.json(); })
        .then(function (d) {
          if (d.limited) return say('Too many checks. Slow down for a minute.', 'field-bad');
          if (!d.valid) return say('Use 3 to 30 letters, numbers or . _ + -', 'field-bad');
          if (d.available) return say('Available', 'field-ok');
          say('Taken.' + (d.suggestions.length ? ' Try ' + d.suggestions.join(', ') : ''), 'field-bad');
        })
        .catch(function () { out.textContent = ''; });
    }, 350);
  });
})();
