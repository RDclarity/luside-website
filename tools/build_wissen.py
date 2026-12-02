#!/usr/bin/env python3
"""Baut das Lusides Wissensarchiv (wissen/*.html) aus Artikel-JSONs.

  python3 tools/build_wissen.py <quellordner> [--sql <datei.sql>]

Öffentliche Teile landen als statisches HTML im Repo (für Google).
Die Mitglieder-Inhalte (premium.html) werden NICHT ins Repo geschrieben, sondern nur
als SQL-Datei für die Tabelle public.knowledge_premium ausgegeben (Repo ist öffentlich).
"""
import json, re, sys, html, os, glob, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://lusides.com"
TODAY = datetime.date.today().isoformat()

CATS = {
    "prozesse": ("Prozesse & Systeme", "Abläufe, Verantwortlichkeiten und Strukturen, die auch ohne den Chef funktionieren.", "leistungen-prozesse-systeme.html"),
    "nachfolge": ("Nachfolge & Generationenwechsel", "Den Betrieb so übergeben, dass Wissen, Kunden und Abläufe bleiben.", "leistungen-prozesse-systeme.html"),
    "marketing": ("Marketing & Vertrieb", "Planbar Anfragen gewinnen statt auf Empfehlungen zu hoffen.", "leistungen-marketing.html"),
    "finanzen": ("Finanzen & Kennzahlen", "Zahlen, auf die man Entscheidungen bauen kann – ergänzend zur Steuerberatung.", "leistungen-finanzen.html"),
    "digitalisierung": ("Digitalisierung & KI", "KI und Automatisierung, die im Alltag eines KMU wirklich Zeit spart.", "leistungen-digitalisierung-ki.html"),
    "onlineshop": ("Onlineshop & E-Commerce", "Shops, die mit Lager, Warenwirtschaft und Buchhaltung zusammenspielen.", "leistungen-onlineshop-entwicklung.html"),
}
CAT_ORDER = ["prozesse", "nachfolge", "marketing", "finanzen", "digitalisierung", "onlineshop"]

ALLOWED = {"p", "h3", "ul", "ol", "li", "strong", "em", "a", "table", "thead", "tbody", "tr", "th", "td", "blockquote", "br"}

def sanitize(fragment):
    """Nur erlaubte Tags, keine Attribute außer href (nur relativ oder https)."""
    def tag(m):
        closing, name, attrs = m.group(1), m.group(2).lower(), m.group(3) or ""
        if name not in ALLOWED:
            return ""
        if closing:
            return f"</{name}>"
        if name == "a":
            hm = re.search(r'href\s*=\s*"([^"]*)"', attrs)
            href = hm.group(1) if hm else "#"
            if not (re.match(r"^https://", href) or re.match(r"^[a-z0-9\-]+\.html(#[\w-]+)?$", href) or href.startswith("wissen/")):
                href = "#"
            ext = ' target="_blank" rel="noopener"' if href.startswith("https://") else ""
            return f'<a href="{html.escape(href, quote=True)}"{ext}>'
        return f"<{name}>"
    return re.sub(r"<(/?)([a-zA-Z0-9]+)([^>]*)>", tag, fragment)

def slugify(s):
    s = s.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60]

def words(fragment):
    return len(re.sub(r"<[^>]+>", " ", fragment).split())

def chrome():
    """Kopf (Header) und Fußzeile aus impressum.html übernehmen, Versionen und Links anpassen."""
    src = open(os.path.join(ROOT, "impressum.html"), encoding="utf-8").read()
    head_assets = re.search(r'<link rel="stylesheet" href="fonts/fonts.css">', src).group(0)
    intro = src[src.index('<div class="ls-intro"'):src.index('<div class="ls-progress"')]
    header = src[src.index('<header class="ls-header">'):src.index("</header>") + len("</header>")]
    footer = src[src.index('<footer class="ls-footer"'):src.index("</footer>") + len("</footer>")]
    scripts = src[src.index('<script src="i18n.js'):src.index("</body>")]
    ver = re.search(r"site\.css\?v=(\d+)", src).group(1)
    csp = re.search(r'<meta http-equiv="Content-Security-Policy"[^>]*>', src).group(0)
    return head_assets, intro, header, footer, scripts, ver, csp

