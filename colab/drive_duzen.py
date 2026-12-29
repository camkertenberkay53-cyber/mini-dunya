"""Drive'ı film film düzenler: kökteki dağınık dosyaları BILGI_TOPU altına TAŞIR, motorun klasöründeki hazır işleri oraya KOPYALAR.
Motorun kendi klasörüne (BILGI_TOPU/motor) ve tanımadığı kişisel dosyalara dokunmaz, hiçbir şey silmez.   python3 colab/drive_duzen.py [kuru]"""
import sys; sys.exit("Bilgi Topu dalında kapalı: bu betik Harp Sineması dosyalarını taşır.")
import glob, json, os, re, shutil, sys, time
KURU = "kuru" in sys.argv; M = os.environ.get("KOK", "/content/drive/MyDrive"); A = M + "/BILGI_TOPU/motor"; F = M + "/BILGI_TOPU"; I = A + "/cikti/prova/izle"
O, N = F + "/1_OTLUKBELI_1473", F + "/2_ANKARA_1402"; DUZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "ai_motor", "kutuphane", "duzenler"); say = {}


def not_et(t, h): say[(t, os.path.dirname(h).replace(F + "/", ""))] = say.get((t, os.path.dirname(h).replace(F + "/", "")), 0) + 1


def tasi(y, h):
    if os.path.exists(h): b, e = os.path.splitext(h); h = f"{b}_{int(os.path.getmtime(y))}{e}"
    if os.path.exists(h): return
    not_et("taşı", h)
    if not KURU: os.makedirs(os.path.dirname(h), exist_ok=True); os.rename(y, h)


def kopya(y, h):
    if not os.path.isfile(y) or time.time() - os.path.getmtime(y) < 90: return
    if os.path.exists(h) and os.path.getsize(h) == os.path.getsize(y) and os.path.getmtime(h) >= os.path.getmtime(y) - 2: return
    not_et("kopya", h)
    if not KURU: os.makedirs(os.path.dirname(h), exist_ok=True); g = os.path.join(os.path.dirname(h), "_yaziliyor_" + os.path.basename(h)); shutil.copyfile(y, g); os.replace(g, h)


# 1) Drive kökü (sıra önemli; eşleşmeyen dosya yerinde kalır)
KURAL = [(r"Man_show", N + "/4_GORSELLER/Yuz_setleri"), (r"Two_men_and_war", N + "/8_KAPAK"), (r"OTLUKBELI_SHORT_|SHORT_KAPAK_100", O + "/4_SHORTS"), (r"OTLUKBELI_KAPAK_EN", O + "/2_KAPAKLAR/Ingilizce"), (r"OTLUKBELI_INGILIZCE_SES", O + "/3_INGILIZCE"), (r"SHORT_(SEC|KONTROL)", O + "/5_KONTROL"),
         (r"ANKARA_SHORT_", N + "/6_SHORTS"), (r"(PLAKA_KONTROL|F_KLIP1|G_KONTROL)\.jpg$", N + "/7_KONTROL"),
         (r"[A-Z][a-z]+('s)?_[A-Za-z]+_.*\.mp4$", N + "/4_GORSELLER/Flow_videolari"), (r"[A-Z][a-z]+('s)?_[A-Za-z]+_.*\.(jpe?g|png)$", N + "/4_GORSELLER/Flow_resimleri")]
for y in sorted(glob.glob(M + "/*")):
    if not os.path.isfile(y) or time.time() - os.path.getmtime(y) < 600: continue
    h = next((k for r, k in KURAL if re.match(r, os.path.basename(y))), None)
    if h: tasi(y, h + "/" + os.path.basename(y))
