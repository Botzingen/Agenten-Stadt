"""Researcher-Agent: findet konkrete Einzelkarten (Singles), die sich sicher flippen lassen.

Zwei Wege:
  1. Merkliste: Karten, die du gezielt beobachten willst (config.yaml -> merkliste)
  2. Entdecken: breite eBay-Suchen; die Karte wird über die Nummer im Titel erkannt (z. B. "199/165")

Bewertet wird vorsichtig:
  - Verkaufspreise: Cardmarket-Durchschnitt der VERKÄUFE (1/7/30 Tage) + Trend, dazu eBay-Vergleichsangebote
  - "Sicherer Verkaufspreis" = der NIEDRIGSTE dieser Werte (eBay-Angebote mit Abschlag)
  - Nur wenn auch mit dem sicheren Preis nach Gebühren und Versand Gewinn bleibt, wird die Karte vorgeschlagen.
Arbeitet ohne KI – kostet nichts.
"""
import math
import re
import statistics

from . import preisquellen, versand

SPRACH_WOERTER = {
    "de": ["deutsch", "german", " ger ", " de ", "(de)", "[de]"],
    "en": ["englisch", "english", " eng ", " en ", "(en)", "[en]"],
    "jp": ["japan", "japanisch", "japanese", " jp ", "(jp)", "[jp]", " jpn "],
}
# Gegradete Karten (Slabs) haben ganz andere Preise – raus aus Einkauf UND Vergleich
GRADED = re.compile(
    r"\b(psa|bgs|cgc|sgc|pca|gsg|ags|beckett|grad(ed|ing|iert)?|gegrad\w*|slab|"
    r"(tag|ace|ap|mnt|gma)\s?-?\s?\d{1,2}(\.5)?|gem\s?mint\s?\d{1,2}|mint\s?(9|10)|(9\.5|10)\s?/\s?10)\b",
    re.I)



def fixgebuehr(cfg, preis):
    """eBay gewerblich: 0,35 € pro Bestellung, 0,45 € bei Bestellungen über 10 €."""
    return cfg.get("ebay_gebuehr_fix_ueber_10_eur", cfg["ebay_gebuehr_fix_eur"]) if preis > 10 else cfg["ebay_gebuehr_fix_eur"]

def _norm(titel):
    return f" {titel.lower()} "


def sprache_von(titel):
    t = _norm(titel)
    treffer = [s for s, woerter in SPRACH_WOERTER.items() if any(w in t for w in woerter)]
    return treffer[0] if len(treffer) == 1 else ("gemischt" if treffer else "unbekannt")


def _grundfilter(a, cfg):
    t = _norm(a["titel"])
    if any(w.lower() in t for w in cfg["ausschliessen"]):
        return False
    versand.einkauf(a, cfg)
    return cfg["preis_min_eur"] <= a["gesamt"] <= cfg["preis_max_eur"] or a.get("_vergleich")


def passt(angebot, eintrag, ausschliessen):
    t = _norm(angebot["titel"])
    if any(w.lower() in t for w in ausschliessen):
        return False
    if not all(m.lower() in t for m in eintrag.get("muss_enthalten", [])):
        return False
    sprache = sprache_von(angebot["titel"])
    gewuenscht = eintrag.get("sprache")
    if gewuenscht and sprache not in (gewuenscht, "unbekannt"):
        return False
    graded = bool(GRADED.search(angebot["titel"]))
    if eintrag.get("zustand", "raw") == "raw" and graded:
        return False
    if eintrag.get("zustand") == "graded" and not graded:
        return False
    return True


def _netto(v, cfg):
    """Was nach Verkauf zu v übrig bleibt: + Versand vom Käufer − Gebühren (inkl. Versand) − Porto/Material."""
    return versand.verkauf(cfg, v)["netto"]


def _auf_99(v):
    return math.floor(v) + 0.99 if v - math.floor(v) <= 0.99 else math.ceil(v) + 0.99


