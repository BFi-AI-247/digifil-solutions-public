#!/usr/bin/env python3
"""Durchlauf-Test des Blogs gegen den lokalen Testserver (tests/lokal.sh) – Lesen, Serien, Feeds, Editor, Vorschau.

Aufruf:  bash tests/lokal.sh /tmp/blog && python3 tests/e2e.py /tmp/blog-bilder [/tmp/blog]
Endet mit „ALLES OK“. Bildschirmfotos (Handy 390×844, hell und dunkel, Entwürfe A/B/C) landen im angegebenen Ordner.
"""
import json, os, shutil, subprocess, sys, time, urllib.error, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from playwright.sync_api import sync_playwright

PORT = int(os.environ.get("BLOG_TESTPORT", "8770"))          # lokal.sh mit demselben Port starten; Vorschau und Start-Test: PORT+1, PORT+2
BASIS = f"http://127.0.0.1:{PORT}/"
B2, B3 = f"http://127.0.0.1:{PORT + 1}/", f"http://127.0.0.1:{PORT + 2}/"
BILDER = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/blog-bilder"); BILDER.mkdir(parents=True, exist_ok=True)
ARBEIT = Path(sys.argv[2] if len(sys.argv) > 2 else "/tmp/blog")
HIER = Path(__file__).resolve().parent.parent
fehler = []


def pruefe(bed, text):
    print(("  ok  " if bed else "  FEHLER  ") + text)
    if not bed: fehler.append(text)


