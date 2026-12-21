"""Verkäufer: bereitet nach jedem Kauf das Verkaufsangebot vor.

Für jede gekaufte Karte / jedes Sealed-Produkt:
  - Wo verkaufen? Vergleich eBay, Cardmarket, Kleinanzeigen – was bleibt nach Gebühren und Versand übrig?
  - Für wie viel? Empfohlener Preis und Untergrenze ("nicht unter"), damit der Gewinn sicher bleibt.
  - Fertige Texte: eBay-Titel (max. 80 Zeichen), Beschreibung, Cardmarket-Kommentar, Kleinanzeigen-Text.
  - Sealed mit Strategie "halten": kein Angebot, sondern Platz im Portfolio.
  - Nicht verkauft nach X Tagen: Vorschlag für einen neuen Preis (nie unter der Untergrenze).
Er stellt NICHTS selbst ein. Du kopierst die Texte und stellst das Angebot selbst online.
"""
import csv
import json
import math
import re
from datetime import date
from pathlib import Path

from . import claude, versand
from .finanzen import _passende_karte

TEXTER = """Du bist der Verkäufer einer kleinen KI-Agenten-Stadt und schreibst Verkaufstexte für Pokémon-Karten und
Sealed-Produkte auf Deutsch. Ehrlich, sachlich, ohne Übertreibung, ohne Emojis, ohne erfundene Details.
Zustand nie selbst behaupten: schreibe "[Zustand prüfen und eintragen]", wo der Besitzer ihn ergänzen muss.
Keine geschützten Logos oder Versprechen wie "garantiert echt", sondern "Original, siehe Bilder".
{status}
Antworte NUR mit JSON:
{"ebay_titel":"max. 80 Zeichen, mit Name, Nummer, Set, Sprache, ggf. Rarität",
 "ebay_beschreibung":"5-10 Zeilen: was genau, Sprache, Zustand-Platzhalter, Versandart",
 "cardmarket_kommentar":"max. 60 Zeichen",
 "kleinanzeigen_text":"3-5 Zeilen",
 "versand":"empfohlene Versandart in einem Satz"}"""


STATUS_REGEL = {
    "gewerblich": ("Der Besitzer verkauft GEWERBLICH (Kleingewerbe, eBay-Konto mit Rechtstexten). Schreibe NIEMALS "
                   "\"Privatverkauf\", \"keine Rücknahme\", \"keine Garantie\" oder \"keine Gewährleistung\" – das ist für "
                   "Gewerbliche unzulässig. Keine eigenen Rechtsbelehrungen; Widerruf und Impressum stehen im eBay-Konto."),
    "privat": "Der Besitzer verkauft privat. Ein kurzer Hinweis \"Privatverkauf\" ist erlaubt.",
}
SCHLUSS = {"gewerblich": "", "privat": "\nPrivatverkauf, keine Rücknahme."}


def _auf_99(v):
    return math.floor(v) + 0.99


def _plattformen(art, einkauf, preise, vcfg, cfg):
    """Rechnet für jede Plattform Preis und Netto-Ertrag aus."""
    p = vcfg.get("plattformen", {})
    ergebnis = []
    basis = preise.get("einstellen_fuer") or 0
    cm = preise.get("cardmarket") or {}
    vorschlaege = {
        "eBay": basis,
        "Cardmarket": round((cm.get("trend") or cm.get("avg7") or basis) * 0.98, 2) if (cm or basis) else 0,
        "Kleinanzeigen": round(basis * 0.95, 2) if art == "sealed" else 0,
    }
    for name, preis in vorschlaege.items():
        if not preis:
            continue
        r = versand.verkauf(cfg, preis, "sealed" if art == "sealed" else "karte", name.lower())
        netto = r["netto"]
        untergrenze = versand.untergrenze(cfg, einkauf, cfg["min_gewinn_eur"], "sealed" if art == "sealed" else "karte", name.lower())
        ergebnis.append({
            "plattform": name,
            "preis": round(_auf_99(preis) if name != "Cardmarket" else preis, 2),
            "nicht_unter": untergrenze,
            "netto": round(netto, 2),
            "rechnung": versand.zeile_vk(r),
            "gewinn": round(netto - einkauf, 2),
            "hinweis": {"eBay": "Sofort-Kaufen, Preisvorschläge erlauben (Untergrenze als automatische Ablehnung)",
                        "Cardmarket": "knapp unter Trend – verkauft sich dort meist schneller",
                        "Kleinanzeigen": "nur Abholung oder PayPal Waren&Dienstleistung – Betrugsgefahr beachten"}[name],
        })
    ergebnis.sort(key=lambda x: -x["gewinn"])
    return ergebnis


