/* Studex Consulting — test «¿Qué carrera va contigo?» (sin dependencias; las respuestas no salen del navegador) */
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
  var slice = function (list) { return Array.prototype.slice.call(list); };
  var questions = slice(form.querySelectorAll('.quiz-question'));
  var inputs = slice(form.querySelectorAll('input'));
  var error = form.querySelector('.quiz-error');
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

  function answers() {
    return inputs.filter(function (input) { return input.checked; }).map(function (input) {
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
    if (!fits.length) return { fits: false, node: copy };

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
    return { fits: true, node: copy };
  }

  function draw() {
    var only = form.querySelector('[data-only]:checked');
    lists.forEach(function (list) { list.textContent = ''; });
    rank(answers()).some(function (area) {
      var made = card(area, only && only.getAttribute('data-only'));
      lists[made.fits ? 0 : 1].appendChild(made.node);
      return lists[0].children.length === 3;
    });
    lists[1].parentNode.hidden = !lists[1].children.length;
  }

  function show(n) {
    var done = n === questions.length;
    step = n;
    questions.forEach(function (question, i) { question.hidden = i !== n; });
    form.hidden = done;
    result.hidden = !done;
    back.hidden = n === 0;
    next.textContent = n === questions.length - 1 ? next.getAttribute('data-last') : nextText;
    error.textContent = '';
    bar.style.width = 100 * (n + 1) / questions.length + '%';
    if (done) draw();
  }

  /* Lleva el foco (y la pantalla, si hace falta) a la pregunta o al resultado */
  function look() {
    var block = result.hidden ? form : result;
    var top = block.getBoundingClientRect().top;
    (result.hidden ? questions[step] : result).querySelector('h2').focus({ preventScroll: true });
    if (top < 0 || top > window.innerHeight / 2) block.scrollIntoView();
  }

  /* Cada pregunta es un paso del historial: el botón de volver del móvil va a la anterior. Las respuestas se
     apuntan ahí, no en el dispositivo, para encontrarlas al volver de otra página. */
  function state() {
    return { attempt: attempt, step: step, answers: inputs.filter(function (input) { return input.checked; }).map(function (input) { return input.id; }) };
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

  form.addEventListener('change', function () {
    limit(questions[step]);
    error.textContent = '';
    window.history.replaceState(state(), '');
  });
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (ticked(questions[step]).length) go(step + 1);
    else error.textContent = form.getAttribute('data-error');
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
})();
