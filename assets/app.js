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
      // Geolocalización "Cerca de mí"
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
    var fuelKey = currentFuel === 'premium' ? 'pr' : (currentFuel === 'diesel' ? 'di' : (currentFuel === 'glp' ? 'glp' : 'r'));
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
      var mapHref = isIOS ? ('https://maps.apple.com/?q=' + q) : ('https://www.google.com/maps/dir/?api=1&destination=' + g.lat + ',' + g.lng);
      return '<article class="station-card">' +
        '<div><div class="station-brand">' + escHtml(g.n) + '</div>' +
        '<div class="station-addr">' + escHtml(g.a) + ' · ' + escHtml(g.d) + '</div>' +
        '<div class="station-meta"><span class="badge badge-mid">A ' + x.dist.toFixed(1) + ' km</span></div></div>' +
        '<div class="price-box"><div class="price-val mono">S/ ' + x.price.toFixed(2) + '</div>' +
        '<a class="btn-maps" href="' + mapHref + '" target="_blank" rel="noopener noreferrer">Cómo llegar (Maps)</a></div></article>';
    }).join('') : '<div style="padding:12px;background:#fff;border-radius:12px;color:#6B6F77;">No hay grifos en ' + nearRadiusKm + ' km. Prueba ampliar el radio a 25 km.</div>';

    nearResults.innerHTML = controlsHtml + '<div class="stations-list">' + cardsHtml + '</div>';
    nearResults.querySelectorAll('[data-near-r]').forEach(function (b) {
      b.addEventListener('click', function () { nearRadiusKm = parseInt(b.getAttribute('data-near-r'), 10); renderNearMe(); });
    });
    nearResults.querySelectorAll('[data-near-s]').forEach(function (b) {
      b.addEventListener('click', function () { nearSort = b.getAttribute('data-near-s'); renderNearMe(); });
    });
  }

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
    });
  }

  document.querySelectorAll('.fuel-btn[data-fuel]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      document.querySelectorAll('.fuel-btn[data-fuel]').forEach(function (b) { b.classList.remove('active'); });
      btn.classList.add('active');
      currentFuel = btn.getAttribute('data-fuel') || 'regular';
      // Geolocalización "Cerca de mí"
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
    var fuelKey = currentFuel === 'premium' ? 'pr' : (currentFuel === 'diesel' ? 'di' : (currentFuel === 'glp' ? 'glp' : 'r'));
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
      var mapHref = isIOS ? ('https://maps.apple.com/?q=' + q) : ('https://www.google.com/maps/dir/?api=1&destination=' + g.lat + ',' + g.lng);
      return '<article class="station-card">' +
        '<div><div class="station-brand">' + escHtml(g.n) + '</div>' +
        '<div class="station-addr">' + escHtml(g.a) + ' · ' + escHtml(g.d) + '</div>' +
        '<div class="station-meta"><span class="badge badge-mid">A ' + x.dist.toFixed(1) + ' km</span></div></div>' +
        '<div class="price-box"><div class="price-val mono">S/ ' + x.price.toFixed(2) + '</div>' +
        '<a class="btn-maps" href="' + mapHref + '" target="_blank" rel="noopener noreferrer">Cómo llegar (Maps)</a></div></article>';
    }).join('') : '<div style="padding:12px;background:#fff;border-radius:12px;color:#6B6F77;">No hay grifos en ' + nearRadiusKm + ' km. Prueba ampliar el radio a 25 km.</div>';

    nearResults.innerHTML = controlsHtml + '<div class="stations-list">' + cardsHtml + '</div>';
    nearResults.querySelectorAll('[data-near-r]').forEach(function (b) {
      b.addEventListener('click', function () { nearRadiusKm = parseInt(b.getAttribute('data-near-r'), 10); renderNearMe(); });
    });
    nearResults.querySelectorAll('[data-near-s]').forEach(function (b) {
      b.addEventListener('click', function () { nearSort = b.getAttribute('data-near-s'); renderNearMe(); });
    });
  }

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

  // Geolocalización "Cerca de mí"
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
    var fuelKey = currentFuel === 'premium' ? 'pr' : (currentFuel === 'diesel' ? 'di' : (currentFuel === 'glp' ? 'glp' : 'r'));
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
      var mapHref = isIOS ? ('https://maps.apple.com/?q=' + q) : ('https://www.google.com/maps/dir/?api=1&destination=' + g.lat + ',' + g.lng);
      return '<article class="station-card">' +
        '<div><div class="station-brand">' + escHtml(g.n) + '</div>' +
        '<div class="station-addr">' + escHtml(g.a) + ' · ' + escHtml(g.d) + '</div>' +
        '<div class="station-meta"><span class="badge badge-mid">A ' + x.dist.toFixed(1) + ' km</span></div></div>' +
        '<div class="price-box"><div class="price-val mono">S/ ' + x.price.toFixed(2) + '</div>' +
        '<a class="btn-maps" href="' + mapHref + '" target="_blank" rel="noopener noreferrer">Cómo llegar (Maps)</a></div></article>';
    }).join('') : '<div style="padding:12px;background:#fff;border-radius:12px;color:#6B6F77;">No hay grifos en ' + nearRadiusKm + ' km. Prueba ampliar el radio a 25 km.</div>';

    nearResults.innerHTML = controlsHtml + '<div class="stations-list">' + cardsHtml + '</div>';
    nearResults.querySelectorAll('[data-near-r]').forEach(function (b) {
      b.addEventListener('click', function () { nearRadiusKm = parseInt(b.getAttribute('data-near-r'), 10); renderNearMe(); });
    });
    nearResults.querySelectorAll('[data-near-s]').forEach(function (b) {
      b.addEventListener('click', function () { nearSort = b.getAttribute('data-near-s'); renderNearMe(); });
    });
  }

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
