# -*- coding: utf-8 -*-
"""Generador estático de GasolinasHoy Perú (https://pe.gasolinashoy.com).
Fuente oficial gratuita: Osinergmin Facilito / Reporte Diario SCOP (CSV público oficial).
"""
import csv
import html
import io
import json
import os
import re
import unicodedata
import urllib.request
from datetime import datetime
from urllib.parse import quote_plus

BASE_URL = "https://pe.gasolinashoy.com"
ADSENSE_CLIENT = "ca-pub-5933333162299846"
CONTACT_EMAIL = "v3digitales.oficial@gmail.com"
ASSET_VER = "20261206v1"

OSINERGMIN_CSV_URL = (
    "https://www.osinergmin.gob.pe/seccion/centro_documental/hidrocarburos/"
    "SCOP/SCOP-DOCS/Reporte-Diario/CL-Registro-precios-DMA-V-CCA-CCE.csv"
)

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _slugify(texto: str) -> str:
    t = unicodedata.normalize("NFKD", (texto or "departamento").strip()).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-zA-Z0-9]+", "-", t.lower()).strip("-")
    return s[:48] or "departamento"


def _clasificar_producto(prod: str) -> str | None:
    p = (prod or "").upper()
    if "GASOHOL REGULAR" in p or "REGULAR" in p and "GASOHOL" in p:
        return "regular"
    if "GASOHOL PREMIUM" in p or "PREMIUM" in p and "GASOHOL" in p:
        return "premium"
    if "DIESEL B5" in p or "DB5" in p or "DIÉSEL" in p or "DIESEL" in p:
        return "diesel"
    if "GLP" in p:
        return "glp"
    return None


def cargar_grifos_osinergmin(max_bytes: int = 3_500_000) -> list[dict]:
    req = urllib.request.Request(OSINERGMIN_CSV_URL, headers={"User-Agent": "GasolinasHoyPE/1.0"})
    chunks: list[bytes] = []
    total = 0
    with urllib.request.urlopen(req, timeout=30) as resp:
        while total < max_bytes:
            block = resp.read(65536)
            if not block:
                break
            chunks.append(block)
            total += len(block)

    raw_txt = b"".join(chunks).decode("latin-1", errors="ignore")
    # Descartar última línea potencialmente truncada
    last_nl = raw_txt.rfind("\n")
    if last_nl > 0:
        raw_txt = raw_txt[:last_nl]

    reader = csv.DictReader(io.StringIO(raw_txt), delimiter=";")
    agrupado: dict[str, dict] = {}
    for row in reader:
        act = (row.get("ACTIVIDAD") or "").upper()
        if "GRIFO" not in act and "ESTACI" not in act:
            continue
        tipo = _clasificar_producto(row.get("PRODUCTO") or "")
        if not tipo:
            continue
        try:
            precio = float((row.get("PRECIO DE VENTA (SOLES)") or "").replace(",", ".").strip())
        except ValueError:
            continue
        if not (2.0 <= precio <= 40.0):
            continue

        nombre = " ".join((row.get("RAZÓN SOCIAL") or row.get("RAZON SOCIAL") or "Grifo").split())
        depto = " ".join((row.get("DEPARTAMENTO") or "").split()).title()
        prov = " ".join((row.get("PROVINCIA") or "").split()).title()
        dist = " ".join((row.get("DISTRITO") or "").split()).title()
        direccion = " ".join((row.get("DIRECCIÓN") or row.get("DIRECCION") or "").split())
        reg_id = (row.get("REGISTRO DE HIDROCARBUROS") or "").strip()
        if not depto:
            continue

        key = f"{reg_id}|{nombre}|{dist}"
        if key not in agrupado:
            agrupado[key] = {
                "id": reg_id or key,
                "nombre": nombre,
                "departamento": depto,
                "depto_slug": _slugify(depto),
                "provincia": prov,
                "distrito": dist,
                "direccion": direccion,
                "regular": 0.0,
                "premium": 0.0,
                "diesel": 0.0,
                "glp": 0.0,
            }
        prev = agrupado[key][tipo]
        if prev == 0.0 or precio < prev:
            agrupado[key][tipo] = round(precio, 2)

    return list(agrupado.values())


