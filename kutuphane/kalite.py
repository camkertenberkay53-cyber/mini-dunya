"""Kütüphane kalite ayıklama: Sketchfab/Objaverse modellerinin yazar önizlemelerini indirir, CLIP ile
(1) konu uygunluğu (sorgu metniyle benzerlik) ve (2) gerçekçilik (dokulu/gerçekçi vs. low-poly/çizgi film/dokusuz) puanlar.
Çıktı: kalite.json (kimlik -> puanlar, karar) + önizleme kontak sayfaları. Kullanım: python kalite.py TUM.json CIKTI"""
import gzip, io, json, math, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

import torch, open_clip
from PIL import Image, ImageDraw

TUM, CIKTI = sys.argv[1], sys.argv[2]
os.makedirs(f"{CIKTI}/onizleme", exist_ok=True)
UA = {"User-Agent": "mini-dunya-kutuphane"}
HF = "https://huggingface.co/datasets/allenai/objaverse/resolve/main/"


def al(url, n=4):
    for _ in range(n):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            err = e
    raise err


tum = [v for v in json.load(open(TUM)) if "sketchfab" in v["kaynak"]]
hedef = {v["kimlik"]: v for v in tum}
print("puanlanacak model:", len(hedef), flush=True)

# 1) önizleme adresleri (Objaverse meta verisi)
kucuk = {}
def parca(i):
    d = json.loads(gzip.decompress(al(f"{HF}metadata/000-{i:03d}.json.gz")))
    out = {}
    for uid, v in d.items():
        if uid in hedef:
            ims = sorted((v.get("thumbnails") or {}).get("images", []), key=lambda x: x.get("width", 0))
            sec = [x for x in ims if x.get("width", 0) >= 256] or ims
            if sec: out[uid] = sec[0]["url"]
    return out
with ThreadPoolExecutor(8) as ex:
    for o in ex.map(parca, range(160)): kucuk.update(o)
print("önizleme adresi:", len(kucuk), flush=True)

# 2) indir
def resim(uid):
    try:
        return uid, Image.open(io.BytesIO(al(kucuk[uid], 2))).convert("RGB")
    except Exception:  # noqa: BLE001
        return uid, None
with ThreadPoolExecutor(24) as ex:
    resimler = {u: im for u, im in ex.map(resim, list(kucuk)) if im is not None}
print("indirilen önizleme:", len(resimler), flush=True)

# 3) CLIP
torch.set_num_threads(os.cpu_count() or 4)
model, _, on = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k")
tok = open_clip.get_tokenizer("ViT-B-32"); model.eval()
def metin(ts):
    with torch.no_grad():
        e = model.encode_text(tok(ts)); return e / e.norm(dim=-1, keepdim=True)
IYI = metin(["a detailed realistic textured 3D model", "a photorealistic 3D scan", "a high quality game asset with realistic textures"])
KOTU = metin(["a low poly cartoon 3D model", "an untextured grey clay 3D model", "a simple stylized toy", "a blurry broken 3D model", "a screenshot of a user interface"])
sorgular = sorted({v.get("sorgu", "") for v in tum})
S = metin([f"a 3D model of a {q}" for q in sorgular]); sidx = {q: i for i, q in enumerate(sorgular)}
GENEL = metin(["a 3D model of an object", "a 3D model of a person", "a 3D model of a building", "a 3D model of a vehicle", "a 3D model of an animal", "a 3D model of a plant"])

uids = list(resimler); emb = {}
with torch.no_grad():
    for i in range(0, len(uids), 64):
        b = torch.stack([on(resimler[u]) for u in uids[i:i + 64]])
        e = model.encode_image(b); e = e / e.norm(dim=-1, keepdim=True)
        for u, x in zip(uids[i:i + 64], e): emb[u] = x
        if i % 1280 == 0: print("clip", i, flush=True)

CELDIRICI_AD = ["a statue or sculpture", "a toy", "a skeleton", "a landscape terrain", "a building", "a modern car", "an engine or machine part",
               "a fruit or food", "a sea creature", "a playground", "a fantasy monster or creature", "a sword or weapon", "a piece of furniture",
               "a robot or mech", "a cartoon character", "a modern person in casual clothes", "a spaceship", "an insect", "a chess piece", "a bust or head"]