def jsonld(obj):
    return '<script type="application/ld+json">\n' + json.dumps(obj, ensure_ascii=False, indent=2) + "\n</script>"

def head(title, desc, canonical, csp, ver, og_type="article", extra_ld=""):
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8">
{csp}
<base href="/">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="description" content="{html.escape(desc, quote=True)}">
<meta name="robots" content="index, follow, max-image-preview:large">
<meta name="author" content="Lusides">
<meta name="geo.region" content="AT-9"><meta name="geo.placename" content="Wien">
<link rel="canonical" href="{canonical}">
<link rel="icon" type="image/svg+xml" href="favicon.svg"><link rel="alternate icon" href="favicon.ico"><link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta name="theme-color" content="#050B18">
<meta property="og:type" content="{og_type}"><meta property="og:site_name" content="Lusides">
<meta property="og:title" content="{html.escape(title, quote=True)}"><meta property="og:description" content="{html.escape(desc, quote=True)}">
<meta property="og:url" content="{canonical}"><meta property="og:image" content="{SITE}/og-image.jpg"><meta property="og:locale" content="de_AT">
<meta name="twitter:card" content="summary_large_image">
<title>{html.escape(title)}</title>
<link rel="stylesheet" href="fonts/fonts.css">
<link rel="stylesheet" href="wissen.css?v={ver}">
<link rel="stylesheet" href="site.css?v={ver}">
{extra_ld}
</head>"""

def build(src_dir, sql_out):
    head_assets, intro, header, footer, scripts, ver, csp = chrome()
    # Navigation: "Wissen" ergänzen
    if 'href="wissen/"' not in header:
        header = header.replace('<a href="team.html" data-i18n="nav.team">Team</a>', '<a href="wissen/" data-i18n="nav.wissen">Wissen</a>\n      <a href="team.html" data-i18n="nav.team">Team</a>')
    scripts = scripts.replace('<script src="site.js', f'<script src="members.js?v={ver}" defer></script>\n<script src="site.js')
    intro_script = '<script>(function(){var h=document.documentElement,seen=null;try{seen=sessionStorage.getItem(\'ls_intro\');}catch(e){}h.classList.add(\'intro-skip\');try{sessionStorage.setItem(\'ls_intro\',\'1\');}catch(e){}})();</script>'

    arts = []
    for f in sorted(glob.glob(os.path.join(src_dir, "*.json"))):
        a = json.load(open(f, encoding="utf-8"))
        assert a["category"] in CATS, (f, a["category"])
        assert re.match(r"^[a-z0-9-]{3,80}$", a["slug"]), a["slug"]
        arts.append(a)
    arts.sort(key=lambda a: (CAT_ORDER.index(a["category"]), a["title"]))
    os.makedirs(os.path.join(ROOT, "wissen"), exist_ok=True)

    def card(a):
        cat = CATS[a["category"]][0]
        return f"""<a class="card" href="wissen/{a['slug']}.html"><span class="cat">{html.escape(cat)}</span><h3>{html.escape(a['title'])}</h3><p>{html.escape(a['meta_description'])}</p><span class="more"><span>Artikel lesen →</span><span class="lock">+ Mitglieder-Teil</span></span></a>"""

    sql = ["-- Premium-Inhalte für public.knowledge_premium (NICHT ins Repo committen)", "begin;"]
    for a in arts:
        slug, cat = a["slug"], a["category"]
        cat_name, _, svc_default = CATS[cat]
        url = f"{SITE}/wissen/{slug}.html"
        sections = [(s["h2"], sanitize(s["html"])) for s in a["sections"]]
        ids = []
        for h2, _ in sections:
            i = slugify(h2) or f"abschnitt-{len(ids)+1}"
            while i in ids: i += "-2"
            ids.append(i)
        toc = "".join(f'<li><a href="wissen/{slug}.html#{i}">{html.escape(h)}</a></li>' for (h, _), i in zip(sections, ids))
        body = "\n".join(f'<h2 id="{i}">{html.escape(h)}</h2>\n{x}' for (h, x), i in zip(sections, ids))
        p = a["premium"]
        teaser = "".join(f"<li>{html.escape(t)}</li>" for t in p["teaser_items"])
        faq = "".join(f"<details><summary>{html.escape(q['q'])}</summary><p>{html.escape(q['a'])}</p></details>" for q in a["faq"])
        svc = a.get("service") or svc_default
        related = [r for r in arts if r["slug"] != slug and r["category"] == cat][:3]
        related += [r for r in arts if r["slug"] != slug and r not in related][: max(0, 3 - len(related))]
        wc = sum(words(x) for _, x in sections)
        ld = jsonld({"@context": "https://schema.org", "@graph": [
            {"@type": "Article", "@id": url + "#article", "headline": a["title"], "description": a["meta_description"],
             "inLanguage": "de-AT", "mainEntityOfPage": url, "datePublished": a.get("published", TODAY), "dateModified": TODAY,
             "wordCount": wc, "keywords": ", ".join(a.get("keywords", [])), "articleSection": cat_name,
             "author": {"@type": "Organization", "name": "Lusides", "url": SITE},
             "publisher": {"@id": SITE + "/#organization", "@type": "Organization", "name": "Lusides", "logo": {"@type": "ImageObject", "url": SITE + "/apple-touch-icon.png"}},
             "image": SITE + "/og-image.jpg",
             "isAccessibleForFree": False,
             "hasPart": {"@type": "WebPageElement", "isAccessibleForFree": False, "cssSelector": ".premium-content"}},
            {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q["q"], "acceptedAnswer": {"@type": "Answer", "text": q["a"]}} for q in a["faq"]]},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Lusides", "item": SITE + "/"},
                {"@type": "ListItem", "position": 2, "name": "Wissen", "item": SITE + "/wissen/"},
                {"@type": "ListItem", "position": 3, "name": a["title"], "item": url}]},
        ]})
        page = head(f"{a['seo_title']} | Lusides", a["meta_description"], url, csp, ver, extra_ld=ld) + f"""