def _head_html(title: str, desc: str, canonical: str, prefix: str = "", extra_head: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="es-PE">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(desc)}">
  <link rel="canonical" href="{html.escape(canonical)}">
  <meta property="og:locale" content="es_PE">
  <meta property="og:type" content="website">
  <meta property="og:title" content="{html.escape(title)}">
  <meta property="og:description" content="{html.escape(desc)}">
  <meta property="og:url" content="{html.escape(canonical)}">
  <meta property="og:site_name" content="GasolinasHoy Perú">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Inter+Tight:wght@700;800&family=JetBrains+Mono:wght@500;700&family=Space+Grotesk:wght@600;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="{prefix}assets/style.css?v={ASSET_VER}">
  <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_CLIENT}" crossorigin="anonymous"></script>
  {extra_head}
</head>"""


def _nav_html(prefix: str = "") -> str:
    return f"""<div class="gr-nav-shell" style="padding:14px 18px 0;">
  <header class="gr-nav-pill">
    <a class="gr-logo" href="{prefix}index.html">
      <span class="gr-logo-badge">G</span>
      <span>GasolinasHoy PE</span>
    </a>
    <nav class="gr-nav-links" aria-label="Navegación principal">
      <a class="active" href="{prefix}index.html#buscador"><span class="gr-nav-dot"></span> Buscador</a>
      <a href="{prefix}index.html#ranking">Ranking nacional</a>
      <a href="{prefix}index.html#departamentos">Departamentos</a>
    </nav>
    <a class="gr-nav-btn" href="{prefix}index.html#buscador">Comparar ahora <span class="gr-arrow">→</span></a>
  </header>
</div>"""


def _footer_html(fecha_str: str, prefix: str = "") -> str:
    return f"""<footer><div class="wrap">GasolinasHoy Perú · Fuente oficial: Osinergmin Facilito / SCOP ({html.escape(fecha_str)}).<div class="gh-footer-links"><a href="{prefix}sobre-nosotros.html">Sobre nosotros</a><a href="{prefix}contacto.html">Contacto</a><a href="{prefix}aviso-legal.html">Aviso Legal</a><a href="{prefix}privacidad.html">Privacidad</a><a href="{prefix}cookies.html">Cookies</a></div></div></footer>
<div id="ghCookieBanner" class="gh-cookie-banner" hidden><span>Usamos almacenamiento local técnico y cookies publicitarias de terceros (Google AdSense) si las aceptas. <a href="{prefix}cookies.html">Política de Cookies</a></span><div style="display:flex;gap:8px;"><button type="button" class="fuel-btn active" onclick="setGhCookie('accepted')">Aceptar</button><button type="button" class="fuel-btn" onclick="setGhCookie('rejected')">Rechazar</button></div></div>
<script src="{prefix}assets/app.js?v={ASSET_VER}"></script>"""


def _render_card(st: dict, media_reg: float) -> str:
    p = st["regular"] or st["premium"] or st["diesel"] or st["glp"]
    diff = p - media_reg if media_reg > 0 and st["regular"] > 0 else 0.0
    save = -diff * 12.0
    badge_cls = "badge-cheap" if diff <= -0.05 else ("badge-high" if diff >= 0.30 else "badge-mid")
    badge_txt = f"S/ {diff:.2f} · Ahorras S/ {save:.2f}" if diff <= -0.05 else f"{diff:+.2f} S/ vs media"
    reg_s = f"S/ {st['regular']:.2f}" if st["regular"] > 0 else "—"
    prem_s = f"S/ {st['premium']:.2f}" if st["premium"] > 0 else "—"
    dies_s = f"S/ {st['diesel']:.2f}" if st["diesel"] > 0 else "—"
    glp_s = f"S/ {st['glp']:.2f}" if st["glp"] > 0 else "—"
    q = quote_plus(f"{st['nombre']} {st['direccion']} {st['distrito']} {st['departamento']} Peru")
    gmaps = f"https://www.google.com/maps/search/?api=1&query={q}"
    amaps = f"https://maps.apple.com/?q={q}"
    return f"""<article class="station-card" data-regular="{st['regular']:.2f}" data-premium="{st['premium']:.2f}" data-diesel="{st['diesel']:.2f}" data-glp="{st['glp']:.2f}">
  <div>
    <div class="station-brand">{html.escape(st['nombre'])}</div>
    <div class="station-addr">{html.escape(st['direccion'])} · {html.escape(st['distrito'])}, {html.escape(st['departamento'])}</div>
    <div class="station-meta">
      <span>Regular: <strong class="mono">{reg_s}</strong></span>
      <span>Premium: <strong class="mono">{prem_s}</strong></span>
      <span>Diésel B5: <strong class="mono">{dies_s}</strong></span>
      <span>GLP: <strong class="mono">{glp_s}</strong></span>
    </div>
  </div>
  <div class="price-box">
    <div class="price-val mono">S/ {p:.2f}</div>
    <div><span class="badge {badge_cls} diff-badge">{badge_txt}</span></div>
    <a class="btn-maps" href="{gmaps}" data-apple-href="{amaps}" target="_blank" rel="noopener noreferrer">Cómo llegar (Maps)</a>
  </div>
