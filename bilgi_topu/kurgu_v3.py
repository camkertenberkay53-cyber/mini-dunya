"""Sürüm 3 (konuşan sahneler kendi sesiyle, saydam bilgi ekranı): Sürüm 2 tabanı: anlatıcı + diyalog + müzik + ortam sesi. python3 bilgi_topu/kurgu_v2.py KLIPLER CIKTI.mp4 SES_KLASORU MUZIK_KLASORU"""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
KL, CIK, SES, MUZ = sys.argv[1:5]; sys.argv = sys.argv[:3]; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kurgu as K, numpy as np, soundfile as sf
from PIL import Image, ImageDraw
G = K.G; W, H, FPS = K.W, K.H, K.FPS; SR = 48000; KOK = K.BU
# (klip, süre) · "ad*4": ad1..ad4 kesintisiz · "k_x+": k_x + k_x_b · "ad@4": klibin 4. saniyesinden başlar · t: ters
B = [
 ("", "", [("n_acilis", 9.5), ("103", 4.8), ("104", 3.6), ("o_mutfak*4", 38.8), ("105", 4.5), ("n_martilar", 7.6), ("n_istiklal*2", 19.6), ("106", 4.6), ("n_isik", 10), ("k_dam", 60), ("n_kopru", 9.8)]),
 ("1. SAAT", "", [("201", 4.5), ("n_rasat", 7.8), ("u_uzay", 7.8), ("n_iskele", 9.8), ("n_market", 7.8), ("205", 4.5, "t"), ("208", 4), ("n_uydu", 7.8), ("n_isi", 9.8), ("n_radyo", 7.8)]),
 ("1. GÜN", "İSTANBUL  4 / 5 °C", [("304", 4.6), ("301", 4.6), ("302", 4.6), ("n_yaprak", 7.8), ("u_303@0", 5), ("305", 3), ("306", 4.6), ("u_309@0", 5), ("u_308", 7.8)]),
 ("7. GÜN", "İSTANBUL  −6 / −1 °C", [("kar", 8), ("u_411", 7.8), ("u_402@0", 6), ("u_410@0", 3.8), ("k_vapur1", 60), ("n_cati2@0", 6), ("n_kuyruk2", 9.8)]),
 ("7. GÜN", "İÇ ANADOLU  −13 / −9 °C", [("n_otoyol", 9.8), ("k_otoyol_b@5", 4.8), ("u_tren@0", 6), ("u_404@0", 5), ("u_406@0", 6), ("u_405@0", 5), ("u_408", 7.8)]),
 ("14. GÜN", "İSTANBUL  −16 / −7 °C", [("buz", 8), ("u_501@0", 5), ("u_503@0", 4), ("u_halic", 9), ("n_catlak@0", 5.8), ("o_yuruyus*4", 37.8), ("u_504", 7.8), ("u_505@0", 6), ("u_510@0", 6)]),
 ("14. GÜN", "SAHRA  −9 / −1 °C", [("u_sahra", 9.5), ("u_506@0", 6)]),
 ("21. GÜN", "AMAZON  −12 / 0 °C", [("u_amazon@0", 5.5), ("u_609@0", 5), ("u_608", 7)]),
 ("21. GÜN", "ELEKTRİK KESİNTİSİ", [("n_kontrol", 7.8), ("n_sehir", 9.8), ("n_trafo@0", 4.5), ("u_602", 7.8), ("u_611", 7), ("n_corba", 9.8), ("u_606@0", 5), ("k_metro1", 60), ("u_612", 7), ("n_mumlar", 9.8)]),
 ("30. GÜN", "İSTANBUL  −34 / −16 °C", [("u_701", 7.8), ("u_702", 7.8), ("u_703@0", 6), ("o_buz*4", 37.8), ("n_deniz", 9.8)]),
 ("31. GÜN", "", [("k_safak1", 60), ("u_802@0", 5.4), ("u_803", 7.8), ("n_sokak", 9.8), ("u_805@0", 6), ("u_807", 9.4), ("u_806", 7.8), ("u_808", 9.8), ("n_son*2", 19.8, "f")]),
]