CEL = metin(CELDIRICI_AD)
sorgu_cel = {}
for q, i in sidx.items():   # sorguya çok benzeyen çeldiricileri çıkar (örn. "sword" sorgusunda "a sword or weapon")
    benz = (S[i] @ CEL.T)
    sorgu_cel[q] = [j for j in range(len(CELDIRICI_AD)) if float(benz[j]) < 0.80]

sonuc = {}
for u, x in emb.items():
    v = hedef[u]; q = v.get("sorgu", "")
    gercek = float(torch.softmax(100 * torch.cat([x @ IYI.T, x @ KOTU.T]), 0)[:3].sum())
    cel = sorgu_cel[q]
    log = torch.cat([(x @ S[sidx[q]]).reshape(1), x @ CEL[cel].T]) * 100
    konu = float(torch.softmax(log, 0)[0])          # sorgu, çeldiricilere karşı olasılık
    begeni = math.log10(1 + (v.get("begeni") or 0)) / 4
    puan = 0.40 * gercek + 0.45 * konu + 0.15 * min(1.0, begeni)
    karar = "iyi" if (konu >= 0.55 and gercek >= 0.5 and puan >= 0.6) else ("orta" if konu >= 0.35 and puan >= 0.45 else "ele")
    sonuc[u] = {"gercekcilik": round(gercek, 3), "konu": round(konu, 3), "puan": round(puan, 3), "karar": karar,
                "sorgu": q, "kategori": v.get("kategori"), "ad": v.get("ad"), "veri_seti": v.get("veri_seti")}
json.dump(sonuc, open(f"{CIKTI}/kalite.json", "w"), ensure_ascii=False, indent=0)
# yapay zekâ seçici için: görüntü gömmeleri (float16) + önizleme adresleri
import numpy as np
_u = list(emb); np.save(f"{CIKTI}/gomme.npy", torch.stack([emb[u] for u in _u]).numpy().astype("float16"))
json.dump({"uid": _u, "kucuk": {u: kucuk[u] for u in _u}}, open(f"{CIKTI}/gomme_dizin.json", "w"))
say = {}
for r in sonuc.values(): say[r["karar"]] = say.get(r["karar"], 0) + 1
print("KARAR", say, flush=True)

# 4) kontak sayfaları (anahtar sorgular: en iyi 24)
ANAHTAR = os.environ.get("ANAHTAR", "horse,war horse,horse archer,cavalry,knight,medieval soldier,byzantine soldier,cataphract,"
          "mamluk,seljuk,janissary,ottoman,archer,galley,galleon,carrack,t-34,tiger tank,sherman tank,ww2 german soldier,"
          "ww2 soviet soldier,battleship,aircraft carrier,spitfire,castle,catapult,trebuchet,siege tower,cannon,ruined building").split(",")
for q in ANAHTAR:
    al_ = sorted([u for u, r in sonuc.items() if (r["sorgu"] or "") == q], key=lambda u: -sonuc[u]["puan"])[:24]
    if not al_: continue
    W, H = 6 * 256, math.ceil(len(al_) / 6) * 170   # (kontak sayfası 256x144 önizleme + yazı)
    sayfa = Image.new("RGB", (W, H), (20, 20, 20)); d = ImageDraw.Draw(sayfa)
    for i, u in enumerate(al_):
        im = resimler[u].copy(); im.thumbnail((256, 256))
        x, y = (i % 6) * 256, (i // 6) * 170
        sayfa.paste(im, (x, y)); r = sonuc[u]
        d.text((x + 4, y + 150), f"{i+1} {r['karar']} p{r['puan']:.2f} k{r['konu']:.2f} g{r['gercekcilik']:.2f}", fill=(255, 255, 0) if r["karar"] == "iyi" else (200, 200, 200))
    sayfa.save(f"{CIKTI}/onizleme/{q.replace(' ', '_')}.jpg", quality=80)
    json.dump(al_, open(f"{CIKTI}/onizleme/{q.replace(' ', '_')}.json", "w"))
print("bitti")