<body data-slug="{slug}">
{intro}{intro_script}
<div class="ls-progress" aria-hidden="true"></div>
<div class="grain" aria-hidden="true"></div>

{header}

<section class="hero">
  <div class="wrap-narrow">
    <nav class="crumbs" aria-label="Brotkrümel"><a href="wissen/">Wissen</a><span aria-hidden="true">›</span><a href="wissen/#{cat}">{html.escape(cat_name)}</a></nav>
    <span class="eyebrow mono">{html.escape(cat_name)}</span>
    <h1 class="display">{html.escape(a['title'])}</h1>
    <p class="hero-sub">{html.escape(a['lead'])}</p>
    <div class="a-meta"><span><b>{a.get('reading_minutes', 8)} Min.</b> Lesezeit</span><span>Von <b>Lusides</b> · Unternehmensberatung Wien</span><span>Aktualisiert <b>{datetime.date.today().strftime('%d.%m.%Y')}</b></span></div>
  </div>
</section>

<main class="article">
  <div class="wrap-narrow">
    <nav class="toc" aria-label="Inhalt"><b>Inhalt</b><ol>{toc}<li><a href="wissen/{slug}.html#premium">{html.escape(p['title'])}</a></li></ol></nav>
{body}

    <div class="cta-box"><p><b>Du willst das nicht alleine umsetzen?</b>Im 30-Minuten-Erstgespräch schauen wir uns deine Situation an – direkt mit den Gründern, per Telefon oder Video.</p><a class="cta-btn" href="termin.html">Erstgespräch buchen →</a></div>

    <section class="premium" id="premium" aria-labelledby="premium-h">
      <div class="premium-head"><span class="tag">Mitglieder-Bereich · kostenlos</span><h2 id="premium-h">{html.escape(p['title'])}</h2></div>
      <div class="premium-body">
        <div data-member-hide>
          <p>Das bekommst du hier als Mitglied:</p>
          <ul class="premium-teaser">{teaser}</ul>
          <div class="gate-blur" aria-hidden="true"></div>
          <form class="gate-form" data-join novalidate>
            <div class="gate-row">
              <label class="sr-only" for="m-email-{slug}">E-Mail-Adresse</label>
              <input id="m-email-{slug}" name="email" type="email" autocomplete="email" required placeholder="name@firma.at">
              <button type="submit" class="gate-btn">Kostenlos freischalten</button>
            </div>
            <label class="gate-consent"><input type="checkbox" name="consent"><span>Ich möchte Zugang zum Wissensarchiv und bin einverstanden, dass Lusides mich per E-Mail kontaktiert. <a href="datenschutz.html">Datenschutz</a></span></label>
            <p class="gate-note" role="status" aria-live="polite"></p>
            <p class="gate-small">Du bekommst einen Freischalt-Link per E-Mail. Damit sind alle Checklisten und Vorlagen im Wissensarchiv offen.</p>
          </form>
        </div>
        <div class="premium-content" hidden></div>
      </div>
    </section>

    <section class="faq" aria-labelledby="faq-h"><h2 id="faq-h">Häufige Fragen</h2>{faq}</section>
    <p style="margin-top:32px">Mehr dazu: <a href="{svc}">{html.escape(cat_name if cat != 'nachfolge' else 'Prozesse & Systeme')} bei Lusides</a> · <a href="wissen/">Alle Artikel im Wissensarchiv</a></p>
  </div>
