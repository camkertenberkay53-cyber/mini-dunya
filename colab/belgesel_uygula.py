"""Slayt gösterisi hissini kaldırır: duran kareler → ordu animasyonu / gerçek video; tekrar eden bölümler 15 dk için atlanır.
python belgesel_uygula.py ISLER_KLASORU belgesel.json   (yinelenebilir; yedek: *_belgesel_oncesi.json)"""
import json, os, shutil, sys
K, S = sys.argv[1], json.load(open(sys.argv[2])); iy, fy = K + "/is.json", K + "/film.json"
for y in (iy, fy): os.path.exists(y[:-5] + "_belgesel_oncesi.json") or shutil.copy(y, y[:-5] + "_belgesel_oncesi.json")
I, F = json.load(open(iy)), json.load(open(fy)); B = F["bolumler"]; ad = [c["ad"] for c in I["cekimler"]]
for i in S["atla"]: B[i]["atla"] = True
for i, (o, ses) in S["ordu"].items():
    b = B[int(i)]; assert b["tip"] in ("kare", "ordu", "harita"), (i, b["tip"]); b.update(tip="ordu", ordu=o, ses=ses); b.pop("kare", None); b.pop("hareket", None)
for i, k in S.get("zemin_klip", {}).items(): assert B[int(i)]["tip"] == "alinti"; B[int(i)]["zemin_klip"] = k
for b in B:
    e = S.get("ek", {}).get(b.get("dosya")) if b["tip"] == "klip" else None
    b.pop("ek", None); b.pop("ek_once", None)
    if e: b.update(e)
for n, c in enumerate(I["cekimler"]):
    if c["ad"] in S["video"]:
        c.pop("sadece_kare", None); c["istem"] = S["video"][c["ad"]] + ". Subtle realistic motion, natural anatomy, live-action historical film, 35mm"
        for b in B:
            if b.get("kare") == f"{n:02d}_kare.jpg" and b["tip"] == "kare": b.update(tip="klip", dosya=c["ad"]); b.pop("kare"); b.pop("hareket", None)
json.dump(I, open(iy, "w"), ensure_ascii=False, indent=1); json.dump(F, open(fy, "w"), ensure_ascii=False, indent=1)
print("KALAN DURAN KARE:", [(i, b["kare"], (b.get("anlatim") or "")[:40]) for i, b in enumerate(B) if b["tip"] == "kare" and not b.get("atla")])
u = [b["dosya"] for b in B if b["tip"] == "klip" and not b.get("atla") and b["dosya"][0] == "u"]
print("YALNIZ", " ".join(u + list(S["video"])))
