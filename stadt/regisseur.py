"""Regisseur im Studio: plant, WAS für ein Video heute entsteht.

Du gibst ihm Formate, Reel-Reihen, Anweisungen und Wünsche – in der Stadtansicht (Studio → "An den Regisseur"),
als Kommentar "regie: ..." im Ideen-Briefkasten oder am PC in studio/regie.md.
Er versteht daraus:
  - Formate / Reihen     z. B. "Reihe 'Deal oder kein Deal': der Kritiker zerlegt jeden Freitag einen Deal, 10 Folgen"
  - Daueranweisungen     z. B. "Hook immer als Frage", "nie länger als 60 Sekunden reden", "Ton: trocken-witzig"
  - Wünsche fürs nächste Video  z. B. "morgen bitte über den Kiosk"
  - Befehle              z. B. "Reihe X pausieren / fortsetzen / löschen", "Vorschlag V2 übernehmen"
Jeden Tag wählt er das Format (Wunsch > fällige Reihe > Pilotfolge eigener Idee > Standard) und gibt dem Autor
eine Regie-Anweisung mit. Einmal pro Woche entwickelt er eigene Format-Ideen (als Vorschlag, ggf. mit Pilotfolge).
Feste Regeln bleiben immer: Deine Ideen/Projekte sind geheim, keine erfundenen Zahlen, keine Gewinnversprechen.
"""
import json
import re
from datetime import date
from pathlib import Path

from . import claude, clips as clipmod

SZENEN_ERLAUBT = ["hook", "update", "news", "researcher", "kritiker", "deal", "verpasst", "geschichte", "sealed", "outro"]

EINGANG = """Du bist der Regisseur im Studio einer KI-Agenten-Stadt (tägliche Hochkant-Reels, 3D-Stadt, Sprecherstimme).
Der Besitzer schickt dir eine Nachricht. Mach daraus Änderungen an deinem Regiebuch. Eine Nachricht kann mehrere Dinge enthalten.
Arten:
- "format": neues Format oder neue Reel-Reihe (Name, Idee, Regeln, Anzahl Folgen (0 = offen), Rhythmus in Tagen
  (1 = täglich, 7 = wöchentlich), optional Szenen-Auswahl aus: hook, update, news, researcher, kritiker, deal, geschichte, sealed, outro)
- "format_aendern": bestehendes Format ändern (Name muss passen)
- "anweisung": dauerhafte Regel für alle Videos
- "anweisung_weg": eine bestehende Daueranweisung streichen (Text wie im Regiebuch)
- "wunsch": einmaliger Wunsch fürs nächste Video
- "befehl": {"aktion":"pausieren|fortsetzen|loeschen","format":"Name"}
- "uebernehmen": einen Vorschlag des Regisseurs übernehmen ({"vorschlag":"V2"})
- "clip": eine echte Aufnahme aus VERFÜGBARE CLIPS einsetzen: {"datei":"genauer Dateiname","szene":"hook|update|news|researcher|kritiker|deal|geschichte|sealed|outro",
  "sekunden":3 (wie lange am Anfang der Szene, 0 = ganze Szene),"wann":"naechstes|immer|format","format":"Name (nur bei wann=format)","beschreibung":"was man sieht, falls genannt"}
  Nimm nur Dateien, die es gibt. Fehlt eine Datei, sag das in der Antwort.
- "clip_weg": Clip-Regel entfernen ({"datei":"..."})
- "plan": Eintrag im Videoplan für einen bestimmten Tag: {"datum":"YYYY-MM-DD","text":"worum es gehen soll","format":"Name einer Reihe oder leer"}.
  Wochentage ("Freitag") rechnest du mit HEUTE in ein Datum um. Bittet der Besitzer um einen Videoplan / Redaktionsplan,
  erstelle für die genannten Tage (sonst die nächsten 7) je einen "plan"-Eintrag mit konkretem Thema, passend zu den Reihen.
- "plan_weg": Plan-Eintrag eines Tages löschen ({"datum":"YYYY-MM-DD"})
- "neustart": Die Serie startet neu bei Tag 1 ({"datum":"YYYY-MM-DD"}, Standard: morgen). Bis dahin sind alle Reels nur Probe.
Gib eine kurze, freundliche Antwort als Regisseur (1-2 Sätze, du-Form). Wenn etwas gegen die festen Regeln verstößt
(Ideen/Projekte des Besitzers verraten, Zahlen erfinden, Gewinne versprechen, reale Personen nachmachen), übernimm diesen Teil nicht
und sag das kurz.
Antworte NUR mit JSON:
{"aenderungen":[{"art":"format","format":{"name":"...","idee":"...","regeln":"...","folgen":10,"rhythmus_tage":7,"szenen":[]}},
 {"art":"anweisung","text":"..."},{"art":"wunsch","text":"..."},{"art":"befehl","aktion":"pausieren","format":"..."},
 {"art":"uebernehmen","vorschlag":"V1"},{"art":"clip","datei":"hook_booster.mp4","szene":"hook","sekunden":3,"wann":"naechstes"},
 {"art":"plan","datum":"2027-01-08","text":"Kritiker zerlegt den Deal der Woche","format":"Deal oder kein Deal"},{"art":"neustart","datum":"2027-01-01"}],
 "antwort":"..."}"""

