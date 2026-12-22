"""Finanzchef: führt die Kasse der Stadt.

- Bucht automatisch, was die Stadt selbst kostet (Claude-Aufrufe, Websuchen, feste Monatskosten).
- Fragt nach, ob du gemeldete Deals gekauft hast, und versteht freie Antworten wie
  "K2 ja", "K3 nein", "verkauft Glurak 199 für 42 €", "Versand 1,80", "Startkapital 600".
- Antworten: auf GitHub als Kommentar im Issue "Kasse: Rückfragen", auf dem PC in data/kasse_antwort.md.
"""
import csv
import json
import re
from datetime import date
from pathlib import Path

from . import claude, github_issues

LABEL = "kasse"
TYPEN = ("kauf", "verkauf", "kosten", "einnahme")
ANTWORT_VORLAGE = """<!--
Antworten an den Finanzchef (wenn die Stadt auf deinem PC läuft). Schreib UNTER diese Box, z. B.:
  K2 ja            -> gekauft zum gemeldeten Preis
  K3 ja 17,50      -> gekauft, aber zu diesem Preis
  K4 nein          -> nicht gekauft
  verkauft Glurak ex 199/165 für 42 €
  Versand 1,80 für Glurak
  Einnahme TikTok 12,40
  Einnahme Print Trikotbild 30
  Startkapital 600
Speichern genügt. Beim nächsten Lauf wird eingetragen und diese Datei geleert.
-->
"""

PARSER = """Du bist der Finanzchef einer kleinen KI-Agenten-Stadt (Pokémon-Karten-Flipping auf eBay).
Der Besitzer schreibt dir in Alltagssprache, was er gekauft, verkauft oder ausgegeben hat,
oder beantwortet deine Rückfragen (K1, K2, ...). Wandle seine Nachricht in Buchungen um.
Regeln:
- typ ist "kauf", "verkauf", "kosten" (Versand, Gebühren, Material usw.) oder "einnahme"
  (Geld, das nicht aus Karten/Sealed kommt: Auszahlungen von TikTok/YouTube/Instagram, Verkäufe aus Ideen-Projekten
  wie Print-on-Demand, Sponsoring). Bei "einnahme" steht in "karte" die Quelle, z. B. "TikTok" oder "Print Trikotbild".
- Bei "K<n> ja" ohne Preis: Kauf zum gemeldeten Preis der Rückfrage. Mit Preis: dieser Preis.
- "K<n> nein" oder "nicht gekauft": keine Buchung, aber die Rückfrage gilt als erledigt.
- Beträge immer positiv in Euro als Zahl. Erfinde keine Beträge: ohne Betrag -> in "unklar" nennen.
- Nennt er ein neues Startkapital, setze "startkapital".
Antworte NUR mit JSON:
{"buchungen":[{"typ":"kauf","karte":"...","betrag_eur":12.5,"notiz":"...","frage":"K2"}],
 "erledigt":["K2","K4"], "startkapital": null, "unklar": ""}"""


# ---------------------------------------------------------------- Stadtkosten
def kosten_buchen(cfg, data, heute: date):
    """Schreibt die heutigen Kosten der Stadt in data/stadtkosten.csv. Gibt den Betrag zurück."""
    kcfg = cfg.get("kosten", {})
    preise = kcfg.get("modelle", {})
    kurs = float(kcfg.get("usd_in_eur", 0.92))
    zeilen = []

    usd, tin, tout, suchen = 0.0, 0, 0, 0
    for v in claude.VERBRAUCH:
        p = preise.get(v["modell"], {"input": 3.0, "output": 15.0})  # unbekanntes Modell: vorsichtig hoch schätzen
        usd += v["input"] / 1e6 * p["input"] + v["output"] / 1e6 * p["output"]
        usd += v["websuchen"] * float(kcfg.get("websuche_usd", 0.01))
        tin += v["input"]; tout += v["output"]; suchen += v["websuchen"]
    if claude.VERBRAUCH:
        zeilen.append((heute.isoformat(), "Claude API", round(usd * kurs, 4),
                       f"{len(claude.VERBRAUCH)} Aufrufe, {tin} Input-/{tout} Output-Tokens, {suchen} Websuchen"))

    zustand = _zustand(data)
    monat = heute.strftime("%Y-%m")
    if zustand.get("fixkosten_gebucht") != monat:
        for f in kcfg.get("fixkosten_monat", []) or []:
            zeilen.append((heute.isoformat(), f.get("posten", "Fixkosten"), float(f.get("betrag_eur", 0)), "monatlich"))
        zustand["fixkosten_gebucht"] = monat
        _zustand_speichern(data, zustand)

    pfad = Path(data) / "stadtkosten.csv"
    neu = not pfad.exists()
    with pfad.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if neu:
            w.writerow(["datum", "posten", "betrag_eur", "details"])
        w.writerows(zeilen)
    claude.VERBRAUCH.clear()
    return round(sum(z[2] for z in zeilen), 4)