</main>

<section class="related"><div class="wrap"><h2>Weiterlesen</h2><div class="cards">{''.join(card(r) for r in related)}</div></div></section>

{footer}
{scripts}</body>
</html>
"""
        open(os.path.join(ROOT, "wissen", f"{slug}.html"), "w", encoding="utf-8").write(page)
        sql.append("insert into public.knowledge_premium (slug, lang, title, html, updated_at) values ({}, 'de', {}, {}, now()) on conflict (slug, lang) do update set title = excluded.title, html = excluded.html, updated_at = now();".format(
            "$q$" + slug + "$q$", "$q$" + p["title"] + "$q$", "$q$" + sanitize(p["html"]) + "$q$"))
        print(f"  {slug}: {wc} Wörter öffentlich, {words(p['html'])} Wörter Mitglieder")
    sql.append("commit;")

    # Übersicht
    sections_html = ""
    for c in CAT_ORDER:
        items = [a for a in arts if a["category"] == c]
        if not items: continue
        name, desc, svc = CATS[c]
        sections_html += f'<section class="hub-section" id="{c}"><h2>{html.escape(name)}</h2><p>{html.escape(desc)} <a href="{svc}">Zur Leistung →</a></p><div class="cards">{"".join(card(a) for a in items)}</div></section>\n'
    cats_nav = "".join(f'<a href="wissen/#{c}">{html.escape(CATS[c][0])}</a>' for c in CAT_ORDER if any(a["category"] == c for a in arts))
    hub_url = SITE + "/wissen/"
    hub_desc = "Praxiswissen für KMU und Familienbetriebe: Prozesse, Marketing, Finanzen, KI, Onlineshop und Nachfolge – mit Checklisten und Vorlagen für Mitglieder."
    hub_ld = jsonld({"@context": "https://schema.org", "@graph": [
        {"@type": "CollectionPage", "@id": hub_url, "name": "Lusides Wissensarchiv", "description": hub_desc, "inLanguage": "de-AT", "url": hub_url,
         "hasPart": [{"@type": "Article", "headline": a["title"], "url": f"{SITE}/wissen/{a['slug']}.html"} for a in arts]},
        {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Lusides", "item": SITE + "/"}, {"@type": "ListItem", "position": 2, "name": "Wissen", "item": hub_url}]}]})
    hub = head("Wissensarchiv für KMU: Prozesse, Marketing, Finanzen & KI | Lusides", hub_desc, hub_url, csp, ver, og_type="website", extra_ld=hub_ld) + f"""