def _texte(cfg, artikel):
    vcfg = cfg.get("verkauf", {})
    if claude.verfuegbar():
        try:
            a, _ = claude.frage(vcfg.get("modell", cfg["kritiker_modell"]), TEXTER.replace("{status}", STATUS_REGEL.get(cfg.get("verkaeufer_status", "gewerblich"), "")),
                                json.dumps({k: artikel.get(k) for k in ("karte", "art", "sprache", "set", "titel_einkauf")}, ensure_ascii=False),
                                max_tokens=1200)
            t = claude.json_aus(a)
            t["ebay_titel"] = str(t.get("ebay_titel", ""))[:80]
            if cfg.get("verkaeufer_status", "gewerblich") == "gewerblich":
                # Sicherheitsnetz: unzulässige Ausschlüsse für Gewerbliche entfernen
                verboten = re.compile(r"privatverkauf|keine\s+(rücknahme|garantie|gewährleistung|gewaehrleistung)", re.I)
                for k in ("ebay_beschreibung", "kleinanzeigen_text", "cardmarket_kommentar"):
                    t[k] = "\n".join(z for z in str(t.get(k, "")).splitlines() if not verboten.search(z))
            return t
        except Exception:
            pass
    schluss = SCHLUSS.get(cfg.get("verkaeufer_status", "gewerblich"), "")
    name = artikel["karte"]
    sprache = {"de": "Deutsch", "en": "Englisch", "jp": "Japanisch"}.get(artikel.get("sprache") or "", "")
    if artikel["art"] == "sealed":
        titel = f"Pokémon {name} {sprache} OVP versiegelt".strip()
        beschr = (f"Pokémon Sammelkartenspiel: {name}\nSprache: {sprache or '[Sprache eintragen]'}\n"
                  "Originalverpackt und versiegelt.\nZustand der Verpackung: [Zustand prüfen und eintragen]\n"
                  "Versand gut gepolstert im Karton mit Sendungsverfolgung." + schluss)
        vtext = "Paket mit Sendungsverfolgung, gut gepolstert"
    else:
        titel = f"Pokemon {name} {sprache} Karte".strip()
        beschr = (f"Pokémon Karte: {name}\nSprache: {sprache or '[Sprache eintragen]'}\n"
                  "Zustand: [Zustand prüfen und eintragen] – siehe Bilder.\n"
                  "Versand in Hülle + Toploader im gepolsterten Umschlag." + schluss)
        vtext = "Brief mit Hülle und Toploader; ab ca. 25 € mit Sendungsverfolgung"
    return {"ebay_titel": titel[:80], "ebay_beschreibung": beschr, "cardmarket_kommentar": "Siehe Zustand, sicher verpackt",
            "kleinanzeigen_text": beschr, "versand": vtext}


