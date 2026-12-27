# -*- coding: utf-8 -*-
"""Generador estático de GasolinasHoy Perú (https://pe.gasolinashoy.com).
Fuente oficial gratuita: Osinergmin Facilito / Reporte Diario SCOP (CSV público oficial).
Granularidad: Nacional -> Departamento/Provincia (incl. Callao) -> Distrito (>= 2 grifos).
"""
import csv
import html
import io
import json
import os
import re
import socket
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime
from urllib.parse import quote_plus

# Forzar IPv4 en todas las conexiones (evita Errno 101 en runners sin ruta IPv6)
_orig_getaddrinfo = socket.getaddrinfo


def _getaddrinfo_ipv4(host, port, family=0, type=0, proto=0, flags=0):
    return _orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)


socket.getaddrinfo = _getaddrinfo_ipv4

BASE_URL = "https://pe.gasolinashoy.com"
ADSENSE_CLIENT = "ca-pub-5933333162299846"
CONTACT_EMAIL = "v3digitales.oficial@gmail.com"
ASSET_VER = "20261206v5"

OSINERGMIN_CSV_URL = (
    "https://www.osinergmin.gob.pe/seccion/centro_documental/hidrocarburos/"
    "SCOP/SCOP-DOCS/Reporte-Diario/CL-Registro-precios-DMA-V-CCA-CCE.csv"
)
OSINERGMIN_GLP_CSV_URL = (
    "https://www.osinergmin.gob.pe/seccion/centro_documental/hidrocarburos/"
    "SCOP/SCOP-DOCS/Reporte-Diario/GLP-Registro-precios-PIC-PE-V.csv"
)

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DEPTO_COORDS = {
    "callao": (-12.0566, -77.1181),
    "lima": (-12.0464, -77.0428),
    "arequipa": (-16.4090, -71.5375),
    "la-libertad": (-8.1116, -79.0288),
    "piura": (-5.1945, -80.6328),
    "cusco": (-13.5319, -71.9675),
    "lambayeque": (-6.7714, -79.8409),
    "junin": (-12.0651, -75.2049),
    "ancash": (-9.5278, -77.5278),
    "ica": (-14.0678, -75.7286),
    "loreto": (-3.7437, -73.2516),
    "tacna": (-18.0146, -70.2536),
    "puno": (-15.8402, -70.0219),
    "cajamarca": (-7.1617, -78.5128),
    "san-martin": (-6.4833, -76.3667),
    "ucayali": (-8.3791, -74.5539),
    "huanuco": (-9.9306, -76.2422),
    "ayacucho": (-13.1631, -74.2236),
    "apurimac": (-13.6353, -72.8814),
    "moquegua": (-17.1933, -70.9353),
    "tumbes": (-3.5669, -80.4515),
    "amazonas": (-6.2317, -77.8690),
    "madre-de-dios": (-12.5933, -69.1891),
    "pasco": (-10.6836, -76.2567),
    "huancavelica": (-12.7864, -74.9764),
}

DISTRITO_COORDS = {
    "callao": (-12.0522, -77.1260),
    "bellavista": (-12.0628, -77.1103),
    "la-perla": (-12.0697, -77.1189),
    "ventanilla": (-11.8744, -77.1286),
    "carmen-de-la-legua-reynoso": (-12.0431, -77.0956),
    "mi-peru": (-11.8556, -77.1219),
    "miraflores": (-12.1191, -77.0290),
    "san-isidro": (-12.0977, -77.0365),
    "santiago-de-surco": (-12.1416, -76.9918),
    "san-juan-de-lurigancho": (-11.9875, -77.0014),
    "san-martin-de-porres": (-11.9914, -77.0725),
    "ate": (-12.0256, -76.9186),
    "los-olivos": (-11.9606, -77.0686),
    "comas": (-11.9333, -77.0500),
    "chorrillos": (-12.1869, -77.0156),
    "surquillo": (-12.1128, -77.0114),
    "san-borja": (-12.0964, -77.0019),
    "villa-el-salvador": (-12.2128, -76.9389),
    "villa-maria-del-triunfo": (-12.1639, -76.9403),
    "san-juan-de-miraflores": (-12.1569, -76.9711),
}


def _slugify(texto: str) -> str:
    t = unicodedata.normalize("NFKD", (texto or "distrito").strip()).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-zA-Z0-9]+", "-", t.lower()).strip("-")
    return s[:48] or "distrito"