AD = {"o_mutfak2": "o_pencere2"}; ilktek = K.tek
K.tek = lambda k: ilktek(AD.get(k, k))


def zincir(ad, n):
    f = [K.tek(f"{ad}{i + 1}") for i in range(n)]; f = [x for x in f if x]; o = f"{G}/z_{ad}.mp4"
    if len(f) < 2: return f[0] if f else None
    v = "".join(f"[{i}:v]trim=start_frame={1 if i else 0},setpts=PTS-STARTPTS[v{i}];" for i in range(len(f))) + "".join(f"[v{i}]" for i in range(len(f))) + f"concat=n={len(f)}:v=1[v];"
    a = "[0:a]anull[a0];" + "".join(f"[a{i}][{i + 1}:a]acrossfade=d=0.4[a{i + 1}];" for i in range(len(f) - 1))
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *sum((["-i", x] for x in f), []), "-filter_complex", v + a[:-1], "-map", "[v]", "-map", f"[a{len(f) - 1}]", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-c:a", "aac", "-b:a", "256k", o], capture_output=True, text=True)
    if r.returncode: print("ZINCIR", ad, r.stderr[-300:], flush=True); return f[0]
    return o


def erit(l, ad, d=.9):      # benzer kadrajlı parçalar 0,9 sn erimeyle tek sahne olur
    l = [x for x in l if x]
    if len(l) < 2: return l[0] if l else None
    v = "".join(f"[{i}:v]fps=24,settb=1/24,format=yuv420p[p{i}];" for i in range(len(l))); a = ""; t = 0.; vs, as_ = "[p0]", "[0:a]"
    for i in range(1, len(l)): t += K.uz(l[i - 1]) - d; v += f"{vs}[p{i}]xfade=duration={d}:offset={t - .05:.3f}[x{i}];"; a += f"{as_}[{i}:a]acrossfade=d={d}[s{i}];"; vs, as_ = f"[x{i}]", f"[s{i}]"
    o = f"{G}/e_{ad}.mp4"; r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *sum((["-i", x] for x in l), []), "-filter_complex", (v + a)[:-1], "-map", vs, "-map", as_, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-c:a", "aac", "-b:a", "256k", o], capture_output=True, text=True)
    if r.returncode: print("ERIME", ad, r.stderr[-300:], flush=True); return l[0]
    return o


eski = K.bul
def bul(k):
    m = re.fullmatch(r"(.+)\*(\d)", k)
    if m and m[1] == "o_mutfak": return erit([zincir("o_mutfak", 2), zincir("o_gece", 4)], "oda")      # pencere çerçevesi üstünden geçiş
    if m and m[1] == "o_yuruyus": return erit([zincir("o_yuruyus", 2), K.tek("o_metro3"), K.tek("o_metro4")], "yuru")      # ilk denemede merdiven yukarı çıkıyordu
    if m and m[1] == "d_mum": return erit([zincir("d_mum", 2), K.tek("d_duvar3")], "mum")
    if m and m[1] == "o_buz": return erit([zincir("o_buz", 2), K.tek("o_ucus3"), K.tek("o_ucus4")], "buz")
    if m: return zincir(m[1], int(m[2]))
    if "@" in k:
        a, b = k.split("@"); f = K.tek(a) or eski(a); o = f"{G}/b_{a}.mp4"
        if f: subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-ss", b, "-i", f, "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-c:a", "aac", "-b:a", "256k", o], check=True)
        return o if f else None
    return eski(k)
K.bul = bul
KONUSMA = {"k_dam": "d_dam1", "k_vapur1": "d_vapur1", "k_metro1": "d_mum1", "k_safak1": "d_safak1"}      # konuşan sahne: arkasına serilecek ortam sesinin klibi
EKR = {}
for e in json.load(open(KOK + "/ekranlar_gunes.json")): EKR.setdefault(e["klip"], []).append(e)


