"""Yapay zekâ varlık seçici: senaryodaki her rol için kütüphaneden en uygun modelleri CLIP ile seçer.
Puan = rol metnine benzerlik (görüntü gömmesi) + gerçekçilik + beğeni; oyun kaynaklı/telif riskli adlar elenir.
Kullanım: python secici.py ROLLER.json KATALOG_DIZINI CIKTI
ROLLER.json: {"rol_adi": {"metin": ["...", "..."], "adet": 3, "yuz_max": 300000, "olumsuz": ["statue", ...]}}"""
import io, json, math, os, re, sys, urllib.request
import numpy as np, torch, open_clip
from PIL import Image, ImageDraw

ROL, KD, CIKTI = sys.argv[1:4]
os.makedirs(CIKTI, exist_ok=True)
roller = json.load(open(ROL))
tum = {v["kimlik"]: v for v in json.load(open(f"{KD}/TUM.json"))}
kal = json.load(open(f"{KD}/kalite.json"))
E = torch.from_numpy(np.load(f"{KD}/gomme.npy").astype("float32"))
dz = json.load(open(f"{KD}/gomme_dizin.json")); U = dz["uid"]
YASAK = re.compile(r"kingdom hearts|total war|machiavell|\bmod\b|warcraft|world of warcraft|lothric|dark souls|skyrim|elder scrolls|witcher|"
                   r"assassin|mount ?& ?blade|bannerlord|fortnite|overwatch|league of legends|dota|halo|star wars|marvel|disney|pokemon|"
                   r"minecraft|ripped|rip\b|game ready.*from|genshin|final fantasy|zelda|nintendo|blizzard|diablo|age of empires|"
                   r"for honor|kingdom come|game of thrones|lord of the rings|lotr|hobbit|gothic ii|gothic 2|hearthstone", re.I)
model, _, _ = open_clip.create_model_and_transforms("ViT-B-32", pretrained="laion2b_s34b_b79k")
tok = open_clip.get_tokenizer("ViT-B-32"); model.eval()
def metin(ts):
    with torch.no_grad():
        e = model.encode_text(tok(ts)); return e / e.norm(dim=-1, keepdim=True)
GENEL_OLUMSUZ = ["a statue or sculpture", "a toy", "a cartoon character", "a low poly stylized model", "a fantasy creature", "a skeleton",
                 "an untextured grey model", "a bust", "a chess piece", "a modern object"]
secim, rapor = {}, {}
for rol, r in roller.items():
    poz = metin([f"a realistic 3D model of {t}" for t in r["metin"]]).mean(0); poz = poz / poz.norm()
    ol = metin(GENEL_OLUMSUZ + [f"a 3D model of {t}" for t in r.get("olumsuz", [])])
    s_poz = E @ poz; s_ol = (E @ ol.T).max(1).values
    puanlar = []
    for i, u in enumerate(U):
        v = tum.get(u); k = kal.get(u)
        if not v or not k: continue
        ad = f"{v.get('ad','')} {' '.join(v.get('etiketler') or [])}"
        if YASAK.search(ad): continue
        yuz = v.get("yuz") or 0
        if yuz > r.get("yuz_max", 400000) or yuz < r.get("yuz_min", 300): continue
        ayrim = float(s_poz[i] - s_ol[i])          # role, olumsuzlardan ne kadar daha çok benziyor
        p = 1.6 * float(s_poz[i]) + 1.2 * ayrim + 0.25 * k["gercekcilik"] + 0.05 * math.log10(1 + (v.get("begeni") or 0))
        puanlar.append((p, u, float(s_poz[i]), ayrim))
    puanlar.sort(reverse=True)
    ust = puanlar[:24]
    secim[rol] = [u for _, u, sp, ay in ust[: r.get("adet", 3)] if ay > r.get("ayrim_min", 0.0)]
    rapor[rol] = [{"uid": u, "ad": tum[u].get("ad"), "puan": round(p, 3), "benzerlik": round(sp, 3), "ayrim": round(ay, 3),
                   "yuz": tum[u].get("yuz"), "kunye": tum[u].get("kunye")} for p, u, sp, ay in ust]
    # kontak sayfası (ilk 12; seçilenler yeşil)
    sayfa = Image.new("RGB", (6 * 256, 2 * 170), (20, 20, 20)); d = ImageDraw.Draw(sayfa)
    for j, (p, u, sp, ay) in enumerate(ust[:12]):
        try:
            with urllib.request.urlopen(dz["kucuk"][u], timeout=60) as rr: im = Image.open(io.BytesIO(rr.read())).convert("RGB")
            im.thumbnail((256, 144)); sayfa.paste(im, ((j % 6) * 256, (j // 6) * 170))
        except Exception: pass  # noqa: BLE001
        d.text(((j % 6) * 256 + 4, (j // 6) * 170 + 150), f"{j+1} {u[:8]} {p:.2f}", fill=(0, 255, 0) if u in secim[rol] else (220, 220, 220))
    sayfa.save(f"{CIKTI}/{rol}.jpg", quality=80)
    print(rol, "→", [tum[u].get("ad") for u in secim[rol]], flush=True)
json.dump({"secim": secim, "rapor": rapor}, open(f"{CIKTI}/secim.json", "w"), ensure_ascii=False, indent=1)
open(f"{CIKTI}/SEC", "w").write("\n".join(sorted({u for l in secim.values() for u in l})))
