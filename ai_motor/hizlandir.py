"""HIZLI SÜRÜM: video klip sayısını N'ye indirir; düşen çekimler 'canlı kare' (2.5D hareketli fotoğraf) olur.
Korunanlar (öncelik sırasıyla): zaten üretilmiş klipler, açılış kancası (ilk 10 film bölümü), kahraman çekimler,
uzun plan zincirleri (devam + öncülü), diyalog/arazi çekimleri. Kalanlar filme yayılmış biçimde seçilir.
Kullanım: python ai_motor/hizlandir.py IS.json FILM.json CIKTI_DIZIN N"""
import json, os, re, shutil, sys

is_yol, film_yol, cikti, N = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
J, F = json.load(open(is_yol)), json.load(open(film_yol))
for y in (is_yol, film_yol):
    if not os.path.exists(y + ".hizli_yedek"):
        shutil.copy(y, y + ".hizli_yedek")
C = J["cekimler"]
video = [i for i, c in enumerate(C) if not c.get("sadece_kare") and not c.get("konusma") and not c.get("arazi")]
hazir = {i for i in video if os.path.exists(os.path.join(cikti, f"{i:02d}_{C[i]['ad']}.mp4"))}
sira = {b.get("dosya"): k for k, b in enumerate(F["bolumler"]) if b.get("tip") == "klip"}   # film içindeki yeri
koru = set(hazir)
for i in video:
    if sira.get(C[i]["ad"], 999) < 10 or C[i].get("kahraman"):
        koru.add(i)
for i in video:                                   # zincir: devam çekimi ve öncülleri birlikte
    if C[i].get("girdi") == "ONCEKI_SON_KARE":
        k = i
        while k >= 0 and (k == i or C[k + 1].get("girdi") == "ONCEKI_SON_KARE"):
            koru.add(k); k -= 1
kalan = [i for i in video if i not in koru]
yer = max(0, N - len(koru))
if yer and kalan:                                 # kalan yeri filme eşit yayılmış seç
    adim = len(kalan) / yer
    sec = {kalan[int(k * adim)] for k in range(min(yer, len(kalan)))}
else:
    sec = set()
dusur = [i for i in kalan if i not in sec]
for i in dusur:
    C[i]["sadece_kare"] = True
ad_kare = {C[i]["ad"]: f"{i:02d}_kare.jpg" for i in dusur}
hareket = ["ic", "sag", "dis", "sol"]
for k, b in enumerate(F["bolumler"]):
    if b.get("tip") == "klip" and b.get("dosya") in ad_kare:
        F["bolumler"][k] = {"tip": "kare", "kare": ad_kare[b["dosya"]], "sure": 5, "hareket": hareket[k % 4],
                            "anlatim": b.get("anlatim", ""), "ton": b.get("ton", ""),
                            **({"vurus": True} if b.get("vurus") else {})}
F["hizli"] = {"klip": len(video) - len(dusur), "kareye_dusen": len(dusur)}
json.dump(J, open(is_yol, "w"), ensure_ascii=False, indent=1)
json.dump(F, open(film_yol, "w"), ensure_ascii=False, indent=1)
print(f"HIZLI: video klip {len(video)} → {len(video) - len(dusur)} (hazır {len(hazir)}, korunan {len(koru)}, "
      f"kareye düşen {len(dusur)})", flush=True)
