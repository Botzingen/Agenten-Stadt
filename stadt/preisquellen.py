"""Weitere Quellen für den Researcher – neben eBay.

1) Cardmarket-Preise über TCGdex (kostenlos, ohne Schlüssel):
   - Durchschnittlicher VERKAUFSPREIS der letzten 1, 7 und 30 Tage, Trendpreis, günstigstes Angebot.
   - Cardmarket selbst vergibt aktuell keinen neuen API-Zugang; TCGdex reicht die Preise weiter.
   - Achtung: Cardmarket-Preise gelten meist sprachübergreifend – deutsche Karten können abweichen.
2) Karte aus dem eBay-Titel erkennen: Nummer wie "199/165" -> passendes Set -> Karte.
3) Fertige Suchlinks für Kleinanzeigen, Vinted, Cardmarket, eBay und eBay-VERKAUFTE.
"""
import json
import os
import random
import re
from datetime import date
from pathlib import Path
from urllib.parse import quote, quote_plus

import requests

TCGDEX = "https://api.tcgdex.net/v2"
NUMMER = re.compile(r"\b([A-Z]{0,3}\d{1,3})\s?/\s?([A-Z]{0,3}\d{1,3})\b", re.I)


class Preise:
    """Merkt sich Sets, erkannte Karten und Tagespreise in data/tcgdex_cache.json."""

    def __init__(self, data_ordner):
        self.pfad = Path(data_ordner) / "tcgdex_cache.json"
        try:
            self.cache = json.loads(self.pfad.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            self.cache = {}
        self.cache.setdefault("sets", {})
        self.cache.setdefault("titel", {})
        self.cache.setdefault("preise", {})
        heute = date.today().isoformat()
        if self.cache.get("preise_tag") != heute:  # Preise jeden Tag frisch
            self.cache["preise"] = {}
            self.cache["preise_tag"] = heute
        self.abrufe = 0
        self.demo = os.environ.get("STADT_DEMO") == "1"

    def speichern(self):
        self.cache["titel"] = dict(list(self.cache["titel"].items())[-5000:])
        self.pfad.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")

    def _get(self, pfad, **params):
        self.abrufe += 1
        r = requests.get(f"{TCGDEX}/{pfad}", params=params or None, timeout=20)
        return r.json() if r.ok else None

    # ---------- Sets ----------
    def _sets_mit_anzahl(self, anzahl, sprache):
        schluessel = f"{sprache}"
        if schluessel not in self.cache["sets"] or self.cache.get("sets_tag") != date.today().isoformat()[:7]:
            liste = self._get(f"{sprache}/sets") or []
            self.cache["sets"][schluessel] = [
                [s["id"], (s.get("cardCount") or {}).get("official")] for s in liste if isinstance(s, dict)
            ]
            self.cache["sets_tag"] = date.today().isoformat()[:7]
        return [sid for sid, off in self.cache["sets"][schluessel] if str(off) == str(anzahl)]

    # ---------- Karte erkennen ----------
    def karte_aus_titel(self, titel, sprache="de"):
        """Gibt {"id","name","set","nummer"} oder None zurück."""
        m = NUMMER.search(titel)
        if not m:
            return None
        nr, gesamt = m.group(1).upper(), m.group(2).upper()
        gesamt_zahl = re.sub(r"\D", "", gesamt).lstrip("0")
        schluessel = f"{sprache}|{nr}/{gesamt}|{_woerter(titel)}"
        if schluessel in self.cache["titel"]:
            return self.cache["titel"][schluessel]
        if self.demo:
            name = re.sub(r"(?i)^pokemon\s+", "", titel[:m.start()]).strip() or "Karte"
            karte = {"id": f"demo-{nr}", "name": name, "set": "Testset", "nummer": f"{nr}/{gesamt}"}
            self.cache["titel"][schluessel] = karte
            return karte
        local_id = nr if re.match(r"[A-Z]", nr) else nr.lstrip("0") or "0"
        treffer = None
        for sid in self._sets_mit_anzahl(gesamt_zahl, sprache)[:6]:
            for lid in {local_id, nr, nr.zfill(3)}:
                k = self._get(f"{sprache}/cards/{sid}-{lid}")
                if k and _name_passt(k.get("name", ""), titel):
                    treffer = k
                    break
            if treffer:
                break
        karte = None
        if treffer:
            karte = {"id": treffer["id"], "name": treffer.get("name"), "set": (treffer.get("set") or {}).get("name"),
                     "nummer": f"{nr}/{gesamt}"}
            self.cache["preise"][treffer["id"]] = _cm(treffer)
        self.cache["titel"][schluessel] = karte
        return karte

    # ---------- Preise ----------
    def cardmarket(self, karten_id, sprache="de"):
        if karten_id in self.cache["preise"]:
            return self.cache["preise"][karten_id]
        if self.demo:
            rnd = random.Random(karten_id)
            avg30 = round(rnd.uniform(18, 45), 2)
            p = {"avg1": round(avg30 * rnd.uniform(0.9, 1.1), 2), "avg7": round(avg30 * rnd.uniform(0.92, 1.08), 2),
                 "avg30": avg30, "trend": round(avg30 * rnd.uniform(0.95, 1.05), 2), "low": round(avg30 * 0.6, 2),
                 "stand": "Testdaten"}
        else:
            k = self._get(f"{sprache}/cards/{karten_id}")
            p = _cm(k) if k else None
        self.cache["preise"][karten_id] = p
        return p

    def fuer_eintrag(self, eintrag, sprache="de"):
        """Für Einträge der Merkliste: Karte über tcgdex_id oder Suchbegriff/Nummer finden."""
        if eintrag.get("tcgdex_id"):
            return {"id": eintrag["tcgdex_id"], "name": eintrag["name"], "set": "", "nummer": ""}
        nummer = next((m for m in eintrag.get("muss_enthalten", []) if NUMMER.fullmatch(m)), None)
        return self.karte_aus_titel(f"{eintrag['suchbegriff']} {nummer or ''}", sprache) if nummer else None


def _cm(karte):
    cm = ((karte or {}).get("pricing") or {}).get("cardmarket") or {}

    def wert(feld):
        v = cm.get(feld)
        if v in (None, 0):
            v = cm.get(f"{feld}-holo")
        try:
            return round(float(v), 2) if v not in (None, 0) else None
        except (TypeError, ValueError):
            return None

    p = {f: wert(f) for f in ("avg1", "avg7", "avg30", "trend", "low")}
    if not any(p.values()):
        return None
    p["stand"] = (cm.get("updated") or "")[:10]
    return p


def _woerter(titel):
    return " ".join(sorted(set(re.findall(r"[a-zäöüß]{4,}", titel.lower())))[:6])


def _name_passt(name, titel):
    t = titel.lower().replace("-", " ")
    teile = [w for w in re.split(r"[\s\-]+", name.lower()) if len(w) >= 3 and w not in ("und", "ex", "gx", "vmax", "vstar")]
    return bool(teile) and teile[0] in t


def suchlinks(suchbegriff, max_preis):
    q = quote_plus(suchbegriff)
    slug = quote(re.sub(r"[^\w\s/-]", "", suchbegriff.lower()).replace("/", " ").strip().replace(" ", "-"))
    return {
        "eBay verkauft": f"https://www.ebay.de/sch/i.html?_nkw={q}&LH_Sold=1&LH_Complete=1",
        "Cardmarket": f"https://www.cardmarket.com/de/Pokemon/Products/Search?searchString={q}",
        "Kleinanzeigen": f"https://www.kleinanzeigen.de/s-{slug}/k0",
        "Vinted": f"https://www.vinted.de/catalog?search_text={q}&price_to={max_preis}",
        "eBay": f"https://www.ebay.de/sch/i.html?_nkw={q}&LH_BIN=1&_udhi={max_preis}",
    }
