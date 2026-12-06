(function () {
  'use strict';

  if (!localStorage.getItem('gh_cookie_consent')) {
    var cb = document.getElementById('ghCookieBanner');
    if (cb) cb.hidden = false;
  }
  window.setGhCookie = function (val) {
    localStorage.setItem('gh_cookie_consent', val);
    var cb = document.getElementById('ghCookieBanner');
    if (cb) cb.hidden = true;
    var st = document.getElementById('cookie-consent-status');
    if (st) st.textContent = val === 'accepted' ? 'Cookies publicitarias y analíticas aceptadas.' : 'Solo cookies técnicas esenciales.';
  };
  window.openGhCookieBanner = function () {
    var cb = document.getElementById('ghCookieBanner');
    if (cb) cb.hidden = false;
  };
  var consentStatusEl = document.getElementById('cookie-consent-status');
  if (consentStatusEl) {
    var curConsent = localStorage.getItem('gh_cookie_consent');
    consentStatusEl.textContent = curConsent === 'accepted'
      ? 'Estado actual: cookies publicitarias y analíticas aceptadas.'
      : (curConsent === 'rejected' ? 'Estado actual: solo cookies técnicas esenciales.' : 'Pendiente de elección en el banner inferior.');
  }

  var isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent || '') || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  if (isIOS) {
    document.querySelectorAll('a.btn-maps[data-apple-href]').forEach(function (a) {
      a.href = a.getAttribute('data-apple-href');
    });
  }

  var currentFuel = 'regular';
  var mediaEl = document.getElementById('media-ref');
  var medios = {
    regular: mediaEl ? parseFloat(mediaEl.getAttribute('data-regular') || '0') : 0,
    premium: mediaEl ? parseFloat(mediaEl.getAttribute('data-premium') || '0') : 0,
    diesel: mediaEl ? parseFloat(mediaEl.getAttribute('data-diesel') || '0') : 0,
    glp: mediaEl ? parseFloat(mediaEl.getAttribute('data-glp') || '0') : 0
  };

  function getGalones() {
    var inp = document.getElementById('calc-litros');
    var v = inp ? parseFloat(inp.value) : 12;
    return (isFinite(v) && v >= 1 && v <= 80) ? v : 12;
  }

  var currentDistrito = '';

  function updateCards() {
    var galones = getGalones();
    var ref = medios[currentFuel] || 0;
    var kpiMedia = document.getElementById('kpi-media-val');
    if (kpiMedia && ref > 0) {
      kpiMedia.textContent = 'S/ ' + ref.toFixed(2);
    }
    document.querySelectorAll('.station-card').forEach(function (card) {
      var p = parseFloat(card.getAttribute('data-' + currentFuel) || '0');
      var cardDist = card.getAttribute('data-distrito') || '';
      var distMatch = !currentDistrito || cardDist === currentDistrito;
      var priceBox = card.querySelector('.price-val');
      var diffBadge = card.querySelector('.diff-badge');
      if (!priceBox || !diffBadge) return;
      if (p > 0 && distMatch) {
        card.style.display = '';
        priceBox.textContent = 'S/ ' + p.toFixed(2);
        if (ref > 0) {
          var diff = p - ref;
          var save = (ref - p) * galones;
          if (diff <= -0.05) {
            diffBadge.className = 'badge badge-cheap diff-badge';
            diffBadge.textContent = 'S/ ' + diff.toFixed(2) + ' · Ahorras S/ ' + save.toFixed(2);
          } else if (diff >= 0.30) {
            diffBadge.className = 'badge badge-high diff-badge';
            diffBadge.textContent = '+S/ ' + diff.toFixed(2) + ' vs media';
          } else {
            diffBadge.className = 'badge badge-mid diff-badge';
            diffBadge.textContent = (diff >= 0 ? '+' : '') + diff.toFixed(2) + ' S/ vs media';
          }
        }
      } else {
        card.style.display = 'none';
      }
    });
  }

  var distSelect = document.getElementById('filter-distrito');
  if (distSelect) {
    distSelect.addEventListener('change', function () {
      currentDistrito = distSelect.value || '';
      updateCards();
    });
  }

  document.querySelectorAll('.fuel-btn[data-fuel]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      document.querySelectorAll('.fuel-btn[data-fuel]').forEach(function (b) { b.classList.remove('active'); });
      btn.classList.add('active');
      currentFuel = btn.getAttribute('data-fuel') || 'regular';
      updateCards();
    });
  });

  var litrosInp = document.getElementById('calc-litros');
  if (litrosInp) {
    litrosInp.addEventListener('input', updateCards);
  }

  var searchInp = document.getElementById('search-muni');
  var resultsBox = document.getElementById('search-results-box');
  if (searchInp && resultsBox && Array.isArray(window.GH_INDEX)) {
    searchInp.addEventListener('input', function () {
      var q = (searchInp.value || '').trim().toLowerCase();
      if (q.length < 2) {
        resultsBox.innerHTML = '';
        return;
      }
      var matches = window.GH_INDEX.filter(function (it) {
        return it.n.toLowerCase().indexOf(q) !== -1;
      }).slice(0, 8);
      if (!matches.length) {
        resultsBox.innerHTML = '<div style="padding:10px 14px;background:#fff;border-radius:12px;margin-top:10px;color:#6B6F77;">Sin coincidencias. Prueba con Lima, Arequipa, Trujillo, Cusco o Piura.</div>';
        return;
      }
      resultsBox.innerHTML = '<div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:12px;">' +
        matches.map(function (m) {
          return '<a class="fuel-btn" href="' + m.u + '">' + m.n + ' (' + m.c + ' grifos) →</a>';
        }).join('') + '</div>';
    });
  }

  document.querySelectorAll('.gr-lens-chip').forEach(function (chip) {
    chip.addEventListener('click', function () {
      document.querySelectorAll('.gr-lens-chip').forEach(function (c) { c.classList.remove('active'); });
      chip.classList.add('active');
      var pin = document.getElementById('grLensPin');
      if (pin) pin.textContent = chip.getAttribute('data-brand') + ' · S/ ' + chip.getAttribute('data-price');
    });
  });

  updateCards();
})();
