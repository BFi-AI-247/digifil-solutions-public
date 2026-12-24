#!/usr/bin/env python3
"""Freigabe aus dem Chat für eine Entwurfsdatei (#64) – nur für genau den Wortlaut, den die Autorin gesehen hat.

Schritt 1 – zeigen:   python3 tools/freigabe.py <entwurfsdatei>
    gibt Titel, Text und die Prüfsumme des Wortlauts aus (sha256 über Titel, Leerzeile, Text). Der Chat zeigt der Autorin genau
    diesen Titel und Text und merkt sich die Prüfsumme.
Schritt 2 – eintragen, nachdem die Autorin im Chat freigegeben hat:
    python3 tools/freigabe.py <entwurfsdatei> --pruefsumme sha256:<…> --wort "<ihr Wort, wörtlich>" --zeit "JJJJ-MM-TT HH:MM"
    prüft, dass Titel und Text noch genau der gezeigten Fassung entsprechen (sonst Abbruch, nichts geschrieben), und trägt im Kopf
    freigabe, freigabe_zeit und freigabe_text ein (vorhandene Freigabe-Zeilen werden ersetzt). Titel und Text bleiben Byte für Byte.
Beim nächsten Upload legt tools/build.py die Datei dann als veröffentlicht ab – nur, solange die Prüfsumme stimmt.
Exit: 0 ok · 1 Datei oder Kopf fehlerhaft · 2 Wortlaut weicht ab oder Angaben fehlen.
"""
import argparse, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import entwurf as E  # noqa: E402

FELDER = ("freigabe", "freigabe_zeit", "freigabe_text")


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("datei")
    a.add_argument("--pruefsumme")
    a.add_argument("--wort")
    a.add_argument("--zeit")
    o = a.parse_args()
    f = Path(o.datei)
    try: roh = f.read_text(encoding="utf-8")
    except OSError as e: print(f"FEHLER: {e}"); return 1
    kopf, text = E.lies_entwurf(roh)
    if kopf is None: print(f"FEHLER: {text}"); return 1
    titel = E.titel_aus(kopf)
    if not titel or not text: print("FEHLER: Titel oder Text fehlt"); return 1
    ist = E.pruefsumme(titel, text)
    if not (o.pruefsumme or o.wort or o.zeit):
        print(f"TITEL: {titel}\n--- TEXT ---\n{text}\n--- ENDE ---\nPRUEFSUMME: {ist}")
        return 0
    if not (o.pruefsumme and o.wort and o.zeit):
        print("FEHLER: für das Eintragen braucht es --pruefsumme, --wort und --zeit"); return 2
    if o.pruefsumme.strip().lower() != ist:
        print(f"FEHLER: Titel oder Text weichen von der gezeigten Fassung ab (gezeigt {o.pruefsumme.strip()}, jetzt {ist}) – nichts eingetragen"); return 2
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}(:\d{2})?", o.zeit.strip()):
        print("FEHLER: --zeit als JJJJ-MM-TT HH:MM (Europe/Berlin)"); return 2
    wort = " ".join(o.wort.split())
    # Kopf neu zusammensetzen: alte Freigabe-Zeilen raus, neue vor die schließende Zeile ---; der Text danach bleibt Byte für Byte
    nl = "\r\n" if "\r\n" in roh else "\n"
    m = re.match(r"(\ufeff?---[ \t]*\r?\n)(.*?)(\r?\n---[ \t]*(?:\r?\n|$))", roh, re.S)
    zeilen = [z for z in m.group(2).split(nl) if z.partition(":")[0].strip().lower() not in FELDER]
    zeilen += [f"freigabe: {wort}", f"freigabe_zeit: {o.zeit.strip()}", f"freigabe_text: {ist}"]
    neu = m.group(1) + nl.join(zeilen) + m.group(3) + roh[m.end():]
    k2, t2 = E.lies_entwurf(neu)
    if k2 is None or E.titel_aus(k2) != titel or t2 != text or roh[m.end():] != neu[len(neu) - len(roh[m.end():]):]:
        print("FEHLER: Prüfung nach dem Eintragen fehlgeschlagen – nichts geschrieben"); return 2
    f.write_text(neu, encoding="utf-8", newline="")
    print(f"FREIGABE eingetragen: {f.name} · {o.zeit.strip()} · {ist}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
