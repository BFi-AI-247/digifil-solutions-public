#!/usr/bin/env python3
"""Baut den Upload-Stand nach dist/ und prüft den Startbestand.

dist/web/     → Web-Ordner (index.php, api.php, rueckmeldung.php, lib.php, .htaccess, blog.css, blog.js, editor/index.html, bilder/…)
dist/privat/  → privater Ordner (startbestand/beitraege/*.json, startbestand/serien.json); zugang.php kommt beim Upload dazu
Entwürfe (#64): Markdown-Dateien mit Kopf im Ordner redaktion/entwuerfe/ (neben blog/, wird nicht gespiegelt) werden wie Startbestand-Beiträge
mit Status „entwurf“ abgelegt (id = Dateiname ohne .md). Trägt die Datei eine gültige Freigabe aus dem Chat (Felder freigabe, freigabe_zeit,
freigabe_text = Prüfsumme des gezeigten Wortlauts, tools/freigabe.py), wird sie als „veroeffentlicht“ abgelegt – nur wenn Titel und Text
genau dem freigegebenen Wortlaut entsprechen. Aufbau der Dateien: README.md, VERHALTEN „Entwürfe aus dem Repo“; Bausteine: tools/entwurf.py.
Aufruf: python3 tools/build.py [--startbestand <ordner>] [--entwuerfe <ordner>] [--dist <ordner>]
        (Vorgaben: startbestand/, ../redaktion/entwuerfe, dist/; im Test tests/attrappe/startbestand und tests/attrappe/redaktion/entwuerfe)
"""
import json, os, re, shutil, sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import entwurf as E  # noqa: E402

hier = Path(__file__).resolve().parent.parent
quelle = hier / "startbestand"
if "--startbestand" in sys.argv:
    quelle = Path(sys.argv[sys.argv.index("--startbestand") + 1]).resolve()
entwuerfe = hier.parent / "redaktion" / "entwuerfe"
if "--entwuerfe" in sys.argv:
    entwuerfe = Path(sys.argv[sys.argv.index("--entwuerfe") + 1]).resolve()
dist = hier / "dist"
if "--dist" in sys.argv:
    dist = Path(sys.argv[sys.argv.index("--dist") + 1]).resolve()
shutil.rmtree(dist, ignore_errors=True)
web, privat = dist / "web", dist / "privat"
(web / "editor").mkdir(parents=True)
for f in ["index.php", "api.php", "rueckmeldung.php", "lib.php", ".htaccess"]:
    shutil.copy(hier / "server" / f, web / f)
shutil.copy(hier / "src" / "blog.css", web / "blog.css")
shutil.copy(hier / "src" / "blog.js", web / "blog.js")
shutil.copy(hier / "src" / "editor.html", web / "editor" / "index.html")

fehler = []
ids = set()
serien = {}
sb = privat / "startbestand"
(sb / "beitraege").mkdir(parents=True)
sf = quelle / "serien.json"
if sf.exists():
    d = json.loads(sf.read_text(encoding="utf-8"))
    for s in d.get("serien", []):
        if not re.fullmatch(r"[a-z0-9-]{1,60}", s.get("id", "")): fehler.append(f"Serie mit ungültiger id: {s.get('id')!r}")
        serien[s["id"]] = s
    shutil.copy(sf, sb / "serien.json")
for f in sorted((quelle / "beitraege").glob("*.json")) if (quelle / "beitraege").exists() else []:
    b = json.loads(f.read_text(encoding="utf-8"))
    i = b.get("id", "")
    if not re.fullmatch(r"[a-z0-9_-]{1,90}", i): fehler.append(f"{f.name}: ungültige id {i!r}")
    if i in ids: fehler.append(f"{f.name}: id {i} doppelt")
    if f.stem != i: fehler.append(f"{f.name}: Dateiname passt nicht zur id {i}")
    if b.get("serie") and b["serie"] not in serien: fehler.append(f"{f.name}: Serie {b['serie']} fehlt in serien.json")
    if not b.get("titel") or not b.get("text"): fehler.append(f"{f.name}: Titel oder Text fehlt")
    for bild in re.findall(r"!\[[^\]]*\]\(([^)\s]+)", b.get("text", "")):
        if not bild.startswith("http") and not (quelle / bild).exists(): fehler.append(f"{f.name}: Bild fehlt {bild}")
    ids.add(i)
    shutil.copy(f, sb / "beitraege" / f.name)