</article>"""


def _calcular_medias(lista: list[dict]) -> dict[str, float]:
    out = {}
    for k in ("regular", "premium", "diesel", "glp"):
        vals = [x[k] for x in lista if x[k] > 0]
        out[k] = round(sum(vals) / len(vals), 2) if vals else 0.0
    return out


def generar_sitio() -> None:
    print("[PE] Descargando datos oficiales públicos de Osinergmin Facilito / SCOP...")
    grifos = cargar_grifos_osinergmin()
    fecha_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    medias = _calcular_medias(grifos)
    print(f"[PE] Grifos válidos: {len(grifos)} | Media Gasohol Regular: S/ {medias['regular']:.2f}")

    por_depto: dict[str, tuple[str, list[dict]]] = {}
    for g in grifos:
        slug = g["depto_slug"]
        if slug not in por_depto:
            por_depto[slug] = (g["departamento"], [])
        por_depto[slug][1].append(g)

    deptos_ordenados = sorted(por_depto.items(), key=lambda x: len(x[1][1]), reverse=True)[:24]
    index_js_data = [
        {"n": nombre, "u": f"departamento/{slug}/index.html", "c": len(ests)}
        for slug, (nombre, ests) in deptos_ordenados
    ]

    top_nac = sorted([s for s in grifos if s["regular"] > 0], key=lambda x: x["regular"])[:15]
    cards_html = "\n".join(_render_card(s, medias["regular"]) for s in top_nac)
    deptos_links = "\n".join(
        f'<a class="fuel-btn" href="departamento/{slug}/index.html">{html.escape(nombre)} ({len(ests)})</a>'
        for slug, (nombre, ests) in deptos_ordenados
    )

    schema_ld = json.dumps({
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "GasolinasHoy Perú",
        "url": f"{BASE_URL}/",
        "applicationCategory": "UtilitiesApplication",
        "operatingSystem": "Web",
        "inLanguage": "es-PE",
    }, ensure_ascii=False)

    index_html = f"""{_head_html(
        "Grifos más baratos en Perú hoy · Precios Osinergmin Facilito",
        "Compara precios oficiales de Gasohol Regular, Premium, Diésel B5 y GLP en Perú con datos públicos de Osinergmin Facilito.",
        f"{BASE_URL}/",
        extra_head=f'<script type="application/ld+json">{schema_ld}</script>',
    )}