def hole(pfad, daten=None, kopf=None, basis=BASIS):
    req = urllib.request.Request(basis + pfad, data=json.dumps(daten).encode() if daten is not None else None,
                                 headers={"Content-Type": "application/json", **(kopf or {})}, method="POST" if daten is not None else "GET")
    class KeinFolgen(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k): return None
    try:
        r = urllib.request.build_opener(KeinFolgen).open(req, timeout=10)
        return r.status, r.read().decode(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(), dict(e.headers)


print("Lesen")
s, t, _ = hole("")
pruefe(s == 200 and t.count('class="karte"') == 4, "Startseite zeigt 4 veröffentlichte Beiträge")
pruefe("Noch geheim" not in t, "Entwurf erscheint nicht")
pruefe("3 Teile" in t and "Leere Serie" not in t, "Serien-Kasten: Garten mit 3 Teilen, leere Serie ausgeblendet")
pruefe('<ul class="serien">' in t and 'class="serien-wahl"' not in t, "Serien-Kasten: bis 4 Serien runde Knöpfe, keine Auswahlliste (#19)")
s, t, _ = hole("der-kompost/")
pruefe("Teil 2 von 3" in t, "Beitrag kennt seinen Platz in der Serie")
pruefe('href="/tomaten-im-oktober/"' in t and 'href="/schnecken/"' in t, "Vor/Zurück zeigen auf Teil 1 und 3")
pruefe("<li>Kaffeesatz</li>" in t and "<em>Gold</em>" in t, "Markdown: Liste und Kursiv")
s, t, _ = hole("tomaten-im-oktober/")
pruefe('<img src="/bilder/import/testbild.png"' in t, "Eigenes Bild wird eingebunden")
pruefe('rel="noopener"' in t and "Altes Blog" in t, "Fremder Link mit noopener, Hinweis auf alte Quelle")
pruefe('hreflang="en"' in t, "Geprüfte englische Fassung ist verlinkt")
pruefe('<a href="/tomaten-im-oktober/">den Tomaten</a>' in hole("ein-buch/")[1], "Interner Link beitrag:… zeigt auf den Beitrag")
s, t, _ = hole("serie/gedanken-zum-garten/")
pruefe(s == 200 and "Von vorne lesen" in t and t.count("<li>") >= 3 and "Gemüsebeet" in t, "Serienseite mit Einleitung, Von vorne lesen, 3 Teilen")
s, t, _ = hole("stichwort/garten/")
pruefe(s == 200 and t.count('class="karte"') == 2, "Stichwort-Seite zeigt 2 Beiträge")
pruefe(hole("noch-geheim/")[0] == 404 and hole("gibt-es-nicht/")[0] == 404, "Entwurf und Unbekanntes geben 404")
s, t, _ = hole("<script>/")
pruefe(s == 404 and "<script>" not in t, "Seltsame Adressen werden nicht ausgegeben")

print("Obere Zeile (#20)")
s, t, _ = hole("tomaten-im-oktober/")
zeile = t.split('<nav class="leiste"', 1)[1].split("</nav>", 1)[0] if '<nav class="leiste"' in t else ""
pruefe(t.index('<nav class="leiste"') < t.index('class="marke"'), "Obere Zeile steht über dem Blognamen")
pruefe('data-springe aria-label="Sprache"' in zeile and '>DE</option>' in zeile and 'value="/en/tomaten-im-oktober/"' in zeile, "Sprache als Auswahl DE/EN, EN führt zur englischen Fassung")
pruefe(">Alle Serien</option>" in zeile and ">Gedanken zum Garten</option>" in zeile and "Leere Serie" not in zeile, "Serien als Auswahl mit „Alle Serien“, leere Serie fehlt")
pruefe("data-stilwahl" in zeile and "data-rm-auf" in zeile and 'href="https://example.org/impressum">Impressum</a>' in zeile, "Gestaltung, 💬 Rückmeldung und Impressum-Link (aus fusszeile) in der Zeile")
pruefe("<details" not in t and 'class="stilwahl"' not in t and '<dialog class="rm"' in t, "Fuß ohne Rückmelde-Bereich und Gestaltungs-Knöpfe; Rückmeldung als Fenster")
pruefe("öffentlicher Eintrag auf GitHub" in t and "nur an mich" not in t, "Hilfetext sagt ehrlich, dass die Rückmeldung öffentlich ist")
s, t, _ = hole("der-kompost/")
pruefe('<span class="z-text" title="Sprache">DE</span>' in t, "Ohne englische Fassung: nur „DE“, keine Auswahl")
with sync_playwright() as p:
    br = p.chromium.launch()
    for schema in ("light", "dark"):
        q = br.new_page(viewport={"width": 390, "height": 844}, color_scheme=schema, device_scale_factor=2)
        q.goto(BASIS + "tomaten-im-oktober/")
        q.screenshot(path=str(BILDER / f"zeile-{schema}.png"), clip={"x": 0, "y": 0, "width": 390, "height": 330})
        hoehe = q.evaluate("document.querySelector('.leiste').getBoundingClientRect().height")
        q.set_viewport_size({"width": 360, "height": 780})
        pruefe(q.evaluate("document.documentElement.scrollWidth") <= 360 and q.evaluate("document.querySelector('.leiste').getBoundingClientRect().height") < 90, f"Obere Zeile: höchstens zwei Zeilen, keine Scrollleiste bei 360 px ({schema})")
        q.set_viewport_size({"width": 390, "height": 844})
        q.click("[data-rm-auf]")
        pruefe(q.evaluate("document.getElementById('rm-fenster').open"), f"💬 öffnet das Rückmelde-Fenster ({schema})")
        q.fill("#rm textarea", "Test über das Fenster")
        q.click("#rm button[type=submit]")
        q.wait_for_function("document.querySelector('.rm-status').textContent.length > 2")
        pruefe("nicht eingerichtet" in q.inner_text(".rm-status"), f"Fenster schickt die Rückmeldung ab und zeigt die Antwort ({schema})")
        q.screenshot(path=str(BILDER / f"rueckmeldung-fenster-{schema}.png"))
        q.click("[data-rm-zu]")
        pruefe(not q.evaluate("document.getElementById('rm-fenster').open"), f"„Schließen“ schließt das Fenster ({schema})")
        q.select_option("select[aria-label=Sprache]", label="EN")
        q.wait_for_url("**/en/tomaten-im-oktober/")
        pruefe("Tomatoes in October" in q.inner_text("h1"), f"Sprachwahl EN führt zur englischen Fassung ({schema})")
        q.select_option("select[aria-label=Series]", label="All series")
        q.wait_for_url("**/en/serien/")
        pruefe(True, f"Serien-Auswahl „All series“ führt zur Serien-Übersicht ({schema})")
        q.close()
    br.close()

print("Englisch")
s, t, _ = hole("en/")
pruefe(s == 200 and t.count('class="karte"') == 1 and "Tomatoes in October" in t, "en/ zeigt nur die geprüfte Übersetzung")
s, t, h = hole("en/der-kompost/")
pruefe(s == 302 and h.get("Location", "").endswith("/der-kompost/"), "Ungeprüftes Englisch leitet auf Deutsch um")
s, t, _ = hole("en/tomaten-im-oktober/")
pruefe("Part 1 of 1" in t and "Thoughts on the Garden" in t, "Englische Serien-Zählung nur über geprüfte Teile")

print("Feeds")
ns = {"a": "http://www.w3.org/2005/Atom"}
s, t, h = hole("feed.xml")
f = ET.fromstring(t)
eintraege = f.findall("a:entry", ns)
pruefe(s == 200 and "atom" in h.get("Content-Type", ""), "Feed liefert Atom")
pruefe(len(eintraege) == 4, f"Feed DE hat 4 Einträge ({len(eintraege)})")
labels = [c.get("label") for e in eintraege for c in e.findall("a:category", ns) if c.get("label")]
pruefe("Gedanken zum Garten · Teil 2 von 3" in labels, "Serie und Teil stehen als Kategorie im Feed")
inhalt = " ".join(e.find("a:content", ns).text or "" for e in eintraege)
pruefe('src="http://127.0.0.1:8770/bilder/import/testbild.png"' in inhalt, "Bilder im Feed mit voller Adresse")
s, t, _ = hole("en/feed.xml")
pruefe(len(ET.fromstring(t).findall("a:entry", ns)) == 1, "Feed EN hat nur den geprüften Beitrag")

print("Schutz")
pruefe(hole("api.php?a=liste", {})[0] == 401, "Editor-Schnittstelle ohne Schlüssel: 401")
pruefe(hole("api.php?a=liste", {}, {"X-Blog-Schluessel": "falsch"})[0] == 401, "falscher Schlüssel: 401")
s, t, _ = hole("rueckmeldung.php", {"text": "Hallo Test", "art": "fehler"})
pruefe(s == 503 and "nicht eingerichtet" in t, "Rückmeldung ohne GitHub-Schlüssel meldet sich verständlich")
pruefe(hole("lib.php")[0] in (403, 404, 200) and "<?php" not in hole("lib.php")[1], "lib.php gibt keinen Quelltext preis")

print("Editor")
with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, locale="de-DE", color_scheme="light")
    pg = ctx.new_page()
    pg.on("dialog", lambda d: d.accept())
    pg.goto(BASIS + "editor/#k=testschluessel")
    pg.wait_for_selector(".liste li")
    pruefe(pg.locator(".liste li").count() == 7, "Editor listet alle 7 Beiträge (mit Entwurf und den 2 Entwürfen aus dem Repo)")
    pg.screenshot(path=str(BILDER / "editor-liste.png"))
    pg.click("#neu")
    pg.fill("#titel", "Der erste Frost")
    pg.select_option("#serie", "gedanken-zum-garten")
    pruefe(pg.get_attribute("#datum", "type") == "date" and pg.get_attribute("#zeit", "type") == "time", "Editor: Datum und Zeit als eigene Wähler")
    pruefe(pg.evaluate("document.querySelector('#serie').getBoundingClientRect().top === document.querySelector('#datum').getBoundingClientRect().top"), "Editor: Serie, Datum und Zeit in einer Zeile")
    pg.fill("#stichwoerter", "gar")
    pruefe(pg.locator("#sw-vorschlaege button[data-w=Garten]").count() == 1, "Editor: schlägt schon verwendete Stichwörter vor")
    pg.click("#sw-vorschlaege button[data-w=Garten]")
    pruefe(pg.input_value("#stichwoerter") == "Garten, ", "Editor: Vorschlag antippen übernimmt das Stichwort")
    pg.screenshot(path=str(BILDER / "editor-kopf.png"))
    pg.fill("#stichwoerter", "Garten, Winter")
    pg.fill("#zeit", "00:01")
    pg.fill("#text", "Heute Nacht kam der **Frost**.\n\nDie Dahlien sind hin.")
    pg.click("#speichern")
    pg.wait_for_function("document.querySelector('#en-titel') && document.querySelector('#en-titel').value.startsWith('[EN]')", timeout=8000)
    pruefe(pg.input_value("#en-titel") == "[EN] Der erste Frost", "Nach dem Speichern wird automatisch übersetzt")
    FROST = datetime.now(ZoneInfo("Europe/Berlin")).strftime("%Y%m%d") + "_der-erste-frost"
    pruefe((ARBEIT / f"privat/daten/beitraege/{FROST}.json").exists(), f"Neuer Beitrag bekommt die Adresse JJJJMMTT_titel ({FROST})")
    gespeichert = json.loads((ARBEIT / f"privat/daten/beitraege/{FROST}.json").read_text())["datum"]
    pruefe(pg.evaluate(f"(function(d){{return d.getHours()===0&&d.getMinutes()===1}})(new Date({json.dumps(gespeichert)}))"), "Editor: gewählte Zeit wird gespeichert")
    pg.screenshot(path=str(BILDER / "editor-beitrag.png"), full_page=True)
    pg.locator("p.klein:has-text('Adresse:')").scroll_into_view_if_needed()
    pg.screenshot(path=str(BILDER / "editor-adresse.png"))
    pg.check("#en-geprueft")
    pg.click("#speichern"); pg.wait_for_timeout(500)
    pg.click("#veroeff"); pg.wait_for_selector("#zurueckziehen", timeout=8000)
    s, t, _ = hole(f"{FROST}/")
    pruefe(s == 200 and "Teil 4 von 4" in t and "<strong>Frost</strong>" in t, "Veröffentlichter Beitrag ist sofort online, als Teil 4 von 4")
    s, t, _ = hole(f"en/{FROST}/")
    pruefe(s == 200 and "[EN] Der erste Frost" in t, "Geprüftes Englisch erscheint unter en/")
    pruefe(len(ET.fromstring(hole("feed.xml")[1]).findall("a:entry", ns)) == 5, "Neuer Beitrag steht im Feed")
    # importierten Beitrag bearbeiten: eigene Fassung, Startbestand bleibt
    pg.click("#zurueck"); pg.wait_for_selector(".liste li")
    pg.click(".liste li:has-text('Schnecken')")
    pg.wait_for_selector("#text")
    pruefe("Übernommen aus" in pg.inner_text("main"), "Editor zeigt Hinweis bei importiertem Beitrag")
    pg.fill("#text", "Die Schnecken waren wieder da.")
    pg.click("#speichern"); pg.wait_for_timeout(800)
    eigen = ARBEIT / "privat/daten/beitraege/schnecken.json"
    alt = ARBEIT / "privat/startbestand/beitraege/schnecken.json"
    pruefe(eigen.exists() and "wieder da" in eigen.read_text() and "Geduld" in alt.read_text(), "Bearbeitung landet als eigene Fassung, Import unangetastet")
    pruefe("wieder da" in hole("schnecken/")[1], "Bearbeitete Fassung ist online")
    # Serien-Ansicht
    pg.click("#zurueck"); pg.wait_for_selector("#serien-knopf"); pg.click("#serien-knopf")
    pg.wait_for_selector(".s-titel")
    pruefe(pg.locator(".kasten").count() == 2, "Serien-Ansicht zeigt beide Serien")
    ctx.close()

    print("Lese-Seiten: Bildschirmfotos")
    for schema in ("light", "dark"):
        c = br.new_context(viewport={"width": 390, "height": 844}, locale="de-DE", color_scheme=schema, device_scale_factor=2)
        q = c.new_page()
        zu_breit = []
        for stil in "abc":
            for pfad, name in (("", "start"), ("der-kompost/", "beitrag"), ("serie/gedanken-zum-garten/", "serie")):
                q.set_viewport_size({"width": 390, "height": 844})
                q.goto(BASIS + pfad)
                q.evaluate(f"document.documentElement.dataset.stil='{stil}'")
                q.screenshot(path=str(BILDER / f"{name}-{stil}-{schema}.png"))
                q.set_viewport_size({"width": 360, "height": 780})
                w = q.evaluate("document.documentElement.scrollWidth")
                if w > 360: zu_breit.append(f"{name}/{stil}: {w}px")
        q.set_viewport_size({"width": 390, "height": 844})
        q.goto(BASIS); q.evaluate("localStorage.removeItem('blog-stil')"); q.goto(BASIS)
        pruefe(q.locator("select[data-stilwahl] option").count() == 2 and q.locator("select[data-stilwahl] option[value=b]").count() == 0, f"Leser: Gestaltung Kaffeehaus/digifil als Auswahl oben ({schema})")
        q.select_option("select[data-stilwahl]", "c"); q.goto(BASIS + "der-kompost/")
        hell = q.evaluate("(function(){var m=getComputedStyle(document.body).backgroundColor.match(/\\d+/g).map(Number);return m[0]+m[1]+m[2]>384})()")
        pruefe(q.evaluate("document.documentElement.dataset.stil") == "c" and hell == (schema == "light"), f"Leser: digifil bleibt gewählt und folgt dem Gerät ({schema})")
        pruefe("serif" in q.evaluate("getComputedStyle(document.querySelector('.text')).fontFamily") and "sans-serif" not in q.evaluate("getComputedStyle(document.querySelector('.text')).fontFamily"), f"digifil: Text mit Serifen ({schema})")
        pruefe(q.input_value("select[data-stilwahl]") == "c", f"Auswahl Gestaltung zeigt die gemerkte Wahl ({schema})")
        q.evaluate("localStorage.removeItem('blog-stil')")
        pruefe(not zu_breit, f"Keine waagerechte Scrollleiste bei 360 px, alle Seiten und Entwürfe ({schema})" + (": " + ", ".join(zu_breit) if zu_breit else ""))
        c.close()
    br.close()