def ekranla(c, k):      # saydam bilgi ekranı yalnız kendi klibinin üstüne biner, klip değişmez
    for e in EKR.get(k, []):
        m = f"{G}/ek/{e['id']}.mov"
        if not os.path.exists(m): sys.path.insert(0, os.environ.get("ORTAK", "/content/ortak")); import saydam_bilgi as SB; os.makedirs(G + "/ek", exist_ok=True); SB.yap(e, G + "/ek")
        o = c[:-4] + "_e.mp4"; r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", c, "-itsoffset", str(e["bas"]), "-i", m, "-filter_complex", f"[0:v][1:v]overlay=eof_action=pass:enable='between(t,{e['bas']},{e['bas'] + e['sure']})',format=yuv420p[v]", "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-preset", os.environ.get("ONAYAR", "medium"), "-crf", "17", "-maxrate", "16M", "-bufsize", "32M", "-c:a", "copy", o], capture_output=True, text=True)
        if r.returncode: print("EKRAN OLMADI", e["id"], r.stderr[-200:], flush=True)
        else: os.replace(o, c); print("EKRAN", e["id"], k, flush=True)
    return c


import hashlib, shutil      # değişmeyen planlar yeniden kodlanmaz
DEPO = os.environ.get("DEPO", ""); ilkparca = K.parca
def anahtar(x, g, s, m, son): return f"{DEPO}/" + hashlib.md5(repr((x, *([json.dumps(EKR[x[0]])] if x[0] in EKR else []), *(["yavas"] if len(x) > 2 and "f" in x[2] else []), g if m == 0 else "", s if m == 0 else "", m == 0, son)).encode()).hexdigest() + ".mp4"
def parca(p):
    c = f"{G}/{p[0]:03d}.mp4"; a = ANA[p[0]] if DEPO else ""
    if a and os.path.exists(a): shutil.copy(a, c); return c
    r = ilkparca(p); r = ekranla(r, p[1]) if r else r
    if a and r: shutil.copy(r, a)
    return r


def oku(f):
    w = f"{G}/o.wav"; subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f, "-vn", "-ac", "2", "-ar", str(SR), w], check=True); return sf.read(w, dtype="float32", always_2d=True)[0]


def ham_ses(f):      # konuşma: replik düzeyi kurgudaki anlatıcıyla aynı
    y = oku(f); m = np.abs(y).max(1) > .01; return y / (np.sqrt((y[m] ** 2).mean()) + 1e-6) * .11 if m.any() else y


def sure(f): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True).stdout)


def zarf(x, on=.25, arka=.6):      # konuşma varken 1, yokken 0; yumuşak iner çıkar
    h = SR // 100; e = np.abs(x[:len(x) // h * h]).reshape(-1, h).max(1) > .004; y = np.zeros(len(e)); d = 0.
    ileri = np.convolve(e, np.ones(int(on * 100) * 2 + 1), "same") > 0
    for i, v in enumerate(ileri): d = min(1, d + 1 / (on * 100)) if v else max(0, d - 1 / (arka * 100)); y[i] = d
    return np.interp(np.arange(len(x)) / h, np.arange(len(y)), y).astype(np.float32)[:, None]


