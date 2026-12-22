"""그래픽 릴스에 넣을 AI 목소리 (H님, 2026-12-22). 모델 = Supertonic 3 (Supertone 공개 모델), 처음 한 번 자동으로 받음.

python3 -I scripts/voice.py <폴더>
<폴더>/voice.json = {"sid":6,"speed":1.03,"lines":[{"text":"화면 글과 같은 뜻의 말","gap":0.3,"sid":1,"speed":1.0,"say":"발음이 이상할 때만 읽을 글"}]}
→ <폴더>/voice.wav + voice_times.json([[시작, 끝], ...]). gap = 앞 말이 끝난 뒤 쉬는 시간(초).
- 특정인의 목소리를 흉내 내지 않음. 게시할 때 캡션에 AI 목소리라고 밝힘.
"""
import json, os, subprocess, sys, wave
import numpy as np

N = "sherpa-onnx-supertonic-3-tts-int8-2026-05-11"
C = os.path.expanduser("~/.cache/withgrow-tts")


def model():
    d = f"{C}/{N}"
    if not os.path.exists(f"{d}/vocoder.int8.onnx"):
        os.makedirs(C, exist_ok=True)
        u = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/{N}.tar.bz2"
        subprocess.run(["curl", "-sfL", "--retry", "3", "-o", f"{C}/m.tar.bz2", u], check=True)
        subprocess.run(["tar", "xjf", f"{C}/m.tar.bz2", "-C", C], check=True); os.remove(f"{C}/m.tar.bz2")
    import sherpa_onnx as s  # pip install sherpa-onnx
    k = {a: f"{d}/{b}" for a, b in dict(duration_predictor="duration_predictor.int8.onnx", text_encoder="text_encoder.int8.onnx",
         vector_estimator="vector_estimator.int8.onnx", vocoder="vocoder.int8.onnx", tts_json="tts.json", unicode_indexer="unicode_indexer.bin", voice_style="voice.bin").items()}
    return s, s.OfflineTts(s.OfflineTtsConfig(model=s.OfflineTtsModelConfig(supertonic=s.OfflineTtsSupertonicModelConfig(**k), num_threads=4)))


def say(s, tts, text, sid=0, speed=1.0, steps=12):
    g = s.GenerationConfig(); g.sid, g.speed, g.num_steps, g.extra = sid, speed, steps, {"lang": "ko"}
    a = tts.generate(text, g); x = np.array(a.samples, dtype=np.float32); r = a.sample_rate
    loud = np.where(np.abs(x) > .012)[0]  # 앞뒤 빈 소리 자르기
    return x[max(0, loud[0] - r // 50): loud[-1] + r // 12], r


def save(p, x, r):
    with wave.open(p, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(r); w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    d = sys.argv[1].rstrip("/"); v = json.load(open(f"{d}/voice.json", encoding="utf-8")); s, tts = model()
    out, times, t = [], [], 0.0
    for L in v["lines"]:
        x, r = say(s, tts, L.get("say", L["text"]), L.get("sid", v.get("sid", 6)), L.get("speed", v.get("speed", 1.03)))
        x = x * (.12 / max(1e-4, float(np.sqrt(np.mean(x ** 2)))))
        g = L.get("gap", .25); out += [np.zeros(int(g * r), np.float32), x]; t += int(g * r) / r
        times.append([round(t, 3), round(t + len(x) / r, 3)]); t += len(x) / r
    save(f"{d}/voice.wav", np.concatenate(out), r); json.dump(times, open(f"{d}/voice_times.json", "w"))
    print(d, times)
