"""Sprecherstimme für das Reel.

Standard: OpenAI (lebendig, steuerbarer Ton, spricht englische Begriffe richtig) – braucht OPENAI_API_KEY.
  Über die Realtime-Schnittstelle (gpt-realtime-2.1-mini); Ersatz bis 06.01.2027: /v1/audio/speech (gpt-4o-mini-tts).
  OpenAI verlangt, dass Zuschauer erfahren, dass die Stimme KI ist -> das Reel zeigt dezent "KI-Stimme".
Ohne Schlüssel: Piper mit der deutschen Stimme "Thorsten" – kostenlos, offline, CC0-Lizenz.
Beim ersten Lauf wird das Stimmmodell (~110 MB) einmal heruntergeladen und danach wiederverwendet.
Ersatz: espeak-ng (klingt robotisch) oder "aus" (nur Untertitel).
"""
import array
import base64
import difflib
import json
import math
import os
import re
import shutil
import subprocess
import wave
from pathlib import Path

RATE = 22050
OPENAI_RATE = 24000
# Sprech-Stil (vom Besitzer auf openai.fm mit der Stimme "marin" ausgesucht)
ANWEISUNG = """Voice: Young German content creator, early twenties, super hyped and charismatic, huge smile you can hear. Sounds like a top TikTok creator who loves what they do.
Tone: Explosive enthusiasm, but authentic - like you just found something insane and can't wait to tell your followers. Talk directly to the viewer ("du"), personal and close. Zero news-anchor energy, zero robot.
Pacing: Fast and snappy, high energy from the very first word. Quick bursts, then a tiny dramatic pause right before a number or twist - then hit it hard. Speed up when it gets exciting, end sentences with upward energy.
Emotion: Hyped, amazed, playful, a little cheeky. React to your own words with real feeling. Laugh slightly in your voice when something is funny or surprising.
Emphasis: Punch numbers, prices and key words strongly. Make every hook sound like the viewer MUST keep watching.
Pronunciation: Native German, casual everyday speech. English words like "Deal", "Researcher", "Sealed", "Flip", "Hype" pronounced naturally in English, like young Germans do.
Language: Speak German.
Rule: Read the user's text EXACTLY as written - do not add, drop or change any words, do not comment, do not answer. All the energy comes from HOW you say it, never from extra words."""
# Nur für Piper: so spricht es englische Wörter halbwegs richtig aus
AUSSPRACHE = {"Deal": "Diel", "Deals": "Diels", "Researcher": "Riesörtscher", "Sealed": "Siehld", "Flipping": "Flipping",
              "Reel": "Riel", "Reels": "Riels", "Booster": "Buhster", "Display": "Disspleh", "Trend": "Trend",
              "Update": "App-deht", "Tagesupdate": "Tages-app-deht", "Pokémon": "Pokemon", "Cardmarket": "Kahrd-markett",
              "eBay": "Ih-bäi", "Discord": "Diskord", "Story": "Stori", "Hook": "Huck", "Shop": "Schopp"}
PIPER_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/de/de_DE/thorsten/high/de_DE-thorsten-high.onnx"


