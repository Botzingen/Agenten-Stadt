"""Sprecherstimme für das Reel.

Standard: Piper mit der deutschen Stimme "Thorsten" – kostenlos, läuft offline, Stimme unter CC0-Lizenz.
Beim ersten Lauf wird das Stimmmodell (~110 MB) einmal heruntergeladen und danach wiederverwendet.
Ersatz: espeak-ng (klingt robotisch) oder "aus" (nur Untertitel).
"""
import array
import math
import shutil
import subprocess
import wave
from pathlib import Path

RATE = 22050
PIPER_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/de/de_DE/thorsten/high/de_DE-thorsten-high.onnx"


class Stimme:
    def __init__(self, cfg, modell_ordner):
        self.cfg = cfg.get("studio", {}).get("stimme", {}) or {}
        self.art = self.cfg.get("art", "piper")
        self.ordner = Path(modell_ordner)
        self.piper = None
        self.status = ""
        if self.art == "piper":
            try:
                self.piper = self._piper_laden()
                self.status = "Piper (Thorsten)"
            except Exception as e:
                self.status = f"Piper nicht verfügbar ({e.__class__.__name__}) – "
                self.art = "espeak" if shutil.which("espeak-ng") else "aus"
        if self.art == "espeak":
            self.status += "espeak-ng" if shutil.which("espeak-ng") else "ohne Stimme"
            if not shutil.which("espeak-ng"):
                self.art = "aus"
        if self.art == "aus" and not self.status:
            self.status = "ohne Stimme (nur Untertitel)"
        elif self.art == "test":
            self.status = "Testton"

    def _piper_laden(self):
        from piper import PiperVoice  # pip install piper-tts
        self.ordner.mkdir(parents=True, exist_ok=True)
        onnx = self.ordner / "de_DE-thorsten-high.onnx"
        for pfad, url in ((onnx, self.cfg.get("modell_url", PIPER_URL)), (Path(str(onnx) + ".json"), self.cfg.get("modell_url", PIPER_URL) + ".json")):
            if not pfad.exists():
                import requests
                r = requests.get(url, timeout=300)
                r.raise_for_status()
                pfad.write_bytes(r.content)
        return PiperVoice.load(str(onnx))

    @property
    def an(self):
        return self.art != "aus"

    def sprechen(self, text, ziel: Path):
        """Schreibt eine WAV-Datei (mono, 16 bit) und gibt die Dauer in Sekunden zurück."""
        ziel = Path(ziel)
        if self.art == "piper":
            self._piper(text, ziel)
        elif self.art == "espeak":
            subprocess.run(["espeak-ng", "-v", "de", "-s", "165", "-w", str(ziel), text], check=True, capture_output=True)
        elif self.art == "test":
            self._testton(text, ziel)
        else:
            return len(text.split()) / 2.5
        with wave.open(str(ziel)) as w:
            return w.getnframes() / w.getframerate()

    def _piper(self, text, ziel):
        tempo = float(self.cfg.get("tempo", 1.0))
        try:  # neue Piper-Schnittstelle (ab 1.3)
            from piper import SynthesisConfig
            chunks = list(self.piper.synthesize(text, syn_config=SynthesisConfig(length_scale=1 / tempo)))
            with wave.open(str(ziel), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(chunks[0].sample_rate)
                for c in chunks:
                    w.writeframes(c.audio_int16_bytes)
        except (ImportError, AttributeError, TypeError):  # ältere Piper-Schnittstelle
            with wave.open(str(ziel), "wb") as w:
                self.piper.synthesize(text, w, length_scale=1 / tempo)

    def _testton(self, text, ziel):
        """Nur für Tests: leiser Ton, so lang wie gesprochener Text ungefähr wäre."""
        dauer = max(0.8, len(text.split()) / 2.5)
        n = int(RATE * dauer)
        daten = array.array("h", (int(1500 * math.sin(2 * math.pi * 220 * i / RATE) * (0.5 + 0.5 * math.sin(i / RATE * 8))) for i in range(n)))
        with wave.open(str(ziel), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(daten.tobytes())


def tonspur_bauen(teile, ziel: Path):
    """teile: Liste (wav_pfad oder None, startzeit_s, gesamtdauer_s). Legt alles auf eine Spur."""
    rate, spur = None, None
    gesamt = max(s + d for _, s, d in teile)
    for pfad, start, _ in teile:
        if not pfad:
            continue
        with wave.open(str(pfad)) as w:
            if rate is None:
                rate = w.getframerate()
                spur = array.array("h", bytes(int(gesamt * rate + rate) * 2))
            daten = array.array("h", w.readframes(w.getnframes()))
            if w.getframerate() != rate:  # einfache Anpassung, falls Raten abweichen
                faktor = w.getframerate() / rate
                daten = array.array("h", (daten[int(i * faktor)] for i in range(int(len(daten) / faktor))))
        o = int(start * rate)
        for i, v in enumerate(daten):
            if o + i < len(spur):
                spur[o + i] = v
    if spur is None:
        return None
    with wave.open(str(ziel), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(spur[: int(gesamt * rate)].tobytes())
    return ziel
