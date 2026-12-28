"""목소리에 섞인 방 울림만 줄임. 음색·높낮이는 바꾸지 않음.
python3 -I scripts/dry_voice.py <들어갈 소리.wav(모노 48k)> <나올 소리.wav> [줄이는 세기 0~1, 기본 0.7]
1) WPE: 조금 전 소리로 지금의 늦은 울림을 예측해 뺌  2) 말끝에 남은 꼬리만 부드럽게 낮춤"""
import sys, wave
import numpy as np
from scipy.signal import stft, istft

FS, N, H = 48000, 1536, 384


def wpe(X, taps=14, delay=3, it=3):
    F, T = X.shape
    out = np.empty_like(X)
    for f in range(F):
        x = X[f]
        Y = np.zeros((taps, T), complex)
        for k in range(taps):
            Y[k, delay + k:] = x[:T - delay - k]
        d = x.copy()
        for _ in range(it):
            p = np.abs(d)**2
            p = np.convolve(p, np.ones(3) / 3, 'same')
            w = 1 / np.maximum(p, 1e-4 * p.max() + 1e-14)
            Rm = (Y * w) @ Y.conj().T
            r = (Y * w) @ x.conj()
            G = np.linalg.solve(Rm + np.eye(taps) * (np.trace(Rm).real / taps * 1e-4 + 1e-12), r)
            d = x - G.conj() @ Y
        out[f] = d
    return out


def tail(X, s, hop=H / FS, rt=.32, late=.045):
    """늦은 울림의 크기를 어림해 그만큼만 낮춤 (가장 많이 낮춰도 s에 맞춘 바닥까지)."""
    P = np.abs(X)**2
    D = max(1, round(late / hop)); a = np.exp(-2 * 3 * np.log(10) / rt * hop)
    R = np.zeros_like(P); S = np.zeros(P.shape[0])
    for t in range(P.shape[1]):
        S = a * S + (1 - a) * P[:, t]
        if t + D < P.shape[1]:
            R[:, t + D] = S * a**D
    g = np.maximum(1 - s * 1.3 * np.sqrt(R / (P + 1e-14)), 1 - .75 * s)
    k = np.array([.25, .5, .25])
    g = np.apply_along_axis(lambda v: np.convolve(np.pad(v, 1, 'edge'), k, 'valid'), 1, g)
    g = np.apply_along_axis(lambda v: np.convolve(np.pad(v, 1, 'edge'), k, 'valid'), 0, g)
    return X * g


if __name__ == '__main__':
    s = float(sys.argv[3]) if len(sys.argv) > 3 else .7
    f = wave.open(sys.argv[1]); assert f.getframerate() == FS and f.getnchannels() == 1
    x = np.frombuffer(f.readframes(f.getnframes()), '<i2') / 32768
    X = stft(x, FS, nperseg=N, noverlap=N - H)[2]
    Y = tail(X + s * (wpe(X) - X), s)
    y = istft(Y, FS, nperseg=N, noverlap=N - H)[1][:len(x)]
    y = np.pad(y, (0, len(x) - len(y)))
    o = wave.open(sys.argv[2], 'w'); o.setnchannels(1); o.setsampwidth(2); o.setframerate(FS)
    o.writeframes((np.clip(y, -1, 1) * 32767).astype('<i2').tobytes()); o.close()
