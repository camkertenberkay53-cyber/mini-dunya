"""Bekleme yok: klipler geldikçe renklerini sabitler ve filmdeki parçalarını önceden kurar (/content/k2 önbelleği). Hepsi bitince filmi birleştirir.
python3 colab/on_kurgu.py [CIKTI.mp4]      /content/KURMA dosyası varken beklemede kalır; klip değişirse eski parçayı kendisi atar."""
import concurrent.futures as cf, glob, os, subprocess, sys, time
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R + "/ai_motor"); os.chdir(R); import kurgu2 as K
I, E = K.KLIP, "/content/dv_eski"; os.makedirs(K.G, exist_ok=True); sys.argv = sys.argv[:2]
var = lambda y: bool(y) and os.path.exists(y) and time.time() - os.path.getmtime(y) > 12


def renk():
    """asıl + devam ikisi de geldiyse ve düzeltilmediyse: düzelt"""
    for y in sorted(glob.glob(f"{I}/drone_*u_0.mp4")):
        u = os.path.basename(y)[6:-6]; a = next((f"{I}/drone_{u[:-1]}_{n}.mp4" for n in (0, 1) if os.path.exists(f"{I}/drone_{u[:-1]}_{n}.mp4")), None)
        if a and var(y) and var(a) and not os.path.exists(f"{E}/RENK_{os.path.basename(y)}"): print(subprocess.run([sys.executable, "colab/renk_sabitle.py", "duzelt", u], capture_output=True, text=True).stdout.strip(), flush=True)


def hazir(o, U):
    if o["tur"] == "harita": return var(f"{K.IS}/harita/{o['ad']}.mp4") and o["ad"] not in os.environ.get("HARITA_BEKLE", "").split(",")
    for ad in (o["zemin"] if o["tur"] == "kart" else [o["ad"]]):
        y = K.klip(ad)
        if not var(y): return False
        b = ad.rsplit("_", 1)[0]; cift = b if b.endswith("u") else b + "u"
        if cift in U and not os.path.exists(f"{E}/RENK_drone_{cift}_0.mp4"): return False      # eşi gelip renkleri eşitlenmeden kurma
    return True


son = -1
while True:
    while os.path.exists("/content/KURMA"): time.sleep(5)
    K._s.clear(); renk(); L, top, uy, S = K.zamanla(); U = {o["ad"][:-2] for o in L if o["tur"] == "klip" and o["ad"].endswith("u_0")}; n = 0; ek = []; isler = []
    for i, o in enumerate(L):
        c = f"{K.G}/{i:03d}_{o['ad']}_{o['kare']}{'_' + o['kart'] if o.get('kart') else ''}.mp4"
        kay = [K.klip(a) for a in o["zemin"]] if o["tur"] == "kart" else [f"{K.IS}/harita/{o['ad']}.mp4"] if o["tur"] == "harita" else [o["yol"]]
        if os.path.exists(c) and all(y and os.path.exists(y) and os.path.getmtime(y) < os.path.getmtime(c) for y in kay): n += 1; continue
        if o["tur"] == "klip" and not o["yol"] or not hazir(o, U): ek.append(o["ad"]); continue      # liste kurulurken klip yoktuysa sıradaki turu bekle (yoksa yazılı kara ekran girer)
        [os.remove(x) for x in (c, f"{K.G}/zemin_{o['ad']}.mp4") if os.path.exists(x)]
        isler.append((i, o))
    def yap(x):
        try: K.parca(x[0], x[1], x[0] == 0, x[0] == len(L) - 1); return None
        except Exception as h: print("PARÇA HATASI", x[1]["ad"], str(h)[-300:], flush=True); return x[1]["ad"]
    with cf.ThreadPoolExecutor(int(os.environ.get("PARALEL", "1"))) as H: r = list(H.map(yap, isler))      # çok çekirdekli makinede parçalar yan yana kurulur
    n += r.count(None); ek += [x for x in r if x]
    if n != son: print(time.strftime("%H:%M:%S"), f"parça {n}/{len(L)} · bekleyen:", *ek, flush=True); son = n
    if not ek: break
    time.sleep(15)
print(time.strftime("%H:%M:%S"), "BÜTÜN PARÇALAR HAZIR", *uy, flush=True)
if len(sys.argv) > 1:
    while not os.path.exists(K.G + "/muzik.wav"): time.sleep(5)
    sys.argv = ["kurgu2.py", "kur", sys.argv[1]]; K.main()