print("Serien-Auswahl ab 5 Serien (#19)")
# vier weitere Serien mit je einem Teil als Editor-Daten anlegen (nur auf dem Haupt-Testserver, danach nicht mehr gebraucht)
d = ARBEIT / "privat/daten"; (d / "beitraege").mkdir(parents=True, exist_ok=True)
sf = d / "serien.json"; serien = json.loads(sf.read_text())["serien"] if sf.exists() else []
for i, name in enumerate(["Gedanken zum Wetter", "Gedanken zur Küche", "Gedanken zum Wald", "Gedanken zum Meer"], 1):
    sid = f"test-serie-{i}"
    serien.append({"id": sid, "titel": name, "einleitung": "", "en": {}})
    (d / "beitraege" / f"{sid}-teil.json").write_text(json.dumps({"id": f"{sid}-teil", "status": "veroeffentlicht", "datum": f"2025-03-0{i}T10:00:00+01:00",
        "titel": f"{name}, erster Teil", "text": "Ein kurzer Testtext.", "serie": sid, "stichwoerter": [], "en": {}, "herkunft": {}}))
sf.write_text(json.dumps({"serien": serien}))
s, t, _ = hole("")
kasten = t.split('class="serien-wahl"', 1)[1].split("</select>", 1)[0] if 'class="serien-wahl"' in t else ""
pruefe(kasten.count("<option") == 6 and '<ul class="serien">' not in t, "Startseite: ab 5 Serien Auswahlliste mit 5 Serien statt Knöpfen")
pruefe("Gedanken zum Garten · 4 Teile" in t and 'href="/serien/">Alle Serien' in t, "Auswahlliste nennt Teile-Zahl, Link „Alle Serien“ als Rückfall")
s, t, _ = hole("en/")
pruefe('class="serien-wahl"' not in t, "Englisch: nur Serien mit geprüften Teilen zählen – dort weiter Knöpfe")
with sync_playwright() as p:
    br = p.chromium.launch()
    for schema in ("light", "dark"):
        q = br.new_page(viewport={"width": 390, "height": 844}, color_scheme=schema, device_scale_factor=2)
        q.goto(BASIS)
        q.screenshot(path=str(BILDER / f"serien-auswahl-{schema}.png"), clip={"x": 0, "y": 0, "width": 390, "height": 420})
        q.set_viewport_size({"width": 360, "height": 780})
        pruefe(q.evaluate("document.documentElement.scrollWidth") <= 360, f"Auswahlliste: keine waagerechte Scrollleiste bei 360 px ({schema})")
        q.select_option(".serien-wahl select", label="Gedanken zum Wald · 1 Teil")
        q.wait_for_url("**/serie/test-serie-3/")
        pruefe("Gedanken zum Wald" in q.inner_text("h1"), f"Auswahl führt direkt zur Serienseite ({schema})")
        q.close()
    br.close()

