"""Film2 modüllerinin çevrimdışı sınaması (GPU ve ağ gerekmez): python deneyler/film2/sinama.py"""
import json, os, sys, tempfile
import numpy as np, soundfile as sf
K = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "ai_motor"); sys.path[:0] = [K, os.path.join(K, "kutuphane")]
import manifesto as mf, ret_kapisi as rk, karakter_seti as ks, ses_degistir as sd, yonetmen as yn
T = []
def ok(ad, k): T.append(bool(k)); print("✓" if k else "✗ HATA", ad)
d = tempfile.mkdtemp(); isj = os.path.join(d, "is.json")
json.dump({"ad": "deneme", "cekimler": [{"ad": "s000", "kare_istem": "janissary with matchlock", "istem": "x", "tohum": 7},
                                       {"ad": "s001", "kare_istem": "sipahi", "istem": "y"}, {"ad": "s002", "kare_istem": "still", "sadece_kare": True}]}, open(isj, "w"))
for i in range(3): open(f"{d}/{i:02d}_kare.jpg", "wb").write(b"kare%d" % i)
open(f"{d}/01_s001.mp4", "wb").write(b"v")
m = mf.kur(isj, d); S = m["sahneler"]
ok("kayıt: 3 sahne, video durumu doğru", [S[k]["video_durum"] for k in ("s000", "s001", "s002")] == ["bekliyor", "hazir", "gerekmez"])
mf.main(["onayla", d, "s001"]); mf.main(["kurgu", d, "s001", "cekim1", "0-43"]); m = mf.kur(isj, d)
ok("kayıt: tazelemede onay ve elle kurgu korunur", m["sahneler"]["s001"]["onay"] == "onayli" and m["sahneler"]["s001"]["kurgu"] == "cekim1 0-43")
open(f"{d}/01_kare.jpg", "wb").write(b"yeni"); m = mf.kur(isj, d)
ok("kayıt: kare değişince onay düşer", m["sahneler"]["s001"]["onay"] == "bekliyor")
ok("kayıt: bekleyen listesi", mf.bekleyenler(m) == ["s000"])
h = lambda g, t="kiyafet": {"hatalar": [{"tur": t, "guven": g, "aciklama": "bare head", "duzelt": "tall white janissary cap"}]}
ok("ret: emin hata → ret", rk.karar(h(9))[0] == "ret"); ok("ret: şüpheli → insan", rk.karar(h(6))[0] == "insan")
ok("ret: zayıf → geçti", rk.karar(h(2))[0] == "gecti"); ok("ret: temiz → geçti", rk.karar({"hatalar": []})[0] == "gecti")
ok("ret: cevap yok/bozuk → insan (sessiz geçmez)", rk.karar(None)[0] == rk.karar({"x": 1})[0] == rk.karar({"hatalar": [{"tur": "silah", "guven": "?"}]})[0] == "insan")
cev = {"n": 0}
def sahte(y, s): cev["n"] += 1; return h(9) if y.endswith("00_kare.jpg") else {"hatalar": []}
r = rk.main(isj, d, "otlukbeli", 2, sahte); j = json.load(open(isj))
ok("ret: hatalı kare taşındı, istem ve tohum yenilendi", r == 3 and not os.path.exists(f"{d}/00_kare.jpg") and len(os.listdir(f"{d}/_ret")) == 1 and "janissary cap" in j["cekimler"][0]["kare_istem"] and j["cekimler"][0]["tohum"] == 218)
n0 = cev["n"]; r = rk.main(isj, d, "otlukbeli", 2, sahte); ok("ret: temiz kare ikinci kez sorulmaz", r == 0 and cev["n"] == n0)
for tur in (2, 3): open(f"{d}/00_kare.jpg", "wb").write(b"t%d" % tur); r = rk.main(isj, d, "otlukbeli", 2, sahte)
ok("ret: iki turdan sonra insana bırakır, kare silinmez", r == 0 and mf.oku(d)["sahneler"]["s000"]["donem"] == "insan" and os.path.exists(f"{d}/00_kare.jpg"))
s = rk.soru("otlukbeli", "x"); ok("ret: soru ordu kartlarını ve yılı içerir", "1473" in s and "janissary" in s and "Akkoyunlu" in s)
ok("karakter: Fatih 5 görünüş", len(ks.set_isi("fatih", "otlukbeli")) == 5)
def red(f):
    try: f(); return False
    except ValueError: return True
ok("karakter: Atatürk için set yok", red(lambda: ks.set_isi("ataturk", "canakkale_savasi"))); ok("karakter: Fatih Mohaç'ta yok", red(lambda: ks.set_isi("fatih", "mohac")))
ok("kamera: düello → elde kamera, 50mm, 3 sn", yn.kamera_sec({"sahne_turu": "duello"})[1:] == ("50mm", 3.0)); ok("kamera: tür yoksa eski davranış", yn.kamera_sec({"kamera": "orbit"})[0] == "orbit")
ok("yönetmen istemi biçimlenir", "duello" in yn.SENARYO.format(konu="a", olgular="b", sn=1, dk=1, harita_notu="", kisa_notu="", sahne_turleri="|".join(yn.KAMERA)))
kd = os.path.join(d, "ses_katman"); os.makedirs(kd); t = np.linspace(0, 1, 48000, dtype=np.float32); a, b = np.sin(300 * t) * .3, np.sin(900 * t) * .2
sf.write(kd + "/anlatim.flac", a / 4, 48000, subtype="PCM_24"); sf.write(kd + "/muzik.flac", b / 4, 48000, subtype="PCM_24")
ok("ses: katmanlar toplamı aynı karışımı verir", np.abs(sd.karistir(kd, {})[0] - (a + b)).max() < 1e-4)
ok("ses: müzik kapatılır, anlatım aynı kalır", np.abs(sd.karistir(kd, {"muzik": "kapali"})[0] - a).max() < 1e-4)
print(sum(T), "/", len(T)); sys.exit(not all(T))
