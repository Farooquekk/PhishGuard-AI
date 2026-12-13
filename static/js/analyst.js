/* "Ask the Analyst" box on the feedback page. */
(function () {
  var form = document.getElementById('analyst-form');
  if (!form) return;
  var log = document.getElementById('analyst-log');
  var input = form.querySelector('input[name=question]');
  var btn = form.querySelector('button');

  function add(cls, text) {
    var d = document.createElement('div');
    d.className = cls;
    d.textContent = text;
    log.appendChild(d);
    return d;
  }
  function csrf() {
    var m = document.cookie.match(/csrftoken=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : form.querySelector('input[name=csrfmiddlewaretoken]').value;
  }
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var q = input.value.trim();
    if (q.length < 5) return;
    add('q', q);
    input.value = '';
    btn.disabled = true;
    var pending = add('a', 'Thinking...');
    var body = new URLSearchParams({ question: q });
    fetch(form.action, { method: 'POST', headers: { 'X-CSRFToken': csrf(), 'Accept': 'application/json' }, body: body })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
      .then(function (x) { pending.textContent = x.d.answer || x.d.error || 'No answer right now.'; })
      .catch(function () { pending.textContent = 'The Analyst could not be reached. Try again in a moment.'; })
      .then(function () { btn.disabled = false; input.focus(); });
  });
})();