print("Adressen im Text klickbar (#22)")
(ARBEIT / "privat/daten/beitraege").mkdir(parents=True, exist_ok=True)
(ARBEIT / "privat/daten/beitraege/linkprobe.json").write_text(json.dumps({"id": "linkprobe", "status": "veroeffentlicht",
    "datum": "2025-02-01T10:00:00+01:00", "titel": "Linkprobe", "serie": None, "stichwoerter": [],
    "text": "Video: <https://youtu.be/abc123>\n\nSiehe https://example.org/seite. Und [Gartenlink](https://example.org/b) und `https://code.example`"}))
s, t, _ = hole("linkprobe/")
pruefe(s == 200 and '<a href="https://youtu.be/abc123" rel="noopener">https://youtu.be/abc123</a>' in t, "Adresse in <…> wird zum Link")
pruefe('<a href="https://example.org/seite" rel="noopener">https://example.org/seite</a>.' in t, "frei stehende Adresse wird zum Link, Punkt bleibt draußen")
pruefe('<a href="https://example.org/b" rel="noopener">Gartenlink</a>' in t and "<code>https://code.example</code>" in t, "normale Links und Code bleiben, wie sie sind")
(ARBEIT / "privat/daten/beitraege/linkprobe.json").unlink()

print("Entwürfe aus dem Repo (#64)")
KEY = {"X-Blog-Schluessel": "testschluessel"}
E1, E2 = "20260105_frost-im-beet", "20260106_ohne-serie"
FIXTUR = HIER / "tests/attrappe/redaktion/entwuerfe"
NEUDIST = Path(str(ARBEIT) + "-dist")
def liste_ids():
    return {b["id"]: b for b in json.loads(hole("api.php?a=liste", {}, KEY)[1])["beitraege"]}
