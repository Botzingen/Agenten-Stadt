"""Versand auf beiden Seiten – eine Rechnung für Researcher, Verkäufer und Briefing.

EINKAUF (EK):  Angebotspreis + Versand des Verkäufers. Nennt ein Angebot keinen Versandpreis, wird vorsichtig
               mit versand.einkauf_unbekannt_eur gerechnet und eine Warnung angezeigt.
VERKAUF (VK):  Was du einnimmst = Verkaufspreis + Versand, den der Käufer zahlt
               minus eBay-Gebühren (die eBay auf den Gesamtbetrag INKL. Versand berechnet)
               minus dein echtes Porto + Material.
               Einzelkarten ab versand.karte.grenze_versichert_eur gehen mit Sendungsverfolgung raus (teurer).
"""
import math

STANDARD = {
    "einkauf_unbekannt_eur": 4.99,
    "karte": {"grenze_versichert_eur": 25, "kosten_eur": 1.80, "kosten_versichert_eur": 4.50,
              "kaeufer_zahlt_eur": 1.80, "kaeufer_zahlt_versichert_eur": 4.50},
    "sealed": {"kosten_eur": 5.49, "kaeufer_zahlt_eur": 5.49},
}


def _vcfg(cfg):
    v = cfg.get("versand") or {}
    aus = {"einkauf_unbekannt_eur": v.get("einkauf_unbekannt_eur", STANDARD["einkauf_unbekannt_eur"])}
    for art in ("karte", "sealed"):
        aus[art] = {**STANDARD[art], **(v.get(art) or {})}
    # ältere Einstellungen weiter beachten
    if "versand" not in cfg and "versand_verkauf_eur" in cfg:
        aus["karte"]["kosten_eur"] = aus["karte"]["kaeufer_zahlt_eur"] = cfg["versand_verkauf_eur"]
    return aus


def einkauf(angebot, cfg):
    """Setzt versand/gesamt am Angebot. Gibt True zurück, wenn der Versand bekannt war."""
    bekannt = angebot.get("versand") is not None
    if not bekannt:
        angebot["versand"] = float(_vcfg(cfg)["einkauf_unbekannt_eur"])
        angebot["versand_unbekannt"] = True
    angebot["gesamt"] = round(angebot["preis"] + angebot["versand"], 2)
    return bekannt


def porto(cfg, preis, art="karte"):
    """(deine Kosten, was der Käufer zahlt) für einen Verkauf zu diesem Preis."""
    v = _vcfg(cfg)[art if art == "sealed" else "karte"]
    if art != "sealed" and preis >= float(v["grenze_versichert_eur"]):
        return float(v["kosten_versichert_eur"]), float(v["kaeufer_zahlt_versichert_eur"])
    return float(v["kosten_eur"]), float(v["kaeufer_zahlt_eur"])


def _gebuehr(g, betrag):
    fix = g.get("gebuehr_fix_ueber_10_eur", g.get("gebuehr_fix_eur", 0)) if betrag > 10 else g.get("gebuehr_fix_eur", 0)
    return betrag * g.get("gebuehr_prozent", 0) / 100 + fix


def plattform_gebuehren(cfg, plattform):
    if plattform == "ebay":
        return {"gebuehr_prozent": cfg["ebay_gebuehr_prozent"], "gebuehr_fix_eur": cfg["ebay_gebuehr_fix_eur"],
                "gebuehr_fix_ueber_10_eur": cfg.get("ebay_gebuehr_fix_ueber_10_eur", cfg["ebay_gebuehr_fix_eur"])}
    return ((cfg.get("verkauf") or {}).get("plattformen") or {}).get(plattform, {})


def verkauf(cfg, preis, art="karte", plattform="ebay"):
    """Was bei einem Verkauf zu 'preis' wirklich übrig bleibt."""
    g = plattform_gebuehren(cfg, plattform)
    if plattform == "kleinanzeigen":          # Abholung: kein Versand
        kosten, kaeufer = 0.0, 0.0
    else:
        kosten, kaeufer = porto(cfg, preis, art)
    basis = preis + kaeufer if plattform == "ebay" else preis   # eBay rechnet die Gebühr auf den Betrag inkl. Versand
    gebuehren = _gebuehr(g, basis)
    netto = preis + kaeufer - gebuehren - kosten
    return {"preis": round(preis, 2), "versand_kaeufer": round(kaeufer, 2), "gebuehren": round(gebuehren, 2),
            "porto": round(kosten, 2), "netto": round(netto, 2)}


def untergrenze(cfg, einkauf_gesamt, min_gewinn, art="karte", plattform="ebay"):
    """Niedrigster Preis, bei dem nach Versand und Gebühren noch min_gewinn übrig bleibt (auf 0,50 € aufgerundet)."""
    preis = max(0.5, einkauf_gesamt + min_gewinn)
    for _ in range(4000):   # einfach hochzählen – berücksichtigt Versandstufen und Fixgebühren sauber
        if verkauf(cfg, preis, art, plattform)["netto"] - einkauf_gesamt >= min_gewinn:
            break
        preis += 0.5
    while preis > 0.5 and verkauf(cfg, preis - 0.5, art, plattform)["netto"] - einkauf_gesamt >= min_gewinn:
        preis -= 0.5
    return round(math.ceil(preis * 2) / 2, 2)


def zeile_vk(r):
    return (f"{r['preis']:.2f} € + {r['versand_kaeufer']:.2f} € Versand vom Käufer − {r['gebuehren']:.2f} € Gebühren "
            f"− {r['porto']:.2f} € Porto/Material = {r['netto']:.2f} €")