<body>
<section class="gr-hero-wrap" aria-label="Comparador interactivo de grifos en Perú">
  <div id="grMapBg" class="gr-map-bg">
    <svg class="gr-map-svg" viewBox="0 0 1200 700" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <rect width="1200" height="700" fill="#F4F0E8" />
      <g fill="#EFE8DC">
        <rect x="40" y="30" width="170" height="105" rx="10" />
        <rect x="260" y="30" width="210" height="105" rx="10" />
        <rect x="520" y="30" width="220" height="105" rx="10" />
        <rect x="40" y="190" width="170" height="140" rx="10" />
        <rect x="450" y="190" width="290" height="105" rx="10" />
        <rect x="40" y="385" width="210" height="145" rx="10" />
        <rect x="300" y="385" width="220" height="145" rx="10" />
      </g>
      <g stroke="#FFFFFF" stroke-linecap="round">
        <line x1="0" y1="160" x2="1200" y2="160" stroke-width="22" />
        <line x1="0" y1="355" x2="1200" y2="355" stroke-width="24" />
        <line x1="235" y1="0" x2="235" y2="700" stroke-width="20" />
        <line x1="765" y1="0" x2="765" y2="700" stroke-width="22" />
      </g>
      <g fill="#9CA3AF" font-family="Inter,sans-serif" font-size="11" font-weight="700" letter-spacing="1.4">
        <text x="110" y="164">AV. JAVIER PRADO</text>
        <text x="530" y="359">AV. AREQUIPA</text>
        <text x="239" y="480" transform="rotate(-90 239 480)">PANAMERICANA SUR</text>
      </g>
    </svg>
  </div>
  {_nav_html()}
  <div class="gr-grid">
    <div>
      <div class="gr-live-pill">
        <span class="gr-pulse-dot"></span>
        <span class="gr-live-tag">EN VIVO</span>
        <span><strong>{len(grifos)}</strong> grifos Osinergmin</span>
      </div>
      <h1 class="gr-h1">Ahorra en cada tanqueada, <span class="gr-h1-accent">en tu ruta.</span></h1>
      <p class="gr-sub">Precios públicos oficiales de Osinergmin Facilito actualizados ({html.escape(fecha_str)}). Compara Gasohol Regular, Premium, Diésel B5 y GLP en soles (S/).</p>
      <div class="gr-actions">
        <a class="gr-btn-primary" href="#buscador">Buscar grifo barato <span>→</span></a>
        <a class="gr-btn-secondary" href="#departamentos">Ver departamentos</a>
      </div>
    </div>
    <div class="gr-iphone" aria-label="Vista previa móvil del comparador">
      <div class="gr-iphone-screen">
        <div class="gr-status-bar"><span>9:41</span><div class="gr-island"></div><span>5G</span></div>
        <div class="gr-lens-window">
          <div id="grLensPin" class="gr-lens-pin">Regular · S/ {medias['regular']:.2f}</div>
          <button type="button" class="gr-lens-chip active" data-brand="Regular" data-price="{medias['regular']:.2f}" style="left:14%;top:22%;">Regular · S/ {medias['regular']:.2f}</button>
          <button type="button" class="gr-lens-chip" data-brand="Premium" data-price="{medias['premium']:.2f}" style="right:10%;top:24%;">Premium · S/ {medias['premium']:.2f}</button>
          <button type="button" class="gr-lens-chip" data-brand="Diésel" data-price="{medias['diesel']:.2f}" style="left:12%;bottom:18%;">Diésel · S/ {medias['diesel']:.2f}</button>
        </div>
        <div class="gr-sheet">
          <div class="gr-fuel-cards">
            <div class="gr-fuel-card active"><div class="fn">Regular</div><div class="fp mono">S/ {medias['regular']:.2f}</div></div>
            <div class="gr-fuel-card"><div class="fn">Premium</div><div class="fp mono">S/ {medias['premium']:.2f}</div></div>
            <div class="gr-fuel-card"><div class="fn">Diésel B5</div><div class="fp mono">S/ {medias['diesel']:.2f}</div></div>
          </div>
        </div>
      </div>
    </div>
  </div>
</section>