def neuer_upload():  # wie der Upload: Startbestand wird neu gebaut und ersetzt den alten (mirror --delete); Editor-Daten bleiben
    subprocess.run([sys.executable, str(HIER / "tools/build.py"), "--startbestand", str(HIER / "tests/attrappe/startbestand"), "--entwuerfe", str(FIXTUR), "--dist", str(NEUDIST)],
                   check=True, stdout=subprocess.DEVNULL)
    shutil.rmtree(ARBEIT / "privat/startbestand"); shutil.copytree(NEUDIST / "privat/startbestand", ARBEIT / "privat/startbestand")
ids = liste_ids()
pruefe(E1 in ids and ids[E1]["status"] == "entwurf" and ids[E1]["serie"] == "gedanken-zum-garten" and ids[E1]["stichwoerter"] == ["Beet", "Messung"],
       "Entwurf aus dem Repo steht im Editor als Entwurf, mit Serie und Stichwörtern aus dem Kopf (doppeltes Stichwort nur einmal)")
pruefe(ids[E1]["datum"].startswith("2026-01-05T09:30") and ids[E2]["datum"].startswith("2026-01-06T08:00"), "Datum aus dem Kopf; ohne Datum der Tag aus dem Dateinamen um 08:00")
pruefe(E2 in ids and ids[E2]["serie"] is None and ids[E2]["titel"] == "Ein Entwurf: mit Doppelpunkt", "Unbekannte Serie: Entwurf kommt ohne Serie; Titel mit Doppelpunkt und Anführungszeichen stimmt")
pruefe(sorted(k for k, b in ids.items() if b["herkunft"] == "redaktion") == [E1, E2],
       "Nur die zwei gültigen Dateien kommen in den Editor; fehlerhafte (Name, Kopf, Titel) und README nicht")
pruefe(hole(f"{E1}/")[0] == 404 and "Frost im Beet" not in hole("")[1] and E1 not in hole("feed.xml")[1] and E1 not in hole("serie/gedanken-zum-garten/")[1],
       "Leser sehen den Entwurf nirgends (Adresse, Startseite, Feed, Serienseite)")
text = json.loads(hole("api.php?a=hole", {"id": E1}, KEY)[1])["beitrag"]["text"]
html = json.loads(hole("api.php?a=vorschau", {"text": text}, KEY)[1])["html"]
pruefe('<a href="https://github.com/example/digifil-solutions-public/blob/main/regeln.md" rel="noopener">offenen Regelwerk</a>' in html
       and '<a href="https://github.com/example/digifil-solutions-public/issues/1" rel="noopener">' in html and "<strong>minus drei Grad</strong>" in html and "<li>Messwert zwei</li>" in html,
       "Links ins öffentliche Repo (mit Link-Text und als <…>) und Markdown funktionieren im Entwurf")
# Die Autorin ändert einen Entwurf im Editor: eigene Fassung in daten/, Datei aus dem Repo bleibt unberührt
s, t, _ = hole("api.php?a=speichern", {"id": E1, "titel": "Frost im Beet (von Hand)", "text": "Meine Fassung.", "serie": "gedanken-zum-garten", "stichwoerter": ["Beet"]}, KEY)
pruefe(s == 200 and (ARBEIT / f"privat/daten/beitraege/{E1}.json").exists() and "Frost im Beet" in (ARBEIT / f"privat/startbestand/beitraege/{E1}.json").read_text()
       and "von Hand" not in (ARBEIT / f"privat/startbestand/beitraege/{E1}.json").read_text(), "Bearbeiteter Entwurf wird eigene Fassung in daten/, Startbestand unangetastet")
n = len(liste_ids())
neuer_upload()
ids = liste_ids()
pruefe(len(ids) == n and ids[E1]["titel"] == "Frost im Beet (von Hand)" and ids[E1]["status"] == "entwurf", "Nach einem neuen Upload: Entwurf nicht doppelt, die Editor-Fassung geht vor")
# Die Autorin löscht einen Entwurf: er bleibt auch nach neuen Uploads gelöscht
s, t, _ = hole("api.php?a=status", {"id": E1, "status": "geloescht"}, KEY)
pruefe(s == 200 and E1 not in liste_ids(), "Gelöschter Entwurf verschwindet aus der Liste")
neuer_upload()
pruefe(E1 not in liste_ids() and hole(f"{E1}/")[0] == 404, "Nach einem neuen Upload kommt der gelöschte Entwurf nicht wieder")
# Die Autorin veröffentlicht einen Entwurf: Datum aus dem Kopf, mehrere Entwürfe lassen sich nacheinander veröffentlichen
s, t, _ = hole("api.php?a=status", {"id": E2, "status": "veroeffentlicht"}, KEY)
s2, t2, _ = hole(f"{E2}/")
pruefe(s == 200 and s2 == 200 and "Ein Entwurf: mit Doppelpunkt" in t2 and "6. Januar 2026" in t2, "Veröffentlichter Entwurf erscheint mit dem Datum aus dem Kopf (Datum im Editor änderbar)")
neuer_upload()
pruefe(hole(f"{E2}/")[0] == 200 and liste_ids()[E2]["status"] == "veroeffentlicht", "Nach einem neuen Upload bleibt er veröffentlicht (Editor-Fassung geht vor)")
# Bau: fehlerhafte Dateien brechen nichts ab, sondern werden gemeldet
r = subprocess.run([sys.executable, str(HIER / "tools/build.py"), "--startbestand", str(HIER / "tests/attrappe/startbestand"), "--entwuerfe", str(FIXTUR), "--dist", str(NEUDIST)],
                   capture_output=True, text=True)