def bewerten(einkauf, cm, ebay_ref, cfg):
    """Sichere Gewinnrechnung + Einstellpreis. Gibt None zurück, wenn keine Verkaufsdaten da sind."""
    werte, quellen = [], {}
    if cm:
        for f in ("avg7", "avg30", "trend"):
            if cm.get(f):
                werte.append(cm[f])
                quellen[f] = cm[f]
    if ebay_ref:
        e = ebay_ref * (1 - cfg["realismus_abschlag_prozent"] / 100)
        werte.append(e)
        quellen["ebay_angebote_mit_abschlag"] = round(e, 2)
    if not werte:
        return None
    if cfg.get("nur_mit_verkaufsdaten", True) and not (cm and (cm.get("avg7") or cm.get("avg30"))):
        return None

    sicher = min(werte)
    warnungen = []
    if cm and cm.get("avg7") and cm.get("avg30") and cm["avg7"] < cm["avg30"] * 0.85:
        sicher *= 0.9
        warnungen.append("Preis fällt (7-Tage-Schnitt deutlich unter 30-Tage-Schnitt)")
    if cm and not cm.get("avg1") and not cm.get("avg7"):
        warnungen.append("Kaum Verkäufe in letzter Zeit – könnte lange dauern")
    if cm and ebay_ref and abs(cm.get("trend", ebay_ref) - ebay_ref) / ebay_ref > 0.4:
        warnungen.append("eBay und Cardmarket weichen stark ab – Sprache/Version prüfen")

    mitte = statistics.median([v for v in (cm or {}).values() if isinstance(v, (int, float)) and v] or [sicher])
    vk = _auf_99(max(mitte, sicher))
    return {
        "verkauf_sicher": round(sicher, 2),
        "gewinn_sicher": round(_netto(sicher, cfg) - einkauf, 2),
        "einstellen_fuer": round(vk, 2),
        "nicht_unter": versand.untergrenze(cfg, einkauf, cfg["min_gewinn_eur"]),
        "vk_rechnung": versand.verkauf(cfg, vk),
        "vk_rechnung_sicher": versand.verkauf(cfg, sicher),
        "gewinn_bei_einstellpreis": round(_netto(vk, cfg) - einkauf, 2),
        "rabatt_prozent": round((1 - einkauf / sicher) * 100) if sicher else 0,
        "preisquellen": quellen,
        "warnungen": warnungen,
    }


def vergleich_bereinigt(preise_liste):
    """Ausreißer raus (z. B. falsche Version, Konvolut, Slab): nur Preise zwischen 50 % und 200 % des Medians."""
    if len(preise_liste) < 3:
        return list(preise_liste)
    m = statistics.median(preise_liste)
    return [p for p in preise_liste if 0.5 * m <= p <= 2.0 * m]


def plausibel(einkauf, cm, ebay_ref, cfg):
    """Zu gut, um wahr zu sein? Dann ist es fast immer die falsche Karte, ein Nachdruck oder eine Fälschung."""
    anteil = cfg.get("plausibel_min_anteil", 0.4)
    ref = [v for v in ((cm or {}).get("avg30"), (cm or {}).get("trend"), ebay_ref) if v]
    if ref and einkauf < anteil * min(ref):
        return f"Preis nur {einkauf / min(ref) * 100:.0f} % vom Marktpreis – zu gut, um wahr zu sein (falsche Version/Nachdruck?)"
    if cm and ebay_ref and cm.get("avg30"):
        faktor = max(cm["avg30"], ebay_ref) / min(cm["avg30"], ebay_ref)
        if faktor > cfg.get("max_abweichung_faktor", 1.8):
            return f"Cardmarket ({cm['avg30']:.2f} €) und eBay ({ebay_ref:.2f} €) passen nicht zusammen – Preise gehören wohl zu verschiedenen Versionen"
    return ""


def _deal(a, karte_name, karte, cm, ebay_ref, cfg, quelle, vergleichstitel, aussortiert=None):
    b = bewerten(a["gesamt"], cm, ebay_ref, cfg)
    if not b or b["gewinn_sicher"] < cfg["min_gewinn_eur"] or b["rabatt_prozent"] < cfg["min_rabatt_prozent"]:
        return None
    grund = plausibel(a["gesamt"], cm, ebay_ref, cfg)
    if grund:
        if aussortiert is not None:
            kurz = "zu gut, um wahr zu sein" if grund.startswith("Preis nur") else "Cardmarket und eBay passen nicht zusammen"
            aussortiert[kurz] = aussortiert.get(kurz, 0) + 1
        return None
    if karte and not karte.get("set_bestaetigt"):
        b["warnungen"] = b["warnungen"] + [f"Set steht nicht im Titel – Set-Symbol und Nummer auf dem Bild mit der Referenzkarte vergleichen"]
    if a.get("versand_unbekannt"):
        b["warnungen"] = b["warnungen"] + [f"Versandkosten im Angebot unbekannt – mit {a['versand']:.2f} € gerechnet, bitte prüfen"]
    such = f"{karte['name']} {karte['nummer']} {karte.get('set') or ''}".strip() if karte else karte_name
    return {
        **a, **b,
        "karte": karte_name,
        "karten_id": (karte or {}).get("id"),
        "set": (karte or {}).get("set"),
        "set_bestaetigt": (karte or {}).get("set_bestaetigt"),
        "bild_referenz": (karte or {}).get("bild"),
        "quelle_researcher": quelle,
        "sprache_erkannt": sprache_von(a["titel"]),
        "cardmarket": cm,
        "vergleich_ebay": round(ebay_ref, 2) if ebay_ref else None,
        "vergleichspreis": b["verkauf_sicher"],
        "gewinn_erwartet": b["gewinn_sicher"],
        "links": preisquellen.suchlinks(such, cfg["preis_max_eur"]),
        "vergleichstitel": vergleichstitel[:5],
    }


