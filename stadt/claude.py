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
    """Holt das JSON aus einer Antwort. Robust gegen Quellenangaben wie [1] vor dem eigentlichen JSON
    (nimmt das längste gültige Stück) und gegen abgeschnittene Antworten (schließt offene Klammern)."""
    text = re.sub(r"```(?:json)?", "", text or "")
    dec = json.JSONDecoder()
    bestes, laenge = None, 0
    i = 0
    while i < len(text):
        if text[i] in "[{":
            try:
                obj, ende = dec.raw_decode(text[i:])
                if ende > laenge and (isinstance(obj, dict) or (isinstance(obj, list) and ende > 8)):
                    bestes, laenge = obj, ende
                if ende > 20:
                    i += ende
                    continue
            except json.JSONDecodeError:
                pass
        i += 1
    repariert = _reparieren(text)
    if repariert is not None and (bestes is None or len(json.dumps(repariert)) > len(json.dumps(bestes)) + 10):
        return repariert
    if bestes is not None:
        return bestes
    raise ValueError("Keine JSON-Antwort erhalten")


def _reparieren(text):
    """Abgeschnittenes JSON (max_tokens erreicht): bis zum letzten vollständigen Eintrag kürzen und Klammern schließen."""
    start = min([p for p in (text.find("{"), text.find("[")) if p >= 0], default=-1)
    if start < 0:
        return None
    roh = text[start:]
    for schnitt in range(len(roh), 0, -1):
        if roh[schnitt - 1] not in "}]\"0123456789el":
            continue
        stueck = roh[:schnitt]
        stapel, in_text, esc = [], False, False
        for c in stueck:
            if in_text:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_text = False
            elif c == '"':
                in_text = True
            elif c in "[{":
                stapel.append("]" if c == "[" else "}")
            elif c in "]}" and stapel:
                stapel.pop()
        if in_text:
            continue
        try:
            return json.loads(stueck.rstrip().rstrip(",") + "".join(reversed(stapel)))
        except json.JSONDecodeError:
            continue
        if len(roh) - schnitt > 4000:
            break
    return None