pruefe(r.returncode == 0 and r.stdout.count("WARNUNG:") == 4 and "kaputter-name.md: Dateiname" in r.stdout and "20260107_ohne-kopf.md: Kopf fehlt" in r.stdout
       and "20260108_ohne-titel.md: Titel oder Text fehlt" in r.stdout and "Serie „gibt-es-nicht“" in r.stdout and "2 davon Entwürfe" in r.stdout,
       "Bau meldet vier Fehler in Entwurfsdateien als WARNUNG und läuft durch")
r = subprocess.run([sys.executable, str(HIER / "tools/build.py"), "--startbestand", str(HIER / "tests/attrappe/startbestand"), "--entwuerfe", str(ARBEIT / "gibt-es-nicht"), "--dist", str(NEUDIST)],
                   capture_output=True, text=True)
pruefe(r.returncode == 0 and "0 davon Entwürfe" in r.stdout and "WARNUNG" not in r.stdout, "Ohne Ordner redaktion/entwuerfe läuft der Bau ohne Entwürfe und ohne Warnung")

print("Entwürfe aus jedem Chat, Serie nach Name, Freigabe im Chat (#64 generisch)")
EXTRA = Path(str(ARBEIT) + "-entwuerfe"); shutil.rmtree(EXTRA, ignore_errors=True); shutil.copytree(FIXTUR, EXTRA)
def upload_aus(ordner):
    r = subprocess.run([sys.executable, str(HIER / "tools/build.py"), "--startbestand", str(HIER / "tests/attrappe/startbestand"), "--entwuerfe", str(ordner), "--dist", str(NEUDIST)],
                       capture_output=True, text=True, check=True)
    shutil.rmtree(ARBEIT / "privat/startbestand"); shutil.copytree(NEUDIST / "privat/startbestand", ARBEIT / "privat/startbestand")
    return r.stdout
FREI, ALT, NAME, TEICH = "20260109_im-chat-freigegeben", "20260110_freigabe-veraltet", "20260111_serie-nach-namen", "20260112_serie-aus-dem-editor"
(EXTRA / f"{FREI}.md").write_text("---\ntitel: Im Chat freigegeben\nserie: gedanken-zum-garten\n---\nDiesen Text hat die Autorin im Chat gesehen und freigegeben.\n")
(EXTRA / f"{ALT}.md").write_text("---\ntitel: Freigabe veraltet\n---\nDieser Text wurde gezeigt.\n")
(EXTRA / f"{NAME}.md").write_text("---\ntitel: Serie nach Namen\nserie: gedanken zum GARTEN\n---\nDie Serie steht mit ihrem Namen im Kopf.\n")
(EXTRA / f"{TEICH}.md").write_text("---\ntitel: Serie aus dem Editor\nserie: Gedanken zum Teich\n---\nDiese Serie gibt es nur im Editor.\n")
FT = [sys.executable, str(HIER / "tools/freigabe.py")]
r = subprocess.run(FT + [str(EXTRA / f"{FREI}.md")], capture_output=True, text=True)
ps = r.stdout.strip().rsplit("PRUEFSUMME: ", 1)[-1]
pruefe(r.returncode == 0 and "Diesen Text hat die Autorin" in r.stdout and ps.startswith("sha256:") and len(ps) == 71, "freigabe.py zeigt Titel, Text und Prüfsumme des Wortlauts")
vorher = (EXTRA / f"{FREI}.md").read_text()
r = subprocess.run(FT + [str(EXTRA / f"{FREI}.md"), "--pruefsumme", ps, "--wort", "„freigegeben“", "--zeit", "2026-01-09 18:20"], capture_output=True, text=True)
nachher = (EXTRA / f"{FREI}.md").read_text()
pruefe(r.returncode == 0 and "freigabe: „freigegeben“\nfreigabe_zeit: 2026-01-09 18:20\nfreigabe_text: " + ps + "\n---\n" in nachher
       and nachher.split("\n---\n", 1)[1] == vorher.split("\n---\n", 1)[1], "freigabe.py trägt Wort, Zeit und Prüfsumme in den Kopf ein, der Text bleibt Byte für Byte")
ps_alt = subprocess.run(FT + [str(EXTRA / f"{ALT}.md")], capture_output=True, text=True).stdout.strip().rsplit("PRUEFSUMME: ", 1)[-1]
(EXTRA / f"{ALT}.md").write_text("---\ntitel: Freigabe veraltet\n---\nDieser Text wurde gezeigt – und danach geändert.\n")
r = subprocess.run(FT + [str(EXTRA / f"{ALT}.md"), "--pruefsumme", ps_alt, "--wort", "freigegeben", "--zeit", "2026-01-10 09:00"], capture_output=True, text=True)
pruefe(r.returncode == 2 and "freigabe" not in (EXTRA / f"{ALT}.md").read_text().split("---")[1], "freigabe.py lehnt ab, wenn der Text nach dem Zeigen geändert wurde – nichts eingetragen")
# von Hand eine Freigabe mit falscher Prüfsumme eintragen (wie ein Chat, der nach dem Zeigen noch geändert hat)
(EXTRA / f"{ALT}.md").write_text(f"---\ntitel: Freigabe veraltet\nfreigabe: freigegeben\nfreigabe_zeit: 2026-01-10 09:00\nfreigabe_text: {ps_alt}\n---\nDieser Text wurde gezeigt – und danach geändert.\n")
out = upload_aus(EXTRA)
ids = liste_ids()
pruefe("FREIGABE: 20260109_im-chat-freigegeben.md" in out and "1 davon im Chat freigegeben" in out and f"{ALT}.md: Freigabe gilt nicht" in out,
       "Bau: gültige Freigabe wird gemeldet, veraltete als WARNUNG")
