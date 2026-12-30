"""ORTAK MOTOR · Diyalog sahnesinin tek ses dosyası + kim ne zaman konuşuyor çizelgesi.
python3 sahne_sesi.py SAHNE.json SESLER CIKTI_KLASORU
SAHNE: [{"id","kaynak","istem","ara":[..],"bas":1.0,"son":1.5,"kisi":{"elif":"the woman in the green parka on the left","kemal":"the old man ..."},"replik":[["d1a","kemal",0.0,"worried"],["d1b","elif",0.6,"quiet"]]}]   (id, kim, önceki replikten sonraki boşluk, duygu)
Çıkan plan konusma.py'ye gider. Replik wav'ları tek kişinin temiz sesi olmalı (müzik ve ortam sonra kurguda eklenir)."""
import json, os, subprocess, sys
import numpy as np
SR = 48000


def oku(f): return np.frombuffer(subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", f, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32)


def kur(s, SS, C):
    t = s.get("bas", 1.0); par, an, ciz = [], [], []
    if t > .4: an.append([0, t, "Nobody speaks yet, both look ahead in silence."])
    for i, (r, kim, bos, duygu) in enumerate(s["replik"]):
        y = oku(f"{SS}/{r}.wav"); t += bos if i else 0; b = t + len(y) / SR; diger = [v for k, v in s["kisi"].items() if k != kim]; k0 = s["kisi"][kim]
        par.append((t, y)); ciz.append([r, kim, round(t, 2), round(b, 2)])
        an.append([t, b, f"{k0[0].upper() + k0[1:]} speaks, {duygu}, lips clearly forming every word" + (f", while {diger[0]} listens with closed lips." if diger else ".")]); t = b
    son = t + s.get("son", 1.5); x = np.zeros(int(son * SR), np.float32)
    for a, y in par: i = int(a * SR); x[i:i + len(y)] += y[:len(x) - i]
    x += np.random.default_rng(1).normal(0, 2e-4, len(x)).astype(np.float32)      # tam sessizlik yerine çok hafif oda sesi
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-ac", "2", f"{C}/{s['id']}.wav"], input=x.tobytes(), check=True)
    return {**{k: s[k] for k in ("id", "kaynak", "istem", "ara", "pencere", "tasima", "tohum", "esleme", "en", "boy") if k in s}, "ses": f"{s['id']}.wav", "an": an, "cizelge": ciz, "sure": round(son, 2)}


if __name__ == "__main__":
    S, SS, C = json.load(open(sys.argv[1])), *sys.argv[2:4]; os.makedirs(C, exist_ok=True); P = {"cekim": [kur(s, SS, C) for s in S]}
    json.dump(P, open(f"{C}/plan.json", "w"), ensure_ascii=False, indent=1); print("SES HAZIR", [(x["id"], x["sure"]) for x in P["cekim"]])
