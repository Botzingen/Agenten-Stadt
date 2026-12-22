"""Ein Tag in der Agenten-Stadt. Wird von GitHub Actions jeden Morgen gestartet."""
import json
import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
import yaml

from stadt import bauhof, buergermeister, chancen, regisseur, dashboard, finanzen, ideenwerkstatt, kasse, kritiker, lernrunde, news, prognose, researcher, sealed, studio, verkaeufer
from stadt import welt3d, ziel, claude, clips as clipmod, jagd, qualitaet, neustart
from stadt.preisquellen import Preise
from stadt.ebay import EbayClient

BASIS = Path(__file__).parent
DATA = BASIS / "data"


def env_laden():
    """Lokal am PC: Schlüssel aus der Datei .env lesen (auf GitHub kommen sie aus den Secrets)."""
    pfad = BASIS / ".env"
    if not pfad.exists():
        return
    for zeile in pfad.read_text(encoding="utf-8").splitlines():
        if "=" in zeile and not zeile.strip().startswith("#"):
            k, v = zeile.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"'))


env_laden()
JETZT = datetime.now(ZoneInfo("Europe/Berlin"))


def laden(pfad, standard):
    try:
        return json.loads(pfad.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return standard


def speichern(pfad, daten):
    pfad.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")


def dashboard_url():
    if os.environ.get("STADT_URL"):
        return os.environ["STADT_URL"]
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if "/" in repo:
        besitzer, name = repo.split("/", 1)
        return f"https://{besitzer.lower()}.github.io/{name}/"
    return ""


def konfig():
    cfg = yaml.safe_load((BASIS / "config.yaml").read_text(encoding="utf-8"))
    # Karten, die du in der Stadtansicht zur Merkliste hinzugefügt hast
    cfg["merkliste"] = (cfg.get("merkliste") or []) + laden(DATA / "merkliste_extra.json", [])
    return cfg


def ziel_setzen(cfg, info):
    """Gibt allen Agenten, die Claude fragen, das Monatsziel mit (das Video bekommt es ohne Beträge)."""
    claude.ZIEL.clear()
    claude.ZIEL.update({"voll": ziel.kontext(info, True), "ohne_zahlen": ziel.kontext(info, False)})


def github_daten(kasse_info, werkstatt, wz):
    """Was der Arbeitsbereich in der Stadtansicht braucht, um dir das Antworten zu ermöglichen."""
    import re
    nr = lambda url: int(m.group(1)) if (m := re.search(r"/issues/(\d+)", url or "")) else None
    ideen_nr = nr(werkstatt.get("bericht_url") or werkstatt.get("offener_bericht", ""))
    return {
        "repo": os.environ.get("GITHUB_REPOSITORY", ""),
        "kasse_issue": nr((kasse_info or {}).get("link", "")),
        "ideen_issue": ideen_nr,
        "ideen_fragen": (wz.get("berichte", {}).get(str(ideen_nr), {}) or {}).get("fragen", []) if ideen_nr else [],
        "briefkasten_issue": wz.get("briefkasten_issue"),
    }


def bauhof_lauf(cfg, nur_befehle=False):
    """Bauhof: übernimmt Projekte mit Go ("umsetzen") und verarbeitet deine Freigaben aus dem Briefkasten."""
    pfad = DATA / "werkstatt.json"
    wz = laden(pfad, {})
    befehle = wz.pop("bauhof_befehle", [])
    if befehle:
        speichern(pfad, wz)
    try:
        return bauhof.ausfuehren(cfg, BASIS, JETZT.date(), wz.get("projekte", []), befehle, nur_befehle=nur_befehle)
    except Exception as e:
        return {"status": f"Bauhof-Fehler: {e}", "meldungen": [], "heute": [], "projekte": []}


def regie_lauf(cfg, nur_eingang=False):
    """Regisseur: deine Nachrichten (aus dem Briefkasten mit "regie:") verarbeiten und die heutige Regie planen."""
    pfad = DATA / "werkstatt.json"
    wz = laden(pfad, {})
    eingang = wz.pop("regie_eingang", [])
    if eingang:
        speichern(pfad, wz)
    try:
        return regisseur.ausfuehren(cfg, BASIS, JETZT.date(), eingang, nur_eingang=nur_eingang)
    except Exception as e:
        return {"antworten": [f"Regisseur-Fehler: {e}"], "regie": None, "regiebuch": {}, "neue_vorschlaege": 0}


def projekte_ansicht(wz):
    """Deine Projekte für die Stadtansicht, mit Steckbrief."""
    aus = []
    for p in wz.get("projekte", []):
        pfad = BASIS / p.get("konzept", "")
        aus.append({k: p.get(k) for k in ("id", "titel", "status", "umsetzbarkeit", "kritiker", "kurzfassung", "eingang", "haupt", "zuletzt", "herkunft")}
                   | {"steckbrief": pfad.read_text(encoding="utf-8")[:8000] if p.get("konzept") and pfad.is_file() else ""})
    return aus


def main():
    DATA.mkdir(exist_ok=True)
    neustart_text = neustart.anwenden(DATA, JETZT.date())   # Tag 1: frische Kasse, Ideen bleiben
    if neustart_text:
        print(f"Neustart: {neustart_text}")
        if os.environ.get("DISCORD_WEBHOOK_URL"):
            try:
                requests.post(os.environ["DISCORD_WEBHOOK_URL"], json={"username": "Bürgermeister", "content": neustart_text[:1900]}, timeout=20)
            except Exception:
                pass
    if os.environ.get("STADT_MODUS") == "kurz":
        return kurzlauf()
    cfg = konfig()
    regeln = (BASIS / "regeln.md").read_text(encoding="utf-8")

    # Das gemeinsame Ziel: jeder Agent bekommt es mit auf den Weg
    ziel_setzen(cfg, ziel.stand(cfg, DATA, JETZT.date(), speichern=False))

    # Gedächtnis: schon gemeldete Angebote (7 Tage nicht erneut melden)
    gesehen = laden(DATA / "gesehen.json", {})
    grenze = (JETZT - timedelta(days=7)).date().isoformat()
    gesehen = {k: v for k, v in gesehen.items() if v >= grenze}
    schnell_gesehen = laden(DATA / "schnell_gesehen.json", {})   # schon von der Schnellsuche gemeldet
    gesehen_alle = {**schnell_gesehen, **gesehen}

    # 0) Kiosk: News des Tages (zuerst, damit die Kritiker sie kennen)
    news_info = news.holen(cfg, DATA, JETZT.date())
    print(f"Kiosk: {news_info['status']}")
    news_text = news.kontext(DATA)
    regeln_mit_news = regeln + (f"\n\nAKTUELLE POKÉMON-NEWS (z. B. Reprints beachten!):\n{news_text}" if news_text else "")

    # 0b) Qualität: Feedback einlesen, mit echten Verkäufen kalibrieren
    q = qualitaet.kontext(DATA, cfg)
    q.verkauft = jagd.verkauft_ref(DATA)   # echte Auktions-Endpreise aus der Schnellsuche
    cfg["_q"] = q
    fb = qualitaet.feedback_verarbeiten(q, DATA)
    try:
        q.kalibrieren(laden(DATA / "logbuch.json", []))
    except Exception as e:
        print(f"Kalibrierung übersprungen: {e}")
    print(f"Qualität: {q.status_text() or 'Standard-Gewichte'}" + (f" · neues Feedback: {len(fb['neu'])}" if fb.get("neu") else ""))

    # 1) Researcher
    preise = Preise(DATA)
    referenz = {}
    try:
        deals, bericht = researcher.recherchieren(EbayClient(), cfg, gesehen_alle, preise, referenz)
    except RuntimeError as e:  # z. B. eBay-Schlüssel fehlen
        deals, bericht = [], [{"karte": "alle", "fehler": str(e)}]
    deals = deals[: cfg["max_deals_pro_tag"] * 2]
    print(f"Researcher: {len(deals)} Kandidaten")

    # 1b) Jagd: Auktionen mit Maximalgebot + Cardmarket-Einkaufsliste (ohne KI)
    jagd_info = {"auktionen": [], "cardmarket": []}
    try:
        q.sprachfaktor_lernen(referenz, JETZT.date())
        ref_alle = jagd.referenz_speichern(DATA, referenz, JETZT.date())
        jagd_info["auktionen"], a_info = jagd.auktionen(EbayClient(), cfg, preise, ref_alle, gesehen_alle)
        jagd_info["cardmarket"], c_info = jagd.cardmarket_liste(cfg, ref_alle)
        print(f"Auktionshaus: {a_info['status']} · Einkäufer: {c_info['status']}")
        for a in jagd_info["auktionen"]:
            gesehen[a["id"]] = JETZT.date().isoformat()
        gestern = (JETZT - timedelta(days=1)).isoformat()
        jagd_info["verpasst"] = q.verpasst_top(3)
        jagd_info["feedback_link"] = fb.get("link", "")
        jagd_info["schnell_treffer"] = sum(1 for v in laden(DATA / "schnell_treffer.json", []) if v.get("zeit", "") >= gestern)
    except Exception as e:
        print(f"Jagd-Fehler: {e}")

    try:
        q.speichern()
    except Exception as e:
        print(f"Qualität nicht gespeichert: {e}")

    # 2) Kritiker
    deals, kritiker_info = kritiker.pruefen(deals, cfg, regeln_mit_news)
    print(f"Kritiker: {kritiker_info['status']}")

    # 2b) Markthalle: Sealed-Scout und Sealed-Kritiker
    try:
        sealed_angebote, sealed_info = sealed.scouten(cfg, gesehen)
        sealed_angebote = sealed.pruefen(cfg, sealed_angebote, news_text)
    except Exception as e:   # ein Gebäude darf nie den ganzen Tag lahmlegen
        sealed_angebote, sealed_info = [], {"status": f"Fehler: {e}", "termine": []}
    print(f"Markthalle: {sealed_info['status']}")

    # 3) Finanzchef: Antworten einlesen, Rückfragen zu neuen Deals stellen, vorläufiger Stand
    try:
        kasse_info = kasse.rueckfragen(cfg, BASIS, JETZT.date(), deals + sealed_angebote)
    except Exception as e:
        kasse_info = {"eingetragen": [], "unklar": [], "offen": [], "link": "", "fehler": str(e)}
    print(f"Finanzchef: {len(kasse_info['eingetragen'])} Buchungen, {len(kasse_info['offen'])} offene Rückfragen")
    # 3b) Verkäufer: Angebote für neue Käufe vorbereiten
    try:
        verkauf_info = verkaeufer.ausfuehren(cfg, BASIS, JETZT.date(), preise)
    except Exception as e:
        verkauf_info = {"neu": [], "erinnerungen": [], "verkauft": [], "offen": 0, "halten": 0, "artikel": [], "fehler": str(e)}
    print(f"Verkäufer: {len(verkauf_info['neu'])} neue Angebote vorbereitet, {verkauf_info['offen']} offen")
    try:
        preise.speichern()
    except Exception as e:
        print(f"Preis-Cache nicht gespeichert: {e}")
    start = kasse.startkapital(cfg, DATA)
    fin = finanzen.stand(DATA, start, JETZT.date())

    # 3c) Kiosk-Chancen: aus den News Geschäfte/Investments/Ideen ableiten und kritisch prüfen
    try:
        news_info["chancen_info"] = chancen.finden(cfg, DATA, JETZT.date(), news_info, fin, [m["name"] for m in cfg["merkliste"]])
    except Exception as e:
        news_info["chancen_info"] = {"status": f"Chancen-Fehler: {e}", "chancen": [], "archiv": []}
    print(f"Chancen: {news_info['chancen_info']['status']}")

    # 4) Logbuch fortschreiben (Grundlage fürs Lernen)
    logbuch = laden(DATA / "logbuch.json", [])
    logbuch = [t for t in logbuch if t.get("datum") != JETZT.date().isoformat()]
    logbuch.append({
        "datum": JETZT.date().isoformat(),
        "zeit": JETZT.strftime("%H:%M"),
        "deals": [{k: v for k, v in d.items() if k not in ("vergleichstitel", "preis_daten")} for d in deals],
        "bericht": bericht,
        "kritiker": kritiker_info.get("status"),
        "kasse": fin["kasse"],
        "sealed": sealed_angebote,
    })
    logbuch = logbuch[-60:]

    # 5) Lernrunde (einmal pro Woche)
    lern_text = None
    if JETZT.weekday() == cfg.get("lernrunde_wochentag", 6):
        try:
            lern_text = lernrunde.ausfuehren(cfg, regeln, logbuch, fin)
        except Exception as e:
            print(f"Lernrunde fehlgeschlagen: {e}")
        if lern_text:
            (DATA / "regel_vorschlaege.md").write_text(
                f"# Regelvorschläge vom {JETZT.date().isoformat()}\n\n{lern_text}\n", encoding="utf-8"
            )
    lern_alt = (DATA / "regel_vorschlaege.md")
    lern_anzeige = lern_text or (lern_alt.read_text(encoding="utf-8") if lern_alt.exists() else "")

    # 6) Ideenwerkstatt
    url = dashboard_url()
    werkstatt = ideenwerkstatt.ausfuehren(cfg, BASIS, JETZT.date(), url)
    print(f"Ideenwerkstatt: {werkstatt['status']}")
    bau = bauhof_lauf(cfg)
    werkstatt["bauhof"] = bau
    print(f"Bauhof: {bau['status']}")

    # 7) Finanzchef bucht, was die Stadt heute gekostet hat, und rechnet neu
    heute_kosten = kasse.kosten_buchen(cfg, DATA, JETZT.date())
    fin = finanzen.stand(DATA, start, JETZT.date())
    fin["stadtkosten_heute"] = heute_kosten
    fin["rueckfragen"] = kasse_info
    logbuch[-1]["kasse"] = fin["kasse"]
    fin["prognose"] = prognose.erstellen(cfg, DATA, logbuch, fin, JETZT.date())
    fin["ziel"] = ziel.stand(cfg, DATA, JETZT.date(), fin["prognose"])
    ziel_setzen(cfg, fin["ziel"])
    print("Ziel:", ziel.kurzzeile(fin["ziel"]))

    # 7b) Lernbericht der Qualität (alle paar Tage)
    try:
        q.zaehlen(deals)
        jagd_info["lernbericht"] = q.lernbericht(JETZT.date())
        q.speichern()
    except Exception as e:
        print(f"Lernbericht übersprungen: {e}")

    # 8) Bürgermeister
    briefing = buergermeister.senden(cfg, deals, fin, bericht, url, lern_text, werkstatt, sealed_angebote, verkauf_info, news_info, jagd_info)

    wz = json.loads((DATA / "werkstatt.json").read_text(encoding="utf-8")) if (DATA / "werkstatt.json").exists() else {}

    # 8b) Studio: Reel des Tages
    scfg = cfg.get("studio", {})
    studio_info = {"status": "heute kein Reel"}
    regie_info = regie_lauf(cfg)
    regie_zeilen = [f"🎬 Regisseur: {a}" for a in regie_info.get("antworten", [])]
    if regie_info.get("neue_vorschlaege"):
        regie_zeilen.append(f"🎬 Regisseur: {regie_info['neue_vorschlaege']} neue Format-Idee(n) – siehe Studio in der Stadtansicht")
    if regie_zeilen and os.environ.get("DISCORD_WEBHOOK_URL"):
        try:
            requests.post(os.environ["DISCORD_WEBHOOK_URL"], json={"username": "Studio", "content": "\n".join(regie_zeilen)[:1900]}, timeout=20)
        except Exception:
            pass
    if scfg.get("aktiv", True) and (scfg.get("taeglich", True) or JETZT.weekday() == scfg.get("wochentag", 6)):
        try:
            tag_nr, probe = regisseur.tag_nummer(regisseur._laden(DATA / "regie.json"), JETZT.date(), len(logbuch))
            reel_daten = studio.daten_sammeln(cfg, deals, bericht, sealed_angebote, wz, fin, verkauf_info, JETZT.strftime("%d.%m.%Y"),
                                              news_info, kasse_info, DATA, tag_nr,
                                              verpasst=(jagd_info.get("verpasst") or [None])[0],
                                              tag_eins=regisseur._laden(DATA / "regie.json").get("tag_eins"))
            reel_daten["_probe"] = probe
            reel_daten["_data"] = DATA
            reel_daten["_regie"] = regie_info.get("regie")
            studio.regie_anwenden(reel_daten)
            pfad, text, status = studio.erzeugen(cfg, reel_daten, BASIS / "docs" / "reel.mp4", BASIS / "modelle")
            studio_info = {"status": status, "bildunterschrift": text, "datei": "reel.mp4" if pfad else ""}
            if pfad:
                regisseur.gesendet(BASIS, regie_info.get("regie"), reel_daten.get("_titel"), JETZT.date())
                r = regie_info.get("regie") or {}
                studio_info["regie"] = ("Dein Wunsch" if r.get("art") == "wunsch" else
                                        f"{r.get('format')} – Folge {r.get('folge')}" + (" (Pilot)" if r.get("art") == "pilot" else "")
                                        if r.get("art") in ("format", "pilot") else "Standard-Tagesvideo") + (f": „{reel_daten['_titel']}“" if reel_daten.get("_titel") else "")
                status += f" · Regie: {studio_info['regie']}"
                studio_info["status"] = status
            if pfad and not os.environ.get("GITHUB_ACTIONS"):  # auf dem PC zusätzlich archivieren
                (BASIS / "studio").mkdir(exist_ok=True)
                shutil.copy(pfad, BASIS / "studio" / f"reel_{JETZT.date().isoformat()}.mp4")
                (BASIS / "studio" / f"reel_{JETZT.date().isoformat()}.txt").write_text(text, encoding="utf-8")
            if pfad and os.environ.get("DISCORD_WEBHOOK_URL"):
                studio_info["status"] += " · " + studio.an_discord(os.environ["DISCORD_WEBHOOK_URL"], pfad, text, reel_daten.get("_probe"))
        except Exception as e:
            studio_info = {"status": f"Studio-Fehler: {e}"}
    print(f"Studio: {studio_info['status']}")
    studio_info["regiebuch"] = regisseur.ansicht(regisseur._laden(DATA / "regie.json"), JETZT.date())
    clipmod.vorschau(BASIS, BASIS / "docs")
    studio_info["clips"] = clipmod.liste(BASIS)
    studio_info["antworten"] = regie_info.get("antworten", [])
    studio_info["neue_vorschlaege"] = regie_info.get("neue_vorschlaege", 0)

    # 9) Stadtansicht bauen (Daten auch speichern, damit der Kurzlauf sie aktualisieren kann)
    ansicht = {
        "stadt": cfg["stadt_name"],
        "stand": JETZT.strftime("%d.%m.%Y %H:%M"),
        "deals": logbuch[-1]["deals"],
        "bericht": bericht,
        "jagd": {   # Auktionen, Cardmarket-Liste, Knapp verpasst, Schnellsuche – auch in der Stadtansicht
            "auktionen": [{k: a.get(k) for k in ("karte", "titel", "url", "bild", "preis", "versand", "gebote", "ende", "max_gebot",
                                                  "gewinn_bei_max", "einstellen_fuer", "urteil", "warnungen", "qualitaet", "code",
                                                  "bild_referenz", "set_bestaetigt")} for a in jagd_info.get("auktionen", [])],
            "cardmarket": jagd_info.get("cardmarket", []),
            "verpasst": jagd_info.get("verpasst", []),
            "schnell": laden(DATA / "schnell_treffer.json", [])[-15:][::-1],
            "lernbericht": jagd_info.get("lernbericht") or "",
            "feedback_link": jagd_info.get("feedback_link", ""),
        },
        "kritiker": kritiker_info.get("status"),
        "finanzen": fin,
        "briefing": briefing,
        "lernrunde": lern_anzeige,
        "regeln": regeln,
        "merkliste": [m["name"] for m in cfg["merkliste"]],
        "merkliste_extra": laden(DATA / "merkliste_extra.json", []),
        "verkauf": verkauf_info,
        "studio": studio_info,
        "news": news_info,
        "welt": welt3d.fuer_browser(),
        "sealed": {"angebote": sealed_angebote, "status": sealed_info.get("status"), "termine": sealed_info.get("termine", []),
                   "verlauf": [s for t in logbuch[-14:-1] for s in t.get("sealed", []) if s.get("urteil") != "NOGO"][-20:]},
        "werkstatt": {
            "projekt": cfg.get("ideenwerkstatt", {}).get("projekt", ""),
            "status": werkstatt.get("status", ""),
            "konzept": (BASIS / "ideen" / "konzept.md").read_text(encoding="utf-8"),
            "entscheidungen": (BASIS / "ideen" / "entscheidungen.md").read_text(encoding="utf-8"),
            "tage": wz.get("tage", [])[-7:],
            "parkplatz": [i for i in wz.get("parkplatz", []) if not i.get("projekt")][-60:],
            "stimmen": wz.get("stimmen", {}),
            "bericht_url": werkstatt.get("bericht_url") or werkstatt.get("offener_bericht", ""),
            "offen": bool(werkstatt.get("offener_bericht")),
            "projekte": projekte_ansicht(wz),
        },
        "bauhof": bau,
        "verlauf": [
            {
                "datum": t["datum"],
                "deals": len(t["deals"]),
                "go": sum(1 for d in t["deals"] if d.get("urteil") == "GO"),
                "gewinn": round(sum(d["gewinn_erwartet"] for d in t["deals"] if d.get("urteil") in ("GO", "PRÜFEN")), 2),
                "kasse": t.get("kasse"),
            }
            for t in logbuch[-30:]
        ],
        "github": github_daten(kasse_info, werkstatt, wz),
    }
    speichern(DATA / "dashboard.json", {k: v for k, v in ansicht.items() if k != "welt"})
    dashboard.bauen(BASIS / "docs" / "index.html", ansicht)

    for d in deals + sealed_angebote:
        gesehen[d["id"]] = JETZT.date().isoformat()
    speichern(DATA / "gesehen.json", gesehen)
    speichern(DATA / "logbuch.json", logbuch)
    ziel.feier_erledigt(DATA)
    print("Fertig.")


def kurzlauf():
    """Schneller Lauf (1–2 Minuten): nur deine Antworten aus der Stadtansicht / GitHub einarbeiten.
    Kein Suchen, keine News, kein Reel – Kasse, Verkäufer, Ideen-Antworten, Finanzen und Stadtansicht."""
    DATA.mkdir(exist_ok=True)
    cfg = konfig()
    kasse_info = kasse.rueckfragen(cfg, BASIS, JETZT.date(), [])
    verkauf_info = verkaeufer.ausfuehren(cfg, BASIS, JETZT.date(), Preise(DATA))
    werkstatt = ideenwerkstatt.ausfuehren(cfg, BASIS, JETZT.date(), dashboard_url(), nur_antworten=True)
    bau = bauhof_lauf(cfg, nur_befehle=True)
    regie = regie_lauf(cfg, nur_eingang=True)
    start = kasse.startkapital(cfg, DATA)
    heute_kosten = kasse.kosten_buchen(cfg, DATA, JETZT.date())
    fin = finanzen.stand(DATA, start, JETZT.date())
    fin["stadtkosten_heute"] = heute_kosten
    fin["rueckfragen"] = kasse_info
    fin["prognose"] = prognose.erstellen(cfg, DATA, laden(DATA / "logbuch.json", []), fin, JETZT.date())
    fin["ziel"] = ziel.stand(cfg, DATA, JETZT.date(), fin["prognose"])
    wz = laden(DATA / "werkstatt.json", {})

    ansicht = laden(DATA / "dashboard.json", {}) or {"stadt": cfg["stadt_name"], "deals": [], "bericht": []}
    alt_werkstatt = ansicht.get("werkstatt", {})
    ansicht.update({
        "stand": JETZT.strftime("%d.%m.%Y %H:%M") + " (Kurzlauf)",
        "finanzen": fin,
        "verkauf": verkauf_info,
        "merkliste": [m["name"] for m in cfg["merkliste"]],
        "merkliste_extra": laden(DATA / "merkliste_extra.json", []),
        "werkstatt": {**alt_werkstatt,
                      "entscheidungen": (BASIS / "ideen" / "entscheidungen.md").read_text(encoding="utf-8"),
                      "bericht_url": werkstatt.get("offener_bericht", ""), "offen": bool(werkstatt.get("offener_bericht")),
                      "projekte": projekte_ansicht(wz),
                      "parkplatz": [i for i in wz.get("parkplatz", []) if not i.get("projekt")][-60:],
                      "stimmen": wz.get("stimmen", {})},
        "github": github_daten(kasse_info, werkstatt, wz),
        "bauhof": bau,
    })
    ansicht.setdefault("studio", {})
    ansicht["studio"]["regiebuch"] = regie.get("regiebuch", {})
    clipmod.vorschau(BASIS, BASIS / "docs")
    ansicht["studio"]["clips"] = clipmod.liste(BASIS)
    ansicht["studio"]["antworten"] = regie.get("antworten", [])
    speichern(DATA / "dashboard.json", ansicht)
    dashboard.bauen(BASIS / "docs" / "index.html", {**ansicht, "welt": welt3d.fuer_browser()})

    zeilen = []
    feier = ziel.feier_text(fin["ziel"], cfg["stadt_name"])
    if feier:
        zeilen.append(feier)
    if kasse_info["eingetragen"]:
        zeilen.append(f"✍️ Finanzchef: {len(kasse_info['eingetragen'])} Buchung(en) eingetragen")
        zeilen.append(ziel.kurzzeile(fin["ziel"]))
    if kasse_info.get("unklar"):
        zeilen.append("❓ Finanzchef hat etwas nicht verstanden – bitte mit Betrag nochmal schreiben")
    for a in verkauf_info.get("neu", []):
        e = a.get("empfehlung") or {}
        if e:
            zeilen.append(f"🏷️ Verkäufer: {a['karte']} → {e['plattform']} für {e['preis']:.2f} € (nicht unter {e['nicht_unter']:.2f} €)")
    if werkstatt.get("neue_antworten"):
        zeilen.append("💡 Ideenwerkstatt: deine Antwort ist übernommen")
    if werkstatt.get("neue_ideen"):
        zeilen.append("📬 Ideen-Briefkasten: " + ", ".join(werkstatt["neue_ideen"]) + " – Erstanalyse beim nächsten Tageslauf")
    for m in werkstatt.get("befehle", []):
        zeilen.append(f"📬 {m}")
    zeilen += bau.get("meldungen", [])
    zeilen += [f"🎬 Regisseur: {a}" for a in regie.get("antworten", [])]
    if zeilen and os.environ.get("DISCORD_WEBHOOK_URL"):
        import requests
        requests.post(os.environ["DISCORD_WEBHOOK_URL"], json={"username": "Bürgermeister", "content": "⚡ **Kurzlauf**\n" + "\n".join(zeilen)}, timeout=30)
    print("Kurzlauf fertig:", "; ".join(zeilen) or "nichts Neues")


if __name__ == "__main__":
    main()
