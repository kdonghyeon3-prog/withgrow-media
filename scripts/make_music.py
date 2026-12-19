"""Background music for reels: our own synth rendering of J.S. Bach, Prelude in C major
(BWV 846, Well-Tempered Clavier I) - the composition is public domain and this
rendering is generated here, so there is no recording copyright.

Usage: python3 -I scripts/make_music.py   -> assets/music/prelude_c.wav (about 18 s, loops)
"""
import wave
from pathlib import Path

import numpy as np

SR = 44100
ROOT = Path(__file__).resolve().parent.parent
N = {"B3": 59, "C4": 60, "D4": 62, "E4": 64, "F#4": 66, "G4": 67, "A4": 69, "B4": 71,
     "C5": 72, "D5": 74, "E5": 76, "F5": 77, "G5": 79, "A5": 81}
BARS = [("C4 E4 G4 C5 E5"), ("C4 D4 A4 D5 F5"), ("B3 D4 G4 D5 F5"), ("C4 E4 G4 C5 E5"),
        ("C4 E4 A4 E5 A5"), ("C4 D4 F#4 A4 D5"), ("B3 D4 G4 D5 G5"), ("B3 C4 E4 G4 C5")]
STEP = 0.15  # one sixteenth


def tone(midi, dur):
    f = 440 * 2 ** ((midi - 69) / 12)
    t = np.arange(int(SR * dur)) / SR
    env = np.exp(-t * 2.2) * np.minimum(1, t / 0.004)
    w = sum(a * np.sin(2 * np.pi * f * k * t) * np.exp(-t * k * 0.9) for k, a in [(1, 1), (2, 0.45), (3, 0.2), (4, 0.1)])
    return w * env


def main():
    total = int(SR * (len(BARS) * 16 * STEP + 2.5))
    out = np.zeros(total)
    for b, bar in enumerate(BARS):
        n = [N[x] for x in bar.split()]
        t0 = b * 16 * STEP
        for half in range(2):
            base = t0 + half * 8 * STEP
            # held bass notes (as in the score) + arpeggio
            for idx, (note, start, dur) in enumerate([(n[0], 0, 8), (n[1], 1, 7)] + [(n[k], s, 1.6) for k, s in zip([2, 3, 4, 2, 3, 4], range(2, 8))]):
                s = int(SR * (base + start * STEP))
                w = tone(note, dur * STEP + 1.2) * (0.8 if idx < 2 else 0.6)
                out[s:s + len(w)] += w[:total - s]
    # small room reverb
    rev = np.zeros_like(out)
    for d, g in [(0.031, 0.35), (0.047, 0.28), (0.071, 0.22), (0.113, 0.15)]:
        k = int(SR * d)
        rev[k:] += out[:-k] * g
    out = out + rev
    out = out / np.max(np.abs(out)) * 0.9
    pcm = (out * 32767).astype(np.int16)
    p = ROOT / "assets/music/prelude_c.wav"
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    print(p, f"{len(pcm) / SR:.1f}s")


if __name__ == "__main__":
    main()