def recherchieren(ebay, cfg, gesehen, preise):
    """Gibt (deals, bericht) zurück."""
    deals, bericht, schon = [], [], set()
    aussortiert = {}   # Grund -> Anzahl (steht im Bericht, damit du siehst, was der Researcher verworfen hat)

    # ---------- 1) Merkliste ----------
    for eintrag in cfg.get("merkliste") or []:
        try:
            angebote = ebay.suche(eintrag["suchbegriff"])
        except Exception as e:
            bericht.append({"karte": eintrag["name"], "fehler": str(e)})
            continue
        passend = [a for a in angebote if passt(a, eintrag, cfg["ausschliessen"])]
        for a in passend:
            versand.einkauf(a, cfg)
        karte = preise.fuer_eintrag(eintrag)
        cm = preise.cardmarket(karte["id"]) if karte else None
        info = {"karte": eintrag["name"], "gefunden": len(angebote), "vergleichbar": len(passend),
                "links": preisquellen.suchlinks(eintrag["suchbegriff"], cfg["preis_max_eur"]), "cardmarket": cm}
        alle = vergleich_bereinigt([a["gesamt"] for a in passend])
        if len(alle) >= cfg["min_vergleiche"]:
            info["vergleichspreis"] = round(statistics.median(alle), 2)
        bericht.append(info)
        for a in passend:
            if a["id"] in gesehen or not (cfg["preis_min_eur"] <= a["gesamt"] <= cfg["preis_max_eur"]):
                continue
            andere = list(alle)
            if a["gesamt"] in andere:
                andere.remove(a["gesamt"])
            ref = statistics.median(andere) if len(andere) >= cfg["min_vergleiche"] else None
            d = _deal(a, eintrag["name"], karte, cm, ref, cfg, "Merkliste", [x["titel"] for x in passend], aussortiert)
            if d:
                deals.append(d)
                schon.add(a["id"])

    # ---------- 2) Entdecken ----------
    ecfg = cfg.get("entdecken", {})
    if ecfg.get("aktiv", True):
        sprachen = ecfg.get("sprachen", ["de"])
        gruppen = {}  # karten_id -> Angebote (für eBay-Vergleich unter den Funden)
        gesehen_ids = set()
        for such in ecfg.get("suchen", []):
            try:
                angebote = ebay.suche(such)
            except Exception as e:
                bericht.append({"karte": f"Entdecken: {such}", "fehler": str(e)})
                continue
            erkannt = 0
            for a in angebote:
                if a["id"] in gesehen_ids or a["id"] in schon:
                    continue
                gesehen_ids.add(a["id"])
                t = _norm(a["titel"])
                if any(w.lower() in t for w in cfg["ausschliessen"]):
                    continue
                if GRADED.search(a["titel"]):
                    aussortiert["gegradet"] = aussortiert.get("gegradet", 0) + 1
                    continue
                sprache = sprache_von(a["titel"])
                if sprache not in sprachen and not (sprache == "unbekannt" and ecfg.get("unbekannte_sprache", False)):
                    continue
                if preise.abrufe >= ecfg.get("max_abrufe_pro_lauf", 250):
                    break
                karte = preise.karte_aus_titel(a["titel"], "de" if sprache in ("de", "unbekannt") else "en")
                if not karte:
                    grund = getattr(preise, "letzter_grund", "") or "nicht erkannt"
                    if grund not in ("keine Nummer", "Karte nicht gefunden", "nicht erkannt"):
                        kurz = grund.split(" (")[0].split(" –")[0]
                        aussortiert[kurz] = aussortiert.get(kurz, 0) + 1
                    continue
                erkannt += 1
                versand.einkauf(a, cfg)
                gruppen.setdefault(karte["id"], {"karte": karte, "angebote": []})["angebote"].append(a)
            bericht.append({"karte": f"Entdecken: „{such}“", "gefunden": len(angebote), "vergleichbar": erkannt,
                            "hinweis": f"{erkannt} Karten erkannt"})

        for kid, g in gruppen.items():
            cm = preise.cardmarket(kid)
            preise_gruppe = vergleich_bereinigt([a["gesamt"] for a in g["angebote"]])
            for a in g["angebote"]:
                if a["id"] in gesehen or not (cfg["preis_min_eur"] <= a["gesamt"] <= cfg["preis_max_eur"]):
                    continue
                andere = list(preise_gruppe)
                if a["gesamt"] in andere:
                    andere.remove(a["gesamt"])
                ref = statistics.median(andere) if len(andere) >= cfg["min_vergleiche"] else None
                name = f"{g['karte']['name']} {g['karte']['nummer']}" + (f" ({g['karte']['set']})" if g["karte"].get("set") else "")
                d = _deal(a, name, g["karte"], cm, ref, cfg, "Entdeckt",
                          [x["titel"] for x in g["angebote"] if x["id"] != a["id"]], aussortiert)
                if d:
                    deals.append(d)

    if aussortiert:
        bericht.append({"karte": "Aussortiert (Sicherheit)", "gefunden": sum(aussortiert.values()), "vergleichbar": 0,
                        "hinweis": " · ".join(f"{k}: {v}" for k, v in sorted(aussortiert.items(), key=lambda x: -x[1]))})
    deals.sort(key=lambda d: (len(d["warnungen"]), -d["gewinn_sicher"]))
    return deals, bericht