class Stimme:
    def __init__(self, cfg, modell_ordner):
        self.cfg = cfg.get("studio", {}).get("stimme", {}) or {}
        self.art = self.cfg.get("art", "openai")
        self.ordner = Path(modell_ordner)
        self.piper = None
        self.status = ""
        self.transkript = {}
        self.ki = False   # True = KI-Stimme -> Hinweis im Video
        if self.art == "openai":
            if os.environ.get("OPENAI_API_KEY"):
                self.status = f"OpenAI ({self.cfg.get('stimme_openai', 'marin')})"
                self.ki = True
            else:
                self.status = "kein OPENAI_API_KEY – "
                self.art = "piper"
        if self.art == "piper":
            try:
                self.piper = self._piper_laden()
                self.status += "Piper (Thorsten)"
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

    def sprechen(self, text, ziel: Path, stimme=None):
        """Schreibt eine WAV-Datei (mono, 16 bit) und gibt die Dauer in Sekunden zurück.
        stimme: OpenAI-Stimme für diese Szene (Duo: abwechselnd), sonst die Standardstimme.
        Danach wird gestrafft: Stille am Anfang/Ende weg, lange Pausen kürzer, etwas schneller (tempo)."""
        ziel = Path(ziel)
        dauer = self._sprechen_roh(text, ziel, stimme)
        if ziel.exists():
            try:
                dauer = straffen(ziel, float(self.cfg.get("tempo_faktor", 1.08)), float(self.cfg.get("max_pause", 0.28)))
            except Exception:
                pass
        return dauer

    def _sprechen_roh(self, text, ziel, stimme=None):
        if self.art == "openai":
            try:
                self.transkript[str(ziel)] = self._openai(text, ziel, stimme)
            except Exception as e:
                # einmalig auf Piper/espeak ausweichen, damit das Reel trotzdem entsteht
                self.status += f" – Fehler ({e.__class__.__name__}: {str(e)[:80]}), Ersatzstimme"
                self.art, self.ki = "piper", False
                try:
                    self.piper = self._piper_laden()
                except Exception:
                    self.art = "espeak" if shutil.which("espeak-ng") else "aus"
                return self._sprechen_roh(text, ziel)
        elif self.art == "piper":
            self._piper(_aussprache(text), ziel)
        elif self.art == "espeak":
            subprocess.run(["espeak-ng", "-v", "de", "-s", "165", "-w", str(ziel), text], check=True, capture_output=True)
        elif self.art == "test":
            self._testton(text, ziel)
        else:
            return len(text.split()) / 2.5
        with wave.open(str(ziel)) as w:
            return w.getnframes() / w.getframerate()

    # ------------------------------------------------------------------ OpenAI
    def _openai(self, text, ziel, stimme=None):
        """Gibt das Transkript des tatsächlich Gesprochenen zurück (für exakte Untertitel)."""
        anweisung = self.cfg.get("anweisung") or ANWEISUNG
        stimme = stimme or self.cfg.get("stimme_openai", "marin")
        fehler = None
        if self.cfg.get("openai_weg", "realtime") == "realtime":
            for _ in range(2):   # bei starker Abweichung vom Text einmal neu
                try:
                    pcm, transkript = _realtime(text, anweisung, stimme, self.cfg.get("openai_modell", "gpt-realtime-2.1-mini"))
                except Exception as e:
                    fehler = e
                    break
                if _aehnlich(text, transkript) >= 0.8 or not transkript:
                    _wav_schreiben(ziel, pcm, OPENAI_RATE)
                    return transkript or text
                fehler = ValueError("Stimme ist vom Text abgewichen")
        # Ersatz: klassische Speech-Schnittstelle (läuft laut OpenAI bis 06.01.2027)
        import requests
        r = requests.post("https://api.openai.com/v1/audio/speech",
                          headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
                          json={"model": "gpt-4o-mini-tts", "voice": stimme, "input": text, "instructions": anweisung,
                                "response_format": "pcm"}, timeout=120)
        if r.status_code >= 400:
            raise RuntimeError(f"OpenAI {r.status_code}: {r.text[:120]}" + (f" (vorher: {fehler})" if fehler else ""))
        _wav_schreiben(ziel, r.content, OPENAI_RATE)
        return text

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


def _aussprache(text):
    for wort, ersatz in AUSSPRACHE.items():
        text = re.sub(rf"\b{re.escape(wort)}\b", ersatz, text)
    return text


def _norm(t):
    return re.sub(r"[^a-zäöüß0-9 ]", "", (t or "").lower())


def _aehnlich(a, b):
    return difflib.SequenceMatcher(None, _norm(a), _norm(b)).ratio()


def _wav_schreiben(ziel, pcm, rate):
    with wave.open(str(ziel), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)


