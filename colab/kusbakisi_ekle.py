"""Benzer duran karelerin yerine kuş bakışı ordu çekimleri: is.json'un sonuna ekler, film.json'da kareyi klibe çevirir (anlatım aynı).
python kusbakisi_ekle.py ISLER_KLASORU kusbakisi.json"""
import json, os, shutil, sys
K, S = sys.argv[1], json.load(open(sys.argv[2])); iy, fy = K + "/is.json", K + "/film.json"
for y in (iy, fy): os.path.exists(y[:-5] + "_kus_oncesi.json") or shutil.copy(y, y[:-5] + "_kus_oncesi.json")
I, F = json.load(open(iy)), json.load(open(fy)); var = {c["ad"] for c in I["cekimler"]}
BAS = "High aerial drone photograph looking down at about forty five degrees, enormous scale, 15th century Anatolian battlefield in a dry steppe valley with pale limestone slopes: "
SON = ". Individual soldiers are tiny, no faces, no close figures, natural colours, clear daylight, soft atmospheric haze, crisp ground texture, photorealistic large scale historical epic film still shot from a helicopter, real landscape, not a video game, no text, no icons, no modern roads, no buildings"
for b in F["bolumler"]:
    s = S.get(b.get("kare") if b.get("tip") == "kare" else b.get("dosya") or "")      # anahtar: kare dosyası ya da değişecek klibin adı
    if b.get("tip") not in ("kare", "klip") or not s: continue
    if s["ad"] not in var:
        I["cekimler"].append({"ad": s["ad"], "plan": "genis", "tohum": 7, "kare_istem": BAS + s["k"] + SON, "istem": s["h"] + ", enormous scale, tiny soldiers keep their formation, realistic motion, steady smooth aerial shot, historical epic film"})
    b.update(tip="klip", dosya=s["ad"]); b.pop("kare", None); b.pop("hareket", None); print("kuş bakışı:", s["ad"], (b.get("anlatim") or "")[:60])
json.dump(I, open(iy, "w"), ensure_ascii=False, indent=1); json.dump(F, open(fy, "w"), ensure_ascii=False, indent=1); print("CEKIM", len(I["cekimler"]))