if (quelle / "bilder").exists():
    shutil.copytree(quelle / "bilder", web / "bilder", dirs_exist_ok=True)
else:
    (web / "bilder").mkdir()


# ---------- Entwürfe aus dem Repo (#64) ----------
# Eine fehlerhafte Entwurfsdatei bricht den Bau nie ab (sonst käme das ganze Blog nicht mehr hoch): sie wird übersprungen und gemeldet.
warnungen = []
def warne(text):
    warnungen.append(text)
    print("WARNUNG: " + text)
    if os.environ.get("GITHUB_ACTIONS"): print("::warning::Entwurf: " + text)

ENTWURF_NAME = re.compile(r"(\d{8})_[a-z0-9-]{1,80}")
FREIGABE_FELDER = {"freigabe", "freigabe_zeit", "freigabe_text"}
KOPF_FELDER = {"titel", "serie", "stichwoerter", "datum"} | FREIGABE_FELDER

def lies_entwurf(f):
    """→ (Kopf als dict, Text) oder (None, Grund). Kopf: Zeilen „feld: wert“ zwischen zwei Zeilen ---."""
    return E.lies_entwurf(f.read_text(encoding="utf-8"))

def freigabe_zeit(wert):
    """JJJJ-MM-TT HH:MM[:SS] (Europe/Berlin) → ISO-Zeit oder None."""
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})(:\d{2})?", (wert or "").strip())
    if not m: return None
    try: return datetime.strptime(f"{m.group(1)} {m.group(2)}{m.group(3) or ':00'}", "%Y-%m-%d %H:%M:%S").replace(tzinfo=ZoneInfo("Europe/Berlin")).isoformat()
    except ValueError: return None

