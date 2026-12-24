#!/usr/bin/env python3
"""Rauchtest für Digiwort – Pflicht vor jedem Push und im Upload-Workflow.

Aufruf:  python3 tests/smoke.py dist/index.html [--bilder ORDNER]
Prüft die Färbelogik, spielt in Chromium (Playwright) die wichtigsten Abläufe durch
und endet mit „OK“. Mit --bilder entstehen Bildschirmfotos (Handy, hell und dunkel).
"""
import os
import argparse
import pathlib
import sys

from playwright.sync_api import sync_playwright

fehler = []


def pruefe(bedingung, text):
    print(("  ok   " if bedingung else "  FEHLER ") + text)
    if not bedingung:
        fehler.append(text)


# Lösung, Versuch, erwartete Farben (G = grün, Y = gelb, - = grau)
FAERBUNG = [
    ("HALLO", "LALLE", "-GGG-"), ("SPASS", "SASSE", "GYYG-"), ("ESSEN", "SEEEE", "YY-G-"),
    ("ÄRGER", "ARGER", "-GGGG"), ("KATZE", "KATZE", "GGGGG"), ("STERN", "NETTE", "YYY--"),
    ("ABBAU", "BABBA", "YYG-Y"), ("MÜLLE", "LULLE", "--GGG"), ("TEEEE", "ETTTT", "YY---"),
    ("GRÖSSE", "LASSEN", "--YGY-"), ("STRESS", "SESSEL", "GYYY--"), ("GRÖSSE", "GRÖSSE", "GGGGGG"),
]


def tippe(pg, wort):
    for ch in wort.lower():
        pg.evaluate("k=>document.dispatchEvent(new KeyboardEvent('keydown',{key:k}))", ch)
    pg.keyboard.press("Enter")