def ausfuehren(cfg, basis, heute: date, preise=None):
    basis = Path(basis)
    data = basis / "data"
    vcfg = cfg.get("verkauf", {})
    zustand_pfad = data / "verkauf.json"
    try:
        z = json.loads(zustand_pfad.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        z = {}
    z.setdefault("artikel", {})
    try:
        fragen = json.loads((data / "finanz.json").read_text(encoding="utf-8")).get("fragen", {})
    except (FileNotFoundError, json.JSONDecodeError):
        fragen = {}
    info = {"neu": [], "erinnerungen": [], "verkauft": [], "offen": 0, "halten": 0}

    # 1) Käufe und Verkäufe aus dem Kassenbuch
    zeilen = []
    pfad = data / "kassenbuch.csv"
    if pfad.exists():
        with pfad.open(encoding="utf-8") as f:
            zeilen = list(csv.DictReader(f))
    for i, zl in enumerate(zeilen):
        typ = (zl.get("typ") or "").lower()
        if typ == "kauf":
            aid = f"A{i + 1}"
            if aid in z["artikel"]:
                continue
            notiz = zl.get("notiz") or ""
            k = re.search(r"\bK\d+\b", notiz)
            frage = fragen.get(k.group()) if k else None
            deal = (frage or {}).get("deal", {})
            try:
                einkauf = float(str(zl.get("betrag_eur")).replace(",", "."))
            except ValueError:
                continue
            z["artikel"][aid] = {
                "karte": zl.get("karte") or "?", "einkauf": einkauf, "kaufdatum": zl.get("datum"),
                "art": "sealed" if "sealed" in notiz.lower() else "karte", "deal": deal,
                "sprache": deal.get("sprache_erkannt") or deal.get("sprache"), "set": deal.get("set"),
                "titel_einkauf": deal.get("titel"), "status": "neu",
            }
        elif typ == "verkauf" and i not in z.setdefault("verkauf_zeilen", []):
            z["verkauf_zeilen"].append(i)
            offen = {aid: a for aid, a in z["artikel"].items() if a["status"] in ("neu", "vorbereitet", "halten")}
            treffer = _passende_karte(zl.get("karte") or "", [a["karte"] for a in offen.values()])
            if treffer:
                aid = next(aid for aid, a in offen.items() if a["karte"] == treffer)
                z["artikel"][aid].update(status="verkauft", verkauft_fuer=zl.get("betrag_eur"), verkauft_am=zl.get("datum"))
                info["verkauft"].append(z["artikel"][aid]["karte"])

    # 2) Neue Artikel vorbereiten
    for aid, a in z["artikel"].items():
        if a["status"] != "neu":
            continue
        d = a["deal"]
        preis_daten = {"einstellen_fuer": d.get("einstellen_fuer"), "cardmarket": d.get("cardmarket")}
        if a["art"] == "sealed":
            preis_daten["einstellen_fuer"] = d.get("marktpreis") or round(a["einkauf"] * 1.25, 2)
            if d.get("strategie") == "halten":
                a.update(status="halten", vorbereitet_am=heute.isoformat())
                info["neu"].append({"id": aid, **a})
                continue
        elif not preis_daten["einstellen_fuer"] and preise:
            karte = preise.karte_aus_titel(a["karte"])
            cm = preise.cardmarket(karte["id"]) if karte else None
            werte = [v for v in (cm or {}).values() if isinstance(v, (int, float)) and v]
            if werte:
                preis_daten["cardmarket"] = cm
                preis_daten["einstellen_fuer"] = _auf_99(sorted(werte)[len(werte) // 2])
        if not preis_daten["einstellen_fuer"]:
            preis_daten["einstellen_fuer"] = _auf_99(a["einkauf"] * 1.3)
            a["preis_hinweis"] = "Keine Marktdaten gefunden – Preis grob geschätzt, bitte auf Cardmarket/eBay (verkauft) prüfen."
        a["plattformen"] = _plattformen(a["art"], a["einkauf"], preis_daten, vcfg, cfg)
        # Kleinanzeigen nur empfehlen, wenn du das willst (Betrugsgefahr) – als Option steht es trotzdem da
        kandidaten = [p for p in a["plattformen"] if p["plattform"] != "Kleinanzeigen" or vcfg.get("kleinanzeigen_empfehlen", False)]
        a["empfehlung"] = (kandidaten or a["plattformen"] or [None])[0]
        a["texte"] = _texte(cfg, a)
        a["links"] = d.get("links", {})
        a.update(status="vorbereitet", vorbereitet_am=heute.isoformat())
        _datei(basis, aid, a)
        info["neu"].append({"id": aid, **a})

    # 3) Erinnerung: lange nicht verkauft -> neuer Preis (nie unter der Untergrenze)
    tage = int(vcfg.get("preis_senken_nach_tagen", 14))
    for aid, a in z["artikel"].items():
        if a["status"] != "vorbereitet" or not a.get("empfehlung"):
            continue
        seit = date.fromisoformat(a.get("erinnert_am") or a["vorbereitet_am"])
        if (heute - seit).days >= tage:
            e = a["empfehlung"]
            neu = max(e["nicht_unter"], round(e["preis"] * 0.93, 2))
            if neu < e["preis"]:
                info["erinnerungen"].append({"id": aid, "karte": a["karte"], "plattform": e["plattform"],
                                             "alt": e["preis"], "neu": neu, "nicht_unter": e["nicht_unter"]})
                e["preis"] = neu
            a["erinnert_am"] = heute.isoformat()

    info["offen"] = sum(1 for a in z["artikel"].values() if a["status"] == "vorbereitet")
    info["halten"] = sum(1 for a in z["artikel"].values() if a["status"] == "halten")
    info["artikel"] = [{"id": k, **v} for k, v in z["artikel"].items() if v["status"] in ("vorbereitet", "halten")][-30:]
    zustand_pfad.write_text(json.dumps(z, ensure_ascii=False, indent=1), encoding="utf-8")
    return info


def _datei(basis, aid, a):
    """Legt das Angebot als Datei zum Kopieren ab: angebote/A3_glurak-ex.md"""
    ordner = basis / "angebote"
    ordner.mkdir(exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", a["karte"].lower()).strip("-")[:40]
    t, e = a["texte"], a["empfehlung"] or {}
    zeilen = [f"# Verkaufsangebot {aid}: {a['karte']}", "",
              f"Gekauft am {a['kaufdatum']} für {a['einkauf']:.2f} €", "",
              f"## Empfehlung: {e.get('plattform', '?')} für {e.get('preis', 0):.2f} € (nicht unter {e.get('nicht_unter', 0):.2f} €)",
              f"Gewinn nach Gebühren und Versand: ca. {e.get('gewinn', 0):.2f} €", "",
              "| Plattform | Preis | nicht unter | Gewinn | Hinweis |", "|---|---|---|---|---|"]
    zeilen += [f"| {p['plattform']} | {p['preis']:.2f} € | {p['nicht_unter']:.2f} € | {p['gewinn']:.2f} € | {p['hinweis']} |" for p in a["plattformen"]]
    if a.get("preis_hinweis"):
        zeilen += ["", f"⚠️ {a['preis_hinweis']}"]
    zeilen += ["", "## eBay-Titel", t.get("ebay_titel", ""), "", "## Beschreibung", t.get("ebay_beschreibung", ""), "",
               "## Cardmarket-Kommentar", t.get("cardmarket_kommentar", ""), "", "## Kleinanzeigen", t.get("kleinanzeigen_text", ""), "",
               "## Versand", t.get("versand", ""), "",
               "Verkauft? Dem Finanzchef schreiben, z. B. „verkauft " + a["karte"] + " für 42 €“."]
    (ordner / f"{aid}_{slug}.md").write_text("\n".join(zeilen) + "\n", encoding="utf-8")
