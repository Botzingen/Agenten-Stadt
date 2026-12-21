"""Lernrunde (einmal pro Woche): Analyst schaut zurück und schlägt neue Regeln vor.

Die Vorschläge werden NICHT automatisch übernommen – du entscheidest.
"""
import json

from . import claude

SYSTEM = """Du bist der Analyst einer KI-Agenten-Stadt, die mit Pokémon-Einzelkarten auf eBay.de handelt.
Du bekommst: die aktuellen Regeln des Kritikers, die Deals der letzten Woche mit Urteil,
und das Kassenbuch (was wirklich gekauft/verkauft wurde).

Schreibe auf Deutsch, kurz und konkret:
1. "Was lief gut / schlecht" (max. 3 Punkte)
2. "Neue Regelvorschläge" (max. 3 Regeln, je eine Zeile, direkt kopierbar)
3. "Merkliste" (max. 2 Vorschläge: Karte streichen oder Einstellung ändern – nur mit Begründung aus den Daten)
Erfinde keine Marktdaten. Wenn die Daten zu dünn sind, sag das ehrlich."""


def ausfuehren(cfg, regeln_text, logbuch, finanzen):
    if not claude.verfuegbar():
        return None
    letzte_woche = logbuch[-7:]
    deals = [
        {k: d.get(k) for k in ("karte", "titel", "gesamt", "vergleichspreis", "gewinn_erwartet", "urteil", "risiko")}
        for tag in letzte_woche
        for d in tag.get("deals", [])
    ]
    text = (
        f"REGELN:\n{regeln_text}\n\n"
        f"DEALS DER WOCHE ({len(deals)}):\n{json.dumps(deals, ensure_ascii=False)}\n\n"
        f"KASSENBUCH:\n{json.dumps(finanzen, ensure_ascii=False)}"
    )
    antwort, _ = claude.frage(cfg["kritiker_modell"], SYSTEM, text, max_tokens=1200)
    return antwort.strip()
