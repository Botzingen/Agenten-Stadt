"""Kleiner Helfer für die Anthropic API (Claude)."""
import json
import os
import re

import requests

API_URL = "https://api.anthropic.com/v1/messages"

# Jeder Aufruf wird hier mitgeschrieben – der Finanzchef rechnet daraus die Stadtkosten aus.
VERBRAUCH = []

# Das gemeinsame Ziel der Stadt (wird von run.py gesetzt): {"voll": text, "ohne_zahlen": text}
ZIEL = {}


def verfuegbar():
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def frage(modell, system, text, max_tokens=2000, websuche=0, temperatur=None, ziel="voll"):
    """websuche > 0 erlaubt Claude so viele Websuchen (kostet extra).
    ziel: "voll" = Agent kennt das Monatsziel mit Zahlen, "ohne_zahlen" = ohne Beträge (fürs Video), None = gar nicht."""
    if ziel and ZIEL.get(ziel):
        system = f"{system}\n\n{ZIEL[ziel]}"
    body = {
        "model": modell,
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": text}],  # text: Zeichenkette oder Liste mit Text-/Bild-Blöcken
    }
    if temperatur is not None:
        body["temperature"] = temperatur
    if websuche:
        body["tools"] = [{"type": "web_search_20250305", "name": "web_search", "max_uses": websuche}]
    r = requests.post(
        API_URL,
        headers={
            "x-api-key": os.environ["ANTHROPIC_API_KEY"],
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        json=body,
        timeout=300,
    )
    r.raise_for_status()
    daten = r.json()
    antwort = "".join(b.get("text", "") for b in daten.get("content", []) if b.get("type") == "text")
    nutzung = daten.get("usage", {})
    VERBRAUCH.append({
        "modell": modell,
        "input": int(nutzung.get("input_tokens", 0)) + int(nutzung.get("cache_creation_input_tokens", 0) or 0)
                 + int(nutzung.get("cache_read_input_tokens", 0) or 0),
        "output": int(nutzung.get("output_tokens", 0)),
        "websuchen": int((nutzung.get("server_tool_use") or {}).get("web_search_requests", 0)),
    })
    return antwort, nutzung


def json_aus(text):
    """Holt das erste JSON-Objekt/-Array aus einer Antwort."""
    text = re.sub(r"```(?:json)?", "", text)
    dec = json.JSONDecoder()
    for i, c in enumerate(text):
        if c in "[{":
            try:
                obj, _ = dec.raw_decode(text[i:])
                return obj
            except json.JSONDecodeError:
                continue
    raise ValueError("Keine JSON-Antwort erhalten")
