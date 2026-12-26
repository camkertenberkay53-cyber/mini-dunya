"""Ankara'nın üç bölümlük müziği (ACE-Step 1.5): gerilim (a–d) · savaş (e–f) · ağıt (g).
python3 colab/muzik_ankara.py uret        → /content/muzik/m1..m3.wav (GPU)
python3 colab/muzik_ankara.py birlestir   → /content/k2/muzik.wav (Colab; bölüm sınırlarında 4 sn çapraz geçiş, stereo)"""
import os, subprocess, sys
M = "/content/muzik"; os.makedirs(M, exist_ok=True); KOK = os.path.dirname(os.path.abspath(__file__)) + "/../ai_motor"
P = [("m1", 330, "slow dark cinematic documentary underscore, brooding low strings drone, lonely ney flute melody, sparse kopuz lute plucks, distant soft frame drum pulse, growing dread before a great battle, fifteenth-century Anatolia and Central Asia, spacious, warm, realistic orchestra recording, instrumental, no vocals"),
     ("m2", 270, "epic cinematic battle score, driving deep frame drums and large orchestral drums, urgent string ostinato, low brass, Ottoman and Central Asian colours, rising tension, powerful but not cheerful, realistic orchestra recording, film soundtrack, instrumental, no vocals"),
     ("m3", 330, "slow mournful cinematic lament after a lost battle, solo ney and solo cello, soft low strings, quiet kopuz, grief and dignity, restrained, spacious, realistic orchestra recording, historical documentary ending, instrumental, no vocals")]
if sys.argv[1] == "uret":
    for ad, sn, ist in P:
        if not os.path.exists(f"{M}/{ad}.wav"): r = subprocess.run([sys.executable, KOK + "/muzik_uret.py", f"{M}/{ad}.wav", str(sn), ist]); print("MÜZİK", ad, "tamam" if r.returncode == 0 else "OLMADI", flush=True)
else:
    sys.path.insert(0, KOK); import kurgu2 as K, film_kurgu as F, numpy as np, soundfile as sf
    L, top, _, _ = K.zamanla(); b = {}; [b.setdefault(o["parca"], o["bas"]) for o in L]; s = [0., b["e1"], b["g1"], top + 1]; n = int((top + 1) * F.SR); y = np.zeros((n, 2), np.float32); g = int(4 * F.SR)
    for i, (ad, _, _) in enumerate(P):
        w = f"{M}/{ad}_s.wav"; subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{M}/{ad}.wav", "-ac", "2", "-ar", str(F.SR), "-af", "loudnorm=I=-20:TP=-2:LRA=9", "-ar", str(F.SR), w], check=True); x = sf.read(w, dtype="float32", always_2d=True)[0]
        a = max(0, int(s[i] * F.SR) - (g // 2 if i else 0)); z = min(n, int(s[i + 1] * F.SR) + (g // 2 if i < 2 else 0)); m = z - a
        while len(x) < m: r = np.linspace(0, 1, g, dtype=np.float32)[:, None]; x = np.concatenate([x[:-g], x[-g:] * (1 - r) + x[:g] * r, x[g:]])      # kısa kalırsa yumuşak geçişle uzat
        x = x[:m].copy(); r = np.sqrt(np.linspace(0, 1, g, dtype=np.float32))[:, None]
        if i: x[:g] *= r
        if i < 2: x[-g:] *= r[::-1]
        y[a:z] += x; print(ad, round(s[i], 1), "→", round(s[i + 1], 1))
    os.makedirs(K.G, exist_ok=True); sf.write(K.G + "/muzik.wav", y / np.abs(y).max() * .95, F.SR); print("MÜZİK BİRLEŞTİ")
