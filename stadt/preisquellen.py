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
import difflib
import re
from datetime import date
from pathlib import Path
from urllib.parse import quote, quote_plus

import requests

TCGDEX = "https://api.tcgdex.net/v2"
NUMMER = re.compile(r"\b([A-Z]{0,3}\d{1,3})\s?/\s?([A-Z]{0,3}\d{1,3})\b", re.I)

# Wörter, die auf Nachdrucke, Jubiläums- oder Sondersets hindeuten. Solche Karten tragen oft dieselbe Nummer
# wie das Original (z. B. Bisaflor 15/102 aus Celebrations = Nummer aus dem Base Set) – Preise wären komplett falsch.
SONDERSET_WOERTER = [
    "celebration", "celebrations", "celebracion", "célébration", "jubiläum", "jubilaeum", "anniversary",
    "25th", "30th", "25 jahre", "30 jahre", "25 years", "30 years", "classic collection", "classic",
    "reprint", "nachdruck", "promo", "black star", "mcdonald", "mc donald", "happy meal", "trick or trade",
    "first partner", "jumbo", "oversize", "world championship", "wcd", "pokemon go", "pokémon go",
    "shiny vault", "trainer gallery", "galarian gallery", "radiant collection", "legendary collection",
]


class Preise:
    """Merkt sich Sets, erkannte Karten und Tagespreise in data/tcgdex_cache.json."""

    def __init__(self, data_ordner, datei="tcgdex_cache.json"):
        """datei: eigene Cache-Datei (die Schnellsuche nutzt eine eigene, startet aber mit dem Wissen des Tageslaufs)."""
        self.pfad = Path(data_ordner) / datei
        self.cache = {}
        for pfad in (self.pfad, Path(data_ordner) / "tcgdex_cache.json"):
            try:
                self.cache = json.loads(pfad.read_text(encoding="utf-8"))
                break
            except (FileNotFoundError, json.JSONDecodeError):
                continue
        self.cache.setdefault("sets", {})
        self.cache.setdefault("titel", {})
        self.cache.setdefault("preise", {})
        heute = date.today().isoformat()
        if self.cache.get("preise_tag") != heute:  # Preise jeden Tag frisch
            self.cache["preise"] = {}
            self.cache["preise_tag"] = heute
        self.abrufe = 0
        self.letzter_grund = ""
        self.demo = os.environ.get("STADT_DEMO") == "1"

    def speichern(self):
        self.cache["titel"] = dict(list(self.cache["titel"].items())[-5000:])
        self.pfad.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")

    def _get(self, pfad, **params):
        self.abrufe += 1
        r = requests.get(f"{TCGDEX}/{pfad}", params=params or None, timeout=20)
        return r.json() if r.ok else None

    # ---------- Sets ----------
    def _setliste(self, sprache):
        """[[id, offizielle Anzahl, Name], ...] – einmal im Monat frisch."""
        monat = date.today().isoformat()[:7]
        liste = self.cache["sets"].get(sprache)
        if not liste or len(liste[0]) < 3 or self.cache.get("sets_tag", {}).get(sprache) != monat:
            roh = self._get(f"{sprache}/sets") or []
            liste = [[s["id"], (s.get("cardCount") or {}).get("official"), s.get("name") or ""]
                     for s in roh if isinstance(s, dict)]
            if liste:
                self.cache["sets"][sprache] = liste
                tage = self.cache.get("sets_tag")
                self.cache["sets_tag"] = {**(tage if isinstance(tage, dict) else {}), sprache: monat}
        return self.cache["sets"].get(sprache) or []

    def _sets_mit_anzahl(self, anzahl, sprache):
        return [sid for sid, off, *_ in self._setliste(sprache) if str(off) == str(anzahl)]

    def set_namen(self, set_id):
        """Alle bekannten Namen eines Sets (deutsch und englisch), klein geschrieben."""
        namen = {set_id.lower()}
        for sp in ("de", "en"):
            for sid, _off, name, *_ in self._setliste(sp):
                if sid == set_id and name:
                    namen.add(name.lower())
        return namen

    def alle_setnamen(self):
        namen = {}
        for sp in ("de", "en"):
            for sid, _off, name, *_ in self._setliste(sp):
                if name and len(name) >= 6:
                    namen.setdefault(name.lower(), set()).add(sid)
        return namen

    # ---------- Karte erkennen ----------
    def karte_aus_titel(self, titel, sprache="de"):
        """Gibt {"id","name","set","nummer","set_bestaetigt","bild"} oder None zurück.
        None auch dann, wenn die Zuordnung nicht eindeutig ist – lieber keine Karte als die falsche.
        Den Grund findest du danach in self.letzter_grund."""
        self.letzter_grund = ""
        m = NUMMER.search(titel)
        if not m:
            self.letzter_grund = "keine Nummer"
            return None
        nr, gesamt = m.group(1).upper(), m.group(2).upper()
        gesamt_zahl = re.sub(r"\D", "", gesamt).lstrip("0")
        schluessel = f"v2|{sprache}|{nr}/{gesamt}|{_woerter(titel)}"
        if schluessel in self.cache["titel"]:
            karte = self.cache["titel"][schluessel]
            if karte is None:
                self.letzter_grund = self.cache.get("gruende", {}).get(schluessel, "nicht erkannt")
            return karte
        t = f" {titel.lower()} "
        sonder = [w for w in SONDERSET_WOERTER if re.search(rf"(?<![\w]){re.escape(w)}(?![\w])", t)]
        if self.demo:
            name = re.sub(r"(?i)^pokemon\s+", "", titel[:m.start()]).strip() or "Karte"
            karte = None if sonder else {"id": f"demo-{nr}", "name": name, "set": "Testset", "nummer": f"{nr}/{gesamt}",
                                         "set_bestaetigt": False, "bild": None}
            return self._merken(schluessel, karte, f"Sonderset/Nachdruck im Titel ({sonder[0]})" if sonder else "")
        local_id = nr if re.match(r"[A-Z]", nr) else nr.lstrip("0") or "0"
        kandidaten = []
        for sid in self._sets_mit_anzahl(gesamt_zahl, sprache)[:8]:
            for lid in {local_id, nr, nr.zfill(3)}:
                k = self._get(f"{sprache}/cards/{sid}-{lid}")
                if k and _name_passt(k.get("name", ""), titel):
                    kandidaten.append(k)
                    break
        if not kandidaten:
            return self._merken(schluessel, None, "Karte nicht gefunden")

        def im_titel(k):
            return any(n in t for n in self.set_namen((k.get("set") or {}).get("id", "")) if len(n) >= 4)

        bestaetigt = [k for k in kandidaten if im_titel(k)]
        if len(kandidaten) > 1 and len(bestaetigt) != 1:
            return self._merken(schluessel, None, "mehrdeutig – Nummer gibt es in mehreren Sets, Set steht nicht im Titel")
        treffer = bestaetigt[0] if bestaetigt else kandidaten[0]
        set_id = (treffer.get("set") or {}).get("id", "")
        eigene = self.set_namen(set_id)
        # Sonderset-Wort im Titel, das nicht zum erkannten Set gehört -> wahrscheinlich Nachdruck mit gleicher Nummer
        fremd_sonder = [w for w in sonder if not any(w in n for n in eigene)]
        if fremd_sonder:
            return self._merken(schluessel, None, f"Sonderset/Nachdruck im Titel ({fremd_sonder[0]}) passt nicht zu {treffer.get('set', {}).get('name', set_id)}")
        # Ein anderes Set wird im Titel genannt
        for name, ids in self.alle_setnamen().items():
            if set_id not in ids and re.search(rf"(?<![\w]){re.escape(name)}(?![\w])", t) and not any(name in n or n in name for n in eigene):
                return self._merken(schluessel, None, f"anderes Set im Titel ({name})")
        bild = treffer.get("image")
        karte = {"id": treffer["id"], "name": treffer.get("name"), "set": (treffer.get("set") or {}).get("name"),
                 "nummer": f"{nr}/{gesamt}", "set_bestaetigt": treffer in bestaetigt,
                 "bild": f"{bild}/high.webp" if bild else None,
                 "erkannt_ueber": "titel" if _name_exakt(treffer.get("name", ""), titel) else "unscharf"}
        self.cache["preise"][treffer["id"]] = _cm(treffer)
        return self._merken(schluessel, karte, "")

    # ---------- Erkennung ohne Nummer im Titel ----------
    def _setkarten(self, set_id, sprache):
        sk = self.cache.setdefault("setkarten", {})
        k = f"{sprache}|{set_id}"
        if k not in sk:
            d = self._get(f"{sprache}/sets/{set_id}") or {}
            sk[k] = {"anzahl": (d.get("cardCount") or {}).get("official"),
                     "karten": [[c.get("localId"), c.get("name", "")] for c in d.get("cards", []) if isinstance(c, dict)]}
        return sk[k]

    def karte_ohne_nummer(self, titel, sprache="de", merkmale=None):
        """Erkennt eine Karte über Name + Set (aus dem Titel oder den eBay-Artikelmerkmalen), optional mit
        Kartennummer aus den Merkmalen. Nur eindeutige Treffer – gibt es den Namen mehrfach im Set
        (z. B. normale Version und Illustration Rare), lieber None. Grund steht in self.letzter_grund."""
        self.letzter_grund = ""
        merkmale = merkmale or {}
        t = f" {titel.lower()} "
        set_text = (merkmale.get("set") or merkmale.get("serie") or "").lower()
        nr_text = merkmale.get("kartennummer") or merkmale.get("karten-nr.") or merkmale.get("nummer") or ""
        sonder = [w for w in SONDERSET_WOERTER if re.search(rf"(?<![\w]){re.escape(w)}(?![\w])", t + set_text)]
        sets = []
        for name, ids in self.alle_setnamen().items():
            if (re.search(rf"(?<![\w]){re.escape(name)}(?![\w])", t) or (set_text and (name == set_text or name in set_text))):
                sets += list(ids)
        sets = list(dict.fromkeys(sets))
        if not sets:
            self.letzter_grund = "kein Set erkennbar"
            return None
        if len(sets) > 2:
            self.letzter_grund = "mehrere Sets im Titel"
            return None
        if sonder and not any(any(w in n for n in self.set_namen(sid)) for w in sonder for sid in sets):
            self.letzter_grund = f"Sonderset/Nachdruck im Titel ({sonder[0]})"
            return None
        kandidaten = []
        m = re.match(r"\s*([A-Z]{0,3}\d{1,3})", nr_text.upper())
        for sid in sets:
            info = self._setkarten(sid, sprache)
            for lid, name in info["karten"]:
                if not name or not _name_passt(name, titel + " " + merkmale.get("kartenname", "") + " " + merkmale.get("charakter", "")):
                    continue
                if m and str(lid).lstrip("0") != m.group(1).lstrip("0"):
                    continue
                kandidaten.append((sid, lid, name, info["anzahl"]))
        namen = {k[2] for k in kandidaten}
        if not kandidaten:
            self.letzter_grund = "Karte im Set nicht gefunden"
            return None
        if len(kandidaten) > 1:
            self.letzter_grund = "mehrere Versionen im Set – Nummer fehlt"
            return None
        sid, lid, name, anzahl = kandidaten[0]
        k = self._get(f"{sprache}/cards/{sid}-{lid}")
        if not k:
            self.letzter_grund = "Karte nicht gefunden"
            return None
        self.cache["preise"][k["id"]] = _cm(k)
        bild = k.get("image")
        exakt = _name_exakt(name, titel + " " + merkmale.get("kartenname", ""))
        return {"id": k["id"], "name": k.get("name"), "set": (k.get("set") or {}).get("name"),
                "nummer": f"{lid}/{anzahl}" if anzahl else str(lid), "set_bestaetigt": True,
                "bild": f"{bild}/high.webp" if bild else None,
                "erkannt_ueber": ("merkmale" if m else "name+set") + ("" if exakt else "+unscharf")}

    def _merken(self, schluessel, karte, grund):
        self.cache["titel"][schluessel] = karte
        if grund:
            self.cache.setdefault("gruende", {})[schluessel] = grund
            self.cache["gruende"] = dict(list(self.cache["gruende"].items())[-5000:])
        self.letzter_grund = grund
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