# ---------------------------------------------------------------- Rückfragen
def rueckfragen(cfg, basis, heute: date, neue_deals):
    data = Path(basis) / "data"
    z = _zustand(data)
    z.setdefault("fragen", {})
    z.setdefault("naechste_nr", 1)
    info = {"eingetragen": [], "unklar": [], "offen": [], "link": "", "fehler": ""}

    # 1) neue Rückfragen zu guten Deals
    bekannt = {f["deal_id"] for f in z["fragen"].values()}
    karten = [d for d in neue_deals if not str(d["id"]).startswith("S-")][: cfg.get("max_deals_pro_tag", 10)]
    for d in karten + [d for d in neue_deals if str(d["id"]).startswith("S-")]:
        ist_sealed = str(d["id"]).startswith("S-")
        relevant = (d.get("urteil") in ("GO", "PRÜFEN") and d.get("strategie") not in ("liegen lassen", "einladung anfragen")
                    and d.get("art") != "einladung") if ist_sealed else d.get("urteil") == "GO"
        if relevant and d["id"] not in bekannt:
            k = f"K{z['naechste_nr']}"
            z["naechste_nr"] += 1
            z["fragen"][k] = {"deal_id": d["id"], "karte": d["karte"], "titel": d["titel"][:120],
                              "preis": d["gesamt"], "url": d["url"], "datum": heute.isoformat(), "status": "offen",
                              "art": "sealed" if str(d["id"]).startswith("S-") else "karte",
                              # Daten für den Verkäufer, falls du kaufst
                              "deal": {k: d.get(k) for k in ("karten_id", "set", "sprache_erkannt", "sprache", "cardmarket",
                                                              "einstellen_fuer", "nicht_unter", "verkauf_sicher", "bild",
                                                              "bilder", "links", "zustand", "strategie", "marktpreis",
                                                              "titel", "haendler") if d.get(k) is not None}}

    # 2) Antworten einlesen
    antworten, issue = [], None
    if github_issues.verfuegbar():
        try:
            issue = github_issues.offenes_issue(LABEL)
            if issue:
                neu = github_issues.kommentare_besitzer(issue["number"], z.get("letzter_kommentar", 0))
                antworten = [a["text"] for a in neu]
                if neu:
                    z["letzter_kommentar"] = neu[-1]["id"]
        except Exception as e:
            info["fehler"] = f"GitHub: {e}"
    else:
        pfad = Path(basis) / "data" / "kasse_antwort.md"
        text = pfad.read_text(encoding="utf-8").split("-->")[-1].strip() if pfad.exists() else ""
        if text:
            antworten = [text]
        pfad.write_text(ANTWORT_VORLAGE, encoding="utf-8")

    for text in antworten:
        ergebnis = _verstehen(cfg, text, z["fragen"])
        for b in ergebnis["buchungen"]:
            if z["fragen"].get(b.get("frage"), {}).get("art") == "sealed" and "sealed" not in (b.get("notiz") or ""):
                b["notiz"] = ((b.get("notiz") or "") + " sealed").strip()
            _buchen(data, heute, b)
            info["eingetragen"].append(b)
            if b.get("frage") in z["fragen"]:
                z["fragen"][b["frage"]]["status"] = "gekauft"
        for k in ergebnis["erledigt"]:
            if k in z["fragen"] and z["fragen"][k]["status"] == "offen":
                z["fragen"][k]["status"] = "nicht gekauft"
        if ergebnis.get("startkapital"):
            z["startkapital"] = float(ergebnis["startkapital"])
            info["eingetragen"].append({"typ": "startkapital", "karte": "", "betrag_eur": z["startkapital"]})
        if ergebnis.get("unklar"):
            info["unklar"].append(ergebnis["unklar"])

    # 3) alte Rückfragen verfallen lassen: Einzelkarten nach 4 Tagen (Angebot meist weg), Sealed nach 14
    for f in z["fragen"].values():
        frist = 14 if f.get("art") == "sealed" else 4
        if f["status"] == "offen" and (heute - date.fromisoformat(f["datum"])).days > frist:
            f["status"] = "abgelaufen"
    z["fragen"] = dict(list(z["fragen"].items())[-200:])
    info["offen"] = [{"nr": k, **f} for k, f in z["fragen"].items() if f["status"] == "offen"]

    # 4) Rückfragen-Seite aktualisieren
    if github_issues.verfuegbar() and not info["fehler"]:
        try:
            text = _issue_text(cfg, info["offen"])
            if issue:
                github_issues.text_aendern(issue["number"], text)
            elif info["offen"]:
                issue = github_issues.issue_anlegen("Kasse: Rückfragen vom Finanzchef", text, LABEL)
            if issue:
                info["link"] = issue["html_url"]
                if antworten:
                    github_issues.kommentieren(issue["number"], _bestaetigung(info))
        except Exception as e:
            info["fehler"] = f"GitHub: {e}"
    elif not github_issues.verfuegbar():
        info["link"] = "data/kasse_antwort.md"
        if antworten:
            (data / "kasse_letzte_buchung.md").write_text(_bestaetigung(info), encoding="utf-8")

    _zustand_speichern(data, z)
    return info


