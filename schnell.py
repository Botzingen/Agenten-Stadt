"""Schnellsuche: läuft tagsüber alle 30 Minuten (Workflow „Schnellsuche“).

Prüft nur Sofortkäufe, die seit dem letzten Lauf neu eingestellt wurden, und meldet gute Treffer sofort in Discord.
Ohne KI – kostet nichts. Kauft nie selbst. Schreibt nur eigene Dateien (data/schnell_*.json, data/tcgdex_schnell.json),
damit es sich nicht mit dem Tageslauf in die Quere kommt.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests
import yaml

from stadt import jagd, qualitaet
from stadt.ebay import EbayClient
from stadt.preisquellen import Preise

BASIS = Path(__file__).parent
DATA = BASIS / "data"


def laden(pfad, standard):
    try:
        return json.loads(pfad.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return standard


def speichern(pfad, daten):
    pfad.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    for zeile in (BASIS / ".env").read_text(encoding="utf-8").splitlines() if (BASIS / ".env").exists() else []:
        if "=" in zeile and not zeile.strip().startswith("#"):
            k, v = zeile.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"'))
    cfg = yaml.safe_load((BASIS / "config.yaml").read_text(encoding="utf-8"))
    scfg = (cfg.get("jagd") or {}).get("schnellsuche") or {}
    if not scfg.get("aktiv", True):
        print("Schnellsuche ist in der config.yaml ausgeschaltet.")
        return
    DATA.mkdir(exist_ok=True)
    jetzt = datetime.now(timezone.utc)
    stand = laden(DATA / "schnell_stand.json", {})
    # ab dem letzten Lauf (5 Minuten Überlappung), höchstens 3 Stunden zurück
    seit = jetzt - timedelta(hours=3)
    if stand.get("letzter_lauf"):
        seit = max(seit, datetime.fromisoformat(stand["letzter_lauf"]) - timedelta(minutes=5))
    seit_iso = seit.strftime("%Y-%m-%dT%H:%M:%SZ")

    gesehen = {**laden(DATA / "gesehen.json", {}), **laden(DATA / "schnell_gesehen.json", {})}
    preise = Preise(DATA, "tcgdex_schnell.json")
    cfg["_q"] = qualitaet.kontext(DATA, cfg)   # nur lesen: Gewichte, Sprachfaktor und Kalibrierung vom Tageslauf
    cfg["_q"].verkauft = jagd.verkauft_ref(DATA)
    referenz = jagd.referenz_laden(DATA)
    try:
        deals, info = jagd.schnellsuche(EbayClient(), cfg, preise, referenz, gesehen, seit_iso)
    except RuntimeError as e:
        print(f"Schnellsuche: {e}")
        return
    print(f"Schnellsuche seit {seit_iso}: {info['status']}")
    try:   # echte Verkaufspreise sammeln: Auktionen kurz vor Schluss
        n = jagd.auktions_endpreise_sammeln(EbayClient(), cfg, preise, DATA)
        print(f"Auktions-Endpreise notiert: {n}")
    except Exception as e:
        print(f"Auktions-Endpreise übersprungen: {e}")
    if info["aussortiert"]:
        print("Aussortiert: " + " · ".join(f"{k}: {v}" for k, v in info["aussortiert"].items()))

    webhook = os.environ.get("DISCORD_WEBHOOK_URL")
    zeigen = deals[: scfg.get("max_meldungen", 5)]
    if zeigen and webhook:
        embeds = [jagd.embed_deal(d, "⚡ ") for d in zeigen]
        for i in range(0, len(embeds), 3):
            r = requests.post(webhook, json={"username": "Schnellsuche",
                                             "content": "⚡ **Gerade neu eingestellt** – schnell sein lohnt sich!" if i == 0 else "",
                                             "embeds": embeds[i:i + 3]}, timeout=30)
            if r.status_code >= 300:
                print(f"Discord-Fehler {r.status_code}: {r.text[:200]}")
    elif zeigen:
        for d in zeigen:
            print(f"TREFFER: {d['karte']} · {d['gesamt']:.2f} € · Gewinn {d['gewinn_sicher']:.2f} € · {d['url']}")

    heute = jetzt.date().isoformat()
    sg = laden(DATA / "schnell_gesehen.json", {})
    for d in zeigen:
        sg[d["id"]] = heute
    grenze = (jetzt - timedelta(days=7)).date().isoformat()
    speichern(DATA / "schnell_gesehen.json", {k: v for k, v in sg.items() if v >= grenze})
    treffer = laden(DATA / "schnell_treffer.json", [])
    treffer += [{"zeit": jetzt.astimezone().isoformat(), "karte": d["karte"], "preis": d["gesamt"],
                 "gewinn": d["gewinn_sicher"], "url": d["url"], "urteil": d["urteil"]} for d in zeigen]
    speichern(DATA / "schnell_treffer.json", treffer[-200:])
    speichern(DATA / "schnell_stand.json", {"letzter_lauf": jetzt.isoformat(), "status": info["status"]})
    try:
        preise.speichern()
    except Exception as e:
        print(f"Cache nicht gespeichert: {e}")


if __name__ == "__main__":
    sys.exit(main())
