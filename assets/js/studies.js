/* Studex Consulting — buscador de estudios (sin dependencias, no guarda nada en el navegador) */
(function () {
  'use strict';

  var root = document.querySelector('[data-studies]');
  if (!root) return;
  var PAGE = 30;
  var slice = function (list) { return Array.prototype.slice.call(list); };
  var plain = function (text) { return text.normalize('NFD').replace(/[\u0300-\u036f·]/g, '').toLowerCase(); };
  var words = function (text) { return plain(text).split(/[^a-z0-9]+/).filter(Boolean); };

  /* Los estudios tienen nombre en inglés o neerlandés y la gente busca en español o catalán.
     Cada grupo son comienzos de palabra que valen lo mismo; con $ tiene que ser la palabra entera. */
  var SAME = [
    'medicin medic geneesk metge', 'enfermer infermer nurs verple', 'odontolog dentist tandheel', 'veterinari veterin diergeneesk',
    'fisioterap fysiotherap physiotherap', 'farmac pharm biofarm', 'salud salut health gezond', 'sanita sanidad health zorg', 'biomedic biomed',
    'nutrici alimentac nutrition food voeding', 'envejec envelli ageing', 'inmun immun', 'oncolog cancer',
    'neuro', 'cerebr cervell brain brein neuro', 'moviment movimiento movement beweging', 'psicolog psycholog', 'psiquiatr psychiatr', 'clinic klinisch', 'infant child kinder',
    'derecho dret law$ recht juri', 'leyes lleis law$ recht', 'abogad abogacia advoca law$ recht', 'penal criminal straf',
    'criminolog crimin', 'mercantil commerci corporate business onderneming', 'privad privat privaat', 'civil privaat',
    'laboral labour arbeid', 'trabajo treball work labour arbeid', 'fiscal fisca tax', 'impuesto impost tax$ belasting fisca',
    'notari notar', 'derechos drets rights', 'humano humana humans$ huma$ human$', 'forense forens',
    'propiedad propietat property eigendom', 'intelectual intellectual intellectueel',
    'empres business bedrijf', 'ade$ business bedrijfsk', 'negoci business', 'administraci administrat bestuur management business',
    'direccio management business administration leadership', 'gestio management', 'econom', 'finanza finance financ',
    'contabil comptabil account', 'auditor audit', 'inmobiliari immobiliari estate', 'marqueting marketing', 'publicidad publicitat marketing persuasive', 'emprend emprenedor entrepren',
    'comercio comerc trade commerc business', 'recursos resource hr$', 'logistic logisti supply', 'cadena chain', 'suministr subministr supply', 'estrateg strateg', 'innovaci innovat',
    'analisi analys analytic', 'estadistic statisti stochast', 'matemati mathemat wiskund', 'actuari', 'econometri',
    'politic politi', 'politolog politi', 'relacion relation betrekking', 'internacional internationa', 'diplomac diplomat', 'gobierno govern governance bestuur', 'public publiek',
    'europe europa', 'paz$ pau$ peace', 'guerra war$ conflict militair', 'seguridad seguretat security veiligheid', 'desarrollo desenvolupament development', 'cooperaci development humanitarian', 'globalizac globalitzac globalis global$',
    'migraci migrat', 'terroris', 'periodis journalis', 'comunicac communicat', 'medios mitjans media$', 'audiovisual film television media$', 'sociolog', 'antropolog anthropolog antropolog',
    'social sociaal societ samenleving', 'sociedad societat society samenleving', 'geograf geograph aardrijk', 'urbanis urban planning planolog', 'planificaci ordenaci territori planning planolog spatial', 'demograf demograph population', 'genero genere gender',
    'histori history geschied', 'arqueolog archaeolog archeolog', 'filosof philosoph', 'etic ethic ethiek', 'teolog theolog religi', 'religio religi', 'antigu antic ancient oud',
    'egipt egypt', 'clasi classi', 'patrimoni heritage erfgoed', 'humanidad humanitat humanit',
    'art$ arte$ artes$ arts$ kunst$ kunstg kunsthist', 'bellas arts$ art$', 'music muziek', 'cine$ cinema film', 'teatr theat', 'muse', 'cultura cultur',
    'idioma languag taal$ linguist', 'lengua llengu languag taal$ linguist', 'filolog languag taal$ linguist literat', 'linguist linguis taalwet',
    'literatur literar literat letterk', 'traducci interpretaci translat vertal vertaal', 'ingles angles english engels', 'frances french frans', 'aleman alemany german duits',
    'italian italia', 'espanol espanyol hispanic spanish spaans', 'friso frisian fries', 'portugues portug', 'chino$ xines chinese china', 'japon japan', 'corean korea', 'arabe arab', 'ruso rus$ russi',
    'griego grec greek griek', 'latin llati latijn', 'hebre hebr', 'turco turc turk', 'persa persian perzi', 'neerland holand dutch nederland neerland', 'africa', 'asia', 'oriente orient east oost', 'judi jueu jewish',
    'informati computer comput', 'programaci programacio software comput', 'ordenador comput', 'ia$ ai$ artificial', 'inteligencia intelligen', 'intelligencia intelligen', 'datos dades data$', 'ciberseguridad ciberseguretat cyber', 'videojuego videojoc game',
    'ingenier enginyer engineer technolog technical technisch', 'mecanic mechanic', 'sistem system', 'aplicad aplicat applied toegepast',
    'tecnolog technolog', 'biotecnolog biotechnolog', 'nano', 'arquitect architect', 'diseno disseny design',
    'fisic fisiq physics physical natuurk natuur$', 'quimi chemi scheik', 'biolog', 'astronom sterrenk', 'astrofisic astrophys astronom', 'nanobiolog nanobio', 'molecular molecul', 'genetic genom', 'cuantic quantic quantum',
    'cienci science scienti wetenschap', 'ambient environment ecolog sustainab', 'sostenib sustainab', 'clima climat', 'cambio$ canvi$ change climat', 'energia energy', 'renovab renewab energy sustainab',
    'tierra$ terra$ earth aardwet', 'geolog earth aardwet', 'agua$ aigua$ water', 'mar$ marin',
    'educaci educat onderwijs pedagog', 'magisteri teach pabo leraar leraren', 'maestr mestr teach pabo leraar leraren', 'profesor professor teach leraar leraren', 'docen teach leraar leraren', 'pedagog', 'deport esport sport',
    'grado$ bachelor', 'grau$ bachelor', 'maestria master', 'doble double dual', 'haia haya hague'
  ].map(function (group) { return group.split(' '); });
  var IGNORE = ' a al amb and d carrera carreras carreres course de degree del dels e el els en estudi estudiar estudio estudios estudis for i in l la las les los of para per quiero study studies the to un una universidad universitat university vull with y ';

  /* ¿Empieza así alguna palabra? 2 = es lo primero del nombre, 1 = está, 0 = no */
  function starts(list, start) {
    var whole = start.slice(-1) === '$';
    if (whole) start = start.slice(0, -1);
    for (var i = 0; i < list.length; i++) {
      if (whole ? list[i] === start : list[i].indexOf(start) === 0) return i === 0 ? 2 : 1;
    }
    return 0;
  }

  /* Todo lo que puede significar una palabra de la búsqueda */
  function meanings(word) {
    var whole = word.length < 3;
    var out = [];
    SAME.forEach(function (group) {
      if (group.indexOf(word + '$') > -1) whole = true;      /* «art» no es «artificial» */
      var hit = group.some(function (start) {
        if (start.slice(-1) === '$') return word === start.slice(0, -1);
        return word.indexOf(start) === 0 || (word.length > 3 && start.indexOf(word) === 0);
      });
      if (hit) out = out.concat(group);
    });
    if (word.length > 6) out.push(word.slice(0, -2));   /* economia → econom */
    out.unshift(whole ? word + '$' : word);
    out.extra = /^(ciencias|ciencies|sciences)$/.test(word);
    return out;
  }

  var list = root.querySelector('.study-list');
  var labels = {};
  slice(root.querySelectorAll('#study-field option')).forEach(function (o) { if (o.value) labels[o.value] = o.textContent; });
  var studies = slice(list.children).map(function (li, i) {
    var link = li.querySelector('a');
    var alt = li.querySelector('small');
    var tags = li.getAttribute('data-s').split(' ');
    return {
      li: li, i: i, tags: tags, name: link.textContent,
      names: words(link.textContent), alts: alt ? words(alt.textContent) : [],
      rest: words(li.querySelector('p').textContent + ' ' + tags.map(function (t) { return labels[t] || ''; }).join(' '))
    };
  });

  var search = document.getElementById('study-q');
  var field = document.getElementById('study-field');
  var count = root.querySelector('.filter-count');
  var clear = root.querySelector('.finder-clear');
  var empty = root.querySelector('.no-results');
  var more = root.querySelector('.finder-more');
  var picked = { level: '', language: '', university: '' };
  var limit = PAGE;
  var found = [];
  var shown = studies;

  /* 0 = no sale; cuanto más se parece el nombre, más arriba */
  function score(study, query) {
    var total = 1;
    for (var i = 0; i < query.length; i++) {
      var best = 0;
      for (var k = 0; k < query[i].length && best < 6; k++) {
        var near = k === 0 ? 1 : 0;                     /* la palabra tal cual vale algo más que una equivalente */
        best = Math.max(best,
          starts(study.names, query[i][k]) && starts(study.names, query[i][k]) * 2 + 1 + near,
          starts(study.alts, query[i][k]) && starts(study.alts, query[i][k]) * 2 + near,
          starts(study.rest, query[i][k]) && 1);
      }
      if (!best && !(query[i].extra && query.length > 1)) return 0;     /* en «ciencias políticas» manda «políticas» */
      total += best;
    }
    return total;
  }

  /* Solo se mueven las filas que se ven: con todas, cada letra tardaba el doble en un móvil lento */
  function draw() {
    shown.forEach(function (s) { s.li.hidden = true; });
    shown = found.slice(0, limit);
    shown.forEach(function (s) { list.appendChild(s.li); s.li.hidden = false; });
    more.hidden = found.length <= limit;
  }

  function apply() {
    var query = words(search.value).filter(function (w) { return IGNORE.indexOf(' ' + w + ' ') < 0; }).map(meanings);
    var wanted = [picked.level, picked.language, picked.university, field.value].filter(Boolean);
    found = studies.filter(function (s) {
      s.score = wanted.every(function (t) { return s.tags.indexOf(t) > -1; }) ? score(s, query) : 0;
      return s.score;
    }).sort(function (a, b) { return b.score - a.score || a.i - b.i; });
    limit = PAGE;
    draw();
    count.textContent = found.length === 1 ? count.getAttribute('data-one') : count.getAttribute('data-many').replace('{n}', found.length);
    empty.hidden = found.length > 0;
    clear.hidden = !(search.value || wanted.length);
  }

  function pick(group, value) {
    picked[group] = value;
    slice(root.querySelectorAll('[data-filter-group="' + group + '"] [data-pick]')).forEach(function (chip) {
      chip.setAttribute('aria-pressed', chip.getAttribute('data-pick') === value ? 'true' : 'false');
    });
  }

  /* El formulario de contacto lee el estudio de la dirección (se pone al pulsar para no crear enlaces de más) */
  function point(ask) {
    var li = ask.parentNode;
    var text = li.querySelector('a').textContent + ' · ' + li.querySelector('p').textContent;
    ask.setAttribute('href', ask.getAttribute('href').split(/[?#]/)[0] + '?study=' + encodeURIComponent(text) + ask.hash);
  }

  root.addEventListener('mousedown', function (e) {
    var ask = e.target.closest('.study-ask');
    if (ask) point(ask);
  });
  root.addEventListener('click', function (e) {
    var chip = e.target.closest('[data-pick]');
    var ask = e.target.closest('.study-ask');
    if (chip) {
      pick(chip.closest('[data-filter-group]').getAttribute('data-filter-group'), chip.getAttribute('data-pick'));
      apply();
    } else if (ask) {
      point(ask);
    }
  });
  search.addEventListener('input', apply);
  field.addEventListener('change', apply);
  clear.addEventListener('click', function () {
    search.value = '';
    field.value = '';
    Object.keys(picked).forEach(function (group) { pick(group, ''); });
    apply();
    search.focus();
  });
  more.querySelector('button').addEventListener('click', function () {
    var next = found[limit];
    limit += PAGE;
    draw();
    if (next) next.li.querySelector('a').focus({ preventScroll: true });
  });

  studies.forEach(function (s) {
    var ask = s.li.querySelector('.study-ask');
    ask.setAttribute('aria-label', ask.textContent + ': ' + s.name);
  });
  /* Al salir se apunta la búsqueda en el historial (no en el dispositivo) para encontrarla igual al volver */
  document.addEventListener('click', function (e) {
    if (e.target.closest('a')) window.history.replaceState({ q: search.value, field: field.value, picked: picked, limit: limit }, '');
  });
  window.addEventListener('pageshow', function () { window.history.replaceState(null, ''); });
  var before = window.history.state;
  /* Desde la página de universidades se llega con #leiden, #uva, #utrecht... */
  var from = window.location.hash.slice(1);
  if (root.querySelector('[data-filter-group="university"] [data-pick="' + (/^[a-z]+$/.test(from) ? from : '-') + '"]')) pick('university', from);
  if (before && before.picked) {
    search.value = before.q;
    field.value = before.field;
    Object.keys(picked).forEach(function (group) { pick(group, before.picked[group]); });
  }
  list.classList.add('is-ready');
  apply();
  if (before && before.limit) { limit = before.limit; draw(); }
})();
