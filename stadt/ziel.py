"""Das gemeinsame Ziel der Stadt.

Ein Gewinnziel pro Monat (Start: 1.000 €). Alle Agenten kennen es und denken mit.
Gezählt wird der echte Gewinn eines Monats nach allen Kosten:
  Flipping  = Verkaufserlös minus Einkaufspreis der verkauften Ware, minus Versand/Gebühren/Material
  Kanal     = Einnahmen aus Reels/Kanälen   (Buchung z. B. "Einnahme TikTok 12,40")
  Ideen     = Einnahmen aus Projekten der Ideenwerkstatt (z. B. "Einnahme Print 30")
  minus die Kosten der Stadt selbst (Claude, Websuchen, Fixkosten).
Ist ein Monat geschafft, gilt ab dem nächsten Monat automatisch ein neues, höheres Ziel.
Kein KI-Aufruf, kostet nichts.
"""
import calendar
import csv
import json
from datetime import date
from pathlib import Path

from .finanzen import _betrag, _passende_karte

QUELLEN = {
    "kanal": ("tiktok", "youtube", "instagram", "insta", "reel", "kanal", "creator", "shorts", "social", "sponsor", "kooperation"),
    "ideen": ("print", "shirt", "trikot", "poster", "druck", "idee", "werkstatt", "pod", "spieler", "verein", "fußball", "fussball", "grafik"),
}
NAMEN = {"flipping": "Flipping", "kanal": "Kanal", "ideen": "Ideen", "sonstiges": "Sonstiges"}


def quelle(text):
    t = (text or "").lower()
    for q, woerter in QUELLEN.items():
        if any(w in t for w in woerter):
            return q
    return "sonstiges"


def monate(data):
    """Gewinn je Monat ('YYYY-MM') und Quelle aus Kassenbuch und Stadtkosten."""
    data = Path(data)
    erg = {}

    def m(datum):
        return erg.setdefault((datum or "")[:7], {"flipping": 0.0, "kanal": 0.0, "ideen": 0.0, "sonstiges": 0.0, "stadtkosten": 0.0, "verkaeufe": 0})

    pfad = data / "kassenbuch.csv"
    if pfad.exists():
        lager = []  # (name, einkaufspreis)
        with pfad.open(encoding="utf-8") as f:
            for z in csv.DictReader(f):
                betrag = _betrag(z.get("betrag_eur"))
                datum = z.get("datum") or ""
                if betrag is None or len(datum) < 7:
                    continue
                typ = (z.get("typ") or "").strip().lower()
                name = (z.get("karte") or "").strip()
                if typ == "kauf":
                    lager.append((name, betrag))
                elif typ == "verkauf":
                    treffer = _passende_karte(name, [n for n, _ in lager])
                    einkauf = 0.0
                    if treffer is not None:
                        i = next(i for i, (n, _) in enumerate(lager) if n == treffer)
                        einkauf = lager.pop(i)[1]
                    m(datum)["flipping"] += betrag - einkauf
                    m(datum)["verkaeufe"] += 1
                elif typ in ("kosten", "gebuehr", "gebühr", "versand"):
                    m(datum)["flipping"] -= betrag
                elif typ == "einnahme":
                    m(datum)[quelle(name + " " + (z.get("notiz") or ""))] += betrag

    pfad = data / "stadtkosten.csv"
    if pfad.exists():
        with pfad.open(encoding="utf-8") as f:
            for z in csv.DictReader(f):
                if len(z.get("datum") or "") >= 7:
                    m(z["datum"])["stadtkosten"] += _betrag(z.get("betrag_eur")) or 0.0

    for werte in erg.values():
        werte["gesamt"] = round(sum(werte[q] for q in NAMEN) - werte["stadtkosten"], 2)
        for k in list(werte):
            if isinstance(werte[k], float):
                werte[k] = round(werte[k], 2)
    return erg


def naechstes(cfg_ziel, aktuell):
    """Nächstes Ziel: aus der Liste in config.yaml, sonst +50 % (auf 250 € gerundet)."""
    for s in cfg_ziel.get("stufen") or []:
        if float(s) > aktuell:
            return float(s)
    faktor = float(cfg_ziel.get("steigerung", 1.5))
    return float(max(aktuell + 250, round(aktuell * faktor / 250) * 250))