<body>
{intro}{intro_script}
<div class="ls-progress" aria-hidden="true"></div>
<div class="grain" aria-hidden="true"></div>

{header}

<section class="hero">
  <div class="wrap">
    <span class="eyebrow mono">Wissensarchiv</span>
    <h1 class="display">Praxiswissen für Unternehmen, die wachsen wollen.</h1>
    <p class="hero-sub">Anleitungen aus der Beratungspraxis zu Prozessen, Marketing, Finanzen, KI und Nachfolge. Die Artikel sind frei – Checklisten, Vorlagen und Schritt-für-Schritt-Pläne gibt es kostenlos für Mitglieder.</p>
  </div>
</section>

<main class="hub">
  <div class="wrap">
    <nav class="hub-cats" aria-label="Themen">{cats_nav}</nav>
{sections_html}
    <section class="join-band" id="mitglied">
      <div>
        <h2>Alle Vorlagen freischalten – kostenlos.</h2>
        <p>Als Mitglied bekommst du in jedem Artikel den Werkzeugkasten: Checklisten, Tabellen-Vorlagen, Rechenbeispiele und Gesprächsleitfäden. Ein Klick auf den Link in deiner E-Mail genügt.</p>
        <p data-member-show hidden>✓ Du bist bereits Mitglied (<span data-member-email></span>). Alle Vorlagen sind in den Artikeln freigeschaltet.</p>
      </div>
      <form class="gate-form" data-join data-member-hide novalidate>
        <label class="sr-only" for="m-email-hub">E-Mail-Adresse</label>
        <input id="m-email-hub" name="email" type="email" autocomplete="email" required placeholder="name@firma.at">
        <label class="sr-only" for="m-name-hub">Name (optional)</label>
        <input id="m-name-hub" name="name" type="text" autocomplete="name" placeholder="Name (optional)">
        <button type="submit" class="gate-btn">Kostenlos Mitglied werden</button>
        <label class="gate-consent"><input type="checkbox" name="consent"><span>Ich möchte Zugang zum Wissensarchiv und bin einverstanden, dass Lusides mich per E-Mail kontaktiert. <a href="datenschutz.html">Datenschutz</a></span></label>
        <p class="gate-note" role="status" aria-live="polite"></p>
      </form>
    </section>

    <div class="cta-box"><p><b>Lieber direkt sprechen?</b>30 Minuten mit den Gründern, per Telefon oder Video – mit konkreten nächsten Schritten für dein Unternehmen.</p><a class="cta-btn" href="termin.html">Erstgespräch buchen →</a></div>
  </div>
</main>