<main class="wrap">
  <section class="hero" id="buscador">
    <h2>Buscador por departamento y calculadora de tanque</h2>
    <p class="lead">Media nacional Gasohol Regular: <strong class="mono">S/ {medias['regular']:.2f}</strong> · Elige combustible y galones de tu tanque.</p>
    <div id="media-ref" data-regular="{medias['regular']:.2f}" data-premium="{medias['premium']:.2f}" data-diesel="{medias['diesel']:.2f}" data-glp="{medias['glp']:.2f}"></div>
    <div class="fuel-tabs" role="tablist" aria-label="Seleccionar combustible">
      <button type="button" class="fuel-btn active" data-fuel="regular">Gasohol Regular</button>
      <button type="button" class="fuel-btn" data-fuel="premium">Gasohol Premium</button>
      <button type="button" class="fuel-btn" data-fuel="diesel">Diésel B5</button>
      <button type="button" class="fuel-btn" data-fuel="glp">GLP</button>
    </div>
    <div class="controls-panel" style="grid-template-columns: 2fr 1fr;">
      <div class="ctrl">
        <label for="search-muni">Buscar departamento</label>
        <input id="search-muni" type="search" placeholder="Ej: Lima, Arequipa, Trujillo, Cusco, Piura...">
      </div>
      <div class="ctrl">
        <label for="calc-litros">Tamaño de tanque (galones)</label>
        <input id="calc-litros" type="number" min="1" max="80" value="12">
      </div>
    </div>
    <div id="search-results-box" class="search-results"></div>
    <div class="kpi-strip">
      <div class="kpi"><div class="lbl">Media Regular</div><div class="val mono" id="kpi-media-val">S/ {medias['regular']:.2f}</div></div>
      <div class="kpi"><div class="lbl">Media Premium</div><div class="val mono">S/ {medias['premium']:.2f}</div></div>
      <div class="kpi"><div class="lbl">Media Diésel B5</div><div class="val mono">S/ {medias['diesel']:.2f}</div></div>
      <div class="kpi"><div class="lbl">Grifos analizados</div><div class="val mono">{len(grifos)}</div></div>
    </div>
  </section>

  <section id="ranking" style="margin-top:24px;">
    <h2>Ranking nacional · Grifos más baratos (Gasohol Regular)</h2>
    <div class="stations-list">{cards_html}</div>
  </section>

  <section id="departamentos" style="margin-top:34px;">
    <h2>Departamentos principales de Perú</h2>
    <div style="display:flex;flex-wrap:wrap;gap:10px;margin-top:14px;">{deptos_links}</div>
  </section>
</main>
<script>window.GH_INDEX = {json.dumps(index_js_data, ensure_ascii=False)};</script>
{_footer_html(fecha_str)}
</body></html>"""

    with open(os.path.join(ROOT_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(index_html)

    sitemap_urls = [
        f"{BASE_URL}/",
        f"{BASE_URL}/sobre-nosotros.html",
        f"{BASE_URL}/contacto.html",
        f"{BASE_URL}/aviso-legal.html",
        f"{BASE_URL}/privacidad.html",
        f"{BASE_URL}/cookies.html",
    ]

    for slug, (nombre, ests) in deptos_ordenados:
        ddir = os.path.join(ROOT_DIR, "departamento", slug)
        os.makedirs(ddir, exist_ok=True)
        m_d = _calcular_medias(ests)
        top_d = sorted([s for s in ests if s["regular"] > 0], key=lambda x: x["regular"])[:25]
        if not top_d:
            top_d = ests[:25]
        d_cards = "\n".join(_render_card(s, m_d["regular"] or medias["regular"]) for s in top_d)
        d_url = f"{BASE_URL}/departamento/{slug}/"
        sitemap_urls.append(d_url)
        d_html = f"""{_head_html(
            f"Grifos baratos en {nombre} hoy · Precios Osinergmin",
            f"Consulta los grifos más económicos en {nombre}. Gasohol Regular S/ {m_d['regular']:.2f}.",
            d_url,
            prefix="../../",
        )}
