/* Studex Consulting — test «¿Qué carrera va contigo?» (sin dependencias). El resultado se calcula en el navegador;
   al dejar el correo se envía a Studex junto con las respuestas. */
(function () {
  'use strict';

  /* Cada respuesta da puntos a unas áreas (data/quiz.json). Devuelve las áreas de más a menos puntos, con las
     tres respuestas que más pesan en cada una. En un empate gana la que tiene la respuesta con más peso. */
  function rank(answers) {
    var areas = {};
    answers.forEach(function (answer) {
      Object.keys(answer.points).forEach(function (key) {
        var points = answer.points[key];
        var area = areas[key] = areas[key] || { key: key, score: 0, why: [] };
        area.score += points;
        if (points > 0) area.why.push({ text: answer.text, points: points });
      });
    });
    var ranked = Object.keys(areas).map(function (key) { return areas[key]; }).filter(function (area) { return area.score > 0; });
    ranked.forEach(function (area) { area.why.sort(function (a, b) { return b.points - a.points; }); });
    ranked.sort(function (a, b) { return b.score - a.score || b.why[0].points - a.why[0].points; });
    return ranked.map(function (area) {
      return { key: area.key, score: area.score, why: area.why.slice(0, 3).map(function (why) { return why.text; }) };
    });
  }
  if (typeof module === 'object') { module.exports = rank; return; }

  var form = document.querySelector('[data-quiz]');
  if (!form) return;
  var SEEN = 3; /* estudios que se ven de entrada en cada área */
  var WAIT = 15000; /* lo que se espera una respuesta al enviar el resultado */
  var slice = function (list) { return Array.prototype.slice.call(list); };
  var steps = slice(form.querySelectorAll('.quiz-question')); /* las preguntas y, al final, el correo */
  var questions = steps.slice(0, -1);
  var inputs = slice(form.querySelectorAll('.quiz-options input'));
  var email = form.querySelector('[name="email"]');
  var error = form.querySelector('.quiz-error');
  var note = form.querySelector('.quiz-note');
  var back = form.querySelector('[data-back]');
  var next = form.querySelector('[type="submit"]');
  var nextText = next.textContent;
  var bar = form.querySelector('.quiz-bar span');
  var result = document.querySelector('.quiz-result');
  var lists = slice(result.querySelectorAll('.faq-list')); /* las tres áreas y, aparte, las que solo se dan en neerlandés */
  var step = 0;
  var attempt = Date.now(); /* cambia al repetir el test */

  function ticked(question) { return slice(question.querySelectorAll('input:checked')); }

  /* Al llegar al máximo de respuestas, las demás esperan a que se quite alguna */
  function limit(question) {
    var full = ticked(question).length >= question.getAttribute('data-max');
    slice(question.querySelectorAll('[type="checkbox"]')).forEach(function (input) { input.disabled = full && !input.checked; });
  }

  function chosen() { return inputs.filter(function (input) { return input.checked; }); }
  function answers() {
    return chosen().map(function (input) {
      var points = {};
      (input.getAttribute('data-points') || '').split(' ').filter(Boolean).forEach(function (pair) {
        points[pair.split(':')[0]] = +pair.split(':')[1];
      });
      return { text: input.nextElementSibling.textContent, points: points };
    });
  }

  /* Una copia del área de la lista de abajo, con el porqué y solo los estudios en el idioma elegido */
  function card(area, language) {
    var copy = document.querySelector('[data-area="' + area.key + '"]').cloneNode(true);
    var rows = slice(copy.querySelectorAll('.study-list > li'));
    var fits = rows.filter(function (li) { return !language || li.getAttribute('data-s').split(' ').indexOf(language) > -1; });
    var why = document.createElement('p');
    why.className = 'quiz-why';
    why.appendChild(document.createElement('strong')).textContent = result.getAttribute('data-why');
    why.appendChild(document.createTextNode(' ' + area.why.join('\u00a0· ')));
    copy.querySelector('.faq-answer').insertBefore(why, copy.querySelector('.faq-answer').firstChild);
    copy.open = fits.length > 0;
    var made = { key: area.key, name: copy.querySelector('summary span').firstChild.textContent.trim(), why: area.why, fits: fits.length > 0, node: copy };
    if (!made.fits) return made;

    rows.forEach(function (li) { if (fits.indexOf(li) < 0) li.remove(); });
    if (fits.length > SEEN + 1) {
      var more = document.createElement('button');
      more.type = 'button';
      more.className = 'btn btn--ghost btn--sm';
      more.setAttribute('data-more', '');
      more.textContent = result.getAttribute('data-more').replace('{n}', fits.length);
      fits.slice(SEEN).forEach(function (li) { li.hidden = true; });
      more.addEventListener('click', function () {
        fits.forEach(function (li) { li.hidden = false; });
        more.remove();
        fits[SEEN].querySelector('a').focus({ preventScroll: true });
      });
      copy.querySelector('.faq-answer').appendChild(more);
    }
    return made;
  }

  /* Las tres áreas y, aparte, las que van por delante pero solo se dan en neerlandés */
  function outcome() {
    var only = form.querySelector('[data-only]:checked');
    var best = [], dutch = [];
    rank(answers()).some(function (area) {
      var made = card(area, only && only.getAttribute('data-only'));
      (made.fits ? best : dutch).push(made);
      return best.length === 3;
    });
    return [best, dutch];
  }
  function draw() {
    outcome().forEach(function (areas, i) {
      lists[i].textContent = '';
      areas.forEach(function (area) { lists[i].appendChild(area.node); });
    });
    lists[1].parentNode.hidden = !lists[1].children.length;
  }

  function say(text) {
    error.textContent = text;
    email.removeAttribute('aria-invalid');
  }

  function show(n) {
    var done = n === steps.length;
    var last = n === steps.length - 1;
    step = n;
    steps.forEach(function (block, i) { block.hidden = i !== n; });
    form.hidden = done;
    result.hidden = !done;
    back.hidden = n === 0;
    next.textContent = last ? next.getAttribute('data-last') : nextText;
    note.hidden = last;
    say('');
    bar.style.width = 100 * (n + 1) / steps.length + '%';
    if (done) draw();
  }

  /* Lleva el foco (y la pantalla, si hace falta) a la pregunta o al resultado */
  function look() {
    var block = result.hidden ? form : result;
    var top = block.getBoundingClientRect().top;
    (result.hidden ? steps[step] : result).querySelector('h2').focus({ preventScroll: true });
    if (top < 0 || top > window.innerHeight / 2) block.scrollIntoView();
  }

  /* Cada pregunta es un paso del historial: el botón de volver del móvil va a la anterior. Las respuestas se
     apuntan ahí, no en el dispositivo, para encontrarlas al volver de otra página. */
  function state() {
    return { attempt: attempt, step: step, answers: chosen().map(function (input) { return input.id; }) };
  }
  function restore(saved) {
    var same = saved.attempt === attempt;
    attempt = saved.attempt;
    questions.forEach(function (question) {
      if (same && ticked(question).length) return; /* lo que hay marcado es más reciente */
      slice(question.querySelectorAll('input')).forEach(function (input) { input.checked = saved.answers.indexOf(input.id) > -1; });
      limit(question);
    });
    show(saved.step);
  }
  function go(n) {
    /* Al volver a la pregunta que se deja, se verá desde el principio y no donde estaba la pantalla */
    window.history.scrollRestoration = 'manual';
    show(n);
    window.history.pushState(state(), '');
    window.history.scrollRestoration = 'auto';
    look();
  }

  function post(url, fields) {
    var body = new FormData();
    Object.keys(fields).forEach(function (name) { body.append(name, fields[name]); });
    return Promise.race([
      fetch(url, { method: 'POST', body: body, headers: { Accept: 'application/json' } }).then(function (res) {
        if (!res.ok) throw new Error(res.status);
      }),
      new Promise(function (resolve, reject) { setTimeout(reject, WAIT); })
    ]);
  }

  /* El resultado va al programa de Studex, que avisa y escribe al estudiante. Si no contesta, llega por
     Formspree, como los demás formularios, y entonces hay que escribirle a mano. */
  function send() {
    var areas = outcome();
    var lang = document.documentElement.lang;
    var trap = form.querySelector('[name="_gotcha"]').value;
    var keys = function (list) { return list.map(function (area) { return area.key; }).join(' '); };
    var names = function (list) { return list.map(function (area) { return area.name; }).join(', '); };
    return post(form.getAttribute('data-send'), {
      email: email.value, lang: lang, areas: keys(areas[0]), dutch: keys(areas[1]), answers: state().answers.join(' '), _gotcha: trap
    }).catch(function () {
      return post(form.action, {
        _subject: 'Test de estudios (' + lang.toUpperCase() + '): ' + names(areas[0]),
        source: 'test',
        aviso: 'Puede que la invitación automática a la llamada gratuita no haya salido: escríbele tú.',
        email: email.value,
        resultado: areas[0].map(function (area, i) { return i + 1 + '. ' + area.name + ' (' + area.why.join(' · ') + ')'; }).join('\n'),
        solo_en_neerlandes: names(areas[1]) || '-',
        respuestas: questions.map(function (question) {
          return question.querySelector('h2').textContent + ' ' + ticked(question).map(function (input) { return input.nextElementSibling.textContent; }).join(', ');
        }).join('\n'),
        _gotcha: trap
      });
    });
  }

  function reveal() {
    if (!email.checkValidity()) {
      say(form.getAttribute('data-email-error'));
      email.setAttribute('aria-invalid', 'true');
      email.focus();
      return;
    }
    var from = attempt;
    say('');
    next.disabled = true;
    next.textContent = form.getAttribute('data-sending');
    send().then(function () { return true; }, function () { return false; }).then(function (sent) {
      next.disabled = false;
      if (attempt !== from || step !== questions.length) return; /* ha vuelto a las preguntas mientras se enviaba */
      if (sent) {
        document.dispatchEvent(new Event('studex:sent'));
        return go(steps.length);
      }
      next.textContent = next.getAttribute('data-last');
      say(form.getAttribute('data-failed'));
    });
  }

  form.addEventListener('input', function () { say(''); });
  form.addEventListener('change', function () {
    if (step >= questions.length) return; /* el correo; en el iPhone, su cambio llega con el resultado ya abierto */
    limit(questions[step]);
    say('');
    window.history.replaceState(state(), '');
  });
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (step === questions.length) reveal();
    else if (ticked(questions[step]).length) go(step + 1);
    else say(form.getAttribute('data-error'));
  });
  back.addEventListener('click', function () { window.history.back(); });
  result.querySelector('[data-again]').addEventListener('click', function () {
    restore({ attempt: Date.now(), step: 0, answers: [] });
    go(0);
  });
  window.addEventListener('popstate', function (e) {
    if (!e.state || !e.state.answers) return;
    restore(e.state);
    look();
  });

  var before = window.history.state;
  if (before && before.answers) restore(before);
  else window.history.replaceState(state(), '');

  /* El correo con el resultado enlaza cada área (…html#pharmacy): se abre en la lista de abajo */
  slice(document.querySelectorAll('#areas [data-area]')).forEach(function (area) {
    if ('#' + area.getAttribute('data-area') !== window.location.hash) return;
    area.open = true;
    area.scrollIntoView({ behavior: 'instant' });
  });
})();
