"""Baut die interaktive Stadtansicht (eine einzige HTML-Datei) aus den Tagesdaten."""
import json
from pathlib import Path

VORLAGE = Path(__file__).parent / "vorlage.html"
PLATZHALTER = "/*__STADT_DATEN__*/null"


def bauen(ziel, daten):
    html = VORLAGE.read_text(encoding="utf-8")
    json_text = json.dumps(daten, ensure_ascii=False).replace("</", "<\\/")
    ziel = Path(ziel)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(html.replace(PLATZHALTER, json_text), encoding="utf-8")