<body>
{_nav_html(prefix="../../")}
<main class="wrap" style="padding-top:24px;">
  <h1>Grifos en {html.escape(nombre)}</h1>
  <p class="lead">Grifos analizados: <strong>{len(ests)}</strong> · Media Regular: <strong class="mono">S/ {m_d['regular']:.2f}</strong> · Premium: <strong class="mono">S/ {m_d['premium']:.2f}</strong> · Diésel B5: <strong class="mono">S/ {m_d['diesel']:.2f}</strong></p>
  <div id="media-ref" data-regular="{m_d['regular']:.2f}" data-premium="{m_d['premium']:.2f}" data-diesel="{m_d['diesel']:.2f}" data-glp="{m_d['glp']:.2f}"></div>
  <div class="fuel-tabs">
    <button type="button" class="fuel-btn active" data-fuel="regular">Gasohol Regular</button>
    <button type="button" class="fuel-btn" data-fuel="premium">Gasohol Premium</button>
    <button type="button" class="fuel-btn" data-fuel="diesel">Diésel B5</button>
    <button type="button" class="fuel-btn" data-fuel="glp">GLP</button>
  </div>
  <div class="stations-list">{d_cards}</div>
  <p style="margin-top:24px;"><a href="../../index.html">← Volver al buscador nacional de Perú</a></p>
</main>
{_footer_html(fecha_str, prefix="../../")}
</body></html>"""
        with open(os.path.join(ddir, "index.html"), "w", encoding="utf-8") as f:
            f.write(d_html)

    legal_pages = {
        "aviso-legal.html": (
            "Aviso Legal — GasolinasHoy Perú",
            f"""<h1>Aviso Legal</h1>
<p><strong>GasolinasHoy Perú</strong> (<a href="{BASE_URL}/">{BASE_URL}</a>) es un portal informativo gratuito de consulta de precios de combustibles en la República del Perú.</p>
<h2>Fuente oficial de datos (Osinergmin Facilito)</h2>
<p>Los precios, razones sociales y direcciones mostrados proceden de los datos públicos oficiales de <strong>Osinergmin Facilito / SCOP</strong>. Los importes mostrados tienen carácter informativo; el precio vinculante es siempre el exhibido en el surtidor de cada grifo.</p>
<h2>Contacto</h2>
<p>Correo de contacto: <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>""",
        ),
        "privacidad.html": (
            "Política de Privacidad — GasolinasHoy Perú",
            f"""<h1>Política de Privacidad</h1>
<p>GasolinasHoy Perú no solicita registro ni recopila datos personales identificativos para consultar precios de grifos. Para consultas escriba a <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>""",
        ),
        "cookies.html": (
            "Política de Cookies — GasolinasHoy Perú",
            """<h1>Política de Cookies</h1>
<p>Utilizamos almacenamiento local técnico (<code>gh_cookie_consent</code>) para recordar tu preferencia y, si lo aceptas, cookies publicitarias de Google AdSense.</p>
<p id="cookie-consent-status"></p>
<button type="button" class="fuel-btn active" onclick="openGhCookieBanner()">Cambiar preferencia de cookies</button>""",
        ),
        "sobre-nosotros.html": (
            "Sobre Nosotros — GasolinasHoy Perú",
            """<h1>Sobre GasolinasHoy Perú</h1>
<p>Comparador independiente y gratuito de precios de Gasohol Regular, Premium, Diésel B5 y GLP en Perú basado en los datos públicos de Osinergmin Facilito.</p>""",
        ),
        "contacto.html": (
            "Contacto — GasolinasHoy Perú",
            f"""<h1>Contacto</h1>
<p>Para sugerencias o incidencias técnicas escribe a <a href="mailto:{CONTACT_EMAIL}">{CONTACT_EMAIL}</a>.</p>""",
        ),
    }

    for fname, (title, body) in legal_pages.items():
        l_html = f"""{_head_html(title, title, f"{BASE_URL}/{fname}")}
<body>
{_nav_html()}
<main class="wrap" style="padding:26px 18px;">
  <article class="legal-card">{body}<p style="margin-top:24px;"><a href="index.html">← Volver al buscador nacional</a></p></article>
</main>
{_footer_html(fecha_str)}
</body></html>"""
        with open(os.path.join(ROOT_DIR, fname), "w", encoding="utf-8") as f:
            f.write(l_html)

    sm_items = "\n".join(f"  <url><loc>{html.escape(u)}</loc></url>" for u in sitemap_urls)
    sitemap_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{sm_items}
</urlset>
"""
    with open(os.path.join(ROOT_DIR, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(sitemap_xml)

    print(f"[PE] Generado correctamente: {len(sitemap_urls)} URLs en sitemap.xml")


if __name__ == "__main__":
    generar_sitio()
