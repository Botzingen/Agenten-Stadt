"""Finanz-Agent: rechnet den Stand der Stadt aus Kassenbuch und Stadtkosten aus."""
import csv
import re
from datetime import date
from pathlib import Path


def _betrag(wert):
    try:
        return float(str(wert or "0").replace(",", "."))
    except ValueError:
        return None


def _passende_karte(karte, lager):
    """Findet die verkaufte Karte im Lager – auch wenn sie etwas anders geschrieben ist."""
    k = karte.lower()
    nummer = re.search(r"\d+/\d+", k)
    for name in lager:
        n = name.lower()
        if n == k or (nummer and nummer.group() in n) or (k and (k in n or n in k)):
            return name
    return None


def stand(data, startkapital, heute: date):
    data = Path(data)
    einkauf = verkauf = kosten = einnahmen = 0.0
    offen, buchungen, sealed = [], [], []
    pfad = data / "kassenbuch.csv"
    if pfad.exists():
        with pfad.open(encoding="utf-8") as f:
            for zeile in csv.DictReader(f):
                betrag = _betrag(zeile.get("betrag_eur"))
                if betrag is None:
                    continue
                typ = (zeile.get("typ") or "").strip().lower()
                karte = (zeile.get("karte") or "").strip()
                buchungen.append({**zeile, "betrag_eur": betrag})
                if typ == "kauf":
                    einkauf += betrag
                    if "sealed" in (zeile.get("notiz") or "").lower():
                        sealed.append({"produkt": karte, "preis": betrag, "datum": zeile.get("datum")})
                    else:
                        offen.append({"karte": karte, "preis": round(betrag, 2), "datum": zeile.get("datum", "")})
                elif typ == "verkauf":
                    verkauf += betrag
                    treffer = _passende_karte(karte, [x["karte"] for x in offen])
                    if treffer is not None:
                        offen.remove(next(x for x in offen if x["karte"] == treffer))
                    else:
                        s_treffer = _passende_karte(karte, [x["produkt"] for x in sealed])
                        if s_treffer is not None:
                            sealed.remove(next(x for x in sealed if x["produkt"] == s_treffer))
                elif typ in ("kosten", "gebuehr", "gebühr", "versand"):
                    kosten += betrag
                elif typ == "einnahme":
                    einnahmen += betrag

    stadt_gesamt = stadt_monat = 0.0
    stadt_posten = {}
    pfad = data / "stadtkosten.csv"
    if pfad.exists():
        with pfad.open(encoding="utf-8") as f:
            for zeile in csv.DictReader(f):
                betrag = _betrag(zeile.get("betrag_eur")) or 0.0
                stadt_gesamt += betrag
                if (zeile.get("datum") or "").startswith(heute.strftime("%Y-%m")):
                    stadt_monat += betrag
                    stadt_posten[zeile.get("posten", "?")] = stadt_posten.get(zeile.get("posten", "?"), 0) + betrag

    handel = verkauf - einkauf - kosten
    return {
        "startbudget": round(startkapital, 2),
        "eingekauft": round(einkauf, 2),
        "verkauft": round(verkauf, 2),
        "kosten": round(kosten, 2),
        "gewinn": round(handel, 2),
        "einnahmen": round(einnahmen, 2),  # Kanal, Ideen-Projekte usw.  # Handelssaldo, Lagerwert nicht eingerechnet
        "stadtkosten_gesamt": round(stadt_gesamt, 2),
        "stadtkosten_monat": round(stadt_monat, 2),
        "stadtkosten_posten": {k: round(v, 2) for k, v in stadt_posten.items()},
        "kasse": round(startkapital + handel + einnahmen - stadt_gesamt, 2),
        "karten_im_lager": len(offen),
        "lager": offen[-60:],                                            # [{karte, preis, datum}] – noch nicht verkauft
        "lagerwert": round(sum(x["preis"] for x in offen), 2),           # gebundenes Kapital in Karten (Einkaufspreis)
        "letzte_buchungen": buchungen[-10:],
        "sealed_bestand": sealed[-30:],
        "sealed_einkauf": round(sum(x["preis"] for x in sealed), 2),
    }
