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
import kalabalik as kb, alev_katmani as al, cv2
P = json.load(open(os.path.join(K, "kutuphane", "duzenler", "suvari_carpisma.json"))); P["sure_kare"] = 60
for b in P["birlikler"]: b["sayi"] = 40
kim, kr, fark = kb.benzet(P); A0, A1 = kr[0][0], kr[-1][0]; u = np.linalg.norm(A1[:, None] - A1[None], axis=2) + np.eye(80) * 99
ok("kalabalık: iki ordu birbirine yaklaşır", np.abs(A1[kim == 0].mean(0) - A1[kim == 1].mean(0))[0] < np.abs(A0[kim == 0].mean(0) - A0[kim == 1].mean(0))[0] * .6)
ok("kalabalık: atlar iç içe geçmez", (u.min(1) > .9).mean() > .95); ok("kalabalık: temasta dövüş başlar", kr[-1][3].any())
Z = lambda **k: kb.govde("atli", 1.0, mizrak=False, **k)[:, :3]
ok("kalabalık: at gerçekten şaha kalkar / yere yatar (çizimde)", Z(saha=.8, binici=False)[:, 2].max() > Z(binici=False)[:, 2].max() + .5 and Z(dus=1.0, binici=False)[:, 2].max() < 1.4)
ok("kalabalık: sancak süvarinin üstünde görünür", Z(sancak=True)[:, 2].max() > 4)
ok("kalabalık: düşen yatar, kalkan ayağa kalkar, yaralı yerde kalır", kb.dusen(.8, True, 1.)[:, 2].max() < .9 and kb.dusen(2.5, True, 1.)[:, 2].max() > 1.8 and kb.dusen(2.5, False, 1.)[:, 2].max() < 1.5)
ok("kalabalık: temasta atlar da biniciler de düşer", max(k[5].max() for k in kr) > .5 and (kr[-1][6] >= 0).sum() >= 3)
V_ = [o for o in fark["olay"] if o[1] == "vurus"]; ok("kalabalık: vuruş anları kaydedilir ve hep düşmana gider", len(V_) > 5 and all(kim[a] != kim[h] for _, _, a, h in V_))
ok("kalabalık: vurulan geri savrulur", max(k[8].max() for k in kr) > .8); ok("kalabalık: kılıç iner", kb.kilic(.55) > 1.4 and kb.kilic(.72) < 0)
ok("kalabalık: boylar birbirinden farklı", np.ptp(fark["boy"]) > .08); P["birlikler"][0]["hedef"] = "yok"; ok("kalabalık: yanlış hedef reddedilir", red(lambda: kb.benzet(P)))
r = np.full((704, 1280, 3), 120, np.uint8); cv2.imwrite(d + "/r.jpg", r); al.main(d + "/r.jpg", d + "/a.mp4", [{"an": .5, "x": .5, "y": .5, "aci": 180, "boy": .2}], 2)
c = cv2.VideoCapture(d + "/a.mp4"); F = [c.read()[1].astype(float) for _ in range(30)]
ok("alev: ateşten önce görüntü değişmez", np.abs(F[3] - F[0]).mean() < .5); ok("alev: ateş anında namlu solunda turuncu parlama", (F[8][330:370, 480:600, 2] - F[8][330:370, 480:600, 0]).mean() > 30)
ok("alev: alev söner, duman kalır", F[24][250:400, 380:620].mean() > 128 and (F[24][330:370, 480:600, 2] - F[24][330:370, 480:600, 0]).mean() < 15)
import derinlik_kare as dk, carpma_sesi as cs
g = np.zeros((360, 640, 3), np.uint8); g[:, ::40] = 255; D = np.zeros((120, 213), np.float32); D[60:] = 1        # üst yarı ufuk, alt yarı yakın
a, b = dk.yurut(g, D, 0.0, "sag").astype(int), dk.yurut(g, D, 1.0, "sag").astype(int)
kay = lambda y: max(range(-40, 41), key=lambda s: (np.roll(a[y, 100:540, 0], s) * b[y, 100:540, 0]).sum() if abs(s) < 20 else -1)
ok("derinlik: yakın nesne ufuktan farklı kayar", abs(kay(320) - kay(40)) >= 10); ok("derinlik: siyah delik/kenar oluşmaz", dk.yurut(np.full((360, 640, 3), 90, np.uint8), D, 1.0, "ic").min() >= 89)
S = cs.iz([{"an": .5, "tip": "vurus", "uzak": 12}, {"an": 1.2, "tip": "dusus", "uzak": 12}], 48000, 24000, oran=1.2)
ok("ses: vuruş tam anında başlar (yavaşlatma dahil)", np.abs(S[:14300]).max() == 0 and np.abs(S[14400:16000]).max() > .2); ok("ses: düşme gümbürtüsü gelir, patlama yok", np.abs(S[34560:40000]).max() > .1 and np.abs(S).max() <= 1)
import film_kurgu as fk; from unittest import mock
with mock.patch.object(dk, "derinlik", side_effect=RuntimeError("model yok")): fk.bolum_kare(d + "/r.jpg", 1.0, d + "/bk.mp4")
ok("derinlik: model yoksa film eski yöntemle sürer", os.path.getsize(d + "/bk.mp4") > 1000 and fk.bolum_kare._yok)
print(sum(T), "/", len(T)); sys.exit(not all(T))
