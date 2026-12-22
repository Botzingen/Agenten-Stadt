"""Verbindung zur eBay Browse API (nur lesen, kauft nichts)."""
import base64
import os
import random

import requests
from urllib.parse import quote

TOKEN_URL = "https://api.ebay.com/identity/v1/oauth2/token"
SEARCH_URL = "https://api.ebay.com/buy/browse/v1/item_summary/search"
SCOPE = "https://api.ebay.com/oauth/api_scope"


class EbayClient:
    def __init__(self):
        self.client_id = os.environ.get("EBAY_CLIENT_ID", "")
        self.client_secret = os.environ.get("EBAY_CLIENT_SECRET", "")
        self.demo = os.environ.get("STADT_DEMO") == "1"
        self._token = None
        if not self.demo and not (self.client_id and self.client_secret):
            raise RuntimeError(
                "EBAY_CLIENT_ID und EBAY_CLIENT_SECRET fehlen. "
                "Trage sie als GitHub Secrets ein (siehe README)."
            )

    def _get_token(self):
        if self._token:
            return self._token
        auth = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode()
        r = requests.post(
            TOKEN_URL,
            headers={
                "Authorization": f"Basic {auth}",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data={"grant_type": "client_credentials", "scope": SCOPE},
            timeout=30,
        )
        r.raise_for_status()
        self._token = r.json()["access_token"]
        return self._token

    def suche(self, suchbegriff, limit=200, art="sofort", sortierung=None, ende_bis=None, start_ab=None):
        """Angebote aus Deutschland zu einem Suchbegriff.
        art: "sofort" (Sofort-Kaufen) oder "auktion"
        sortierung: None (beste Treffer), "newlyListed" (neueste zuerst) oder "endingSoonest" (endet bald)
        ende_bis / start_ab: Zeitpunkt als ISO-Text in UTC, z. B. "2026-12-22T20:00:00Z"."""
        if self.demo:
            return _demo_angebote(suchbegriff, art)
        filter_ = ["buyingOptions:{AUCTION}" if art == "auktion" else "buyingOptions:{FIXED_PRICE}",
                   "itemLocationCountry:DE", "deliveryCountry:DE", "priceCurrency:EUR"]
        if ende_bis:
            filter_.append(f"itemEndDate:[..{ende_bis}]")
        if start_ab:
            filter_.append(f"itemStartDate:[{start_ab}]")
        params = {"q": suchbegriff, "limit": str(limit), "filter": ",".join(filter_)}
        if sortierung:
            params["sort"] = sortierung
        r = requests.get(
            SEARCH_URL,
            headers={
                "Authorization": f"Bearer {self._get_token()}",
                "X-EBAY-C-MARKETPLACE-ID": "EBAY_DE",
                "Accept-Language": "de-DE",
            },
            params=params,
            timeout=30,
        )
        r.raise_for_status()
        return [_vereinfachen(x) for x in r.json().get("itemSummaries", [])]


    def merkmale(self, item_id):
        """Artikelmerkmale eines Angebots (z. B. Set, Kartennummer, Sprache, Professionell bewertet)."""
        if self.demo:
            return {}
        r = requests.get(
            SEARCH_URL.rsplit("/item_summary", 1)[0] + f"/item/{quote(str(item_id), safe='')}",
            headers={"Authorization": f"Bearer {self._get_token()}", "X-EBAY-C-MARKETPLACE-ID": "EBAY_DE",
                     "Accept-Language": "de-DE"},
            params={"fieldgroups": "PRODUCT"}, timeout=30)
        if not r.ok:
            return {}
        return {str(a.get("name", "")).strip().lower(): str(a.get("value", "")).strip()
                for a in (r.json().get("localizedAspects") or []) if a.get("name")}


def _vereinfachen(x):
    versand = None   # unbekannt -> der Researcher rechnet vorsichtig mit einer Annahme
    for opt in x.get("shippingOptions", []) or []:
        cost = (opt.get("shippingCost") or {}).get("value")
        if cost is not None:
            versand = float(cost)
            break
    seller = x.get("seller") or {}
    bilder = [(x.get("image") or {}).get("imageUrl", "")] + [b.get("imageUrl", "") for b in x.get("additionalImages", []) or []]
    gebot = (x.get("currentBidPrice") or {}).get("value")
    preis = (x.get("price") or {}).get("value")
    return {
        "id": x.get("itemId"),
        "titel": x.get("title", ""),
        "preis": float(gebot if gebot is not None else (preis or 0)),
        "auktion": "AUCTION" in (x.get("buyingOptions") or []),
        "gebote": int(x.get("bidCount") or 0),
        "ende": x.get("itemEndDate", ""),
        "start": x.get("itemCreationDate", "") or x.get("itemOriginDate", ""),
        "versand": versand,
        "url": x.get("itemWebUrl", ""),
        "bild": bilder[0],
        "bilder": [b for b in bilder if b][:6],
        "zustand": x.get("condition", ""),
        "verkaeufer": seller.get("username", ""),
        "bewertung_prozent": float(seller.get("feedbackPercentage") or 0),
        "bewertung_anzahl": int(seller.get("feedbackScore") or 0),
    }


# ---------- Testdaten, damit man alles ohne eBay-Zugang ausprobieren kann ----------
DEMO_KARTEN = [("Glurak ex", "199/165"), ("Pikachu ex", "238/191"), ("Mew ex", "205/165"),
               ("Evoli", "167/131"), ("Gengar", "092/091"), ("Lugia V", "186/195")]


def _demo_angebote(suchbegriff, art="sofort"):
    from datetime import datetime, timedelta, timezone
    liste = _demo_roh(suchbegriff + ("|a" if art == "auktion" else ""))
    jetzt = datetime.now(timezone.utc)
    for i, a in enumerate(liste):
        a["auktion"] = art == "auktion"
        a["gebote"] = (i * 7) % 5 if art == "auktion" else 0
        a["ende"] = (jetzt + timedelta(hours=1 + (i * 5) % 30)).strftime("%Y-%m-%dT%H:%M:%S.000Z") if art == "auktion" else ""
        a["start"] = (jetzt - timedelta(minutes=(i * 11) % 90)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        if art == "auktion":
            a["preis"] = round(a["preis"] * 0.45, 2)   # Auktionen stehen oft noch niedrig
    return liste


def _demo_roh(suchbegriff):
    rnd = random.Random(suchbegriff)
    if "/" not in suchbegriff.split("|")[0]:  # Entdecken-Suche: gemischte Karten
        out = []
        for i in range(60):
            name, nr = rnd.choice(DEMO_KARTEN)
            preis = round(rnd.uniform(8, 48), 2)
            sprache = rnd.choice(["deutsch", "deutsch", "DE", "english", ""])
            titel = f"Pokemon {name} {nr} {sprache} {rnd.choice(['NM', 'Near Mint', 'Top Zustand', 'Holo'])}".replace("  ", " ")
            out.append(_demo(suchbegriff, 200 + i, titel, preis, rnd))
        return out
    basis = rnd.uniform(18, 45)
    suchbegriff = suchbegriff.split("|")[0]
    nummer = suchbegriff.split()[-1]
    name = " ".join(suchbegriff.split()[:-1])
    angebote = []
    for i in range(30):
        preis = round(basis * rnd.uniform(0.85, 1.35), 2)
        titel = f"Pokemon {name} {nummer} Deutsch NM"
        angebote.append(_demo(suchbegriff, i, titel, preis, rnd))
    # ein paar Schnäppchen und Fallen
    angebote.append(_demo(suchbegriff, 90, f"{name} {nummer} deutsch Near Mint Top", round(basis * 0.55, 2), rnd))
    angebote.append(_demo(suchbegriff, 91, f"{name} {nummer} DE Sammlerstück", round(basis * 0.62, 2), rnd, schlechter_verkaeufer=True))
    angebote.append(_demo(suchbegriff, 92, f"{name} {nummer} Proxy Custom Karte", round(basis * 0.2, 2), rnd))
    angebote.append(_demo(suchbegriff, 93, f"{name} {nummer} english", round(basis * 0.5, 2), rnd))
    angebote.append(_demo(suchbegriff, 94, f"{name} {nummer} PSA 10 deutsch", round(basis * 3, 2), rnd))
    angebote.append(_demo(suchbegriff, 95, f"{name} {nummer} deutsch leichter Knick", round(basis * 0.6, 2), rnd))
    return angebote


def _demo(suchbegriff, i, titel, preis, rnd, schlechter_verkaeufer=False):
    return {
        "id": f"demo-{abs(hash(suchbegriff)) % 10000}-{i}",
        "titel": titel,
        "preis": preis,
        "versand": rnd.choice([0.0, 0.95, 1.60, 1.95]),
        "url": "https://www.ebay.de/",
        "bild": "",
        "bilder": [],
        "zustand": "Gebraucht",
        "verkaeufer": f"haendler{rnd.randint(1, 99)}",
        "bewertung_prozent": 91.0 if schlechter_verkaeufer else rnd.choice([99.2, 100.0, 99.8]),
        "bewertung_anzahl": 7 if schlechter_verkaeufer else rnd.randint(40, 3000),
    }