def _limpiar_nombre_empresa(raw: str) -> str:
    s = " ".join((raw or "").split())
    s = re.sub(
        r"\b(S\.?A\.?C\.?|S\.?R\.?L\.?|E\.?I\.?R\.?L\.?|S\.?A\.?A\.?|S\.?A\.?|"
        r"SOCIEDAD\s+ANONIMA\s+CERRADA|SOCIEDAD\s+ANONIMA|SOCIEDAD\s+COMERCIAL\s+DE\s+RESPONSABILIDAD\s+LIMITADA)\b\.?",
        "",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(r"[\s,\-]+$", "", s).strip()
    s = " ".join(s.split())
    return s.title() if s else "Estación de Servicio"


def _limpiar_direccion(raw: str) -> str:
    s = " ".join((raw or "").split())
    return s.title() if s else ""


def _norm_text(texto: str) -> str:
    t = unicodedata.normalize("NFKD", (texto or "")).encode("ascii", "ignore").decode("ascii")
    return " ".join(t.upper().split())


def _normalizar_depto(depto_raw: str) -> tuple[str, str, str]:
    d = _norm_text(depto_raw)
    if "CALLAO" in d:
        return "Callao", "callao", "Callao (Provincia Constitucional)"
    nombre = d.title()
    return nombre, _slugify(nombre), f"{nombre} (Departamento)"


def _coords_aprox(depto_slug: str, dist_slug: str, key: str) -> tuple[float, float]:
    base = DISTRITO_COORDS.get(dist_slug) or DEPTO_COORDS.get(depto_slug) or (-12.0464, -77.0428)
    h = abs(hash(key))
    dlat = ((h % 100) - 50) * 0.00012
    dlng = (((h // 100) % 100) - 50) * 0.00012
    return round(base[0] + dlat, 6), round(base[1] + dlng, 6)


def _clasificar_producto(prod: str) -> str | None:
    p = _norm_text(prod)
    if "GASOHOL REGULAR" in p or ("REGULAR" in p and "GASOHOL" in p):
        return "regular"
    if "GASOHOL PREMIUM" in p or ("PREMIUM" in p and "GASOHOL" in p):
        return "premium"
    if "DIESEL B5" in p or "DB5" in p or "DIESEL" in p:
        return "diesel"
    if ("GLP" in p or "GAS LICUADO DE PETROLEO" in p) and not any(
        ex in p for ex in ("ENVASADO", "BALON", "CILINDRO")
    ):
        return "glp"
    if "GNV" in p or "GAS NATURAL VEHICULAR" in p:
        return "gnv"
    return None


LITROS_POR_GALON = 3.78541


def _cargar_csv_osinergmin(url: str, agrupado: dict[str, dict], max_bytes: int = 20_000_000) -> None:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
            ),
            "Accept": "text/csv,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Range": f"bytes=0-{max_bytes - 1}",
        },
    )
    chunks: list[bytes] = []
    total = 0
    with urllib.request.urlopen(req, timeout=15) as resp:
        while total < max_bytes:
            block = resp.read(65536)
            if not block:
                break
            chunks.append(block)
            total += len(block)

    raw_txt = b"".join(chunks).decode("utf-8-sig", errors="replace")
    last_nl = raw_txt.rfind("\n")
    if last_nl > 0:
        raw_txt = raw_txt[:last_nl]

    reader = csv.DictReader(io.StringIO(raw_txt), delimiter=";")
    for row in reader:
        act = _norm_text(row.get("ACTIVIDAD") or "")
        if not any(k in act for k in ("GRIFO", "ESTACI", "EE.SS", "EESS", "GASOCENTRO", "GNV")):
            continue
        tipo = _clasificar_producto(row.get("PRODUCTO") or "")
        if not tipo:
            continue
        try:
            precio = float((row.get("PRECIO DE VENTA (SOLES)") or "").replace(",", ".").strip())
        except ValueError:
            continue
        if tipo == "glp":
            if not (0.5 <= precio <= 40.0):
                continue
            unidad = _norm_text(
                row.get("UNIDAD DE MEDIDA") or row.get("UNIDAD") or row.get("UM") or ""
            )
            if "KILO" in unidad or unidad in ("KG", "KGS"):
                continue
            es_galon = "GAL" in unidad or unidad in ("GL", "GLN")
            es_litro = "LITRO" in unidad or unidad in ("L", "LT", "LTS")
            if not es_galon and (es_litro or precio < 4.5):
                precio = precio * LITROS_POR_GALON
        elif tipo == "gnv":
            if not (0.5 <= precio <= 10.0):
                continue
        elif not (2.0 <= precio <= 45.0):
            continue

        raw_razon = row.get("RAZÓN SOCIAL") or row.get("RAZON SOCIAL") or ""
        nombre = _limpiar_nombre_empresa(raw_razon)
        depto_raw = row.get("DEPARTAMENTO") or ""
        if not depto_raw.strip():
            continue
        depto, depto_slug, depto_label = _normalizar_depto(depto_raw)
        prov = " ".join((row.get("PROVINCIA") or "").split()).title()
        dist = " ".join((row.get("DISTRITO") or "").split()).title() or prov or depto
        dist_slug = _slugify(dist)
        direccion = _limpiar_direccion(row.get("DIRECCIÓN") or row.get("DIRECCION") or "")
        reg_id = (row.get("REGISTRO DE HIDROCARBUROS") or "").strip()

        key = reg_id if reg_id else f"{nombre}|{dist_slug}"
        if key not in agrupado:
            lat, lng = _coords_aprox(depto_slug, dist_slug, key)
            agrupado[key] = {
                "id": reg_id or key,
                "nombre": nombre,
                "departamento": depto,
                "depto_slug": depto_slug,
                "depto_label": depto_label,
                "provincia": prov,
                "distrito": dist,
                "distrito_slug": dist_slug,
                "direccion": direccion,
                "lat": lat,
                "lng": lng,
                "regular": 0.0,
                "premium": 0.0,
                "diesel": 0.0,
                "glp": 0.0,
                "gnv": 0.0,
            }
        prev = agrupado[key][tipo]
        if prev == 0.0 or precio < prev:
            agrupado[key][tipo] = round(precio, 2)


def cargar_grifos_osinergmin(max_bytes: int = 20_000_000) -> list[dict]:
    agrupado: dict[str, dict] = {}
    _cargar_csv_osinergmin(OSINERGMIN_CSV_URL, agrupado, max_bytes=max_bytes)
    try:
        _cargar_csv_osinergmin(OSINERGMIN_GLP_CSV_URL, agrupado, max_bytes=max_bytes)
    except Exception as exc:
        print(f"[PE] Aviso: no se pudo cargar CSV GLP ({exc})")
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
      <a href="{prefix}index.html#distritos">Distritos</a>
    </nav>
    <a class="gr-nav-btn" href="{prefix}index.html#buscador">Comparar ahora <span class="gr-arrow">→</span></a>
  </header>
</div>"""


def _footer_html(fecha_str: str, prefix: str = "") -> str:
    return f"""<footer><div class="wrap">GasolinasHoy Perú · Fuente oficial: Osinergmin Facilito / SCOP ({html.escape(fecha_str)}).<div class="gh-footer-links"><a href="{prefix}sobre-nosotros.html">Sobre nosotros</a><a href="{prefix}contacto.html">Contacto</a><a href="{prefix}aviso-legal.html">Aviso Legal</a><a href="{prefix}privacidad.html">Privacidad</a><a href="{prefix}cookies.html">Cookies</a></div></div></footer>
<div id="ghCookieBanner" class="gh-cookie-banner" hidden><span>Usamos almacenamiento local técnico y cookies publicitarias de terceros (Google AdSense) si las aceptas. <a href="{prefix}cookies.html">Política de Cookies</a></span><div style="display:flex;gap:8px;"><button type="button" class="fuel-btn active" onclick="setGhCookie('accepted')">Aceptar</button><button type="button" class="fuel-btn" onclick="setGhCookie('rejected')">Rechazar</button></div></div>
<script src="{prefix}assets/app.js?v={ASSET_VER}"></script>"""


def _render_card(st: dict, media_reg: float) -> str:
    p = st["regular"] or st["premium"] or st["diesel"] or st["glp"] or st["gnv"]
    diff = p - media_reg if media_reg > 0 and st["regular"] > 0 else 0.0
    save = -diff * 12.0
    badge_cls = "badge-cheap" if diff <= -0.05 else ("badge-high" if diff >= 0.30 else "badge-mid")
    badge_txt = f"S/ {diff:.2f}/gal · Ahorras S/ {save:.2f}" if diff <= -0.05 else f"{diff:+.2f} S/ vs media"
    reg_s = f"S/ {st['regular']:.2f}" if st["regular"] > 0 else "—"
    prem_s = f"S/ {st['premium']:.2f}" if st["premium"] > 0 else "—"
    dies_s = f"S/ {st['diesel']:.2f}" if st["diesel"] > 0 else "—"
    glp_s = f"S/ {st['glp']:.2f}" if st["glp"] > 0 else "—"
    gnv_s = f"S/ {st['gnv']:.2f}" if st["gnv"] > 0 else "—"
    addr_line = f"{st['distrito']}, {st['departamento']}"
    if st["direccion"]:
        addr_line += f" — {st['direccion']}"
    q = quote_plus(f"{st['nombre']} {st['direccion']} {st['distrito']} {st['departamento']} Peru")
    gmaps = f"https://www.google.com/maps/search/?api=1&query={q}"
    amaps = f"https://maps.apple.com/?q={q}"
    return f"""<article class="station-card" data-distrito="{html.escape(st['distrito_slug'])}" data-regular="{st['regular']:.2f}" data-premium="{st['premium']:.2f}" data-diesel="{st['diesel']:.2f}" data-glp="{st['glp']:.2f}" data-gnv="{st['gnv']:.2f}">
  <div>
    <div class="station-brand">{html.escape(st['nombre'])}</div>
    <div class="station-addr">{html.escape(addr_line)}</div>
    <div class="station-meta">
      <span>Regular (gal): <strong class="mono">{reg_s}</strong></span>
      <span>Premium (gal): <strong class="mono">{prem_s}</strong></span>
      <span>Diésel B5 (gal): <strong class="mono">{dies_s}</strong></span>
      <span>GLP (gal): <strong class="mono">{glp_s}</strong></span>
      <span>GNV (m³): <strong class="mono">{gnv_s}</strong></span>
    </div>
  </div>
  <div class="price-box">
    <div class="price-val mono">S/ {p:.2f}/gal</div>
    <div class="price-fuel-lbl" style="font-size:0.75rem;color:#6B6F77;margin-bottom:4px;">Gasohol Regular</div>
    <div><span class="badge {badge_cls} diff-badge">{badge_txt}</span></div>
    <a class="btn-maps" href="{gmaps}" data-apple-href="{amaps}" target="_blank" rel="noopener noreferrer">Cómo llegar (Maps)</a>
  </div>
</article>"""


def _calcular_medias(lista: list[dict]) -> dict[str, float]:
    out = {}
    for k in ("regular", "premium", "diesel", "glp", "gnv"):
        vals = [x[k] for x in lista if x[k] > 0]
        out[k] = round(sum(vals) / len(vals), 2) if vals else 0.0
    return out


def generar_sitio() -> None:
    print("[PE] Descargando datos oficiales públicos de Osinergmin Facilito / SCOP...")
    try:
        grifos = cargar_grifos_osinergmin()
    except urllib.error.URLError as exc:
        print(
            f"[PE] AVISO: No se pudo conectar con Osinergmin ({exc}). "
            "Se conservan los últimos datos publicados y se finaliza sin error."
        )
        return
    fecha_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    medias = _calcular_medias(grifos)
    print(f"[PE] Grifos válidos: {len(grifos)} | Media Gasohol Regular: S/ {medias['regular']:.2f}/gal")

    por_depto: dict[str, tuple[str, str, list[dict]]] = {}
    por_distrito: dict[tuple[str, str], dict] = {}
    for g in grifos:
        dslug = g["depto_slug"]
        if dslug not in por_depto:
            por_depto[dslug] = (g["departamento"], g["depto_label"], [])
        por_depto[dslug][2].append(g)

        key_dist = (dslug, g["distrito_slug"])
        if key_dist not in por_distrito:
            por_distrito[key_dist] = {
                "depto_slug": dslug,
                "depto_nombre": g["departamento"],
                "dist_slug": g["distrito_slug"],
                "dist_nombre": g["distrito"],
                "grifos": [],
            }
        por_distrito[key_dist]["grifos"].append(g)

    distritos_validos = [v for v in por_distrito.values() if len(v["grifos"]) >= 2]
    distritos_validos.sort(key=lambda x: len(x["grifos"]), reverse=True)
    used_filenames: set[str] = set()
    for d in distritos_validos:
        cand = f"{d['dist_slug']}.html"
        if cand in used_filenames:
            cand = f"{d['depto_slug']}-{d['dist_slug']}.html"
        used_filenames.add(cand)
        d["filename"] = cand

    distritos_por_depto: dict[str, list[dict]] = {}
    for d in distritos_validos:
        distritos_por_depto.setdefault(d["depto_slug"], []).append(d)

    deptos_ordenados = sorted(por_depto.items(), key=lambda x: len(x[1][2]), reverse=True)

    index_js_data = [
        {"n": label, "u": f"departamento/{slug}/index.html", "c": len(ests)}
        for slug, (nombre, label, ests) in deptos_ordenados
    ] + [
        {"n": f"{d['dist_nombre']} — Distrito ({d['depto_nombre']})", "u": f"distrito/{d['filename']}", "c": len(d["grifos"])}
        for d in distritos_validos
    ]

    top_nac = sorted([s for s in grifos if s["regular"] > 0], key=lambda x: x["regular"])[:30]
    cards_html = "\n".join(_render_card(s, medias["regular"]) for s in top_nac)
    deptos_links = "\n".join(
        f'<a class="fuel-btn" href="departamento/{slug}/index.html">{html.escape(label)} ({len(ests)})</a>'
        for slug, (nombre, label, ests) in deptos_ordenados
    )
    dist_destacados = sorted(
        distritos_validos,
        key=lambda d: (0 if d["depto_slug"] == "callao" else 1, -len(d["grifos"])),
    )[:40]
    distritos_links = "\n".join(
        f'<a class="fuel-btn" href="distrito/{d["filename"]}">{html.escape(d["dist_nombre"])} · {html.escape(d["depto_nombre"])} ({len(d["grifos"])})</a>'
        for d in dist_destacados
    )

    m_lima = _calcular_medias(por_depto.get("lima", ("", "", []))[2])
    m_callao = _calcular_medias(por_depto.get("callao", ("", "", []))[2])
    m_aqp = _calcular_medias(por_depto.get("arequipa", ("", "", []))[2])
    m_trujillo = _calcular_medias(por_depto.get("la-libertad", ("", "", []))[2])

    def _p_str(m_dict, key):
        return f"{(m_dict[key] or medias[key]):.2f}"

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
        "Compara precios oficiales de Gasohol Regular, Premium, Diésel B5 y GLP en Perú por departamento y distrito con Osinergmin Facilito.",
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
        <span><strong>{len(grifos)}</strong> grifos Osinergmin · <strong>{len(distritos_validos)}</strong> distritos</span>
      </div>
      <h1 class="gr-h1">Ahorra en cada tanqueada, <span class="gr-h1-accent">en tu ruta.</span></h1>
      <p class="gr-sub">Precios públicos oficiales de Osinergmin Facilito actualizados ({html.escape(fecha_str)}). Compara Gasohol Regular, Premium, Diésel B5 y GLP por departamento y distrito.</p>
      <div class="gr-actions">
        <a class="gr-btn-primary" href="#buscador">Buscar grifo barato <span>→</span></a>
        <a class="gr-btn-secondary" href="#distritos">Ver distritos y Callao</a>
      </div>
    </div>
    <div class="gr-iphone" aria-label="Vista previa móvil del comparador">
      <div class="gr-iphone-screen">
        <div class="gr-status-bar"><span>Osinergmin</span><span>Perú en vivo</span></div>
        <div class="gr-lens-window">
          <svg class="gr-lens-svg" viewBox="0 0 400 260" aria-hidden="true">
            <rect width="400" height="260" fill="#ECE6DA" />
            <rect x="20" y="20" width="95" height="65" rx="8" fill="#E1D9C8" />
            <rect x="140" y="20" width="110" height="65" rx="8" fill="#D7E4C4" />
            <rect x="275" y="20" width="105" height="65" rx="8" fill="#E1D9C8" />
            <line x1="0" y1="105" x2="400" y2="105" stroke="#FFFFFF" stroke-width="14" />
            <line x1="125" y1="0" x2="125" y2="260" stroke="#FFFFFF" stroke-width="14" />
            <line x1="262" y1="0" x2="262" y2="260" stroke="#FFFFFF" stroke-width="14" />
            <line x1="125" y1="105" x2="262" y2="105" stroke="#F6B51E" stroke-width="4" stroke-dasharray="6 4" />
          </svg>
          <div id="grLensPin" class="gr-lens-pin" data-brand="Lima" data-regular="{_p_str(m_lima, 'regular')}" data-premium="{_p_str(m_lima, 'premium')}" data-diesel="{_p_str(m_lima, 'diesel')}">Lima · S/ {_p_str(m_lima, 'regular')}/gal</div>
          <button type="button" class="gr-lens-chip active" data-brand="Trujillo" data-regular="{_p_str(m_trujillo, 'regular')}" data-premium="{_p_str(m_trujillo, 'premium')}" data-diesel="{_p_str(m_trujillo, 'diesel')}" style="left:12%;top:20%;">Trujillo · S/ {_p_str(m_trujillo, 'regular')}</button>
          <button type="button" class="gr-lens-chip" data-brand="Callao" data-regular="{_p_str(m_callao, 'regular')}" data-premium="{_p_str(m_callao, 'premium')}" data-diesel="{_p_str(m_callao, 'diesel')}" style="right:10%;top:22%;">Callao · S/ {_p_str(m_callao, 'regular')}</button>
          <button type="button" class="gr-lens-chip" data-brand="Arequipa" data-regular="{_p_str(m_aqp, 'regular')}" data-premium="{_p_str(m_aqp, 'premium')}" data-diesel="{_p_str(m_aqp, 'diesel')}" style="left:14%;bottom:18%;">Arequipa · S/ {_p_str(m_aqp, 'regular')}</button>
        </div>
        <div class="gr-sheet">
          <div class="gr-fuel-cards">
            <button type="button" class="gr-fuel-card active" data-fuel="regular" style="cursor:pointer;"><div class="fn">Regular (gal)</div><div class="fp mono">S/ {medias['regular']:.2f}</div></button>
            <button type="button" class="gr-fuel-card" data-fuel="premium" style="cursor:pointer;"><div class="fn">Premium (gal)</div><div class="fp mono">S/ {medias['premium']:.2f}</div></button>
            <button type="button" class="gr-fuel-card" data-fuel="diesel" style="cursor:pointer;"><div class="fn">Diésel B5 (gal)</div><div class="fp mono">S/ {medias['diesel']:.2f}</div></button>
          </div>
        </div>
      </div>
    </div>
  </div>
</section>

<main class="wrap">
  <section class="hero" id="buscador">
    <h2>Buscador por departamento o distrito y calculadora de tanque</h2>
    <p class="lead">Media nacional Gasohol Regular: <strong class="mono">S/ {medias['regular']:.2f}/gal</strong> · Busca Lima, Callao, Bellavista, Ventanilla, Miraflores, Arequipa…</p>
    <div id="media-ref" data-regular="{medias['regular']:.2f}" data-premium="{medias['premium']:.2f}" data-diesel="{medias['diesel']:.2f}" data-glp="{medias['glp']:.2f}" data-gnv="{medias['gnv']:.2f}"></div>
    <div class="fuel-tabs" role="tablist" aria-label="Seleccionar combustible">
      <button type="button" class="fuel-btn active" data-fuel="regular">Gasohol Regular</button>
      <button type="button" class="fuel-btn" data-fuel="premium">Gasohol Premium</button>
      <button type="button" class="fuel-btn" data-fuel="diesel">Diésel B5</button>
      <button type="button" class="fuel-btn" data-fuel="glp">GLP</button>
      <button type="button" class="fuel-btn" data-fuel="gnv">GNV</button>
    </div>
    <div class="controls-panel" style="grid-template-columns: 2fr 1fr;">
      <div class="ctrl">
        <label for="search-muni">Buscar departamento o distrito</label>
        <div class="search-row">
          <input id="search-muni" type="search" placeholder="Ej: Callao, Bellavista, Ventanilla, Miraflores, Lima, Arequipa...">
          <button type="button" id="btn-near-me" class="btn-near-me" title="Detectar grifos más cercanos">📍 Cerca de mí</button>
        </div>
        <div id="near-me-status" class="near-me-status" aria-live="polite" hidden></div>
      </div>
      <div class="ctrl">
        <label for="calc-litros" id="calc-label">Tamaño de tanque (galones)</label>
        <input id="calc-litros" type="number" min="1" max="80" value="12">
      </div>
    </div>
    <div id="near-me-results" style="margin-top:14px;"></div>
    <div id="search-results-box" class="search-results"></div>
    <div class="kpi-strip">
      <div class="kpi"><div class="lbl">Media <span id="kpi-fuel-name">Gasohol Regular</span></div><div class="val mono" id="kpi-media-val">S/ {medias['regular']:.2f}/gal</div></div>
      <div class="kpi"><div class="lbl">Media Premium</div><div class="val mono">S/ {medias['premium']:.2f}/gal</div></div>
      <div class="kpi"><div class="lbl">Distritos activos</div><div class="val mono">{len(distritos_validos)}</div></div>
      <div class="kpi"><div class="lbl">Grifos analizados</div><div class="val mono">{len(grifos)}</div></div>
    </div>
  </section>

  <section id="ranking" style="margin-top:24px;">
    <h2>Ranking nacional · Grifos más baratos (<span id="ranking-fuel-title">Gasohol Regular</span>)</h2>
    <div class="stations-list">{cards_html}</div>
  </section>

  <section id="departamentos" style="margin-top:34px;">
    <h2>Departamentos y Provincia Constitucional del Callao</h2>
    <div style="display:flex;flex-wrap:wrap;gap:10px;margin-top:14px;">{deptos_links}</div>
  </section>

  <section id="distritos" style="margin-top:34px;">
    <h2>Distritos destacados (incluye Callao y distritos principales)</h2>
    <div style="display:flex;flex-wrap:wrap;gap:10px;margin-top:14px;">{distritos_links}</div>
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

    for slug, (nombre, label, ests) in deptos_ordenados:
        ddir = os.path.join(ROOT_DIR, "departamento", slug)
        os.makedirs(ddir, exist_ok=True)
        m_d = _calcular_medias(ests)
        if len(ests) <= 120:
            top_d = sorted(
                ests,
                key=lambda x: (
                    x["regular"] if x["regular"] > 0 else 999.0,
                    x["glp"] if x["glp"] > 0 else 999.0,
                    x["gnv"] if x["gnv"] > 0 else 999.0,
                ),
            )
        else:
            top_reg = sorted([s for s in ests if s["regular"] > 0], key=lambda x: x["regular"])[:40]
            top_glp = sorted([s for s in ests if s["glp"] > 0], key=lambda x: x["glp"])[:25]
            top_gnv = sorted([s for s in ests if s["gnv"] > 0], key=lambda x: x["gnv"])[:25]
            seen_ids = {s["id"] for s in top_reg}
            top_d = list(top_reg)
            for s in top_glp + top_gnv:
                if s["id"] not in seen_ids:
                    top_d.append(s)
                    seen_ids.add(s["id"])
            if not top_d:
                top_d = ests[:40]
        d_cards = "\n".join(_render_card(s, m_d["regular"] or medias["regular"]) for s in top_d)
        dists_depto = sorted({(s["distrito_slug"], s["distrito"]) for s in ests}, key=lambda x: x[1])
        dist_options = "\n".join(
            f'<option value="{html.escape(ds)}">{html.escape(dn)}</option>'
            for ds, dn in dists_depto
        )
        dist_pages_links = "\n".join(
            f'<a class="fuel-btn" href="../../distrito/{dp["filename"]}">{html.escape(dp["dist_nombre"])} ({len(dp["grifos"])})</a>'
            for dp in sorted(distritos_por_depto.get(slug, []), key=lambda x: x["dist_nombre"])
        )
        d_url = f"{BASE_URL}/departamento/{slug}/"
        sitemap_urls.append(d_url)
        d_html = f"""{_head_html(
            f"Grifos baratos en {label} hoy · Precios Osinergmin",
            f"Consulta los grifos más económicos en {label} y filtra por distrito. Gasohol Regular S/ {m_d['regular']:.2f}/gal.",
            d_url,
            prefix="../../",
        )}
<body>
{_nav_html(prefix="../../")}
<main class="wrap" style="padding-top:24px;">
  <h1>Grifos en {html.escape(label)}</h1>
  <p class="lead">Grifos analizados: <strong>{len(ests)}</strong> · Media Regular: <strong class="mono">S/ {m_d['regular']:.2f}/gal</strong> · Premium: <strong class="mono">S/ {m_d['premium']:.2f}/gal</strong> · Diésel B5: <strong class="mono">S/ {m_d['diesel']:.2f}/gal</strong></p>
  <div id="media-ref" data-regular="{m_d['regular']:.2f}" data-premium="{m_d['premium']:.2f}" data-diesel="{m_d['diesel']:.2f}" data-glp="{m_d['glp']:.2f}" data-gnv="{m_d['gnv']:.2f}"></div>
  <div class="fuel-tabs">
    <button type="button" class="fuel-btn active" data-fuel="regular">Gasohol Regular</button>
    <button type="button" class="fuel-btn" data-fuel="premium">Gasohol Premium</button>
    <button type="button" class="fuel-btn" data-fuel="diesel">Diésel B5</button>
    <button type="button" class="fuel-btn" data-fuel="glp">GLP</button>
    <button type="button" class="fuel-btn" data-fuel="gnv">GNV</button>
  </div>
  <div class="controls-panel" style="grid-template-columns: 1fr 1fr; margin-bottom: 16px;">
    <div class="ctrl">
      <label for="filter-distrito">Filtrar por Distrito</label>
      <select id="filter-distrito">
        <option value="">Todos los distritos ({len(dists_depto)})</option>
        {dist_options}
      </select>
    </div>
    <div class="ctrl">
      <label for="calc-litros" id="calc-label">Tamaño de tanque (galones)</label>
      <input id="calc-litros" type="number" min="1" max="80" value="12">
    </div>
  </div>
  <div class="stations-list">{d_cards}</div>
  {f'<section style="margin-top:28px;"><h2>Distritos en {html.escape(nombre)}</h2><div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:10px;">{dist_pages_links}</div></section>' if dist_pages_links else ''}
  <p style="margin-top:24px;"><a href="../../index.html">← Volver al buscador nacional de Perú</a></p>
</main>
{_footer_html(fecha_str, prefix="../../")}
</body></html>"""
        with open(os.path.join(ddir, "index.html"), "w", encoding="utf-8") as f:
            f.write(d_html)

    dist_dir = os.path.join(ROOT_DIR, "distrito")
    os.makedirs(dist_dir, exist_ok=True)
    for d in distritos_validos:
        ests = d["grifos"]
        m_dist = _calcular_medias(ests)
        top_dist = sorted(
            ests,
            key=lambda x: (
                x["regular"] if x["regular"] > 0 else 999.0,
                x["glp"] if x["glp"] > 0 else 999.0,
                x["gnv"] if x["gnv"] > 0 else 999.0,
            ),
        )
        dist_cards = "\n".join(_render_card(s, m_dist["regular"] or medias["regular"]) for s in top_dist)
        dist_url = f"{BASE_URL}/distrito/{d['filename']}"
        sitemap_urls.append(dist_url)
        dist_html = f"""{_head_html(
            f"Grifos baratos en {d['dist_nombre']} ({d['depto_nombre']}) · Precios Osinergmin",
            f"Precios vigentes de combustibles en {d['dist_nombre']}, {d['depto_nombre']}. Gasohol Regular S/ {m_dist['regular']:.2f}/gal.",
            dist_url,
            prefix="../",
        )}
<body>
{_nav_html(prefix="../")}
<main class="wrap" style="padding-top:24px;">
  <p><a href="../departamento/{d['depto_slug']}/index.html">← {html.escape(d['depto_nombre'])}</a></p>
  <h1>Grifos en {html.escape(d['dist_nombre'])} ({html.escape(d['depto_nombre'])})</h1>
  <p class="lead">Grifos en el distrito: <strong>{len(ests)}</strong> · Media Regular: <strong class="mono">S/ {m_dist['regular']:.2f}/gal</strong> · Premium: <strong class="mono">S/ {m_dist['premium']:.2f}/gal</strong> · Diésel B5: <strong class="mono">S/ {m_dist['diesel']:.2f}/gal</strong></p>
  <div id="media-ref" data-regular="{m_dist['regular']:.2f}" data-premium="{m_dist['premium']:.2f}" data-diesel="{m_dist['diesel']:.2f}" data-glp="{m_dist['glp']:.2f}" data-gnv="{m_dist['gnv']:.2f}"></div>
  <div class="fuel-tabs">
    <button type="button" class="fuel-btn active" data-fuel="regular">Gasohol Regular</button>
    <button type="button" class="fuel-btn" data-fuel="premium">Gasohol Premium</button>
    <button type="button" class="fuel-btn" data-fuel="diesel">Diésel B5</button>
    <button type="button" class="fuel-btn" data-fuel="glp">GLP</button>
    <button type="button" class="fuel-btn" data-fuel="gnv">GNV</button>
  </div>
  <div class="controls-panel" style="grid-template-columns: 1fr; margin-bottom: 16px;">
    <div class="ctrl">
      <label for="calc-litros" id="calc-label">Tamaño de tanque (galones)</label>
      <input id="calc-litros" type="number" min="1" max="80" value="12">
    </div>
  </div>
  <div class="stations-list">{dist_cards}</div>
  <p style="margin-top:24px;"><a href="../index.html">← Volver al buscador nacional de Perú</a></p>
</main>
{_footer_html(fecha_str, prefix="../")}
</body></html>"""
        with open(os.path.join(dist_dir, d["filename"]), "w", encoding="utf-8") as f:
            f.write(dist_html)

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

    geo_data = [
        {
            "n": g["nombre"],
            "d": f"{g['distrito']}, {g['departamento']}",
            "a": g["direccion"],
            "lat": g["lat"],
            "lng": g["lng"],
            "r": g["regular"],
            "pr": g["premium"],
            "di": g["diesel"],
            "glp": g["glp"],
            "gnv": g["gnv"],
        }
        for g in grifos
    ]
    with open(os.path.join(ROOT_DIR, "estaciones_geo.json"), "w", encoding="utf-8") as f:
        json.dump(geo_data, f, ensure_ascii=False, separators=(",", ":"))

    print(
        f"[PE] Generado: {len(deptos_ordenados)} departamentos, {len(distritos_validos)} distritos, "
        f"{len(sitemap_urls)} URLs en sitemap.xml, {len(geo_data)} en estaciones_geo.json"
    )


if __name__ == "__main__":
    generar_sitio()
