"""Finanzchef-Prognose: Wie könnte der kommende Monat aussehen, wenn wir so weitermachen?

Reine Rechnung aus den eigenen Daten (kein KI-Aufruf, kostet nichts).
Wo noch zu wenig Daten da sind, rechnet er mit vorsichtigen Annahmen und sagt das dazu.
"""
import calendar
import csv
import json
import statistics
from datetime import date
from pathlib import Path

MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
          "August", "September", "Oktober", "November", "Dezember"]


def _naechster_monat(heute):
    j, m = (heute.year + 1, 1) if heute.month == 12 else (heute.year, heute.month + 1)
    return j, m, calendar.monthrange(j, m)[1]


def erstellen(cfg, data, logbuch, fin, heute: date):
    data = Path(data)
    j, m, tage_monat = _naechster_monat(heute)
    letzte = logbuch[-30:]
    annahmen, warnungen = [], []

    # Deal-Fluss: wie viele gute Deals pro Tag (Karten + Sealed zum Flippen)
    gute = [d for t in letzte for d in t.get("deals", []) if d.get("urteil") in ("GO", "PRÜFEN")]
    gute += [s for t in letzte for s in t.get("sealed", []) if s.get("urteil") in ("GO", "PRÜFEN") and s.get("strategie") == "flippen" and s.get("bekannter_haendler")]
    pro_tag = len(gute) / max(len(letzte), 1)
    gewinn_schnitt = statistics.mean([d.get("gewinn_erwartet", 0) for d in gute]) if gute else 0
    preis_schnitt = statistics.mean([d.get("gesamt", 0) for d in gute]) if gute else 0

    # Kaufquote: wie oft du bei Rückfragen "ja" gesagt hast
    try:
        fragen = json.loads((data / "finanz.json").read_text(encoding="utf-8")).get("fragen", {}).values()
    except (FileNotFoundError, json.JSONDecodeError):
        fragen = []
    ja = sum(1 for f in fragen if f.get("status") == "gekauft")
    nein = sum(1 for f in fragen if f.get("status") == "nicht gekauft")
    if ja + nein >= 5:
        kaufquote = ja / (ja + nein)
    else:
        kaufquote = 0.25
        annahmen.append("Kaufquote 25 % angenommen (noch zu wenige Antworten auf Rückfragen)")

    # Wie viel vom erwarteten Gewinn wirklich ankommt
    realisierung = float(cfg.get("prognose", {}).get("realisierung", 0.7))
    annahmen.append(f"Von jedem erwarteten Gewinn kommen {round(realisierung * 100)} % wirklich an (Preise schwanken, nicht alles verkauft sich sofort)")

    # Stadtkosten pro Tag (ohne Fixkosten) aus den letzten 30 Tagen
    tageskosten, fix = {}, sum(float(f.get("betrag_eur", 0)) for f in cfg.get("kosten", {}).get("fixkosten_monat", []) or [])
    pfad = data / "stadtkosten.csv"
    if pfad.exists():
        with pfad.open(encoding="utf-8") as f:
            for z in csv.DictReader(f):
                if z.get("details") != "monatlich":
                    tageskosten[z["datum"]] = tageskosten.get(z["datum"], 0) + float(z.get("betrag_eur") or 0)
    werte = sorted(tageskosten.items())[-30:]
    kosten_tag = statistics.mean([v for _, v in werte]) if werte else 0.12
    if not werte:
        annahmen.append("Stadtkosten mit 0,12 € pro Tag geschätzt (noch keine Messwerte)")
    stadtkosten = kosten_tag * tage_monat + fix

    kaeufe = pro_tag * tage_monat * kaufquote
    gewinn = kaeufe * gewinn_schnitt * realisierung
    kapital = kaeufe * preis_schnitt

    szenarien = {
        "vorsichtig": {"faktor": 0.5, "kosten": 1.2},
        "wie bisher": {"faktor": 1.0, "kosten": 1.0},
        "gut": {"faktor": 1.4, "kosten": 1.0},
    }
    ergebnis = {}
    for name, s in szenarien.items():
        g = gewinn * s["faktor"]
        k = stadtkosten * s["kosten"]
        ergebnis[name] = {
            "gewinn_handel": round(g, 2),
            "stadtkosten": round(k, 2),
            "ergebnis": round(g - k, 2),
            "kasse_ende": round(fin["kasse"] + g - k, 2),
        }

    if len(letzte) < 14:
        warnungen.append(f"Erst {len(letzte)} Tage Daten – die Prognose ist noch sehr unsicher.")
    if kapital > fin["kasse"]:
        warnungen.append(f"Für alle erwarteten Käufe bräuchtest du ca. {kapital:.0f} €, in der Kasse sind {fin['kasse']:.0f} €.")
    if ergebnis["wie bisher"]["ergebnis"] < 0:
        warnungen.append("Im normalen Fall kostet die Stadt mehr, als sie einbringt.")

    return {
        "monat": f"{MONATE[m - 1]} {j}",
        "tage_daten": len(letzte),
        "gute_deals_pro_tag": round(pro_tag, 2),
        "erwartete_kaeufe": round(kaeufe, 1),
        "gewinn_pro_deal": round(gewinn_schnitt, 2),
        "kapitalbedarf": round(kapital, 2),
        "kaufquote": round(kaufquote, 2),
        "szenarien": ergebnis,
        "annahmen": annahmen,
        "warnungen": warnungen,
    }


def kurzzeile(p):
    w = p["szenarien"]["wie bisher"]
    return (f"🔮 Prognose {p['monat']}: Ergebnis ca. {w['ergebnis']:+.2f} € "
            f"(Spanne {p['szenarien']['vorsichtig']['ergebnis']:+.2f} bis {p['szenarien']['gut']['ergebnis']:+.2f} €), "
            f"Stadtkosten ca. {w['stadtkosten']:.2f} €" + (" ⚠️" if p["warnungen"] else ""))