def entwurf_datum(wert, tag):
    """Datum aus dem Kopf (JJJJ-MM-TT oder JJJJ-MM-TT HH:MM, Europe/Berlin); sonst der Tag aus dem Dateinamen um 08:00."""
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(?:[ T](\d{2}:\d{2}))?", wert or "")
    try:
        if m: return datetime.strptime(f"{m.group(1)} {m.group(2) or '08:00'}", "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo("Europe/Berlin")).isoformat(), True
    except ValueError: pass
    return datetime.strptime(f"{tag} 08:00", "%Y%m%d %H:%M").replace(tzinfo=ZoneInfo("Europe/Berlin")).isoformat(), wert in (None, "")

anzahl_entwuerfe = 0
anzahl_freigaben = 0
if entwuerfe.is_dir():
    for f in sorted(entwuerfe.glob("*.md")):
        if f.name.lower() == "readme.md": continue
        i = f.stem
        nm = ENTWURF_NAME.fullmatch(i)
        if not nm: warne(f"{f.name}: Dateiname muss JJJJMMTT_kurztitel.md heißen (a–z, 0–9, -) – übersprungen"); continue
        try: datetime.strptime(nm.group(1), "%Y%m%d")
        except ValueError: warne(f"{f.name}: kein gültiges Datum im Dateinamen – übersprungen"); continue
        kopf, text = lies_entwurf(f)
        if kopf is None: warne(f"{f.name}: {text} – übersprungen"); continue
        for feld in sorted(set(kopf) - KOPF_FELDER): warne(f"{f.name}: Kopffeld „{feld}“ ist unbekannt und wird ignoriert")
        titel = E.titel_aus(kopf)
        if not titel or not text: warne(f"{f.name}: Titel oder Text fehlt – übersprungen"); continue
        if len(text) > 200000: warne(f"{f.name}: Text länger als 200000 Zeichen – übersprungen"); continue
        if i in ids: warne(f"{f.name}: id {i} gibt es schon im Startbestand – übersprungen"); continue
        # Serie: Kennung oder Name einer Serie aus serien.json; unbekannt → ohne Serie, mit Vorschlag für eine im Editor angelegte Serie
        serie, vorschlag = E.finde_serie(kopf.get("serie"), serien)
        if vorschlag:
            warne(f"{f.name}: Serie „{kopf.get('serie', '').strip()}“ gibt es nicht in startbestand/serien.json – der Entwurf kommt ohne Serie in den Editor"
                  f" (außer im Editor gibt es eine Serie mit der Kennung {vorschlag})")
        datum, datum_ok = entwurf_datum(kopf.get("datum"), nm.group(1))
        if not datum_ok: warne(f"{f.name}: Datum {kopf.get('datum')!r} nicht verstanden (JJJJ-MM-TT oder JJJJ-MM-TT HH:MM) – Tag aus dem Dateinamen, 08:00")
        # Freigabe aus dem Chat: gilt nur für genau den gezeigten Wortlaut (Prüfsumme über Titel und Text)
        status, freigabe = "entwurf", None
        if FREIGABE_FELDER & set(kopf):
            wort = " ".join(kopf.get("freigabe", "").split())[:300]
            zeit = freigabe_zeit(kopf.get("freigabe_zeit"))
            soll = E.pruefsumme(titel, text)
            if not wort or not zeit or not kopf.get("freigabe_text", "").strip():
                warne(f"{f.name}: Freigabe unvollständig (freigabe, freigabe_zeit JJJJ-MM-TT HH:MM, freigabe_text) – bleibt Entwurf")
            elif kopf["freigabe_text"].strip().lower() != soll:
                warne(f"{f.name}: Freigabe gilt nicht – Titel oder Text weichen vom freigegebenen Wortlaut ab (Prüfsumme) – bleibt Entwurf")
            else:
                status, freigabe = "veroeffentlicht", {"wort": wort, "zeit": zeit, "pruefsumme": soll}
                if not (kopf.get("datum") or "").strip(): datum = zeit  # ohne Datum im Kopf erscheint er mit der Zeit der Freigabe
                anzahl_freigaben += 1
                print(f"FREIGABE: {f.name} – im Chat freigegeben ({zeit}), wird mit diesem Upload veröffentlicht, außer im Editor gibt es schon eine Fassung")
                if os.environ.get("GITHUB_ACTIONS"): print(f"::notice::Freigabe aus dem Chat: {f.name} ({zeit})")
        woerter = []
        for w in kopf.get("stichwoerter", "").split(","):
            w = w.strip()[:40]
            if w and w not in woerter: woerter.append(w)
        herkunft = {"quelle": "redaktion", "titel": titel}
        if vorschlag: herkunft["serie_vorschlag"] = vorschlag
        if freigabe: herkunft["freigabe"] = freigabe
        b = {"id": i, "status": status, "datum": datum, "geaendert": datum, "titel": titel, "text": text, "serie": serie, "reihe": None,
             "stichwoerter": woerter, "en": {"titel": "", "text": "", "geprueft": False, "stand": ""}, "herkunft": herkunft}
        (sb / "beitraege" / f"{i}.json").write_text(json.dumps(b, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        ids.add(i)
        anzahl_entwuerfe += 1

if fehler:
    print("Startbestand fehlerhaft:\n  " + "\n  ".join(fehler)); sys.exit(1)
print(f"dist/ gebaut: {len(ids)} Beiträge ({anzahl_entwuerfe} davon Entwürfe aus dem Repo, {anzahl_freigaben} davon im Chat freigegeben), {len(serien)} Serien im Startbestand ({quelle.relative_to(hier) if quelle.is_relative_to(hier) else quelle})"
      + (f" · {len(warnungen)} Warnung(en)" if warnungen else ""))