def _realtime(text, anweisung, stimme, modell):
    """Spricht einen Text über die OpenAI-Realtime-Schnittstelle. Gibt (pcm16_24khz, transkript) zurück."""
    import websocket  # pip install websocket-client
    ws = websocket.create_connection(f"wss://api.openai.com/v1/realtime?model={modell}",
                                     header=[f"Authorization: Bearer {os.environ['OPENAI_API_KEY']}"], timeout=60)
    try:
        ws.send(json.dumps({"type": "session.update", "session": {
            "type": "realtime", "instructions": anweisung, "output_modalities": ["audio"],
            "audio": {"output": {"format": {"type": "audio/pcm", "rate": OPENAI_RATE}, "voice": stimme}}}}))
        ws.send(json.dumps({"type": "conversation.item.create", "item": {
            "type": "message", "role": "user", "content": [{"type": "input_text", "text": "Lies genau diesen Text vor:\n\n" + text}]}}))
        ws.send(json.dumps({"type": "response.create", "response": {"output_modalities": ["audio"]}}))
        pcm, transkript = bytearray(), []
        while True:
            ev = json.loads(ws.recv())
            typ = ev.get("type", "")
            if typ in ("response.output_audio.delta", "response.audio.delta"):
                pcm += base64.b64decode(ev.get("delta", ""))
            elif typ in ("response.output_audio_transcript.delta", "response.audio_transcript.delta"):
                transkript.append(ev.get("delta", ""))
            elif typ == "error":
                raise RuntimeError(str(ev.get("error", {}).get("message", ev))[:200])
            elif typ == "response.done":
                status = (ev.get("response") or {}).get("status")
                if status not in (None, "completed"):
                    raise RuntimeError(f"Antwort {status}")
                break
        if not pcm:
            raise RuntimeError("keine Audiodaten")
        return bytes(pcm), "".join(transkript).strip()
    finally:
        ws.close()


def straffen(pfad, tempo=1.08, max_pause=0.28):
    """Macht eine Sprachaufnahme knackiger: Stille vorn/hinten weg, Pausen über max_pause gekürzt,
    dann per ffmpeg (atempo, Tonhöhe bleibt) etwas schneller. Gibt die neue Dauer zurück."""
    import numpy as np
    with wave.open(str(pfad)) as w:
        rate, n = w.getframerate(), w.getnframes()
        x = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32)
    if len(x) < rate // 4:
        return len(x) / rate
    fenster = max(1, int(rate * 0.02))
    m = len(x) // fenster
    energie = np.sqrt((x[: m * fenster].reshape(m, fenster) ** 2).mean(axis=1))
    schwelle = max(250.0, float(np.percentile(energie, 95)) * 0.06)
    laut = energie > schwelle
    if not laut.any():
        return len(x) / rate
    erst, letzt = int(np.argmax(laut)), int(len(laut) - np.argmax(laut[::-1]))
    teile, i, max_f = [], erst, int(max_pause / 0.02)
    while i < letzt:
        if laut[i]:
            j = i
            while j < letzt and laut[j]:
                j += 1
        else:
            j = i
            while j < letzt and not laut[j]:
                j += 1
            if j - i > max_f:   # lange Pause -> auf max_pause kürzen (Mitte rausschneiden)
                teile.append(x[i * fenster: (i + max_f // 2) * fenster])
                teile.append(x[(j - max_f // 2) * fenster: j * fenster])
                i = j
                continue
        teile.append(x[i * fenster: j * fenster])
        i = j
    rand = int(rate * 0.04)
    y = np.concatenate([x[max(0, erst * fenster - rand): erst * fenster]] + teile + [x[letzt * fenster: letzt * fenster + rand]])
    with wave.open(str(pfad), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(np.clip(y, -32768, 32767).astype(np.int16).tobytes())
    if abs(tempo - 1.0) > 0.01 and shutil.which("ffmpeg"):
        tmp = Path(str(pfad) + ".t.wav")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(pfad), "-filter:a", f"atempo={tempo}",
                        "-ac", "1", "-ar", str(rate), str(tmp)], check=True)
        tmp.replace(pfad)
    with wave.open(str(pfad)) as w:
        return w.getnframes() / w.getframerate()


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
