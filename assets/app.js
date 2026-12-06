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

  function normText(s) {
    return String(s || '')
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .replace(/\s+/g, ' ')
      .trim()
      .toLowerCase();
  }

  function normalizeFuel(raw) {
    var f = normText(raw);
    if (!f) return 'regular';
    if (f === 'glp' || f.indexOf('glp') !== -1 || f.indexOf('gas licuado de petroleo') !== -1) return 'glp';
    if (f === 'gnv' || f.indexOf('gnv') !== -1 || f.indexOf('gas natural vehicular') !== -1) return 'gnv';
    if (f.indexOf('premium') !== -1) return 'premium';
    if (f.indexOf('diesel') !== -1 || f === 'db5') return 'diesel';
    return 'regular';
  }

  var currentFuel = 'regular';
  var currentDistrito = '';
  var mediaEl = document.getElementById('media-ref');
  var medios = {
    regular: mediaEl ? parseFloat(mediaEl.getAttribute('data-regular') || '0') : 0,
    premium: mediaEl ? parseFloat(mediaEl.getAttribute('data-premium') || '0') : 0,
    diesel: mediaEl ? parseFloat(mediaEl.getAttribute('data-diesel') || '0') : 0,
    glp: mediaEl ? parseFloat(mediaEl.getAttribute('data-glp') || '0') : 0,
    gnv: mediaEl ? parseFloat(mediaEl.getAttribute('data-gnv') || '0') : 0
  };
  var fuelMeta = {
    regular: { label: 'Gasohol Regular', unit: '/gal', tankUnit: 'galones' },
    premium: { label: 'Gasohol Premium', unit: '/gal', tankUnit: 'galones' },
    diesel: { label: 'Diésel B5', unit: '/gal', tankUnit: 'galones' },
    glp: { label: 'GLP', unit: '/gal', tankUnit: 'galones' },
    gnv: { label: 'GNV', unit: '/m³', tankUnit: 'm³' }
  };

  function getVolumen() {
    var inp = document.getElementById('calc-litros');
    var v = inp ? parseFloat(inp.value) : 12;
    return (isFinite(v) && v >= 1 && v <= 150) ? v : 12;
  }

  function updateCards() {
    var vol = getVolumen();
    var meta = fuelMeta[currentFuel] || fuelMeta.regular;
    var ref = medios[currentFuel] || 0;

    var kpiName = document.getElementById('kpi-fuel-name');
    if (kpiName) kpiName.textContent = meta.label;
    var kpiMedia = document.getElementById('kpi-media-val');
    if (kpiMedia && ref > 0) kpiMedia.textContent = 'S/ ' + ref.toFixed(2) + meta.unit;
    var rankTitle = document.getElementById('ranking-fuel-title');
    if (rankTitle) rankTitle.textContent = meta.label;
    var calcLbl = document.getElementById('calc-label');
    if (calcLbl) calcLbl.textContent = 'Tamaño de tanque (' + meta.tankUnit + ')';

    document.querySelectorAll('main .stations-list').forEach(function (listEl) {
      if (listEl.closest('#near-me-results')) return;
      var cards = Array.prototype.slice.call(listEl.querySelectorAll('.station-card'));
      cards.sort(function (a, b) {
        var pa = parseFloat(a.getAttribute('data-' + currentFuel) || '0');
        var pb = parseFloat(b.getAttribute('data-' + currentFuel) || '0');
        if (pa <= 0 && pb <= 0) return 0;
        if (pa <= 0) return 1;
        if (pb <= 0) return -1;
        return pa - pb;
      });
      cards.forEach(function (card) {
        listEl.appendChild(card);
        var p = parseFloat(card.getAttribute('data-' + currentFuel) || '0');
        var cardDist = normText(card.getAttribute('data-distrito') || '');
        var distMatch = !currentDistrito || cardDist === normText(currentDistrito);
        var priceBox = card.querySelector('.price-val');
        var fuelLbl = card.querySelector('.price-fuel-lbl');
        var diffBadge = card.querySelector('.diff-badge');
        if (!priceBox || !diffBadge) return;
        if (p > 0 && distMatch) {
          card.style.display = '';
          priceBox.textContent = 'S/ ' + p.toFixed(2) + meta.unit;
          if (fuelLbl) fuelLbl.textContent = meta.label;
          var tankCost = p * vol;
          if (ref > 0) {
            var diff = p - ref;
            var save = (ref - p) * vol;
            if (diff <= -0.05) {
              diffBadge.className = 'badge badge-cheap diff-badge';
              diffBadge.textContent = 'Ahorras S/ ' + save.toFixed(2) + ' · Tanque: S/ ' + tankCost.toFixed(2);
            } else if (diff >= 0.30) {
              diffBadge.className = 'badge badge-high diff-badge';
              diffBadge.textContent = '+S/ ' + diff.toFixed(2) + ' vs media · Tanque: S/ ' + tankCost.toFixed(2);
            } else {
              diffBadge.className = 'badge badge-mid diff-badge';
              diffBadge.textContent = (diff >= 0 ? '+' : '') + diff.toFixed(2) + ' vs media · Tanque: S/ ' + tankCost.toFixed(2);
            }
          } else {
            diffBadge.className = 'badge badge-mid diff-badge';
            diffBadge.textContent = 'Tanque (' + vol + ' ' + meta.tankUnit + '): S/ ' + tankCost.toFixed(2);
          }
        } else {
          card.style.display = 'none';
        }
      });
    });
  }

  var nearBtn = document.getElementById('btn-near-me');
  var nearStatus = document.getElementById('near-me-status');
  var nearResults = document.getElementById('near-me-results');
  var geoCache = null;
  var userCoords = null;
  var nearRadiusKm = 10;
  var nearSort = 'dist';

  function haversineKm(lat1, lon1, lat2, lon2) {
    var R = 6371;
    var dLat = (lat2 - lat1) * Math.PI / 180;
    var dLon = (lon2 - lon1) * Math.PI / 180;
    var a = Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(lat1 * Math.PI / 180) * Math.cos(lat2 * Math.PI / 180) *
      Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return 2 * R * Math.asin(Math.sqrt(a));
  }

  function escHtml(s) {
    return String(s || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function renderNearMe() {
    if (!nearResults || !geoCache || !userCoords) return;
    var meta = fuelMeta[currentFuel] || fuelMeta.regular;
    var vol = getVolumen();
    var fuelKey = currentFuel === 'premium' ? 'pr' : (currentFuel === 'diesel' ? 'di' : (currentFuel === 'glp' ? 'glp' : (currentFuel === 'gnv' ? 'gnv' : 'r')));
    var list = geoCache
      .filter(function (g) { return (g[fuelKey] || 0) > 0; })
      .map(function (g) {
        return { item: g, dist: haversineKm(userCoords.lat, userCoords.lng, g.lat, g.lng), price: g[fuelKey] };
      })
      .filter(function (x) { return x.dist <= nearRadiusKm; });

    list.sort(function (a, b) {
      return nearSort === 'price' ? (a.price - b.price || a.dist - b.dist) : (a.dist - b.dist || a.price - b.price);
    });

    var controlsHtml = '<div style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:12px;">' +
      '<strong style="font-size:0.9rem;">Radio:</strong>' +
      [5, 10, 25].map(function (r) {
        return '<button type="button" class="fuel-btn ' + (nearRadiusKm === r ? 'active' : '') + '" data-near-r="' + r + '">' + r + ' km</button>';
      }).join('') +
      '<strong style="font-size:0.9rem;margin-left:8px;">Ordenar:</strong>' +
      '<button type="button" class="fuel-btn ' + (nearSort === 'dist' ? 'active' : '') + '" data-near-s="dist">Más cercana</button>' +
      '<button type="button" class="fuel-btn ' + (nearSort === 'price' ? 'active' : '') + '" data-near-s="price">Más barata</button>' +
      '</div>';

    var top = list.slice(0, 12);
    var cardsHtml = top.length ? top.map(function (x) {
      var g = x.item;
      var q = encodeURIComponent((g.n || '') + ' ' + (g.a || '') + ' ' + (g.d || '') + ' Peru');
      var mapHref = isIOS ? ('https://maps.apple.com/?q=' + q) : ('https://www.google.com/maps/search/?api=1&query=' + q);
      var tankCost = x.price * vol;
      return '<article class="station-card">' +
        '<div><div class="station-brand">' + escHtml(g.n) + '</div>' +
        '<div class="station-addr">' + escHtml(g.d) + (g.a ? ' — ' + escHtml(g.a) : '') + '</div>' +
        '<div class="station-meta"><span class="badge badge-mid">A ' + x.dist.toFixed(1) + ' km</span><span>Tanque: <strong class="mono">S/ ' + tankCost.toFixed(2) + '</strong></span></div></div>' +
        '<div class="price-box"><div class="price-val mono">S/ ' + x.price.toFixed(2) + meta.unit + '</div>' +
        '<div style="font-size:0.75rem;color:#6B6F77;margin-bottom:4px;">' + meta.label + '</div>' +
        '<a class="btn-maps" href="' + mapHref + '" target="_blank" rel="noopener noreferrer">Cómo llegar (Maps)</a></div></article>';
    }).join('') : '<div style="padding:12px;background:#fff;border-radius:12px;color:#6B6F77;">No hay grifos con ' + meta.label + ' en ' + nearRadiusKm + ' km. Prueba ampliar el radio a 25 km.</div>';

    nearResults.innerHTML = controlsHtml + '<div class="stations-list">' + cardsHtml + '</div>';
    nearResults.querySelectorAll('[data-near-r]').forEach(function (b) {
      b.addEventListener('click', function () { nearRadiusKm = parseInt(b.getAttribute('data-near-r'), 10); renderNearMe(); });
    });
    nearResults.querySelectorAll('[data-near-s]').forEach(function (b) {
      b.addEventListener('click', function () { nearSort = b.getAttribute('data-near-s'); renderNearMe(); });
    });
  }

  function syncHeroFuel(fuel) {
    var fKey = (fuel === 'premium' || fuel === 'diesel') ? fuel : 'regular';
    document.querySelectorAll('.gr-fuel-card[data-fuel]').forEach(function (c) {
      c.classList.toggle('active', c.getAttribute('data-fuel') === fKey);
    });
    document.querySelectorAll('.gr-lens-chip').forEach(function (chip) {
      var p = chip.getAttribute('data-' + fKey);
      var b = chip.getAttribute('data-brand');
      if (p && b) chip.textContent = b + ' · S/ ' + p;
    });
    var pin = document.getElementById('grLensPin');
    if (pin) {
      var activeChip = document.querySelector('.gr-lens-chip.active');
      var pinBrand = (activeChip && activeChip.getAttribute('data-brand')) || pin.getAttribute('data-brand') || 'Lima';
      var pinPrice = (activeChip && activeChip.getAttribute('data-' + fKey)) || pin.getAttribute('data-' + fKey);
      if (pinPrice) pin.textContent = pinBrand + ' · S/ ' + pinPrice + '/gal';
    }
  }

  function syncTankDefault(nextFuel) {
    var inp = document.getElementById('calc-litros');
    if (!inp) return;
    if (nextFuel === 'gnv' && inp.value === '12') {
      inp.value = '18';
    } else if (nextFuel !== 'gnv' && inp.value === '18') {
      inp.value = '12';
    }
  }

  document.querySelectorAll('.fuel-btn[data-fuel]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      document.querySelectorAll('.fuel-btn[data-fuel]').forEach(function (b) { b.classList.remove('active'); });
      btn.classList.add('active');
      currentFuel = normalizeFuel(btn.getAttribute('data-fuel'));
      syncTankDefault(currentFuel);
      syncHeroFuel(currentFuel);
      updateCards();
      renderNearMe();
    });
  });

  document.querySelectorAll('.gr-fuel-card[data-fuel]').forEach(function (card) {
    card.addEventListener('click', function () {
      var f = normalizeFuel(card.getAttribute('data-fuel'));
      currentFuel = f;
      document.querySelectorAll('.fuel-btn[data-fuel]').forEach(function (b) {
        b.classList.toggle('active', b.getAttribute('data-fuel') === f);
      });
      syncTankDefault(f);
      syncHeroFuel(f);
      updateCards();
      renderNearMe();
    });
  });

  var distSelect = document.getElementById('filter-distrito');
  if (distSelect) {
    distSelect.addEventListener('change', function () {
      currentDistrito = distSelect.value || '';
      updateCards();
    });
  }

  var litrosInp = document.getElementById('calc-litros');
  if (litrosInp) {
    litrosInp.addEventListener('input', function () {
      updateCards();
      renderNearMe();
    });
  }

  var searchInp = document.getElementById('search-muni');
  var resultsBox = document.getElementById('search-results-box');
  if (searchInp && resultsBox && Array.isArray(window.GH_INDEX)) {
    searchInp.addEventListener('input', function () {
      var q = normText(searchInp.value);
      if (q.length < 2) {
        resultsBox.innerHTML = '';
        return;
      }
      var matches = window.GH_INDEX.filter(function (it) {
        return normText(it.n).indexOf(q) !== -1;
      }).slice(0, 8);
      if (!matches.length) {
        resultsBox.innerHTML = '<div style="padding:10px 14px;background:#fff;border-radius:12px;margin-top:10px;color:#6B6F77;">Sin coincidencias. Prueba con Callao, Bellavista, Ventanilla, Miraflores, Lima o Arequipa.</div>';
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
      var fKey = (currentFuel === 'premium' || currentFuel === 'diesel') ? currentFuel : 'regular';
      var pin = document.getElementById('grLensPin');
      var p = chip.getAttribute('data-' + fKey) || chip.getAttribute('data-regular');
      if (pin && p) pin.textContent = chip.getAttribute('data-brand') + ' · S/ ' + p + '/gal';
    });
  });

  if (nearBtn && nearStatus) {
    nearBtn.addEventListener('click', function () {
      if (!navigator.geolocation) {
        nearStatus.hidden = false;
        nearStatus.textContent = 'Tu navegador no soporta geolocalización.';
        return;
      }
      nearBtn.disabled = true;
      nearStatus.hidden = false;
      nearStatus.textContent = 'Obteniendo tu ubicación y cargando grifos cercanos...';
      navigator.geolocation.getCurrentPosition(function (pos) {
        userCoords = { lat: pos.coords.latitude, lng: pos.coords.longitude };
        var loadGeo = geoCache ? Promise.resolve(geoCache) : fetch('estaciones_geo.json').then(function (r) { return r.json(); });
        loadGeo.then(function (data) {
          geoCache = data;
          nearBtn.disabled = false;
          nearStatus.textContent = 'Ubicación detectada (' + data.length + ' grifos analizados).';
          renderNearMe();
        }).catch(function () {
          nearBtn.disabled = false;
          nearStatus.textContent = 'No se pudo cargar estaciones_geo.json.';
        });
      }, function () {
        nearBtn.disabled = false;
        nearStatus.textContent = 'Permiso de ubicación denegado o no disponible.';
      }, { enableHighAccuracy: false, timeout: 10000 });
    });
  }

  updateCards();
})();