s, t, _ = hole(f"{FREI}/")
pruefe(ids[FREI]["status"] == "veroeffentlicht" and s == 200 and "Diesen Text hat die Autorin im Chat gesehen" in t and "9. Januar 2026" in t,
       "Im Chat freigegebener Entwurf ist nach dem Upload veröffentlicht, mit der Zeit der Freigabe als Datum")
pruefe(ids[ALT]["status"] == "entwurf" and hole(f"{ALT}/")[0] == 404, "Freigabe für einen geänderten Text gilt nicht: bleibt Entwurf")
b = json.loads(hole("api.php?a=hole", {"id": FREI}, KEY)[1])["beitrag"]
pruefe(b["herkunft"]["freigabe"]["wort"] == "„freigegeben“" and b["herkunft"]["freigabe"]["zeit"].startswith("2026-01-09T18:20") and b["freigabe_gilt"] is True,
       "Wort und Zeit der Freigabe stehen beim Beitrag, die Freigabe gilt")
pruefe(ids[NAME]["serie"] == "gedanken-zum-garten", "Serie im Kopf mit ihrem Namen (Groß/klein egal) wird erkannt")
pruefe(ids[TEICH]["serie"] is None, "Serie, die es noch nicht gibt: Entwurf ohne Serie")
hole("api.php?a=serie", {"titel": "Gedanken zum Teich", "einleitung": ""}, KEY)
pruefe(liste_ids()[TEICH]["serie"] == "gedanken-zum-teich", "Legt die Autorin die Serie im Editor an, gehört der Entwurf dazu")
with sync_playwright() as p:
    br = p.chromium.launch(); q = br.new_page(viewport={"width": 390, "height": 844}, locale="de-DE")
    q.on("dialog", lambda d: d.accept())
    q.goto(BASIS + "editor/#k=testschluessel"); q.wait_for_selector(".liste li")
    q.click(f".liste li:has-text('Im Chat freigegeben')"); q.wait_for_selector("#freigabe-hinweis")
    pruefe("Im Chat freigegeben: „freigegeben“ · 2026-01-09 18:20 Uhr." in q.inner_text("#freigabe-hinweis") and "genau diesen Titel und Text" in q.inner_text("#freigabe-hinweis"), "Editor zeigt Wort und Zeit der Freigabe")
    q.screenshot(path=str(BILDER / "editor-freigabe.png"))
    q.fill("#text", "Die Autorin ändert den Text im Editor."); q.click("#speichern"); q.wait_for_timeout(800)
    q.click("#zurueck"); q.wait_for_selector(".liste li"); q.click(f".liste li:has-text('Im Chat freigegeben')"); q.wait_for_selector("#freigabe-hinweis")
    pruefe("gilt die Freigabe nicht mehr" in q.inner_text("#freigabe-hinweis"), "Nach einer Änderung im Editor sagt der Hinweis: Freigabe gilt für diese Fassung nicht mehr")
    br.close()
out = upload_aus(EXTRA)
pruefe("Die Autorin ändert den Text" in hole(f"{FREI}/")[1], "Nach einem neuen Upload geht die Editor-Fassung weiter vor")
upload_aus(FIXTUR); shutil.rmtree(EXTRA, ignore_errors=True)
shutil.rmtree(NEUDIST, ignore_errors=True)
print("Wissens-Export ohne Einstellung (#81)")
pruefe(hole("api.php?a=export", {}, {"X-Blog-Schluessel": "testschluessel"})[1].count('"ok":false') == 1, "Ohne Einstellung wissen_export: Export meldet „kein Ziel“")
pruefe(not list(ARBEIT.glob("**/blog-uebersicht.md")), "Ohne Einstellung wissen_export: keine Datei geschrieben (Editor geöffnet, gespeichert, veröffentlicht)")

print("Vorschau")
W2 = Path(str(ARBEIT) + "-vorschau")
subprocess.run(["bash", str(HIER / "tests/lokal.sh"), str(W2), str(PORT + 1)], env={**os.environ, "BLOG_VORSCHAU": "1"}, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.5)
s, t, h = hole("", basis=B2)
pruefe("vorschau-schild" in t and "noindex" in t and "noindex" in h.get("X-Robots-Tag", ""), "Vorschau: Schild und nicht in Suchmaschinen")
with sync_playwright() as p:
    br = p.chromium.launch(); q = br.new_page(viewport={"width": 390, "height": 844})
    q.goto(B2 + "der-kompost/"); q.click(".vorschau-schild button[data-s=b]")
    q.goto(B2)
    pruefe(q.evaluate("document.documentElement.dataset.stil") == "b", "Vorschau: gewählter Entwurf bleibt beim Weiterklicken")
    q.screenshot(path=str(BILDER / "vorschau-schild.png")); br.close()
hole("api.php?a=liste", {}, {"X-Blog-Schluessel": "testschluessel"}, basis=B2)
pruefe((W2 / "privat/wissen-export/blog-uebersicht.md").exists() and not list(W2.glob("wissen*")), "Vorschau: Wissens-Export nur in den eigenen privaten Ordner (#81)")
subprocess.run(["bash", "-c", f"for p in $(ps -C php -o pid=,args= | grep {PORT + 1} | awk '{{print $1}}'); do kill $p; done"])