def _vormonat(monat):
    j, mo = int(monat[:4]), int(monat[5:7])
    return f"{j - 1}-12" if mo == 1 else f"{j}-{mo - 1:02d}"


def stand(cfg, data, heute: date, prognose=None, speichern=True):
    """Fortschritt zum Ziel. Prüft beim Monatswechsel, ob der Vormonat das Ziel geschafft hat."""
    zcfg = cfg.get("ziel") or {}
    pfad = Path(data) / "ziel.json"
    try:
        z = json.loads(pfad.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        z = {}
    monat = heute.strftime("%Y-%m")
    z.setdefault("aktuell", float(zcfg.get("monatsgewinn_eur", 1000)))
    z.setdefault("stufe", 1)
    z.setdefault("seit", monat)
    z.setdefault("geschafft", [])
    z.setdefault("geprueft", _vormonat(monat))  # beim ersten Lauf: alte Monate nicht nachträglich werten

    werte = monate(data)
    # Jeden abgeschlossenen Monat genau einmal prüfen
    while z["geprueft"] < _vormonat(monat):
        pruef = _naechster(z["geprueft"])
        ergebnis = werte.get(pruef, {}).get("gesamt", 0.0)
        if ergebnis >= z["aktuell"]:
            alt = z["aktuell"]
            z["geschafft"].append({"monat": pruef, "ziel": alt, "ergebnis": ergebnis, "stufe": z["stufe"]})
            z["aktuell"] = naechstes(zcfg, alt)
            z["stufe"] += 1
            z["seit"] = monat
            z["feier_offen"] = {"monat": pruef, "ziel": alt, "ergebnis": ergebnis, "neues_ziel": z["aktuell"], "stufe": z["stufe"] - 1}
        z["geprueft"] = pruef
    neu_erreicht = z.get("feier_offen")  # bleibt stehen, bis Briefing und Reel des Tageslaufs gefeiert haben
    if speichern:
        pfad.write_text(json.dumps(z, ensure_ascii=False, indent=1), encoding="utf-8")

    jetzt = werte.get(monat, {"flipping": 0, "kanal": 0, "ideen": 0, "sonstiges": 0, "stadtkosten": 0, "gesamt": 0, "verkaeufe": 0})
    tage_monat = calendar.monthrange(heute.year, heute.month)[1]
    rest_tage = tage_monat - heute.day + 1
    fehlt = max(0.0, z["aktuell"] - jetzt["gesamt"])
    vergangen = sorted((k, v["gesamt"]) for k, v in werte.items() if k < monat)
    bester = max(vergangen, key=lambda x: x[1]) if vergangen else None
    prog = None
    if prognose:
        p = prognose["szenarien"]["wie bisher"]["ergebnis"]
        # Einnahmen aus Kanal/Ideen der letzten 3 Monate im Schnitt dazurechnen
        letzte = [werte[k] for k, _ in vergangen[-3:]]
        extra = sum(v["kanal"] + v["ideen"] + v["sonstiges"] for v in letzte) / len(letzte) if letzte else 0.0
        prog = {"monat": prognose["monat"], "ergebnis": round(p + extra, 2),
                "prozent": round(max(0.0, p + extra) / z["aktuell"] * 100)}
    return {
        "ziel": z["aktuell"],
        "stufe": z["stufe"],
        "monat": monat,
        "stand": jetzt,
        "prozent": max(0, min(100, round(jetzt["gesamt"] / z["aktuell"] * 100))),
        "fehlt": round(fehlt, 2),
        "rest_tage": rest_tage,
        "pro_tag_noetig": round(fehlt / rest_tage, 2) if rest_tage else fehlt,
        "erreicht_diesen_monat": jetzt["gesamt"] >= z["aktuell"],
        "neu_erreicht": neu_erreicht,
        "geschafft": z["geschafft"][-10:],
        "bester_monat": {"monat": bester[0], "ergebnis": bester[1]} if bester else None,
        "verlauf": [{"monat": k, "ergebnis": v} for k, v in vergangen[-12:]] + [{"monat": monat, "ergebnis": jetzt["gesamt"]}],
        "prognose": prog,
    }


def feier_erledigt(data):
    """Nach dem Tageslauf: Meilenstein ist gefeiert (Briefing + Reel), nicht nochmal melden."""
    pfad = Path(data) / "ziel.json"
    try:
        z = json.loads(pfad.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return
    if z.pop("feier_offen", None):
        pfad.write_text(json.dumps(z, ensure_ascii=False, indent=1), encoding="utf-8")


def _naechster(monat):
    j, mo = int(monat[:4]), int(monat[5:7])
    return f"{j + 1}-01" if mo == 12 else f"{j}-{mo + 1:02d}"


def kontext(info, mit_zahlen=True):
    """Text, den jeder Agent zusätzlich zu seiner Aufgabe bekommt."""
    if mit_zahlen:
        s = info["stand"]
        lage = (f"Ziel (Stufe {info['stufe']}): {info['ziel']:.0f} € Gewinn pro Monat nach allen Kosten. "
                f"Stand {info['monat']}: {s['gesamt']:.2f} € ({info['prozent']} %) – Flipping {s['flipping']:.2f} €, "
                f"Kanal {s['kanal']:.2f} €, Ideen {s['ideen']:.2f} €, Stadtkosten −{s['stadtkosten']:.2f} €. "
                f"Noch {info['rest_tage']} Tage im Monat.")
    else:
        lage = (f"Ziel (Stufe {info['stufe']}): ein festes Gewinnziel pro Monat. Der Betrag und alle Geldzahlen dazu sind GEHEIM "
                f"und werden nie genannt. Fortschritt diesen Monat: {info['prozent']} %.")
    return ("GEMEINSAMES ZIEL DER STADT: Alle Agenten arbeiten zusammen darauf hin, dass die Stadt dauerhaft ein festes "
            "Monatsziel an Gewinn erreicht – und dass der Besitzer dabei lernt. " + lage + "\n"
            "Denk bei deiner Aufgabe mit, was die Stadt diesem Ziel näher bringt: wiederholbare, sichere Gewinne statt Glückstreffer, "
            "Zeit des Besitzers sparen, und erkläre kurz das Warum, damit er etwas lernt.\n"
            "WICHTIG: Das Ziel ist NIE ein Grund, Risiken einzugehen, Sicherheitsregeln zu lockern, Deals schönzurechnen oder "
            "Zahlen zu erfinden. Ein vermiedener Verlust bringt die Stadt dem Ziel näher als ein riskanter Deal.")


def kurzzeile(info):
    s = info["stand"]
    balken = "█" * (info["prozent"] // 10) + "░" * (10 - info["prozent"] // 10)
    z = (f"🎯 Ziel {info['ziel']:.0f} €/Monat: {balken} {info['prozent']} % · {s['gesamt']:.2f} € "
         f"(Flipping {s['flipping']:.2f} · Kanal {s['kanal']:.2f} · Ideen {s['ideen']:.2f} · Kosten −{s['stadtkosten']:.2f})")
    if info["erreicht_diesen_monat"]:
        z += " ✅ diesen Monat geschafft!"
    elif info["fehlt"]:
        z += f" · fehlen {info['fehlt']:.2f} € in {info['rest_tage']} Tagen"
    if info.get("prognose"):
        z += f" · Prognose {info['prognose']['monat']}: {info['prognose']['prozent']} %"
    return z


def monat_name(monat):
    from .prognose import MONATE
    return f"{MONATE[int(monat[5:7]) - 1]} {monat[:4]}"


def feier_text(info, stadt):
    n = info.get("neu_erreicht")
    if not n:
        return ""
    return (f"🏆 **ZIEL ERREICHT!** {stadt} hat im {monat_name(n['monat'])} **{n['ergebnis']:.2f} €** Gewinn gemacht – "
            f"das Ziel von {n['ziel']:.0f} € ist geschafft (Stufe {n['stufe']}). "
            f"🎯 **Neues Ziel ab jetzt: {n['neues_ziel']:.0f} € pro Monat.**")