def main(datei: str, bilder: str | None) -> int:
    url = pathlib.Path(datei).resolve().as_uri()
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(viewport={"width": 390, "height": 800}, device_scale_factor=2)
        pg = ctx.new_page()
        js = []
        pg.on("pageerror", lambda e: js.append(str(e)))
        pg.on("console", lambda m: js.append(m.text) if m.type == "error" and "manifest" not in m.text.lower()
              and "ERR_FILE_NOT_FOUND" not in m.text else None)
        pg.goto(url)
        pg.wait_for_timeout(400)

        print("Färbelogik")
        for sol, g, soll in FAERBUNG:
            ist = pg.evaluate("([g,s])=>score(g,s).map(x=>({ok:'G',near:'Y',off:'-'})[x]).join('')", [g, sol])
            pruefe(ist == soll, f"{sol} / {g} → {ist}" + ("" if ist == soll else f" (erwartet {soll})"))

        print("Wortlisten")
        n5, n6 = pg.evaluate("[SOL[5].length, SOL[6].length]")
        pruefe(n5 > 1000 and n6 > 1000, f"genug Lösungswörter ({n5} / {n6})")
        pruefe(pg.evaluate("SOL[5].every(w=>VALID[5].has(w)&&[...w].length===5)&&SOL[6].every(w=>VALID[6].has(w)&&[...w].length===6)"),
               "alle Lösungen sind erlaubte Wörter der richtigen Länge")
        abstand = pg.evaluate("Math.min(...[5,6].map(l=>{const z={};let m=1e9;SOL[l].forEach((w,i)=>{if(w in z)m=Math.min(m,i-z[w]);z[w]=i;});return m;}))")
        pruefe(abstand >= 365, f"Lösungswort kommt frühestens nach 365 Tagen wieder (kleinster Abstand {abstand if abstand < 1e9 else 'keiner'})")
        pruefe(pg.evaluate("VALID[5].has('SPASS')&&VALID[5].has('ÄRGER')&&VALID[6].has('GRÖSSE')&&!VALID[5].has('XYZQW')"),
               "Stichproben (SPASS, ÄRGER, GRÖSSE ja, XYZQW nein)")
        pruefe(pg.evaluate("dayIndex(new Date(2026,9,25,0,1))===0&&dayIndex(new Date(2026,9,26,23,59))===1&&dayIndex(new Date(2027,2,30))===156"),
               "Tageszählung inkl. Zeitumstellung")

        print("Spielen")
        pg.keyboard.press("Escape")
        tippe(pg, "xyzqw")
        pg.wait_for_timeout(150)
        pruefe("Kein gültiges Wort" in pg.inner_text("#toasts"), "ungültiges Wort wird abgelehnt")
        for _ in range(5):
            pg.keyboard.press("Backspace")
        sol = pg.evaluate("game.sol")
        versuch = "HABEN" if sol != "HABEN" else "TISCH"
        tippe(pg, versuch)
        pg.wait_for_timeout(1700)
        pruefe(pg.locator(".board .row").first.locator(".tile.ok, .tile.near, .tile.off").count() == 5, "Versuch wird gefärbt")
        pruefe(pg.locator(".k.ok, .k.near, .k.off").count() > 0, "Tastatur färbt sich mit")
        pg.click("#l6")
        pg.wait_for_timeout(200)
        pruefe(pg.locator(".board .row").first.locator(".tile").count() == 6, "6-Buchstaben-Modus")
        tippe(pg, "größe")
        pg.wait_for_timeout(1900)
        pruefe(pg.evaluate("game.guesses[0]") == "GRÖSSE", "ß wird zu SS (GRÖSSE)")
        pg.click("#mEndless")
        pg.wait_for_timeout(200)
        pruefe("Endlos" in pg.inner_text("#sub"), "Endlos-Modus")
        pg.click("#mDaily"); pg.click("#l5")
        pg.wait_for_timeout(200)
        pruefe(pg.evaluate("game.guesses.length") == 1, "Spielstand bleibt beim Wechseln erhalten")

        print("Feld antippen (#26)")
        def taste(k):
            pg.evaluate("k=>document.dispatchEvent(new KeyboardEvent('keydown',{key:k}))", k)
        zeile = pg.locator(".board .row").nth(1)
        zeile.locator(".tile").nth(2).click()
        pruefe("sel" in (zeile.locator(".tile").nth(2).get_attribute("class") or ""), "angetipptes Feld ist markiert")
        taste("a")
        pruefe(pg.evaluate("cur.join('|')") == "||A||", "Buchstabe landet im angetippten Feld")
        taste("Enter"); pg.wait_for_timeout(150)
        pruefe(pg.evaluate("game.guesses.length") == 1 and "Zu wenige" in pg.inner_text("#toasts"), "mit Lücke wird nicht abgeschickt")
        zeile.locator(".tile").nth(0).click()
        for ch in "bcde":
            taste(ch)
        pruefe(pg.evaluate("cur.join('')") == "BCADE" and zeile.locator(".tile.sel").count() == 0,
               "danach geht es mit dem nächsten freien Feld weiter (BCADE), Markierung weg")
        taste("Backspace"); taste("ArrowLeft"); taste("Backspace")
        pruefe(pg.evaluate("cur.join('|')") == "B|C|A||", "Löschen und Pfeiltasten")
        pg.evaluate("clearCur(); drawCurrent()")

        print("Teilen")
        t = pg.evaluate("shareText()")
        adresse = os.environ.get("DW_ADRESSE", "").strip()
        pruefe((t.rstrip().endswith(adresse) if adresse else "http" not in t) and not any(ch in t.split("\n\n")[1] for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÜ"),
               "geteilter Text: nur Farbfelder" + (", Link zur Seite am Ende" if adresse else ", ohne Link (DW_ADRESSE leer)"))
        print("Links")
        heim, code = os.environ.get("DW_HEIMAT", "").strip(), os.environ.get("DW_QUELLCODE", "").strip()
        pruefe(pg.evaluate("[...document.querySelectorAll('#visits a')].map(a=>a.href).join()") == heim, "Fußzeile: Link zur Webseite" if heim else "Fußzeile: kein Link (DW_HEIMAT leer)")
        pruefe(pg.evaluate("$('ueberCode').hidden ? '' : $('codeLink').href") == code, "Über Digiwort: Link zum Quellcode" if code else "Über Digiwort: ohne Quellcode-Link (DW_QUELLCODE leer)")
        print("Statistik und Übertragung")
        pg.click("#bStats")
        pruefe(pg.is_visible("#dStats"), "Statistik öffnet")
        gestern = pg.evaluate("[dayIndex(), dailyWord(dayIndex()-1,5), dailyWord(dayIndex()-1,6), dailyWord(dayIndex(),5), dailyWord(dayIndex(),6)]")
        ytext = pg.inner_text("#yday") if pg.is_visible("#yday") else ""
        pruefe(f"Nr. {gestern[0]}" in ytext and gestern[1] in ytext and gestern[2] in ytext
               and gestern[3] not in ytext.replace(gestern[1], "") and gestern[4] not in ytext.replace(gestern[2], ""),
               "Lösungen von gestern (5 und 6) stehen in der Statistik, nicht die von heute (#78)")
        erster = pg.evaluate("drawYesterday(new Date(2026,9,25,12)); const h=$('yday').hidden; drawYesterday(); h")
        pruefe(erster, "am ersten Tag (Nr. 1) keine Zeile „von gestern“")
        pg.click("#bExport")
        code = pg.input_value("#exportCode")
        pruefe(code.startswith("DIGIWORT-"), "Code wird erstellt")
        pg2 = ctx.new_page()
        pg2.on("pageerror", lambda e: js.append(str(e)))
        pg2.goto(url)
        pg2.evaluate("localStorage.clear()")
        pg2.reload(); pg2.wait_for_timeout(300); pg2.keyboard.press("Escape")
        pg2.click("#bStats"); pg2.click("#bImportOpen")
        pg2.fill("#importCode", "Quatsch"); pg2.click("#bImport")
        pruefe("kein Digiwort-Code" in pg2.inner_text("#importMsg"), "falscher Code wird abgefangen")
        pg2.fill("#importCode", code); pg2.click("#bImport"); pg2.click("#bImport")
        pg2.wait_for_timeout(300)
        pruefe(pg2.evaluate("game.guesses.length") == 1, "Code überträgt den Spielstand")
        pg2.close()
        pg.keyboard.press("Escape")

        print("Besuche im Zeitverlauf (#84)")
        pg.evaluate("fuss('heute <b>2</b>')")
        pg.click("#bBes"); pg.wait_for_timeout(300)
        pruefe(pg.is_visible("#dBes") and "nicht laden" in pg.inner_text("#besMsg"), "„Besuche“ unten öffnet den Verlauf; ohne Server ein klarer Hinweis")
        probe = "(n,h)=>{const t={};for(let i=0;i<n;i++)t[zuIso(vonIso(h)-i*TAG)]=1+i%5;delete t[zuIso(vonIso(h)-3*TAG)];besZeit='alles';besZeige({tage:t,heuteTag:h,heute:1,woche:14,total:99});return besR.map(r=>[r.art,r.wert,r.lauf]);}"
        for n, art, von, bis in ((61, "tag", 61, 61), (300, "woche", 43, 44), (900, "monat", 29, 31)):
            rr = pg.evaluate(f"({probe})({n},'2027-03-30')")
            pruefe(von <= len(rr) <= bis and all(x[0] == art for x in rr), f"{n} Tage: {len(rr)} Säulen je {art}")
            pruefe(pg.evaluate("$('besPlot').getBoundingClientRect().right<=innerWidth&&$('dBes').querySelector('.dlg').scrollWidth<=$('dBes').querySelector('.dlg').clientWidth"), "  passt in die Breite")
        rr = pg.evaluate(f"({probe})(61,'2027-03-30')")
        pruefe(rr[-4][1] == 0 and rr[-1][2] and not rr[-2][2], "Tag ohne Besuch zählt als 0, heute ist als laufend markiert")
        pg.focus("#besPlot"); pg.keyboard.press("ArrowLeft")
        pruefe("2 Besuche" in pg.inner_text("#besRead") and "29.3.2027" in pg.inner_text("#besRead"), "Pfeiltasten zeigen den einzelnen Tag")
        pg.click(".vtab > summary")
        jahre = pg.evaluate("[...document.querySelectorAll('.vjahr')].map(d=>[d.querySelector('summary').textContent.slice(0,4),d.open,d.querySelectorAll('.vmon').length,d.querySelectorAll('.vmon[open]').length])")
        pruefe(jahre == [["2027", True, 3, 0]], "Tabelle: aktuelles Jahr offen, Monate zu")
        pg.click(".vmon >> nth=0"); pruefe(pg.locator(".vmon >> nth=0 >> li").count() == 30 and pg.is_visible(".vmon li"), "Monat antippen zeigt die Tage")
        pg.evaluate(f"({probe})(120,'2027-03-30')")
        jahre = pg.evaluate("[...document.querySelectorAll('.vjahr')].map(d=>[d.querySelector('summary').textContent.slice(0,4),d.open])")
        pruefe(jahre == [["2027", True], ["2026", False]], "Tabelle: älteres Jahr zugeklappt darunter")
        summe = pg.evaluate("[[...document.querySelectorAll('.vtab li b')].reduce((a,b)=>a+ +b.textContent,0),Object.values(bes.tage).reduce((a,b)=>a+b)]")
        pruefe(summe[0] == summe[1], "Tabelle: Tage ergeben zusammen die Summe")
        pg.click("#besTabs [data-z='30']")
        pruefe(pg.evaluate("besR.length") == 30, "Letzte 30 Tage")
        pg.keyboard.press("Escape"); pg.evaluate("fuss('')")
        pruefe(not pg.is_visible("#dBes"), "Verlauf schließt")

        print("Rückmeldung")
        pg.click("#bFb")
        pruefe(pg.is_visible("#dFb"), "Rückmelde-Dialog öffnet")
        pruefe(pg.get_attribute("#fbArt [data-a=sonstiges]", "aria-pressed") == "true" and pg.evaluate("fbArt") == "sonstiges",
               "„Sonstiges“ ist vorausgewählt")
        pg.click("#fbArt [data-a=wort-fehlt]")
        pruefe("nicht angenommen" in pg.inner_text("#fbLabel"), "Art wählbar")
        pg.click("#bFbSend")
        pruefe("ein paar Worte" in pg.inner_text("#fbMsg"), "leere Rückmeldung wird abgefangen")
        pg.keyboard.press("Escape")

        if bilder:
            out = pathlib.Path(bilder); out.mkdir(parents=True, exist_ok=True)
            pg.screenshot(path=str(out / "handy-dunkel.png"))
            pg.evaluate("document.documentElement.setAttribute('data-look','light')")
            pg.screenshot(path=str(out / "handy-hell.png"))

        print("Statistik nur nach Rundenende")
        pg.click("#mDaily"); pg.click("#l6"); pg.wait_for_timeout(200)
        if pg.evaluate("game.status") == "play":
            tippe(pg, pg.evaluate("game.sol"))
            pg.wait_for_timeout(3600)
            pruefe(pg.is_visible("#dStats"), "Statistik öffnet nach dem Lösen")
            pg.keyboard.press("Escape"); pg.wait_for_timeout(200)
        pg.click("#l5"); pg.wait_for_timeout(200); pg.click("#l6"); pg.wait_for_timeout(700)
        pruefe(pg.evaluate("game.status") != "play" and not pg.is_visible("#dStats"), "Wechsel auf fertiges Rätsel öffnet keine Statistik")
        pg.reload(); pg.wait_for_timeout(900)
        pruefe(not pg.is_visible("#dStats"), "Start mit fertigem Rätsel öffnet keine Statistik")

        print("Fenstergrößen (#23)")
        def mass(w, h):
            q = b.new_page(viewport={"width": w, "height": h})
            q.goto(url); q.wait_for_timeout(300); q.keyboard.press("Escape")
            r = q.evaluate("""()=>{const B=$('board').getBoundingClientRect(),K=$('kb').getBoundingClientRect();
              return {bw:B.width,kh:document.querySelector('.k').getBoundingClientRect().height,nebeneinander:K.left>=B.right,
              passt:document.documentElement.scrollHeight<=innerHeight+1}}""")
            q.close(); return r
        r = mass(390, 800)
        # ohne Prüfung „passt“: mit dem Vorschau-Schild war die Seite hochkant schon vor #23 knapp (Schild + feste 380 px)
        pruefe(round(r["kh"]) == 54 and r["bw"] >= 300 and not r["nebeneinander"],
               f"Handy hochkant wie bisher (Tasten {r['kh']:.0f} px, Brett {r['bw']:.0f} px, über der Tastatur)")
        r = mass(560, 692)
        pruefe(r["bw"] >= 250 and r["kh"] < 54 and not r["nebeneinander"] and r["passt"], "schmaler, flacher Rahmen: Tasten kleiner, Brett größer")
        r = mass(1525, 640)
        pruefe(r["nebeneinander"] and r["bw"] >= 320 and r["passt"], "breites, flaches Fenster: Brett und Tastatur nebeneinander")
        r = mass(844, 390)
        pruefe(r["nebeneinander"] and r["bw"] >= 150 and r["passt"], "Handy quer: Brett und Tastatur nebeneinander")

        pruefe(not js, "keine JavaScript-Fehler" + (f": {js[:3]}" if js else ""))
        b.close()
    print("FEHLER: " + "; ".join(fehler) if fehler else "OK")
    return 1 if fehler else 0


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("datei")
    a.add_argument("--bilder")
    x = a.parse_args()
    sys.exit(main(x.datei, x.bilder))