IDEEN = """Du bist der kreative Regisseur im Studio einer KI-Agenten-Stadt. Die Stadt macht täglich ein Hochkant-Reel
(ca. 60 Sekunden, 3D-Stadt, Sprecherstimme, Untertitel). Inhalt: was die Agenten der Stadt tun – Pokémon-Karten-Deals,
Kritiker, Finanzen, News, Geschichten aus der Stadt. Die Ideen und Projekte des Besitzers sind GEHEIM und kein Thema.
Entwickle 2 neue, starke Formate oder Reel-Reihen, die Zuschauer binden (wiederkehrend, klarer Wiedererkennungswert,
Serienspannung, Mitmachen in den Kommentaren). Nicht wiederholen, was es schon gibt. Nur mit den Szenen umsetzbar:
hook, update, news, researcher, kritiker, deal, geschichte, sealed, outro.
Antworte NUR mit JSON:
{"vorschlaege":[{"name":"...","idee":"2-3 Sätze","regeln":"wie jede Folge aufgebaut ist","folgen":8,"rhythmus_tage":7,
 "szenen":["hook","..."],"warum":"1 Satz, warum das Reichweite bringt"}]}"""


def _laden(pfad):
    try:
        return json.loads(Path(pfad).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {"formate": [], "anweisungen": [], "wuensche": [], "vorschlaege": [], "verlauf": [], "antworten": [], "clips": []}


def _speichern(pfad, z):
    Path(pfad).parent.mkdir(exist_ok=True)
    Path(pfad).write_text(json.dumps(z, ensure_ascii=False, indent=1), encoding="utf-8")


def _szenen(liste):
    s = [x for x in (liste or []) if x in SZENEN_ERLAUBT]
    if not s:
        return []
    if "hook" not in s:
        s.insert(0, "hook")
    if "outro" not in s:
        s.append("outro")
    return list(dict.fromkeys(s))


def _format(f, herkunft, nr):
    return {"id": f"F{nr}", "name": str(f.get("name", "Format"))[:60], "idee": str(f.get("idee", ""))[:800],
            "regeln": str(f.get("regeln", ""))[:800], "folgen": int(f.get("folgen") or 0),
            "rhythmus_tage": max(1, min(30, int(f.get("rhythmus_tage") or 7))), "szenen": _szenen(f.get("szenen")),
            "status": "aktiv", "herkunft": herkunft, "gesendet": 0, "zuletzt": ""}


def _finde(z, name):
    name = (name or "").strip().lower()
    for f in z["formate"]:
        if name in (f["id"].lower(), f["name"].lower()) or (name and name in f["name"].lower()):
            return f
    return None


def eingang_lesen(basis):
    """Lokaler Briefkasten für den PC-Betrieb: studio/regie.md."""
    pfad = Path(basis) / "studio" / "regie.md"
    vorlage = ("<!--\nAn den Regisseur: Schreib UNTER diese Box Formate, Reel-Reihen, Anweisungen oder Wünsche.\n"
               "Mehrere Nachrichten trennst du mit einer Zeile, auf der nur --- steht.\n-->\n")
    texte = []
    if pfad.exists():
        inhalt = pfad.read_text(encoding="utf-8").split("-->")[-1].strip()
        texte = [t.strip() for t in inhalt.split("\n---\n") if t.strip()]
    if texte or not pfad.exists():
        pfad.parent.mkdir(exist_ok=True)
        pfad.write_text(vorlage, encoding="utf-8")
    return texte


def verarbeiten(cfg, z, nachrichten, heute, basis=None):
    """Deine Nachrichten ins Regiebuch übernehmen. Gibt Antworten zurück."""
    rcfg = (cfg.get("studio") or {}).get("regisseur", {}) or {}
    antworten = []
    for text in nachrichten:
        text = text.strip()
        for p in ("regie:", "video:", "regisseur:"):
            if text.lower().startswith(p):
                text = text[len(p):].strip()
        if not text:
            continue
        if re.match(r"^\s*neustart\b", text, re.I):   # Knopf in der Stadtansicht – ohne KI verstehen
            m = re.search(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", text)
            try:
                d = date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else date.fromordinal(heute.toordinal() + 1)
            except ValueError:
                d = date.fromordinal(heute.toordinal() + 1)
            z["tag_eins"] = max(d, date.fromordinal(heute.toordinal() + 1)).isoformat()
            antworten.append(f"Neustart steht: Am {date.fromisoformat(z['tag_eins']):%d.%m.%Y} ist Tag 1, alle Reihen beginnen bei Folge 1. "
                             "Bis dahin sind die Reels Probe.")
            continue
        if not claude.verfuegbar():
            z["wuensche"].append({"datum": heute.isoformat(), "text": text[:600]})
            antworten.append("Notiert als Wunsch fürs nächste Video (ohne Claude kann ich es nicht genauer einordnen).")
            continue
        try:
            a, _ = claude.frage(rcfg.get("modell", "claude-sonnet-5-5"), EINGANG,
                                f"HEUTE: {heute.isoformat()} ({WOCHENTAGE[heute.weekday()]})\n"
                                f"REGIEBUCH JETZT:\n{json.dumps(ansicht(z, heute), ensure_ascii=False)[:6000]}\n\n"
                                f"VERFÜGBARE CLIPS: {json.dumps(clipmod.liste(basis) if basis else [], ensure_ascii=False)}\n\n"
                                f"NACHRICHT DES BESITZERS:\n{text[:3000]}",
                                max_tokens=1500, ziel=None)
            erg = claude.json_aus(a)
            erg = erg if isinstance(erg, dict) else {"aenderungen": erg}
        except Exception as e:
            z["wuensche"].append({"datum": heute.isoformat(), "text": text[:600]})
            antworten.append(f"Als Wunsch notiert (Regisseur nicht erreichbar: {e}).")
            continue
        for ae in erg.get("aenderungen", []):
            art = ae.get("art")
            if art == "format" and isinstance(ae.get("format"), dict):
                z["formate"].append(_format(ae["format"], "du", len(z["formate"]) + 1))
            elif art == "format_aendern" and isinstance(ae.get("format"), dict):
                f = _finde(z, ae["format"].get("name"))
                if f:
                    neu = _format(ae["format"], f["herkunft"], 0)
                    for k in ("idee", "regeln", "folgen", "rhythmus_tage", "szenen"):
                        if ae["format"].get(k) not in (None, "", []):
                            f[k] = neu[k]
            elif art == "anweisung" and ae.get("text"):
                z["anweisungen"].append(str(ae["text"])[:300])
            elif art == "anweisung_weg" and ae.get("text"):
                z["anweisungen"] = [x for x in z["anweisungen"] if x.strip().lower() != str(ae["text"]).strip().lower()]
            elif art == "wunsch" and ae.get("text"):
                z["wuensche"].append({"datum": heute.isoformat(), "text": str(ae["text"])[:600]})
            elif art == "befehl":
                f = _finde(z, ae.get("format"))
                if f:
                    if ae.get("aktion") == "loeschen":
                        z["formate"].remove(f)
                    else:
                        f["status"] = "pausiert" if ae.get("aktion") == "pausieren" else "aktiv"
            elif art == "clip" and ae.get("datei"):
                pfad, c = clipmod.finden(basis, ae["datei"]) if basis else (None, None)
                if not c:
                    antworten.append(f"Die Datei „{ae['datei']}“ finde ich nicht im Clip-Ordner.")
                    continue
                szene = ae.get("szene") if ae.get("szene") in SZENEN_ERLAUBT else "hook"
                wann = ae.get("wann") if ae.get("wann") in ("naechstes", "immer", "format") else "naechstes"
                z["clips"] = [r for r in z["clips"] if not (r["datei"] == c["name"] and r["szene"] == szene and r["wann"] == wann)]
                z["clips"].append({"datei": c["name"], "szene": szene, "sekunden": max(0.0, min(30.0, float(ae.get("sekunden") or 0))),
                                   "wann": wann, "format": str(ae.get("format", ""))[:60] if wann == "format" else "",
                                   "beschreibung": str(ae.get("beschreibung", ""))[:200]})
            elif art == "clip_weg" and ae.get("datei"):
                z["clips"] = [r for r in z["clips"] if r["datei"].lower() != str(ae["datei"]).lower()
                              and Path(r["datei"]).stem.lower() != Path(str(ae["datei"])).stem.lower()]
            elif art == "plan" and ae.get("datum") and ae.get("text"):
                try:
                    d = date.fromisoformat(str(ae["datum"])[:10])
                except ValueError:
                    continue
                if d >= heute:
                    z["plan"] = [p for p in z.get("plan", []) if p["datum"] != d.isoformat()]
                    z["plan"].append({"datum": d.isoformat(), "text": str(ae["text"])[:300], "format": str(ae.get("format") or "")[:60]})
                    z["plan"].sort(key=lambda p: p["datum"])
            elif art == "plan_weg" and ae.get("datum"):
                z["plan"] = [p for p in z.get("plan", []) if p["datum"] != str(ae["datum"])[:10]]
            elif art == "neustart":
                try:
                    d = date.fromisoformat(str(ae.get("datum") or "")[:10])
                except ValueError:
                    d = date.fromordinal(heute.toordinal() + 1)
                z["tag_eins"] = max(d, heute).isoformat()
                antworten.append(f"Neustart steht: Am {date.fromisoformat(z['tag_eins']):%d.%m.%Y} ist Tag 1. Bis dahin sind alle Reels Probe.")
            elif art == "uebernehmen":
                v = next((v for v in z["vorschlaege"] if v["id"] == str(ae.get("vorschlag", "")).upper()), None)
                if v:
                    f = _format(v, "regisseur", len(z["formate"]) + 1)
                    z["formate"].append(f)
                    v["status"] = "übernommen"
        if erg.get("antwort"):
            antworten.append(str(erg["antwort"])[:400])
    z["anweisungen"] = list(dict.fromkeys(z["anweisungen"]))[-20:]
    z["antworten"] = (z.get("antworten", []) + [{"datum": heute.isoformat(), "text": t} for t in antworten])[-10:]
    return antworten


def eigene_ideen(cfg, z, heute):
    """Einmal pro Woche: neue Format-Ideen des Regisseurs (als Vorschlag, auf Wunsch mit Pilotfolge)."""
    rcfg = (cfg.get("studio") or {}).get("regisseur", {}) or {}
    letzte = max([v["datum"] for v in z["vorschlaege"]] or ["2000-01-01"])
    if (heute - date.fromisoformat(letzte)).days < int(rcfg.get("ideen_alle_tage", 7)) or not claude.verfuegbar():
        return 0
    try:
        a, _ = claude.frage(rcfg.get("modell", "claude-sonnet-5-5"), IDEEN,
                            f"SCHON VORHANDEN: {json.dumps([f['name'] for f in z['formate']] + [v['name'] for v in z['vorschlaege']], ensure_ascii=False)}\n"
                            f"DAUERANWEISUNGEN DES BESITZERS: {json.dumps(z['anweisungen'], ensure_ascii=False)}",
                            max_tokens=1800, temperatur=1.0, ziel=None)
        neu = claude.json_aus(a).get("vorschlaege", [])[:2]
    except Exception:
        return 0
    for v in neu:
        nr = len(z["vorschlaege"]) + 1
        z["vorschlaege"].append({"id": f"V{nr}", "datum": heute.isoformat(), "name": str(v.get("name", ""))[:60],
                                 "idee": str(v.get("idee", ""))[:600], "regeln": str(v.get("regeln", ""))[:600],
                                 "folgen": int(v.get("folgen") or 0), "rhythmus_tage": int(v.get("rhythmus_tage") or 7),
                                 "szenen": _szenen(v.get("szenen")), "warum": str(v.get("warum", ""))[:300],
                                 "status": "pilot" if rcfg.get("pilotfolgen", True) else "vorschlag"})
    return len(neu)


WOCHENTAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


def tag_nummer(z, heute, standard):
    """Folgen-Tag fürs Video. Mit Neustart: Tag 1 = tag_eins. Vorher (oder ohne Neustart): Probe."""
    if z.get("tag_eins"):
        t1 = date.fromisoformat(z["tag_eins"])
        if heute >= t1:
            return (heute - t1).days + 1, False
        return max(0, (heute - t1).days + 1), True   # vor dem Start: Tag 0 (Probe)
    return standard, True


def planen(z, heute):
    """Heutige Regie: Videoplan für heute > Wunsch > fällige Reihe (deine zuerst) > Pilotfolge > Standard."""
    regie = {"anweisungen": z["anweisungen"][-12:]}
    eintrag = next((p for p in z.get("plan", []) if p["datum"] == heute.isoformat()), None)
    if eintrag:
        f = _finde(z, eintrag.get("format")) if eintrag.get("format") else None
        if f:
            regie.update({"art": "format", "format_id": f["id"], "format": f["name"], "idee": f["idee"], "regeln": f["regeln"],
                          "folge": f["gesendet"] + 1, "folgen_gesamt": f["folgen"] or None, "szenen": f["szenen"],
                          "thema_heute": eintrag["text"],
                          "bisherige_folgen": [v.get("titel") for v in z["verlauf"] if v.get("format_id") == f["id"]][-6:]})
        else:
            regie.update({"art": "wunsch", "wunsch": eintrag["text"]})
        regie["aus_plan"] = True
        return regie
    if z["wuensche"]:
        w = z["wuensche"].pop(0)
        regie.update({"art": "wunsch", "wunsch": w["text"]})
        return regie
    faellig = []
    for f in z["formate"]:
        if f["status"] != "aktiv" or (f["folgen"] and f["gesendet"] >= f["folgen"]):
            continue
        tage = (heute - date.fromisoformat(f["zuletzt"])).days if f["zuletzt"] else 999
        if tage >= f["rhythmus_tage"]:
            faellig.append((0 if f["herkunft"] == "du" else 1, -tage, f))
    if faellig:
        f = sorted(faellig, key=lambda x: (x[0], x[1]))[0][2]
        regie.update({"art": "format", "format_id": f["id"], "format": f["name"], "idee": f["idee"], "regeln": f["regeln"],
                      "folge": f["gesendet"] + 1, "folgen_gesamt": f["folgen"] or None, "szenen": f["szenen"],
                      "bisherige_folgen": [v.get("titel") for v in z["verlauf"] if v.get("format_id") == f["id"]][-6:]})
        return regie
    pilot = next((v for v in z["vorschlaege"] if v["status"] == "pilot"), None)
    if pilot:
        regie.update({"art": "pilot", "vorschlag_id": pilot["id"], "format": pilot["name"], "idee": pilot["idee"],
                      "regeln": pilot["regeln"], "folge": 1, "szenen": pilot["szenen"]})
        return regie
    regie["art"] = "standard"
    return regie


def ausfuehren(cfg, basis, heute: date, nachrichten=(), nur_eingang=False):
    """Nachrichten verarbeiten, ggf. eigene Ideen, und die Regie für heute planen."""
    pfad = Path(basis) / "data" / "regie.json"
    z = _laden(pfad)
    for k in ("formate", "anweisungen", "wuensche", "vorschlaege", "verlauf", "antworten", "clips", "plan"):
        z.setdefault(k, [])
    if z.get("tag_eins") == heute.isoformat() and z.get("neustart_erledigt") != heute.isoformat():
        _neustart_anwenden(z)   # Tag 1: Reihen fangen wieder bei Folge 1 an, Probe-Verlauf wird archiviert
        z["neustart_erledigt"] = heute.isoformat()
    nachrichten = list(nachrichten) + eingang_lesen(basis)
    antworten = verarbeiten(cfg, z, nachrichten, heute, basis) if nachrichten else []
    info = {"antworten": antworten, "neue_vorschlaege": 0, "regie": None}
    if not nur_eingang and (cfg.get("studio") or {}).get("regisseur", {}).get("aktiv", True):
        info["neue_vorschlaege"] = eigene_ideen(cfg, z, heute)
        info["regie"] = planen(z, heute)
        info["regie"]["clips"] = clips_fuer(z, info["regie"], basis)
    z["plan"] = [p for p in z.get("plan", []) if p["datum"] >= heute.isoformat()]
    _speichern(pfad, z)
    info["regiebuch"] = ansicht(z, heute)
    info["tag_eins"] = z.get("tag_eins")
    return info


def clips_fuer(z, regie, basis):
    """Clips für heute: "naechstes" (einmalig), "immer" und die des heutigen Formats. Fehlende Dateien fallen weg."""
    aus, belegt = [], set()
    for r in sorted(z.get("clips", []), key=lambda r: {"naechstes": 0, "format": 1, "immer": 2}[r["wann"]]):
        if r["wann"] == "format" and r.get("format", "").lower() not in (regie.get("format") or "").lower():
            continue
        if r["szene"] in belegt:
            continue
        pfad, c = clipmod.finden(basis, r["datei"])
        if not c:
            continue
        aus.append({**r, "art": c["art"]})
        belegt.add(r["szene"])
    return aus


def gesendet(basis, regie, titel, heute):
    """Nach dem Video: Folge zählen und merken."""
    if not regie:
        return
    pfad = Path(basis) / "data" / "regie.json"
    z = _laden(pfad)
    eintrag = {"datum": heute.isoformat(), "art": regie.get("art"), "format": regie.get("format", ""), "titel": (titel or "")[:100]}
    if regie.get("art") == "format":
        f = next((f for f in z["formate"] if f["id"] == regie["format_id"]), None)
        if f:
            f["gesendet"] += 1
            f["zuletzt"] = heute.isoformat()
            eintrag.update({"format_id": f["id"], "folge": f["gesendet"]})
    elif regie.get("art") == "pilot":
        v = next((v for v in z["vorschlaege"] if v["id"] == regie["vorschlag_id"]), None)
        if v:
            v["status"] = "pilot gesendet"
            eintrag["vorschlag_id"] = v["id"]
    elif regie.get("art") == "wunsch":
        eintrag["format"] = "Dein Wunsch"
    benutzt = {c["datei"] for c in (regie.get("clips") or []) if c.get("wann") == "naechstes"}
    z["clips"] = [r for r in z.get("clips", []) if not (r["wann"] == "naechstes" and r["datei"] in benutzt)]
    if regie.get("clips"):
        eintrag["clips"] = [c["datei"] for c in regie["clips"]]
    z["verlauf"] = (z["verlauf"] + [eintrag])[-60:]
    _speichern(pfad, z)


def _neustart_anwenden(z):
    for f in z.get("formate", []):
        f["gesendet"], f["zuletzt"] = 0, ""
    z["probe_verlauf"] = (z.get("probe_verlauf", []) + z.get("verlauf", []))[-60:]
    z["verlauf"] = []


def videoplan(z, heute, tage=7):
    """Vorschau der nächsten Tage: was der Regisseur nach heutigem Stand drehen würde."""
    import copy
    sim = copy.deepcopy({k: z.get(k, []) for k in ("formate", "wuensche", "vorschlaege", "plan", "verlauf", "anweisungen")})
    out = []
    for n in range(tage):
        d = date.fromordinal(heute.toordinal() + n)
        if z.get("tag_eins") == d.isoformat() and n > 0:
            _neustart_anwenden(sim)
        r = planen(sim, d)
        if r.get("aus_plan"):
            was = (f"{r['format']} – Folge {r['folge']}: " if r.get("art") == "format" else "") + (r.get("thema_heute") or r.get("wunsch", ""))
            art = "geplant"
        elif r["art"] == "wunsch":
            was, art = r["wunsch"], "Wunsch"
        elif r["art"] == "format":
            was, art = f"{r['format']} – Folge {r['folge']}" + (f" von {r['folgen_gesamt']}" if r.get("folgen_gesamt") else ""), "Reihe"
            f = next(f for f in sim["formate"] if f["id"] == r["format_id"])
            f["gesendet"] += 1
            f["zuletzt"] = d.isoformat()
        elif r["art"] == "pilot":
            was, art = f"Pilot: {r['format']}", "Pilot"
            for v in sim["vorschlaege"]:
                if v["id"] == r["vorschlag_id"]:
                    v["status"] = "pilot gesendet"
        else:
            was, art = "Tagesvideo: was heute in der Stadt passiert", "Standard"
        tag, probe = tag_nummer(z, d, None)
        out.append({"datum": d.isoformat(), "wochentag": WOCHENTAGE[d.weekday()][:2], "art": art, "was": was[:160],
                    "tag": tag if not probe else None})
    return out


def ansicht(z, heute=None):
    heute = heute or date.today()
    return {"formate": z["formate"], "anweisungen": z["anweisungen"], "wuensche": z["wuensche"], "clips": z.get("clips", []),
            "vorschlaege": [v for v in z["vorschlaege"] if v["status"] != "übernommen"][-6:],
            "verlauf": z["verlauf"][-10:], "antworten": z.get("antworten", [])[-5:],
            "videoplan": videoplan(z, heute), "tag_eins": z.get("tag_eins"),
            "probe": tag_nummer(z, heute, 0)[1]}


def drehbuch_text(regie):
    """Teil fürs Autoren-Prompt."""
    if not regie:
        return ""
    t = {"anweisungen_des_besitzers": regie.get("anweisungen", [])}
    if regie.get("clips"):
        t["echte_aufnahmen"] = [{"szene": c["szene"], "was_man_sieht": c.get("beschreibung") or c["datei"].rsplit(".", 1)[0].replace("_", " "),
                                 "art": c.get("art"), "sekunden": c.get("sekunden") or "ganze Szene"} for c in regie["clips"]]
        t["hinweis_aufnahmen"] = ("In diesen Szenen sieht man echte Aufnahmen statt der 3D-Stadt. Lass den Text dazu passen "
                                  "(z. B. 'Und so sieht sie in echt aus'), aber beschreibe nichts, was du nicht weißt.")
    if regie.get("thema_heute"):
        t["thema_heute_aus_dem_videoplan"] = regie["thema_heute"]
    if regie["art"] == "wunsch":
        t["wunsch_fuer_heute"] = regie["wunsch"]
    elif regie["art"] in ("format", "pilot"):
        t.update({k: regie.get(k) for k in ("format", "idee", "regeln", "folge", "folgen_gesamt", "bisherige_folgen") if regie.get(k)})
        if regie["art"] == "pilot":
            t["hinweis"] = "Pilotfolge eines neuen Formats – zeig, was es kann."
    return json.dumps(t, ensure_ascii=False)