def startkapital(cfg, data):
    return float(_zustand(data).get("startkapital") or cfg["startbudget_eur"])


def _verstehen(cfg, text, fragen):
    leer = {"buchungen": [], "erledigt": [], "startkapital": None, "unklar": ""}
    offene = {k: {"karte": f["karte"], "preis": f["preis"]} for k, f in fragen.items() if f["status"] == "offen"}
    if claude.verfuegbar():
        try:
            a, _ = claude.frage(cfg["kritiker_modell"], PARSER,
                                f"OFFENE RÜCKFRAGEN:\n{json.dumps(offene, ensure_ascii=False)}\n\nNACHRICHT:\n{text}",
                                max_tokens=1000, ziel=None)
            e = {**leer, **claude.json_aus(a)}
        except Exception:
            e = _regeln(text, fragen)
    else:
        e = _regeln(text, fragen)
    # prüfen, damit nichts Unsinniges ins Kassenbuch kommt
    gut = []
    for b in e.get("buchungen") or []:
        try:
            betrag = float(str(b.get("betrag_eur")).replace(",", "."))
        except (TypeError, ValueError):
            continue
        if b.get("typ") in TYPEN and 0 < betrag < 100000:
            gut.append({**b, "betrag_eur": round(betrag, 2)})
    e["buchungen"] = gut
    e["erledigt"] = [k for k in e.get("erledigt") or [] if isinstance(k, str)]
    return e


def _zahl(s):
    return float(s.replace(".", "").replace(",", ".")) if s.count(",") == 1 and s.count(".") >= 1 else float(s.replace(",", "."))


