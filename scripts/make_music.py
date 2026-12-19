"""Background music for reels: our own soft synth rendering of Erik Satie,
Gymnopedie No. 1 (1888, public domain - composer died 1925). Slow (Lent), calm,
so the viewer can focus on the text. Generated here, so no recording copyright.

Usage: python3 -I scripts/make_music.py   -> assets/music/gymnopedie.wav
"""
import wave
from pathlib import Path

import numpy as np

SR = 44100
ROOT = Path(__file__).resolve().parent.parent
BEAT = 0.95  # slow: about 63 bpm


def midi(n):
    names = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}
    return 12 * (int(n[-1]) + 1) + names[n[:-1]]


def tone(m, dur, amp):
    f = 440 * 2 ** ((m - 69) / 12)
    t = np.arange(int(SR * dur)) / SR
    env = np.minimum(1, t / 0.02) * np.exp(-t * 0.9)          # soft attack, long ring
    w = np.sin(2 * np.pi * f * t) + 0.25 * np.sin(4 * np.pi * f * t) * np.exp(-t * 2) + 0.08 * np.sin(6 * np.pi * f * t) * np.exp(-t * 3)
    return w * env * amp


def main():
    # left hand: bass on beat 1, chord on beat 2 (held), alternating two harmonies
    lh = [("G2", ["B3", "D4", "F#4"]), ("D2", ["A3", "C#4", "F#4"])] * 6
    # melody enters on bar 5 (beat, note, beats)
    mel = [(4, 1, "F#5", 1), (4, 2, "A5", 1), (5, 0, "G5", 1), (5, 1, "F#5", 1), (5, 2, "C#5", 1),
           (6, 0, "B4", 1), (6, 1, "C#5", 1), (6, 2, "D5", 1), (7, 0, "A4", 3), (8, 0, "F#4", 3),
           (9, 0, "F#4", 3), (10, 0, "F#4", 3), (11, 0, "F#4", 3)]
    bars = len(lh)
    total = int(SR * (bars * 3 * BEAT + 4))
    out = np.zeros(total)

    def add(m, start, dur, amp):
        s = int(SR * start)
        w = tone(m, dur + 2.5, amp)
        out[s:s + len(w)] += w[:total - s]

    for b, (bass, chord) in enumerate(lh):
        t0 = b * 3 * BEAT
        add(midi(bass), t0, 3 * BEAT, 0.5)
        for n in chord:
            add(midi(n), t0 + BEAT, 2 * BEAT, 0.22)
    for bar, beat, n, beats in mel:
        add(midi(n), (bar * 3 + beat) * BEAT, beats * BEAT, 0.42)
    rev = np.zeros_like(out)
    for d, g in [(0.043, 0.4), (0.067, 0.32), (0.097, 0.25), (0.149, 0.18), (0.211, 0.12)]:
        k = int(SR * d)
        rev[k:] += out[:-k] * g
    out = out + rev
    out = out / np.max(np.abs(out)) * 0.9
    pcm = (out * 32767).astype(np.int16)
    p = ROOT / "assets/music/gymnopedie.wav"
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    print(p, f"{len(pcm) / SR:.1f}s")


if __name__ == "__main__":
    main()
