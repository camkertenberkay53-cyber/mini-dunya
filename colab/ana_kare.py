"""Tek savaş alanı: ana kare ve ondan türeyen durumlar (aynı arazi, değişen ordu düzeni).
python ana_kare.py LISTE.json KLASOR SAYFA.jpg — öğe: {id, k, h, kaynak?: "id_n", guc?: .6, aday?: 3}"""
import json, os, sys
import torch; from diffusers import DiffusionPipeline, ZImageImg2ImgPipeline; from PIL import Image, ImageDraw
YB = "Breathtaking real cinematic aerial photograph from a helicopter about one hundred metres up, horizon and sky visible, early 15th century Anatolia. "
ALAN = "The place: one broad open plain of golden green summer grass, a shallow winding dry stream bed running through the middle from the foreground to the distance, one single rounded grassy hill standing alone at the far left, a long ridge of rugged blue mountains along the whole horizon, white summer clouds. "
YS = " Dense real crowds with real shadows, crisp ultra detailed ground texture, light haze far away, big-budget live-action historical film shot on real location, sharp focus, not CGI, not a video game, not a miniature, no circles, no flags, no banners, no text, no modern objects, no roads"
def ortak_zemin(im, zemin, taslak):
    """Başlangıç ve bitiş karesinde arazi, tepe ve gök birebir aynı kalsın: yalnız birliklerin olduğu yer çizimden, gerisi ortak zeminden."""
    import cv2, numpy as np
    Z, T, I = cv2.resize(cv2.imread(zemin), (1280, 720)), cv2.resize(cv2.imread(taslak), (1280, 720)), cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)
    M = (cv2.absdiff(Z, T).max(2) > 14).astype(np.uint8) * 255; M = cv2.morphologyEx(M, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)); M = cv2.dilate(M, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (57, 41))); d = (M == 0) & (np.arange(720)[:, None] > 250)
    if d.sum() > 5000: I = np.clip(I.astype(np.float32) + (Z[d].mean(0) - I[d].mean(0)), 0, 255).astype(np.uint8)      # çizimin renk tonu zemine eşitlenir
    A = cv2.GaussianBlur(M, (0, 0), 11).astype(np.float32)[..., None] / 255; return Image.fromarray(cv2.cvtColor((Z * (1 - A) + I * A).astype(np.uint8), cv2.COLOR_BGR2RGB))


P = json.load(open(sys.argv[1])); K = sys.argv[2]; os.makedirs(K, exist_ok=True)
p = DiffusionPipeline.from_pretrained("Tongyi-MAI/Z-Image-Turbo", torch_dtype=torch.bfloat16); g = ZImageImg2ImgPipeline(**p.components) if any(s.get("kaynak") or s.get("faz") is not None for s in P) else None
(g or p).enable_model_cpu_offload(); T = []
for s in P:
    A = []
    for a in range(s.get("aday", 3)):
        y = f"{K}/{s['id']}_{a}.jpg"
        if not os.path.exists(y):
            kw = dict(prompt=YB + ALAN + s["k"] + YS, width=1280, height=720, guidance_scale=0.0, generator=torch.Generator("cpu").manual_seed(300 + 1000 * a))
            if s.get("faz") is not None:                                         # yerleşimi koordinat planı belirler, model yalnız boyar
                sys.path.insert(0, "ai_motor"); import savas_motoru as sm; z = f"{K}/{s['zemin']}.jpg"; b = f"/content/taslak_{s['id']}_{a}.jpg"
                sm.taslak(json.load(open("ai_motor/kutuphane/duzenler/" + s.get("plan", "ankara_savas.json"))), z, s["faz"], b, tohum=a + 3, kam=s.get('kam'), boy=s.get('boy', 1.)); im = g(image=Image.open(b).convert("RGB").resize((1280, 720)), strength=s.get("guc", [.64, .68, .72])[a] if not isinstance(s.get('guc'), float) else s['guc'], num_inference_steps=16, **kw).images[0]
            elif s.get("kaynak"): im = g(image=Image.open(f"{K}/{s['kaynak']}.jpg").convert("RGB").resize((1280, 720)), strength=s.get("guc", .6), num_inference_steps=14, **kw).images[0]
            else: im = p(num_inference_steps=9, **kw).images[0]
            if s.get('ortak'): im = ortak_zemin(im, z, b)
            im.save(y, quality=95)
        i = Image.open(y).resize((640, 360)); ImageDraw.Draw(i).text((8, 6), f"{s['id']}_{a}", fill=(255, 0, 0), font_size=34); A.append(i)
    T.append(A); print("KARE", s["id"], flush=True)
W = Image.new("RGB", (640 * max(map(len, T)), 360 * len(T))); [W.paste(i, (640 * x, 360 * y)) for y, A in enumerate(T) for x, i in enumerate(A)]; W.save(sys.argv[3], quality=90); print("ANA_KARE_TAMAM", flush=True)