def _regeln(text, fragen):
    """Einfacher Ersatz-Leser ohne Claude."""
    e = {"buchungen": [], "erledigt": [], "startkapital": None, "unklar": ""}
    zahl = r"(\d+(?:[.,]\d{1,2})?)"
    for zeile in [z.strip() for z in text.splitlines() if z.strip()]:
        z = zeile.lower()
        m = re.match(r"(k\d+)\s+(ja|nein)\b\s*" + zahl + "?", z)
        if m:
            k = m.group(1).upper()
            if k not in fragen:
                e["unklar"] += (" | " if e["unklar"] else "") + f"{k} gibt es nicht"
                continue
            e["erledigt"].append(k)
            if m.group(2) == "ja" and k in fragen:
                betrag = _zahl(m.group(3)) if m.group(3) else fragen[k]["preis"]
                e["buchungen"].append({"typ": "kauf", "karte": fragen[k]["karte"], "betrag_eur": betrag, "notiz": k, "frage": k})
            continue
        m = re.match(r"startkapital\D*" + zahl, z)
        if m:
            e["startkapital"] = _zahl(m.group(1)); continue
        m = re.search(zahl + r"\s*(?:€|eur|euro)?\s*$", z)
        typ = ("verkauf" if z.startswith("verkauf") else "kauf" if z.startswith(("kauf", "gekauft"))
               else "einnahme" if z.startswith(("einnahme", "auszahlung"))
               else "kosten" if z.startswith(("kosten", "versand", "gebühr", "gebuehr", "material")) else None)
        if typ and m:
            karte = re.sub(r"^(verkauft|verkauf|gekauft|kauf|kosten|versand|gebühr|gebuehr|material|einnahmen?|auszahlung)\s*", "", zeile, flags=re.I)
            karte = re.sub(r"\s*(für|fuer)?\s*" + zahl + r"\s*(€|eur|euro)?\s*$", "", karte, flags=re.I)
            notiz = "" if typ != "kosten" else zeile.split()[0]
            e["buchungen"].append({"typ": typ, "karte": karte.strip(), "betrag_eur": _zahl(m.group(1)), "notiz": notiz})
        else:
            e["unklar"] += (" | " if e["unklar"] else "") + zeile
    return e


def _buchen(data, heute, b):
    pfad = Path(data) / "kassenbuch.csv"
    neu = not pfad.exists() or not pfad.read_text(encoding="utf-8").strip()
    with pfad.open("a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if neu:
            w.writerow(["datum", "typ", "karte", "betrag_eur", "notiz"])
        w.writerow([heute.isoformat(), b["typ"], b.get("karte", ""), f"{b['betrag_eur']:.2f}", b.get("notiz", "")])


def _issue_text(cfg, offen):
    z = ["# Rückfragen vom Finanzchef", "",
         "Hast du einen dieser Deals gekauft? Antworte unten als Kommentar – ganz normal, zum Beispiel:",
         "`K2 ja` · `K3 ja 17,50` · `K4 nein` · `verkauft Glurak ex 199/165 für 42 €` · `Versand 1,80` · `Einnahme TikTok 12,40` · `Startkapital 600`",
         "Bei Amazon-Einladungen: `K5 ja` erst, wenn die Einladung kam und du wirklich gekauft hast.", ""]
    if offen:
        z += ["| Nr. | Karte | gemeldeter Preis | gemeldet am |", "|---|---|---|---|"]
        z += [f"| **{f['nr']}** | [{f['karte']}]({f['url']}) | {f['preis']:.2f} € | {f['datum']} |" for f in offen]
    else:
        z.append("Gerade keine offenen Rückfragen. Verkäufe und Ausgaben kannst du trotzdem jederzeit hier melden.")
    z += ["", "_Rückfragen verfallen bei Einzelkarten nach 4 Tagen, bei Sealed nach 14 Tagen. Nur Kommentare von dir werden gelesen._"]
    return "\n".join(z)


def _bestaetigung(info):
    z = ["**Finanzchef:** Danke, eingetragen:"] if info["eingetragen"] else ["**Finanzchef:** Ich habe nichts zum Eintragen gefunden."]
    for b in info["eingetragen"]:
        if b["typ"] == "startkapital":
            z.append(f"- Startkapital jetzt {b['betrag_eur']:.2f} €")
        else:
            z.append(f"- {b['typ']}: {b.get('karte') or b.get('notiz', '')} – {b['betrag_eur']:.2f} €")
    for u in info["unklar"]:
        z.append(f"\nDas habe ich nicht verstanden (bitte mit Betrag nochmal schreiben): _{u}_")
    return "\n".join(z)


def _zustand(data):
    p = Path(data) / "finanz.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _zustand_speichern(data, z):
    Path(data).mkdir(exist_ok=True)
    (Path(data) / "finanz.json").write_text(json.dumps(z, ensure_ascii=False, indent=1), encoding="utf-8")
