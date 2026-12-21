"""Katalogda ad/etiket araması + önizleme kontak sayfası; seçilen modelleri (SEC) indirir.
ARA dosyası: satır başına 'başlık: kelime1|kelime2 ...' (herhangi biri ad/etikette geçerse aday).
SEC dosyası: satır başına uid. Çıktı: ara/<başlık>.jpg + .json, secim/<uid>/model.glb + secim/secim.json"""
import gzip, io, json, math, os, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw

TUM, KAL, ARA, SEC, CIKTI = sys.argv[1:6]
HF = "https://huggingface.co/datasets/allenai/objaverse/resolve/main/"
UA = {"User-Agent": "mini-dunya-kutuphane"}
def al(u, n=4):
    for _ in range(n):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=180) as r: return r.read()
        except Exception as e: err = e  # noqa: BLE001
    raise err
tum = {v["kimlik"]: v for v in json.load(open(TUM)) if "sketchfab" in v["kaynak"]}
kal = json.load(open(KAL))
os.makedirs(f"{CIKTI}/ara", exist_ok=True); os.makedirs(f"{CIKTI}/secim", exist_ok=True)

aramalar = []
for s in open(ARA).read().splitlines():
    if ":" in s:
        b, k = s.split(":", 1); aramalar.append((b.strip(), [x.strip().lower() for x in k.split("|") if x.strip()]))
aday = {}
for b, kel in aramalar:
    l = []
    for u, v in tum.items():
        t = (str(v.get("ad", "")) + " " + " ".join(v.get("etiketler") or [])).lower()
        if any(re.search(r"\b" + re.escape(k) + r"\b", t) for k in kel) and kal.get(u, {}).get("karar") in ("iyi", "orta"):
            l.append(u)
    l.sort(key=lambda u: -kal[u]["puan"]); aday[b] = l[:36]
gerek = {u for l in aday.values() for u in l}
sec = [x.strip() for x in open(SEC).read().split() if x.strip()] if os.path.exists(SEC) else []
yol = json.loads(gzip.decompress(al(HF + "object-paths.json.gz")))

kucuk = {}
def parca(i):
    d = json.loads(gzip.decompress(al(f"{HF}metadata/000-{i:03d}.json.gz"))); o = {}
    for u in gerek & d.keys():
        ims = sorted((d[u].get("thumbnails") or {}).get("images", []), key=lambda x: x.get("width", 0))
        s2 = [x for x in ims if x.get("width", 0) >= 256] or ims
        if s2: o[u] = s2[0]["url"]
    return o
if gerek:
    with ThreadPoolExecutor(8) as ex:
        for o in ex.map(parca, range(160)): kucuk.update(o)
def resim(u):
    try: return u, Image.open(io.BytesIO(al(kucuk[u], 2))).convert("RGB")
    except Exception: return u, None  # noqa: BLE001
with ThreadPoolExecutor(24) as ex:
    res = {u: im for u, im in ex.map(resim, list(kucuk)) if im}
for b, l in aday.items():
    l = [u for u in l if u in res]
    if not l: print("aday yok:", b); continue
    sayfa = Image.new("RGB", (6 * 256, math.ceil(len(l) / 6) * 170), (20, 20, 20)); d = ImageDraw.Draw(sayfa)
    for i, u in enumerate(l):
        im = res[u].copy(); im.thumbnail((256, 144)); x, y = (i % 6) * 256, (i // 6) * 170
        sayfa.paste(im, (x, y)); d.text((x + 4, y + 150), f"{i+1} {u[:8]} y{(tum[u].get('yuz') or 0)//1000}k", fill=(255, 255, 0))
    sayfa.save(f"{CIKTI}/ara/{b}.jpg", quality=80)
    json.dump([{"no": i + 1, "uid": u, "ad": tum[u].get("ad"), "yuz": tum[u].get("yuz"), "anim": tum[u].get("animasyonlu")} for i, u in enumerate(l)],
              open(f"{CIKTI}/ara/{b}.json", "w"), ensure_ascii=False, indent=0)
    print(b, len(l))
secjson = []
for u in sec:
    try:
        v = al(HF + yol[u]); os.makedirs(f"{CIKTI}/secim/{u}", exist_ok=True); open(f"{CIKTI}/secim/{u}/model.glb", "wb").write(v)
        t = tum.get(u, {}); secjson.append({"uid": u, "ad": t.get("ad"), "kunye": t.get("kunye"), "lisans": t.get("lisans"), "boyut_mb": round(len(v) / 1e6, 1)})
        print("indirildi", u, round(len(v) / 1e6, 1), "MB")
    except Exception as e: print("hata", u, e)  # noqa: BLE001
json.dump(secjson, open(f"{CIKTI}/secim/secim.json", "w"), ensure_ascii=False, indent=1)
