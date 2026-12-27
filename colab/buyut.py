"""1920'den küçük kareleri yapay zekâyla büyütür (Real-ESRGAN general x4v3, BSD; kiralık kartta görsel başına 1 sn, Colab işlemcisinde dakikalar), yarı yarıya Lanczos ile karıştırır: plastik görünüm olmaz.
python3 colab/buyut.py KLASOR KAYNAK_LOG   (KAYNAK_LOG: kare_paket.py çıktısı; yalnız küçük kaynaklı çekimler işlenir)"""
import os, re, sys, time, urllib.request
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
from PIL import Image, ImageOps
K, LOG = sys.argv[1:3]; M = "/content/realesr-general-x4v3.pth"
os.path.exists(M) or urllib.request.urlretrieve("https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-x4v3.pth", M)


class Ag(nn.Module):
    def __init__(s, n=64, k=32):
        super().__init__(); L = [nn.Conv2d(3, n, 3, 1, 1), nn.PReLU(n)]
        for _ in range(k): L += [nn.Conv2d(n, n, 3, 1, 1), nn.PReLU(n)]
        s.body = nn.ModuleList(L + [nn.Conv2d(n, 48, 3, 1, 1)]); s.up = nn.PixelShuffle(4)

    def forward(s, x):
        y = x
        for b in s.body: y = b(y)
        return s.up(y) + F.interpolate(x, scale_factor=4, mode="nearest")


a = Ag(); a.load_state_dict(torch.load(M, map_location="cpu", weights_only=True)["params"]); a.eval(); n = 0; C = "cuda" if torch.cuda.is_available() else "cpu"; a.to(C)
for s in open(LOG):
    m = re.match(r"(\w+) \((\d+), (\d+)\) (.+?) \(\d+ aday\)", s)
    if not m or int(m[2]) >= 1900: continue
    y = f"{K}/{m[1]}.jpg"; t = time.time(); im = Image.open(y).convert("RGB"); k = im.resize((1344, 762), Image.LANCZOS)
    with torch.inference_mode(): o = a(torch.from_numpy(np.array(k)).permute(2, 0, 1)[None].float().to(C) / 255)[0].clamp(0, 1).permute(1, 2, 0).mul(255).byte().cpu().numpy()
    b = Image.fromarray(o).resize(im.size, Image.LANCZOS); Image.blend(im, b, .6).save(y, quality=97); n += 1; print(m[1], round(time.time() - t, 1), "sn", flush=True)
print("BUYUT_TAMAM", n)