{footer}
{scripts}</body>
</html>
"""
    open(os.path.join(ROOT, "wissen", "index.html"), "w", encoding="utf-8").write(hub)
    if sql_out:
        open(sql_out, "w", encoding="utf-8").write("\n".join(sql) + "\n")
    return arts

STATIC_PAGES = [  # (Pfad, Priorität, Änderungsfrequenz) – nur indexierbare Seiten
    ("", "1.0", "weekly"), ("termin.html", "0.9", "monthly"), ("wissen/", "0.9", "weekly"),
    ("leistungen-prozesse-systeme.html", "0.8", "monthly"), ("leistungen-marketing.html", "0.8", "monthly"),
    ("leistungen-finanzen.html", "0.8", "monthly"), ("leistungen-digitalisierung-ki.html", "0.8", "monthly"),
    ("leistungen-onlineshop-entwicklung.html", "0.8", "monthly"), ("team.html", "0.6", "monthly"),
    ("seminar.html", "0.5", "monthly"), ("datenschutz.html", "0.2", "yearly"), ("agb.html", "0.2", "yearly"), ("widerruf.html", "0.2", "yearly"),
]

def write_sitemap(arts):
    urls = [(SITE + "/" + path, prio, freq) for path, prio, freq in STATIC_PAGES]
    urls += [(f"{SITE}/wissen/{a['slug']}.html", "0.7", "monthly") for a in arts]
    body = "".join(f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{TODAY}</lastmod>\n    <changefreq>{f}</changefreq>\n    <priority>{p}</priority>\n  </url>\n" for u, p, f in urls)
    open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + "</urlset>\n")

BLOCK_CSS = ("<style>.wx{padding:72px 0 8px}.wx-in{max-width:1180px;margin:0 auto;padding:0 32px}@media(max-width:640px){.wx-in{padding:0 20px}}"
             ".wx-k{font-family:'JetBrains Mono',monospace;font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:#1E6FD9;margin-bottom:10px}"
             ".wx h2{font-size:clamp(26px,3vw,38px);line-height:1.1;letter-spacing:-.02em;font-weight:600;margin:0 0 22px}"
             ".wx-g{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:14px}"
             ".wx-c{display:flex;flex-direction:column;gap:8px;background:#fff;border:1px solid #D3E2F2;border-radius:16px;padding:20px;text-decoration:none;color:#0B1F3A;transition:border-color .2s,transform .2s}"
             ".wx-c:hover{border-color:#1E6FD9;transform:translateY(-2px)}.wx-c b{font-size:1.05rem;line-height:1.3}.wx-c span{font-size:.9rem;color:#4A5F7A}"
             ".wx-c i{font-style:normal;margin-top:auto;font-size:.85rem;font-weight:600;color:#0F3D7A}.wx-all{display:inline-block;margin-top:18px;font-weight:600;color:#0F3D7A}</style>")

def block(items, heading):
    cards = "".join(f'<a class="wx-c" href="wissen/{a["slug"]}.html"><b>{html.escape(a["title"])}</b><span>{html.escape(a["meta_description"])}</span><i>Artikel lesen →</i></a>' for a in items)
    return (f'<!-- wissen:start -->\n{BLOCK_CSS}<section class="wx" aria-label="Wissensarchiv"><div class="wx-in"><div class="wx-k">Aus dem Wissensarchiv</div>'
            f'<h2>{html.escape(heading)}</h2><div class="wx-g">{cards}</div><a class="wx-all" href="wissen/">Alle Artikel im Wissensarchiv →</a></div></section>\n<!-- wissen:end -->\n')

def inject(path, html_block, before):
    f = os.path.join(ROOT, path); s = open(f, encoding="utf-8").read()
    s = re.sub(r"<!-- wissen:start -->.*?<!-- wissen:end -->\n", "", s, flags=re.S)
    assert before in s, (path, before)
    s = s.replace(before, html_block + before, 1)
    open(f, "w", encoding="utf-8").write(s)

def link_pages(arts):
    svc_map = {}
    for a in arts:
        svc_map.setdefault(a.get("service") or CATS[a["category"]][2], []).append(a)
    for svc, items in svc_map.items():
        inject(svc, block(items[:3], "Praxiswissen zum Thema"), '<section id="kontakt" class="kontakt"')
    picks, seen = [], set()
    for c in CAT_ORDER:
        for a in arts:
            if a["category"] == c and c not in seen:
                picks.append(a); seen.add(c); break
    inject("index.html", block(picks[:6], "Praxiswissen für Unternehmer"), '<section class="folder" id="folder">')

if __name__ == "__main__":
    src = sys.argv[1]
    out = sys.argv[sys.argv.index("--sql") + 1] if "--sql" in sys.argv else None
    arts = build(src, out)
    write_sitemap(arts)
    link_pages(arts)
    print(f"{len(arts)} Artikel gebaut, Sitemap und interne Links aktualisiert.")