# 2) Otlukbeli: yayınlanan işler
C = A + "/cikti/otlukbeli_savasi"; B = A + "/isler/otlukbeli_savasi"; T = sorted(glob.glob(A + "/cikti/otlukbeli_savasi_TAM_*.mp4"))
if T: kopya(T[-1], O + "/1_FILM/OTLUKBELI_FILM.mp4")
for i in (1, 2, 3): kopya(f"{C}/kapak/kapak_{i}.jpg", f"{O}/2_KAPAKLAR/Turkce/OTLUKBELI_KAPAK_{i}.jpg")
for y in glob.glob(C + "/shorts/*_short0*.mp4"): kopya(y, f"{O}/4_SHORTS/OTLUKBELI_SHORT_{y[-5]}.mp4")
kopya(B + "/dublaj/otlukbeli_savasi_EN.srt", O + "/3_INGILIZCE/OTLUKBELI_INGILIZCE_ALTYAZI.srt"); kopya(B + "/dublaj/otlukbeli_savasi_EN_dinle.mp4", O + "/3_INGILIZCE/OTLUKBELI_INGILIZCE_IZLE.mp4")
for d in ("tr", "en"): kopya(f"{B}/short/OTLUKBELI_SHORT_100_ADIM_{d}.srt", f"{O}/4_SHORTS/OTLUKBELI_SHORT_100_ADIM_{d}.srt")
# 3) Ankara: haritalar ve klipler film sırasıyla
P = json.load(open(DUZ + "/ankara_kurgu2.json", encoding="utf-8")); HR = json.load(open(DUZ + "/ankara_haritalar.json", encoding="utf-8")); K = N + "/2_KLIPLER"; ad = lambda s: s.translate(str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU"))
hs = [m[2:] for v in P.values() for m in v.split() if m[:2] == "H:"]; sira, no = {}, 0
for v in P.values():
    for m in v.split():
        if m[:2] == "H:": continue
        for k in (m.split(":")[3].split(",") if m[:2] == "K:" else [re.split(r"[+:]", m)[0]]):
            if k not in sira: no += 1; sira[k] = no
for i, h in enumerate(hs, 1):
    b = re.sub(r"[^A-Za-z0-9]+", "_", ad(HR[h].get("baslik", h))).strip("_"); kopya(f"{A}/isler/ankara_1402/harita/{h}.mp4", f"{N}/1_HARITALAR/{i:02d}_{b}.mp4")
for y in glob.glob(I + "/drone_*.mp4"):
    k = os.path.basename(y)[6:-4]; h = f"{K}/{sira[k]:03d}_{k}.mp4" if k in sira else f"{K}/Filmde_olmayan/{k}.mp4"
    for e in glob.glob(f"{K}/*_{k}.mp4") + glob.glob(f"{K}/Filmde_olmayan/{k}.mp4"):
        if e != h and re.fullmatch(rf"(\d{{3}}_)?{k}\.mp4", os.path.basename(e)) and not os.path.exists(h) and not KURU: os.makedirs(os.path.dirname(h), exist_ok=True); os.rename(e, h)
    kopya(y, h)
for y in glob.glob(A + "/isler/ankara_1402/drone/*_0.jpg"):
    k = os.path.basename(y)[:-4]
    if k in sira: kopya(y, f"{N}/4_GORSELLER/Film_kareleri/{sira[k]:03d}_{k}.jpg")
kopya(A + "/isler/ankara_1402/anlatim.wav", N + "/3_SES/ANKARA_ANLATIM_TURKCE.wav")
for a, b in (("DIKEY", "SHORT_FRAGMAN"), ("YATAY", "FRAGMAN_YATAY")): kopya(f"{I}/ANKARA_FRAGMAN_{a}.mp4", f"{N}/6_SHORTS/ANKARA_{b}.mp4")
kopya(A + "/isler/ankara_1402/dublaj_short/ankara_short_EN.srt", N + "/6_SHORTS/ANKARA_SHORT_INGILIZCE_ALTYAZI.srt")
if not KURU: os.makedirs(N + "/5_FILM", exist_ok=True)
kopya(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "FILM_TARIFI.md"), F + "/FILM_TARIFI.md")
for (t, d), n in sorted(say.items(), key=lambda x: x[0][1]): print(f"{t:6}{n:4}  {d}")
print("KURU DENEME" if KURU else "DUZEN TAMAM", time.strftime("%H:%M"), "· kökte kalan:", sum(os.path.isfile(x) for x in glob.glob(M + "/*")))
