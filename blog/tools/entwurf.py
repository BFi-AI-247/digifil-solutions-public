"""Gemeinsame Bausteine für Entwurfsdateien (#64): Kopf lesen, Kennung einer Serie finden, Prüfsumme des Wortlauts.

Genutzt von tools/build.py (legt Entwürfe im Startbestand ab) und tools/freigabe.py (trägt eine Freigabe aus dem Chat ein).
Eine Entwurfsdatei: Kopf zwischen zwei Zeilen ---, je Zeile „feld: wert“, darunter der Text als Markdown.
"""
import hashlib, re

TITEL_MAX = 200
UMLAUTE = {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "é": "e", "è": "e", "á": "a", "à": "a", "ó": "o", "í": "i", "ñ": "n", "ç": "c"}


def zerlege(roh):
    """Rohtext → (Kopfzeilen als Liste, Text) oder (None, Grund)."""
    roh = roh.replace("\r\n", "\n").lstrip("\ufeff")
    m = re.match(r"---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)(.*)", roh, re.S)
    if not m: return None, "Kopf fehlt (die Datei muss mit einer Zeile --- beginnen, der Kopf endet mit einer zweiten Zeile ---)"
    return m.group(1).split("\n"), m.group(2).strip()


def lies_entwurf(roh):
    """Rohtext → (Kopf als dict, Text) oder (None, Grund)."""
    zeilen, text = zerlege(roh)
    if zeilen is None: return None, text
    kopf = {}
    for z in zeilen:
        if not z.strip() or z.lstrip().startswith("#"): continue
        feld, sep, wert = z.partition(":")
        if not sep: return None, f"Kopfzeile ohne Doppelpunkt: {z.strip()!r}"
        wert = wert.strip()
        if len(wert) >= 2 and wert[0] == wert[-1] == '"': wert = wert[1:-1]
        kopf[feld.strip().lower()] = wert
    return kopf, text


def titel_aus(kopf):
    return kopf.get("titel", "").strip()[:TITEL_MAX]


def pruefsumme(titel, text):
    """Prüfsumme des Wortlauts, den der Betreiber gesehen hat: Titel, Leerzeile, Text (so, wie das Blog ihn ablegt). → "sha256:<hex>" """
    return "sha256:" + hashlib.sha256((titel + "\n\n" + text).encode("utf-8")).hexdigest()


def slug(s, laenge=60):
    """wie slug() in server/lib.php: klein, Umlaute umschreiben, alles andere zu „-“."""
    s = "".join(UMLAUTE.get(c, c) for c in s.lower())
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s[:laenge].strip("-")


def finde_serie(wert, serien):
    """Serie aus dem Kopf: Kennung oder Name einer Serie. → (kennung, None) gefunden · (None, vorschlag) unbekannt · (None, None) leer.
    serien: {kennung: {"titel": …}} aus startbestand/serien.json. Der Vorschlag ist die Kennung, die eine im Editor angelegte Serie
    dieses Namens hätte; das Blog ordnet den Entwurf ihr zu, sobald es sie auf dem Server gibt (server/lib.php, alle_beitraege())."""
    w = (wert or "").strip()
    if not w: return None, None
    if w in serien: return w, None
    for sid, s in serien.items():
        if str(s.get("titel", "")).strip().casefold() == w.casefold(): return sid, None
    k = slug(w)
    if k in serien: return k, None
    return None, (k or None)
