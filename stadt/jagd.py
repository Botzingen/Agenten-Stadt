"""Jagd: drei zusätzliche Wege zu echten Deals (alle ohne KI, kosten nichts).

1) Auktionen kurz vor Ende: Für jede erkannte Karte rechnet die Stadt ein sicheres MAXIMALGEBOT aus.
   Du bietest höchstens so viel (eBay bietet automatisch bis dahin) – dann bleibt der Mindestgewinn sicher.
2) Schnellsuche: Alle 30 Minuten nur neu eingestellte Sofortkäufe prüfen und Treffer sofort in Discord melden.
3) Cardmarket-Einkaufsliste: Karten, die auf eBay deutlich mehr bringen als auf Cardmarket kosten –
   mit dem Preis, bis zu dem sich der Einkauf auf Cardmarket lohnt.

Die Stadt kauft und bietet nie selbst. Sie rechnet nur und meldet.
"""
import json
import math
import re
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote_plus

from . import researcher, versand
from .qualitaet import code as _code

SCHADEN = ("beschädigt", "damaged", "knick", "played", "kratzer", "defekt", "riss", "wasserschaden", "poor")


# ------------------------------------------------------------------ eBay-Referenzpreise
def referenz_speichern(data, referenz, heute):
    """Vergleichspreise des Tageslaufs für Schnellsuche und Auktionen merken (3 Tage gültig)."""
    pfad = Path(data) / "ebay_referenz.json"
    alt = _laden(pfad, {})
    for kid, r in referenz.items():
        alt[kid] = {**r, "datum": heute.isoformat()}
    grenze = (heute - timedelta(days=3)).isoformat()
    alt = {k: v for k, v in alt.items() if v.get("datum", "") >= grenze}
    pfad.write_text(json.dumps(alt, ensure_ascii=False), encoding="utf-8")
    return alt


def referenz_laden(data):
    return _laden(Path(data) / "ebay_referenz.json", {})


