"""Filmin bölümlü müziği (ACE-Step 1.5, MIT): FILM=drakula python3 colab/muzik_film.py uret [KLASOR]   → m1.. (GPU; KLASOR verilirse muzik_mN_1.mp4 olarak da yazar, klip yollayıcıyla gelir)
FILM=drakula python3 colab/muzik_film.py birlestir [KLASOR]   → $GECICI/muzik.wav (bölüm sınırlarında 4 sn çapraz geçiş, stereo)"""
import os, subprocess, sys
M = "/content/muzik"; os.makedirs(M, exist_ok=True); KOK = os.path.dirname(os.path.abspath(__file__)) + "/../ai_motor"
FILM = dict(drakula=dict(sinir=["f3", "g1"], bolum=[   # ad, saniye, istem; sinir = 2. ve sonraki bölümlerin başladığı paragraf
 ("m1", 400, "slow dark cinematic documentary underscore, night suspense, brooding low strings drone, lonely Ottoman ney melody, sparse solo cello, Balkan colours, distant soft frame drum pulse, dread slowly growing before a night raid, spacious, realistic orchestra recording, instrumental, no vocals"),
 ("m2", 170, "intense cinematic night battle score, driving deep frame drums and orchestral drums, urgent string ostinato, low brass swells, Ottoman and Balkan colours, dark, relentless, not cheerful, realistic orchestra recording, film soundtrack, instrumental, no vocals"),
 ("m3", 270, "slow solemn cinematic ending, solo ney and solo cello, soft low strings, mystery and dignity, a quiet noble rise at the very end, restrained, spacious, realistic orchestra recording, historical documentary, instrumental, no vocals")]),
 hannibal=dict(sinir=["c1", "d1", "f1", "h5"], bolum=[
 ("m1", 130, "epic ancient Mediterranean cinematic underscore, 80 bpm, one repeated heroic minor theme on low brass and cellos, deep frame drums, solo reed pipe, Carthage and Rome, quiet menace growing, realistic orchestra recording, film soundtrack, instrumental, no vocals"),
 ("m2", 70, "cold mountain cinematic underscore, icy high strings, slow heavy low drums like marching steps, wind-like textures, hardship and will, minor key, realistic orchestra recording, film soundtrack, instrumental, no vocals"),
 ("m3", 110, "suspenseful ancient war underscore, plucked lyre pattern, pulsing low strings, sparse frame drums, cunning and waiting, tension slowly tightening before a battle, realistic orchestra recording, film soundtrack, instrumental, no vocals"),
 ("m4", 140, "massive ancient battle score, relentless deep war drums, urgent string ostinato, dark low brass swells, 110 bpm, closing ring of armies, dramatic, not cheerful, realistic orchestra recording, film soundtrack, instrumental, no vocals"),
 ("m5", 130, "slow solemn cinematic aftermath, solo cello and solo reed pipe over soft low strings, lonely sea wind feeling, dignity and loss, quiet noble rise at the end, realistic orchestra recording, historical documentary, instrumental, no vocals")]))
A = FILM[os.environ["FILM"]]; P = A["bolum"]; KL = sys.argv[2] if len(sys.argv) > 2 else None
if sys.argv[1] == "uret":
    for ad, sn, ist in P:
        if not os.path.exists(f"{M}/{ad}.wav"): r = subprocess.run([sys.executable, KOK + "/muzik_uret.py", f"{M}/{ad}.wav", str(sn), ist]); print("MÜZİK", ad, "tamam" if r.returncode == 0 else "OLMADI", flush=True)
        if KL and os.path.exists(f"{M}/{ad}.wav"): subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "color=s=64x64:r=24", "-i", f"{M}/{ad}.wav", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "320k", f"{KL}/.{ad}.mp4"]); os.replace(f"{KL}/.{ad}.mp4", f"{KL}/muzik_{ad}_1.mp4")
else:
    sys.path.insert(0, KOK); import kurgu2 as K, film_kurgu as F, numpy as np, soundfile as sf
    L, top, _, _ = K.zamanla(); b = {}; [b.setdefault(o["parca"], o["bas"]) for o in L]; s = [0.] + [b[x] for x in A["sinir"]] + [top + 1]; n = int((top + 1) * F.SR); y = np.zeros((n, 2), np.float32); g = int(4 * F.SR)
    for i, (ad, _, _) in enumerate(P):
        w = f"{M}/{ad}_s.wav"; subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", (f"{KL}/muzik_{ad}_1.mp4" if KL else f"{M}/{ad}.wav"), "-vn", "-ac", "2", "-ar", str(F.SR), "-af", "loudnorm=I=-20:TP=-2:LRA=9", "-ar", str(F.SR), w], check=True); x = sf.read(w, dtype="float32", always_2d=True)[0]
        a = max(0, int(s[i] * F.SR) - (g // 2 if i else 0)); z = min(n, int(s[i + 1] * F.SR) + (g // 2 if i < len(P) - 1 else 0)); m = z - a
        while len(x) < m: r = np.linspace(0, 1, g, dtype=np.float32)[:, None]; x = np.concatenate([x[:-g], x[-g:] * (1 - r) + x[:g] * r, x[g:]])      # kısa kalırsa yumuşak geçişle uzat
        x = x[:m].copy(); r = np.sqrt(np.linspace(0, 1, g, dtype=np.float32))[:, None]
        if i: x[:g] *= r
        if i < len(P) - 1: x[-g:] *= r[::-1]
        y[a:z] += x; print(ad, round(s[i], 1), "→", round(s[i + 1], 1))
    os.makedirs(K.G, exist_ok=True); sf.write(K.G + "/muzik.wav", y / np.abs(y).max() * .95, F.SR); print("MÜZİK BİRLEŞTİ")