def _name_passt(name, titel, unscharf=True):
    """Passt der Kartenname zum Titel? Mit unscharf=True werden kleine Tippfehler verziehen (Glurack, Charizad)."""
    t = titel.lower().replace("-", " ")
    teile = [w for w in re.split(r"[\s\-]+", name.lower()) if len(w) >= 3 and w not in ("und", "ex", "gx", "vmax", "vstar")]
    if not teile:
        return False
    if teile[0] in t:
        return True
    if unscharf and len(teile[0]) >= 5:
        return bool(difflib.get_close_matches(teile[0], re.findall(r"[a-zäöüßé]{4,}", t), n=1, cutoff=0.82))
    return False


def _name_exakt(name, titel):
    t = titel.lower().replace("-", " ")
    teile = [w for w in re.split(r"[\s\-]+", name.lower()) if len(w) >= 3 and w not in ("und", "ex", "gx", "vmax", "vstar")]
    return bool(teile) and teile[0] in t


OHNE_GRADING = " -psa -bgs -cgc -sgc -pca -gsg -graded -gegradet -lot -konvolut"


def suchlinks(suchbegriff, max_preis):
    q = quote_plus(suchbegriff)
    q_ebay = quote_plus(suchbegriff + OHNE_GRADING)
    slug = quote(re.sub(r"[^\w\s/-]", "", suchbegriff.lower()).replace("/", " ").strip().replace(" ", "-"))
    return {
        "eBay verkauft": f"https://www.ebay.de/sch/i.html?_nkw={q_ebay}&LH_Sold=1&LH_Complete=1",
        "Cardmarket": f"https://www.cardmarket.com/de/Pokemon/Products/Search?searchString={q}",
        "Kleinanzeigen": f"https://www.kleinanzeigen.de/s-{slug}/k0",
        "Vinted": f"https://www.vinted.de/catalog?search_text={q}&price_to={max_preis}",
        "eBay": f"https://www.ebay.de/sch/i.html?_nkw={q_ebay}&LH_BIN=1&_udhi={max_preis}",
    }