def _laden(pfad, standard):
    try:
        return json.loads(Path(pfad).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return standard


# ------------------------------------------------------------------ gemeinsame Prüfung eines Angebots
def erkennen(a, cfg, preise, aussortiert):
    """Filter + Kartenerkennung. Gibt die Karte oder None zurück."""
    t = f" {a['titel'].lower()} "
    if any(w.lower() in t for w in cfg["ausschliessen"]):
        return None
    if researcher.GRADED.search(a["titel"]):
        aussortiert["gegradet"] = aussortiert.get("gegradet", 0) + 1
        return None
    if any(w in t for w in SCHADEN):
        aussortiert["Schaden im Titel"] = aussortiert.get("Schaden im Titel", 0) + 1
        return None
    hart = 95 if cfg.get("_q") else cfg.get("jagd", {}).get("min_bewertung_prozent", 98)   # mit Score: Rest regelt die Qualität
    if a.get("bewertung_prozent", 100) < hart or a.get("bewertung_anzahl", 0) < 10:
        aussortiert["schwacher Verkäufer"] = aussortiert.get("schwacher Verkäufer", 0) + 1
        return None
    ecfg = cfg.get("entdecken", {})
    sprache = researcher.sprache_von(a["titel"])
    q_unbekannt = (cfg.get("qualitaet") or {}).get("unbekannte_sprache", True) if cfg.get("_q") else False
    if sprache not in ecfg.get("sprachen", ["de"]) and not (sprache == "unbekannt" and (ecfg.get("unbekannte_sprache", False) or q_unbekannt)):
        return None
    karte = preise.karte_aus_titel(a["titel"], "de" if sprache in ("de", "unbekannt") else "en")
    if not karte:
        grund = preise.letzter_grund or "nicht erkannt"
        if grund not in ("keine Nummer", "Karte nicht gefunden", "nicht erkannt"):
            kurz = grund.split(" (")[0].split(" –")[0]
            aussortiert[kurz] = aussortiert.get(kurz, 0) + 1
        return None
    a["sprache_erkannt"] = sprache
    return karte


def _name(karte):
    return f"{karte['name']} {karte['nummer']}" + (f" ({karte['set']})" if karte.get("set") else "")


def _ref(referenz, kid):
    r = referenz.get(kid) or {}
    return r.get("median")


def _ref_info(referenz, kid):
    r = referenz.get(kid) or {}
    return {"median": r.get("median"), "n": r.get("n", 0) if r.get("median") else 0, "streuung": r.get("streuung")}


# ------------------------------------------------------------------ 1) Auktionen
def max_gebot(cfg, verkauf_sicher, versand_einkauf, min_gewinn):
    """Höchstes Gebot, bei dem nach Gebühren, Porto und Versand noch min_gewinn bleibt (auf 0,50 abgerundet)."""
    netto = versand.verkauf(cfg, verkauf_sicher)["netto"]
    roh = netto - min_gewinn - versand_einkauf
    return math.floor(roh * 2) / 2 if roh > 0 else 0.0


def auktionen(ebay, cfg, preise, referenz, gesehen, jetzt=None):
    """Auktionen, die in den nächsten Stunden enden und noch deutlich unter dem sicheren Maximalgebot stehen."""
    jcfg = (cfg.get("jagd") or {}).get("auktionen") or {}
    if not jcfg.get("aktiv", True):
        return [], {"status": "aus"}
    jetzt = jetzt or datetime.now(timezone.utc)
    bis = (jetzt + timedelta(hours=jcfg.get("stunden", 30))).strftime("%Y-%m-%dT%H:%M:%SZ")
    suchen = jcfg.get("suchen") or cfg.get("entdecken", {}).get("suchen", [])
    min_gewinn = jcfg.get("min_gewinn_eur", 3) if not cfg.get("_q") else min(jcfg.get("min_gewinn_eur", 3), 3)
    abstand = min(jcfg.get("min_abstand_eur", 2), 2)
    treffer, aussortiert, gesehen_ids, geprueft = [], {}, set(), 0
    for such in suchen:
        try:
            liste = ebay.suche(such, limit=200, art="auktion", sortierung="endingSoonest", ende_bis=bis)
        except Exception as e:
            aussortiert[f"Fehler bei „{such}“: {str(e)[:60]}"] = 1
            continue
        for a in liste:
            if a["id"] in gesehen_ids:
                continue
            gesehen_ids.add(a["id"])
            geprueft += 1
            if preise.abrufe >= (cfg["_q"].max_abrufe(250) if cfg.get("_q") else cfg.get("entdecken", {}).get("max_abrufe_pro_lauf", 250)) + jcfg.get("extra_abrufe", 150):
                break
            karte = erkennen(a, cfg, preise, aussortiert)
            if not karte:
                continue
            versand.einkauf(a, cfg)
            cm = preise.cardmarket(karte["id"])
            ref = _ref(referenz, karte["id"])
            ri = _ref_info(referenz, karte["id"])
            q = cfg.get("_q")
            if q and q.aktiv:
                set_id = karte["id"].rsplit("-", 1)[0]
                vk = q.verkauft.get(karte["id"])
                if vk:
                    ri = {**ri, "verkauft_n": vk["n"]}
                b = researcher.bewerten(0.01, cm, ref, cfg, q.abschlag(ri["n"], ri["streuung"], a.get("sprache_erkannt")), q.cm_faktor(set_id), vk)
            else:
                b = researcher.bewerten(0.01, cm, ref, cfg)
            if not b:
                continue
            grund = researcher.plausibel(b["verkauf_sicher"] * 0.99, cm, ref, cfg) if ref else ""
            if grund and "passen nicht zusammen" in grund:
                aussortiert["Cardmarket und eBay passen nicht zusammen"] = aussortiert.get("Cardmarket und eBay passen nicht zusammen", 0) + 1
                continue
            mg = max_gebot(cfg, b["verkauf_sicher"], a["versand"], min_gewinn)
            if mg < 3 or a["preis"] + abstand > mg:
                continue
            urteil = "GO"
            score = None
            if q and q.aktiv:
                probe = {**a, "karte": _name(karte), "set_bestaetigt": karte.get("set_bestaetigt")}
                score, _p, schwach = q.bewerten(probe, karte, cm, ri)
                urteil = q.urteil(score, probe, ri)
                if not urteil:
                    q.knapp_verpasst({**probe, "gewinn_sicher": None, "gesamt": a["preis"] + a["versand"]}, score, schwach)
                    continue
            warn = []
            if not karte.get("set_bestaetigt"):
                warn.append("Set nicht im Titel – Bild mit Referenzkarte vergleichen")
            if a.get("versand_unbekannt"):
                warn.append(f"Versand unbekannt – mit {a['versand']:.2f} € gerechnet")
            if not ref:
                warn.append("kein eBay-Vergleich, nur Cardmarket")
            treffer.append({
                **a, "karte": _name(karte), "karten_id": karte["id"], "set": karte.get("set"),
                "set_bestaetigt": karte.get("set_bestaetigt"), "bild_referenz": karte.get("bild"),
                "cardmarket": cm, "vergleich_ebay": ref, "verkauf_sicher": b["verkauf_sicher"],
                "max_gebot": mg, "gewinn_bei_max": round(versand.verkauf(cfg, b["verkauf_sicher"])["netto"] - mg - a["versand"], 2),
                "einstellen_fuer": b["einstellen_fuer"], "warnungen": warn,
                "urteil": "PRÜFEN" if (warn or urteil == "PRÜFEN") else "GO",
                "qualitaet": score, "code": _code(a["id"]),
            })
    treffer.sort(key=lambda x: x.get("ende") or "")
    treffer = treffer[: jcfg.get("max_anzeigen", 8)]
    return treffer, {"status": f"{geprueft} Auktionen geprüft, {len(treffer)} mit Luft bis zum Maximalgebot",
                     "aussortiert": aussortiert}


def ende_text(ende_iso, zone="Europe/Berlin"):
    from zoneinfo import ZoneInfo
    try:
        t = datetime.fromisoformat(ende_iso.replace("Z", "+00:00")).astimezone(ZoneInfo(zone))
    except ValueError:
        return "?"
    heute = datetime.now(ZoneInfo(zone)).date()
    tag = "heute" if t.date() == heute else ("morgen" if t.date() == heute + timedelta(days=1) else t.strftime("%d.%m."))
    return f"{tag} {t:%H:%M} Uhr"


# ------------------------------------------------------------------ 2) Schnellsuche (neue Sofortkäufe)
def schnellsuche(ebay, cfg, preise, referenz, gesehen, seit_iso):
    """Nur Angebote, die seit seit_iso eingestellt wurden. Gibt (deals, info) zurück."""
    jcfg = (cfg.get("jagd") or {}).get("schnellsuche") or {}
    suchen = jcfg.get("suchen") or cfg.get("entdecken", {}).get("suchen", [])
    deals, aussortiert, ids, geprueft = [], {}, set(), 0
    for such in suchen:
        try:
            liste = ebay.suche(such, limit=100, art="sofort", sortierung="newlyListed", start_ab=seit_iso)
        except Exception as e:
            aussortiert[f"Fehler: {str(e)[:60]}"] = 1
            continue
        for a in liste:
            if a["id"] in ids or a["id"] in gesehen:
                continue
            if a.get("start") and a["start"] < seit_iso:   # falls der Filter nicht greift
                continue
            ids.add(a["id"])
            geprueft += 1
            if preise.abrufe >= jcfg.get("max_abrufe", 120):
                break
            if not (cfg["preis_min_eur"] <= a["preis"] <= cfg["preis_max_eur"]):
                continue
            karte = erkennen(a, cfg, preise, aussortiert)
            if not karte:
                continue
            versand.einkauf(a, cfg)
            if a["gesamt"] > cfg["preis_max_eur"]:
                continue
            cm = preise.cardmarket(karte["id"])
            ref = _ref(referenz, karte["id"])
            d = researcher._deal(a, _name(karte), karte, cm, ref, cfg, "Schnellsuche", [], aussortiert, _ref_info(referenz, karte["id"]))
            if not d:
                continue
            if not ref:
                d["warnungen"] = d["warnungen"] + ["kein eBay-Vergleich von heute, nur Cardmarket"]
            d["urteil"] = "PRÜFEN" if (d["warnungen"] or d.get("urteil_score") == "PRÜFEN") else "GO"
            d["begruendung"] = "Schnellsuche ohne KI-Kritiker – Bilder selbst prüfen."
            deals.append(d)
    deals.sort(key=lambda d: -d["gewinn_sicher"])
    return deals, {"status": f"{geprueft} neue Angebote geprüft, {len(deals)} Treffer", "aussortiert": aussortiert}


# ------------------------------------------------------------------ 3) Cardmarket-Einkaufsliste
def cm_versand(cfg, preis):
    c = (cfg.get("jagd") or {}).get("cardmarket") or {}
    return c.get("versand_ab_grenze", 3.95) if preis >= c.get("versand_grenze", 25) else c.get("versand_bis_grenze", 1.65)


def cardmarket_liste(cfg, referenz):
    """Karten, bei denen Cardmarket-Einkauf + Versand deutlich unter dem sicheren eBay-Verkauf liegt."""
    c = (cfg.get("jagd") or {}).get("cardmarket") or {}
    if not c.get("aktiv", True):
        return [], {"status": "aus"}
    liste = []
    for kid, r in referenz.items():
        cm = r.get("cardmarket") or {}
        if not cm or r.get("n", 0) < cfg["min_vergleiche"]:
            continue
        basis = [v for v in (cm.get("avg7"), cm.get("trend"), cm.get("avg30")) if v]
        if not basis:
            continue
        # Realistischer Einkauf auf Cardmarket (deutsch, NM kostet meist mehr als das allerbilligste Angebot)
        ek = max(cm.get("low") or 0, c.get("einkauf_anteil", 0.9) * min(basis))
        q = cfg.get("_q")
        if q and q.aktiv and r.get("n", 0) < cfg["min_vergleiche"]:
            continue   # Einkaufsliste nur mit belastbarer deutscher eBay-Basis
        if ek < 2:
            continue
        vk = r["median"] * (1 - cfg["realismus_abschlag_prozent"] / 100)
        if vk > c.get("max_faktor", 2.5) * max(basis):   # eBay viel teurer als Cardmarket? Dann meist andere Version
            continue
        netto = versand.verkauf(cfg, vk)["netto"]
        gewinn = netto - ek - cm_versand(cfg, ek)
        if gewinn < min(c.get("min_gewinn_eur", 3), 3) or gewinn / (ek + cm_versand(cfg, ek)) < c.get("min_marge", 0.2):
            continue
        # Bis zu welchem Preis (ohne Versand) lohnt sich der Kauf auf Cardmarket noch?
        max_ek = netto - min(c.get("min_gewinn_eur", 3), 3) - cm_versand(cfg, ek)
        karte = r["karte"]
        such = f"{karte['name']} {karte.get('set') or ''}".strip()
        liste.append({
            "karte": _name(karte), "karten_id": kid, "cm_einkauf_ca": round(ek, 2), "cm_versand": cm_versand(cfg, ek),
            "max_einkauf": math.floor(max_ek * 2) / 2, "ebay_median": r["median"], "ebay_angebote": r["n"],
            "verkauf_sicher": round(vk, 2), "gewinn_ca": round(gewinn, 2),
            "einstellen_fuer": researcher._auf_99(max(vk, r["median"])),
            "link_cardmarket": f"https://www.cardmarket.com/de/Pokemon/Products/Search?searchString={quote_plus(such)}",
            "set_bestaetigt": karte.get("set_bestaetigt"), "bild_referenz": karte.get("bild"),
        })
    liste.sort(key=lambda x: -x["gewinn_ca"])
    liste = liste[: c.get("max_anzeigen", 10)]
    return liste, {"status": f"{len(liste)} Karten lohnen sich auf Cardmarket"}


# ------------------------------------------------------------------ Discord
def embed_deal(d, titel_vorsatz=""):
    cm = d.get("cardmarket") or {}
    verkauft = " · ".join(f"{n} {cm[k]:.2f} €" for k, n in (("avg7", "Ø7T"), ("avg30", "Ø30T"), ("trend", "Trend")) if cm.get(k))
    kopf = []
    if d.get("qualitaet") is not None:
        kopf.append(f"⭐ Qualität **{d['qualitaet']}/100**")
    if d.get("code"):
        kopf.append(f"Feedback-Code `{d['code']}`")
    zeilen = ([" · ".join(kopf)] if kopf else []) + [f"🃏 Erkannt als: **{d['karte']}**" + (" · Set ✅" if d.get("set_bestaetigt") else " · Set ⚠️")
              + (f" · [Referenzkarte]({d['bild_referenz']})" if d.get("bild_referenz") else "")]
    if d.get("max_gebot") is not None:   # Auktion mit Maximalgebot (Sofortkäufe mit Auktionsoption haben keins)
        zeilen += [f"⏰ Endet **{ende_text(d['ende'])}** · aktuell {d['preis']:.2f} € + {d['versand']:.2f} € Versand · {d.get('gebote', 0)} Gebote",
                   f"🔨 **Maximalgebot: {d['max_gebot']:.2f} €** (darüber nicht bieten)",
                   f"Gewinn beim Maximalgebot ca. {d['gewinn_bei_max']:.2f} € · Verkaufen für ca. {d['einstellen_fuer']:.2f} €"]
    else:
        zeilen += [f"Einkauf **{d['gesamt']:.2f} €** (inkl. Versand) · Gewinn sicher **{d['gewinn_sicher']:.2f} €**",
                   f"➡️ Einstellen für {d['einstellen_fuer']:.2f} € (nicht unter {d['nicht_unter']:.2f} €)"]
    zeilen.append(f"Cardmarket: {verkauft or 'keine Daten'}" + (f" · eBay-Vergleich {d['vergleich_ebay']:.2f} €" if d.get("vergleich_ebay") else ""))
    if d.get("warnungen"):
        zeilen.append("⚠️ " + "; ".join(d["warnungen"]))
    e = {"title": f"{titel_vorsatz}{'🟢' if d.get('urteil') == 'GO' else '🟡'} {d['karte']}"[:256], "url": d.get("url", ""),
         "color": 0x2ECC71 if d.get("urteil") == "GO" else 0xF1C40F,
         "description": (d["titel"][:150] + "\n\n" + "\n".join(zeilen))[:4000]}
    if d.get("bild"):
        e["thumbnail"] = {"url": d["bild"]}
    return e


def cardmarket_text(liste):
    if not liste:
        return ""
    z = ["🛒 **Cardmarket-Einkaufsliste** – auf Cardmarket kaufen, im eBay-Shop verkaufen",
         "_Auf Cardmarket filtern: Sprache Deutsch, Zustand NM. Nur kaufen, wenn Preis ohne Versand ≤ max._"]
    for x in liste:
        z.append(f"• **{x['karte']}** – kaufen bis **{x['max_einkauf']:.2f} €** (ca. {x['cm_einkauf_ca']:.2f} €) → "
                 f"eBay ca. {x['verkauf_sicher']:.2f} € · Gewinn ca. {x['gewinn_ca']:.2f} € · [Cardmarket]({x['link_cardmarket']})")
    return "\n".join(z)[:2000]



# ------------------------------------------------------------------ Echte Verkaufspreise aus Auktionen
def auktions_endpreise_sammeln(ebay, cfg, preise, data, jetzt=None, minuten=35):
    """Läuft in der Schnellsuche: Auktionen erkannter Karten, die in den nächsten ~30 Minuten enden und schon
    mindestens 2 Gebote haben, werden mit ihrem aktuellen Preis notiert. Das ist fast der echte Endpreis
    (eher etwas darunter, weil kurz vor Schluss oft noch geboten wird) – also eine vorsichtige, echte Verkaufsbasis."""
    jetzt = jetzt or datetime.now(timezone.utc)
    bis = (jetzt + timedelta(minutes=minuten)).strftime("%Y-%m-%dT%H:%M:%SZ")
    pfad = Path(data) / "schnell_auktion_endpreise.json"
    db = _laden(pfad, {})
    q = cfg.get("_q")
    suchen = q.suchen(cfg.get("entdecken", {}).get("suchen", [])) if q else cfg.get("entdecken", {}).get("suchen", [])
    neu, ids = 0, set()
    for such in suchen:
        try:
            liste = ebay.suche(such, limit=100, art="auktion", sortierung="endingSoonest", ende_bis=bis)
        except Exception:
            continue
        for a in liste:
            if a["id"] in ids or a.get("gebote", 0) < 2:
                continue
            ids.add(a["id"])
            if preise.abrufe >= (cfg.get("jagd", {}).get("schnellsuche", {}).get("max_abrufe", 120) + 80):
                break
            karte = erkennen(a, cfg, preise, {})
            if not karte or karte.get("erkannt_ueber", "titel") not in ("titel",):
                continue
            versand.einkauf(a, cfg)
            eintraege = [e for e in db.get(karte["id"], []) if e[3] != a["id"]]
            eintraege.append([jetzt.date().isoformat(), round(a["gesamt"], 2), a.get("gebote", 0), a["id"]])
            db[karte["id"]] = eintraege[-30:]
            neu += 1
    grenze = (jetzt - timedelta(days=60)).date().isoformat()
    db = {k: [e for e in v if e[0] >= grenze] for k, v in db.items()}
    db = {k: v for k, v in db.items() if v}
    Path(pfad).write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return neu


def verkauft_ref(data, tage=45):
    """Pro Karte: Median der notierten Auktions-Endpreise (mind. 2) der letzten `tage` Tage."""
    grenze = (datetime.now(timezone.utc) - timedelta(days=tage)).date().isoformat()
    out = {}
    for kid, eintraege in _laden(Path(data) / "schnell_auktion_endpreise.json", {}).items():
        werte = [e[1] for e in eintraege if e[0] >= grenze]
        if len(werte) >= 2:
            out[kid] = {"median": round(statistics.median(werte), 2), "n": len(werte)}
    return out
