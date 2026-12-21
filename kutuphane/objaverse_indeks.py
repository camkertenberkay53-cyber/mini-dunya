"""Objaverse (allenai/objaverse, Hugging Face) meta verisinden ticari kullanıma uygun (CC0, CC-BY) modellerin dizinini kurar.
Çıktı: satır başına bir JSON (uid, ad, metin, lisans, yazar, url, yuz, begeni, yol)."""
import gzip, json, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

HF = "https://huggingface.co/datasets/allenai/objaverse/resolve/main/"
UA = {"User-Agent": "mini-dunya-kutuphane"}
IZIN = {"by": "CC-BY 4.0", "cc0": "CC0", "cc-by": "CC-BY 4.0"}


def al(yol):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(HF + yol, headers=UA), timeout=300) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            err = e
    raise err


def lis(v):
    l = v.get("license")
    if isinstance(l, dict): l = l.get("label") or l.get("slug") or ""
    l = (l or "").lower()
    if "creative commons" in l or "attribution" in l:
        if "noncommercial" in l or "non-commercial" in l or "sharealike" in l or "noderiv" in l: return None
        return "CC-BY 4.0"
    if "cc0" in l or "public domain" in l: return "CC0"
    return IZIN.get(l)


yollar = json.loads(gzip.decompress(al("object-paths.json.gz")))
print("toplam nesne:", len(yollar), flush=True)
cikti = gzip.open(sys.argv[1], "wt")
lis_say = {}


def parca(i):
    return json.loads(gzip.decompress(al(f"metadata/000-{i:03d}.json.gz")))


n = 0
with ThreadPoolExecutor(8) as ex:
    for d in ex.map(parca, range(160)):
        for uid, v in d.items():
            l = lis(v); ham = str(v.get("license"))[:30]; lis_say[ham] = lis_say.get(ham, 0) + 1
            if not l or uid not in yollar: continue
            etik = [t.get("name", "") for t in v.get("tags", []) if isinstance(t, dict)]
            kat = [c.get("name", "") for c in v.get("categories", []) if isinstance(c, dict)]
            u = v.get("user") or {}
            cikti.write(json.dumps({"uid": uid, "ad": v.get("name", ""), "metin": " ".join([v.get("name", "")] + etik + kat).lower(),
                                    "etiketler": etik[:15], "lisans": l, "yazar": u.get("username"), "yazar_ad": u.get("displayName"),
                                    "url": v.get("viewerUrl") or f"https://sketchfab.com/3d-models/{uid}", "yuz": v.get("faceCount") or 0,
                                    "begeni": v.get("likeCount") or 0, "anim": v.get("animationCount") or 0, "yol": yollar[uid]},
                                   ensure_ascii=False) + "\n")
            n += 1
cikti.close()
print("ticari uygun model:", n)
print("lisans dağılımı (ilk 12):", sorted(lis_say.items(), key=lambda x: -x[1])[:12])