if __name__ == "__main__":
    P, i = [], 0; ANA = {}; DEPO and os.makedirs(DEPO, exist_ok=True)
    for g, s, l in B:
        for m, x in enumerate(l):
            ANA[i] = anahtar(x, g, s, m, m == len(l) - 1); png = f"{G}/y{i}.png"; K.yazi(g, s, m == 0, "", png); P.append((i, x[0], x[1], x[2] if len(x) > 2 else "", png, m == 0, m == len(l) - 1)); i += 1
    if os.environ.get("TOHUM"):
        for j, a in ANA.items(): os.path.exists(f"{G}/{j:03d}.mp4") and shutil.copy(f"{G}/{j:03d}.mp4", a)
        print("TOHUM", len(os.listdir(DEPO))); sys.exit()
    with ThreadPoolExecutor(int(os.environ.get("PARALEL", 4))) as h: S = list(h.map(parca, P))
    son = Image.new("RGB", (W, H), "black"); d = ImageDraw.Draw(son); d.text((W / 2, H / 2), "Sırada ne değişsin?", font=K.font("Inter-Bold", 84), fill="white", anchor="mm"); son.save(f"{G}/son.png")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-loop", "1", "-t", "5", "-i", f"{G}/son.png", "-f", "lavfi", "-t", "5", "-i", "anullsrc=r=48000:cl=stereo", "-vf", "format=yuv420p,fade=in:d=0.8,fade=out:st=4:d=1", "-r", str(FPS), "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-c:a", "aac", "-ar", "48000", "-b:a", "192k", f"{G}/son.mp4"], check=True)
    C = [(p[1], c) for p, c in zip(P, S) if c] + [("son", f"{G}/son.mp4")]; bas, t, hr = {}, 0., []
    for k, c in C: bas[re.sub(r"[+*@].*", "", k)] = t; hr.append((t, k, K.uz(c))); t += sure(c)
    open(f"{G}/l.txt", "w").write("".join(f"file '{c}'\n" for _, c in C)); subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{G}/l.txt", "-c", "copy", f"{G}/ham.mp4"], check=True)
    open(CIK[:-4] + "_harita.txt", "w").write("\n".join(f"{int(a // 60)}:{a % 60:04.1f} {k}" for a, k, _ in hr))
    N = int(t * SR); ort = np.zeros((N, 2), np.float32)
    for (a, _, _), (_, c) in zip(hr, C): y = oku(c); b = int(a * SR); y = y[:max(0, min(int(sure(c) * SR), N - b))]; ort[b:b + len(y)] = y      # her sahnenin sesi kendi başlangıcına konur; birleşik izden okununca sona doğru 2,5 sn kayıyordu
    ses = np.zeros((N, 2), np.float32); M = [x for x in json.load(open(KOK + "/metin_v2.json")) if x["yer"][:2] != "d_"]
    for (a, k, _), (_, c) in zip(hr, C):      # konuşan sahnenin kendi sesi konuşma izine, ortamı eski klipten
        if k not in KONUSMA: continue
        b = int(a * SR); e = min(N, b + int(sure(c) * SR)); y = ham_ses(K.tek(k)); y = y[:e - b]; ses[b:b + len(y)] = y; f = K.tek(KONUSMA[k]); ort[b:e] = 0
        if f:
            o = oku(f); n = int(.8 * SR)
            while len(o) < e - b: r = np.linspace(0, 1, n, dtype=np.float32)[:, None]; o = np.concatenate([o[:-n], o[-n:] * (1 - r) + o[:n] * r, o[n:]])
            o = o[:e - b] / (np.sqrt((o ** 2).mean()) + 1e-6) * .03; g0 = np.ones((e - b, 1), np.float32); n = int(.4 * SR); g0[:n, 0] = np.linspace(0, 1, n); g0[-n:, 0] = np.linspace(1, 0, n); ort[b:e] = o * g0
    # yerleşim: anlatıcı klip başından 0,8 sn sonra; diyalog zinciri baştan sona doğal aralıkla
    ARA = {"d1b": .5, "d1c": .7, "d1d": .9, "d1e": 1.1, "d1f": .9, "d2b": .5, "d2c": .6, "d2d": .5, "d2e": .8, "d2f": .7, "d3b": 1.0, "d3c": 1.1, "d3d": .8, "d3e": .9, "d3f": 2.2, "d3g": 1.6, "d4b": .8, "d4c": 1.4, "d4d": .7, "d4e": 1.0}; imlec = 0.; rap = []
    for x in M:
        f = f"{SES}/{x['id']}.wav"
        if not os.path.exists(f): print("SES YOK", x["id"]); continue
        y = sf.read(f, dtype="float32")[0]; z = x["yer"].rstrip("0123456789") if x["yer"][:2] in ("o_", "d_") else x["yer"]
        if z not in bas: print("YER YOK", x["id"], z); continue
        n = int(re.search(r"\d+$", x["yer"])[0]) if x["yer"][:2] in ("o_", "d_") else 1
        a = bas[z] + (n - 1) * 10 + (1.2 if x["yer"][:2] == "d_" else .8)
        if x["id"] in ARA: a = max(imlec + ARA[x["id"]], a if x["id"] in ("d4c", "d3g", "d2d", "d1d") else 0)
        a = max(a, imlec + .5 if x["id"] not in ARA else a); b = int(a * SR); y = y[:max(0, N - b)]
        if x["yer"].startswith("d_mum"): r = np.zeros_like(y); g1 = int(.031 * SR); g2 = int(.067 * SR); r[g1:] += .16 * y[:-g1]; r[g2:] += .10 * y[:-g2]; y = y + r
        p = {"elif": (1.06, .94), "kemal": (.94, 1.06)}.get(x["kim"], (1., 1.)); ses[b:b + len(y)] += np.stack([y * p[0], y * p[1]], 1); imlec = a + len(y) / SR; rap.append(f"{x['id']} {int(a // 60)}:{a % 60:04.1f}-{imlec % 60:04.1f}")
    print("SES YERI", " | ".join(rap), flush=True); z = zarf(ses.max(1)); muz = np.zeros((N, 2), np.float32)
    BM = [("m1", "n_acilis"), ("m2", "105"), ("m3", "304"), ("m4", "kar"), ("m5", "buz"), ("m6", "n_kontrol"), ("m7", "u_701"), ("m8", "k_safak1")]; g = int(3 * SR)
    for q, (m, y0) in enumerate(BM):
        f = next((f"{MUZ}/{a}" for a in (f"muzik_{m}_1.mp4", f"BT_GUNES_muzik_{m}_1.mp4") if os.path.exists(f"{MUZ}/{a}")), None)
        if not f: print("MUZIK YOK", m); continue
        a = max(0, int(bas[y0] * SR) - (g // 2 if q else 0)); b = min(N, (int(bas[BM[q + 1][1]] * SR) if q + 1 < len(BM) else N) + g // 2); x = oku(f); x = x / (np.sqrt((x ** 2).mean()) + 1e-6) * .075
        while len(x) < b - a: k2 = int(4 * SR); f2 = np.linspace(0, 1, k2, dtype=np.float32)[:, None]; x = np.concatenate([x[:-k2], x[-k2:] * (1 - f2) + x[:k2] * f2, x[k2:]])
        x = x[:b - a].copy(); r = np.linspace(0, 1, g, dtype=np.float32)[:, None]; x[:g] *= r; x[-g:] *= r[::-1]; muz[a:b] += x
    if "n_son" in bas: kes = int((bas["n_son"] + next(u for _, k, u in hr if k.startswith("n_son")) - .9) * SR); muz[kes:] = 0; ort[kes:] = 0      # final: güneş yine söner, her şey bir anda susar
    s0, s1 = int(bas["o_mutfak"] * SR), int((bas["o_mutfak"] + 8) * SR); muz[s0:s1] *= np.interp(np.arange(s1 - s0), [0, SR, (s1 - s0) - 2 * SR, s1 - s0], [1, .0, .0, .7])[:, None].astype(np.float32)      # güneş sönerken müzik susar
    son = ses * 1.25 + ort * .8 * (1 - .68 * z) + muz * (1 - .55 * z); sf.write(f"{G}/son.wav", son / max(1, np.abs(son).max() / .95), SR)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f"{G}/ham.mp4", "-i", f"{G}/son.wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.2:LRA=11", "-ar", "48000", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", CIK], check=True)
    print("KURGU TAMAM", len(C) - 1, "/", len(P), "plan", round(t, 1), "sn", flush=True)
