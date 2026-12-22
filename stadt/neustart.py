"""Neustart der Stadt: Tag 1 der Serie und frische Kasse – Ideen, Lernwissen und Regiebuch bleiben.

Auslöser (eins davon):
  - Datei data/neustart.json mit {"tag_eins": "YYYY-MM-DD"} (liegt dem Update bei, wird danach gelöscht)
  - Knopf „Neustart“ im Studio der Stadtansicht bzw. „regie: Neustart“ im Briefkasten

Am Tag 1 (vor allem anderen im Tageslauf) wird einmalig zurückgesetzt und vorher archiviert:
  Kassenbuch, Stadtkosten, Finanz-Rückfragen, Ziel-Fortschritt, Logbuch, Verkaufs-Vorbereitungen, Studio-Verlauf.
Bleibt erhalten: Ideenwerkstatt (Projekte, Ideen, Parkplatz, Entscheidungen), Regiebuch (Reihen, Anweisungen),
Lernwissen des Researchers (Qualität, Sprachfaktor, Vergleichspreise, Verkaufspreise), News, gesehene Angebote.
"""
import json
import shutil
from datetime import date
from pathlib import Path

ZURUECKSETZEN = ["kassenbuch.csv", "stadtkosten.csv", "ziel.json", "logbuch.json", "verkauf.json",
                 "studio_verlauf.json", "schnell_treffer.json", "kasse_letzte_buchung.md", "kasse_antwort.md"]


def _laden(p, standard):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return standard


def anwenden(data, heute: date):
    """Gibt einen kurzen Statustext zurück, wenn etwas passiert ist, sonst ''."""
    data = Path(data)
    meldung = []
    regie_pfad = data / "regie.json"
    regie = _laden(regie_pfad, {})
    # 1) Auslöser-Datei aus dem Update übernehmen
    ausloeser = data / "neustart.json"
    if ausloeser.exists():
        wunsch = _laden(ausloeser, {}).get("tag_eins")
        try:
            t1 = max(date.fromisoformat(wunsch), heute).isoformat()
        except (TypeError, ValueError):
            t1 = heute.isoformat()
        regie["tag_eins"] = t1
        regie_pfad.write_text(json.dumps(regie, ensure_ascii=False, indent=1), encoding="utf-8")
        ausloeser.unlink()
        meldung.append(f"Neustart geplant: Tag 1 = {date.fromisoformat(t1):%d.%m.%Y}")
    # 2) Am Tag 1 einmalig zurücksetzen
    t1 = regie.get("tag_eins")
    if t1 == heute.isoformat() and regie.get("stadt_reset") != t1:
        archiv = data / f"archiv_probe_{t1}"
        archiv.mkdir(exist_ok=True)
        for name in ZURUECKSETZEN:
            p = data / name
            if p.exists():
                shutil.copy2(p, archiv / name)
                p.unlink()
        fin = data / "finanz.json"
        if fin.exists():
            shutil.copy2(fin, archiv / "finanz.json")
            alt = _laden(fin, {})
            neu = {k: v for k, v in alt.items() if "issue" in k}   # GitHub-Issues weiterverwenden
            neu["fragen"], neu["naechste_nr"] = {}, alt.get("naechste_nr", 1)   # K-Nummern laufen weiter, keine Verwechslung
            fin.write_text(json.dumps(neu, ensure_ascii=False, indent=1), encoding="utf-8")
        q = _laden(data / "qualitaet.json", None)
        if q is not None:   # Lernwissen bleibt, nur die Zähler für den Lernbericht starten neu
            q["zaehler"] = {"go": 0, "pruefen": 0, "verpasst": 0, "laeufe": 0}
            q.pop("letzter_bericht", None)
            (data / "qualitaet.json").write_text(json.dumps(q, ensure_ascii=False, indent=1), encoding="utf-8")
        regie["stadt_reset"] = t1
        regie_pfad.write_text(json.dumps(regie, ensure_ascii=False, indent=1), encoding="utf-8")
        meldung.append(f"🎬 Tag 1! Kasse, Kassenbuch und Ziel starten frisch (alter Stand archiviert in data/{archiv.name}). "
                       "Ideen, Regiebuch und Lernwissen bleiben.")
    return " · ".join(meldung)