print("Vor dem Start")
W3 = Path(str(ARBEIT) + "-start")
subprocess.run(["bash", str(HIER / "tests/lokal.sh"), str(W3), str(PORT + 2)], env={**os.environ, "BLOG_LIVE": "0", "BLOG_WISSEN": "../wissen/blog"}, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.5)
s, t, h = hole("", basis=B3)
pruefe("bald geht es los" in t and "Tomaten" not in t and "noindex" in h.get("X-Robots-Tag", ""), "Ohne „live“: Leser sehen nur den Platzhalter")
pruefe("Tomaten" not in hole("feed.xml", basis=B3)[1], "Ohne „live“: Feed verrät nichts")
s, t, _ = hole("api.php?a=liste", {}, {"X-Blog-Schluessel": "testschluessel"}, basis=B3)
pruefe(s == 200 and "tomaten-im-oktober" in t, "Ohne „live“: Editor arbeitet schon mit den Daten")

print("Wissens-Export mit Einstellung (#81)")
K = {"X-Blog-Schluessel": "testschluessel"}
WX = W3 / "wissen/blog"   # Einstellung "../wissen/blog" relativ zum privaten Ordner W3/privat
u = (WX / "blog-uebersicht.md").read_text() if (WX / "blog-uebersicht.md").exists() else ""
v = (WX / "blog-volltext.md").read_text() if (WX / "blog-volltext.md").exists() else ""
pruefe(u.startswith("# Blog „Testblog“ – Beiträge\nStand: ") and "· Beiträge: 4\n" in u, "Editor öffnen schreibt blog-uebersicht.md mit Kopf und 4 veröffentlichten Beiträgen (Einmal-Anstoß)")
pruefe("Noch geheim" not in u and "Noch geheim" not in v, "Entwurf steht nicht im Export")
pruefe(u.index("Ein Buch") < u.index("Schnecken") < u.index("Tomaten im Oktober"), "Neueste oben")
pruefe("Serie: Gedanken zum Garten · Teil 2 von 3" in u and "Stichwörter: Garten" in u and "Ursprünglich: Altes Blog" in u, "Kopf je Beitrag: Serie mit Teil, Stichwörter, Herkunft")
pruefe(f"Link: {B3}der-kompost/" in u, "Kopf je Beitrag: Link mit voller Adresse")
pruefe("Die letzten **Tomaten** hängen noch." in v and "[EN]" not in v and "## Fazit" in v, "Volltext: deutscher Text als Markdown, nichts aus en{}")
pruefe(f"[den Tomaten]({B3}tomaten-im-oktober/)" in v and f"[Bild: Ein Testbild]({B3}bilder/import/testbild.png)" in v, "Volltext: beitrag:-Links und Bilder als volle Adresse")
pruefe(not list(WX.glob(".*tmp*")), "Atomar geschrieben: keine temporären Dateien übrig")
alt_u = u
hole("api.php?a=liste", {}, K, basis=B3)
pruefe((WX / "blog-uebersicht.md").read_text() == alt_u, "Ohne Änderung wird nicht neu geschrieben (Stand bleibt)")
hole("api.php?a=status", {"id": "noch-geheim", "status": "veroeffentlicht"}, K, basis=B3)
pruefe("Noch geheim" in (WX / "blog-uebersicht.md").read_text() and "· Beiträge: 5" in (WX / "blog-uebersicht.md").read_text(), "Veröffentlichen schreibt den Export neu")
hole("api.php?a=status", {"id": "noch-geheim", "status": "geloescht"}, K, basis=B3)
pruefe("Noch geheim" not in (WX / "blog-uebersicht.md").read_text(), "Papierkorb nimmt den Beitrag aus dem Export")
s, t, _ = hole("api.php?a=speichern", {"titel": "Ein Blick voraus", "text": "Kommt erst noch.", "datum": "2099-01-02T08:00:00+01:00"}, K, basis=B3)
neu_id = json.loads(t)["beitrag"]["id"] if s == 200 else ""
pruefe("Ein Blick voraus" not in (WX / "blog-uebersicht.md").read_text(), "Neuer Entwurf steht nicht im Export")
hole("api.php?a=status", {"id": neu_id, "status": "veroeffentlicht"}, K, basis=B3)
pruefe("### 2099-01-02T08:00:00+01:00 · Ein Blick voraus" in (WX / "blog-uebersicht.md").read_text(), "Beitrag mit Datum in der Zukunft steht mit vollem Datum drin")
hole("api.php?a=speichern", {"id": "der-kompost", "titel": "Der Kompost", "text": "Neuer Kompost-Text aus dem Editor.", "serie": "gedanken-zum-garten"}, K, basis=B3)
pruefe("Neuer Kompost-Text aus dem Editor." in (WX / "blog-volltext.md").read_text(), "Editor-Fassung geht im Volltext vor")
hole("api.php?a=serie", {"id": "gedanken-zum-garten", "titel": "Gedanken zum Gartenjahr", "einleitung": ""}, K, basis=B3)
pruefe("Serie: Gedanken zum Gartenjahr · Teil" in (WX / "blog-uebersicht.md").read_text(), "Serie umbenennen schreibt den Export neu")
s, t, _ = hole("api.php?a=export", {}, K, basis=B3)
pruefe(s == 200 and '"ok":true' in t and '"beitraege":5' in t, "Einmal-Anstoß von Hand: api.php?a=export")
subprocess.run(["bash", "-c", f"for p in $(ps -C php -o pid=,args= | grep {PORT + 2} | awk '{{print $1}}'); do kill $p; done"])

# Testserver von lokal.sh wieder beenden, damit der nächste Lauf einen freien Port findet
subprocess.run(["bash", "-c", f"for p in $(ps -C php -o pid=,args= | grep {PORT} | awk '{{print $1}}'); do kill $p; done"])

print()
if fehler:
    print(f"{len(fehler)} FEHLER:\n  - " + "\n  - ".join(fehler)); sys.exit(1)
print("ALLES OK")
