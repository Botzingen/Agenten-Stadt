"""Soundeffekte fürs Reel – selbst erzeugt (keine fremden Dateien, keine Lizenzfragen).

wusch: Schnitt / Szenenwechsel · pop: Karte erscheint · ding: Gewinn / gute Nachricht · tick: Zahl zählt hoch
"""
import wave

import numpy as np


def _huelle(n, rate, an=0.01, ab=0.2):
    t = np.arange(n) / rate
    return np.minimum(1, t / an) * np.exp(-t / ab)


def wusch(rate, dauer=0.42):
    n = int(rate * dauer)
    rng = np.random.default_rng(7)
    rauschen = rng.standard_normal(n)
    # Tiefpass mit wanderndem Filter: erst dumpf, dann hell, dann weg
    t = np.linspace(0, 1, n)
    alpha = 0.02 + 0.35 * np.sin(np.pi * t) ** 2
    y = np.zeros(n)
    acc = 0.0
    for i in range(n):
        acc += alpha[i] * (rauschen[i] - acc)
        y[i] = acc
    return y / (np.abs(y).max() + 1e-9) * np.sin(np.pi * t) ** 1.5 * 0.55


def pop(rate):
    n = int(rate * 0.09)
    t = np.arange(n) / rate
    f = 1200 * np.exp(-t * 30) + 400
    return np.sin(2 * np.pi * np.cumsum(f) / rate) * _huelle(n, rate, 0.002, 0.025) * 0.5


def ding(rate):
    n = int(rate * 1.1)
    t = np.arange(n) / rate
    ton = np.sin(2 * np.pi * 1318.5 * t) + 0.5 * np.sin(2 * np.pi * 1975.5 * t) + 0.25 * np.sin(2 * np.pi * 2637 * t)
    return ton * _huelle(n, rate, 0.003, 0.28) * 0.28


def tick(rate):
    n = int(rate * 0.03)
    t = np.arange(n) / rate
    return np.sin(2 * np.pi * 2400 * t) * _huelle(n, rate, 0.001, 0.008) * 0.3


EFFEKTE = {"wusch": wusch, "pop": pop, "ding": ding, "tick": tick}


def mischen(stimme_wav, ereignisse, ziel, gesamt_s, rate=24000, lautstaerke=0.6):
    """Legt Effekte unter die Stimme. ereignisse: [(zeit_s, name)]. Schreibt 16-bit mono WAV."""
    if stimme_wav:
        with wave.open(str(stimme_wav)) as w:
            rate = w.getframerate()
            spur = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    else:
        spur = np.zeros(0, dtype=np.float32)
    n = int(gesamt_s * rate) + rate
    if len(spur) < n:
        spur = np.concatenate([spur, np.zeros(n - len(spur), dtype=np.float32)])
    cache = {}
    for zeit, name in ereignisse:
        if name not in EFFEKTE:
            continue
        if name not in cache:
            cache[name] = EFFEKTE[name](rate).astype(np.float32)
        e = cache[name] * lautstaerke
        o = max(0, int(zeit * rate))
        ende = min(len(spur), o + len(e))
        spur[o:ende] += e[: ende - o]
    spur = np.tanh(spur * 1.1) / np.tanh(1.1)   # weich begrenzen statt übersteuern
    spur = spur[: int(gesamt_s * rate)]
    with wave.open(str(ziel), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((spur * 32000).astype(np.int16).tobytes())
    return ziel
