"""3B KALABALIK → DERİNLİK VİDEOSU: yüzlerce atlı/yaya/filin savaş düzenini ve hareketini hesaplar, YALNIZ derinliğini çizer.
İzleyici bunu görmez: kontrol_uret.py (Wan 2.2 Fun Control) derinliğe bakıp gerçekçi askerleri kendisi giydirir → formasyon ve
yön bizim, görüntü yapay zekânın. Blender gerekmez (C ile küre çizici).
Kullanım: python kalabalik.py PLAN.json DERINLIK.mp4 [ONIZLEME.mp4]
PLAN: {"kamera":{"yer":[[x,y,z],[x,y,z]],"bakis":[[..],[..]],"mercek":35}, "sure_kare":81, "tohum":1,
 "birlikler":[{"ad":"sipahi","tur":"atli|yaya|fil","sayi":120,"duzen":"hat|hilal|kama|dagilik","merkez":[x,y],"yon":0,"aralik":[2.6,3.4],
               "derinlik":4,"hiz":9,"hedef":"timur","dur":6}]}   (metre, saniye; +x sağ, +y ileri, yon: derece, 0=+x)"""
import ctypes, json, math, os, subprocess, sys, tempfile
import numpy as np

W, H, FPS = 1280, 704, 16
C = r"""
#include <math.h>
#include <stdlib.h>
void ciz(const float*s,int n,const float*cam,int W,int H,float*z,unsigned char*id,const unsigned char*sid){
 /* cam: konum3, sag3, yukari3, ileri3, f */
 const float*p=cam,*r=cam+3,*u=cam+6,*f=cam+9;float F=cam[12];
 for(int i=0;i<n;i++){float x=s[4*i]-p[0],y=s[4*i+1]-p[1],w=s[4*i+2]-p[2],R=s[4*i+3];
  float d=x*f[0]+y*f[1]+w*f[2];if(d<R+.3f)continue;
  float a=x*r[0]+y*r[1]+w*r[2],b=x*u[0]+y*u[1]+w*u[2],k=F/d,cx=W*.5f+a*k,cy=H*.5f-b*k,q=R*k;if(q<.5f)q=.5f;
  int x0=cx-q,x1=cx+q+1,y0=cy-q,y1=cy+q+1;if(x1<0||y1<0||x0>=W||y0>=H)continue;
  if(x0<0)x0=0;if(y0<0)y0=0;if(x1>=W)x1=W-1;if(y1>=H)y1=H-1;
  for(int j=y0;j<=y1;j++)for(int i2=x0;i2<=x1;i2++){float dx=(i2-cx)/q,dy=(j-cy)/q,t=dx*dx+dy*dy;if(t>1)continue;
   float zz=d-R*sqrtf(1-t);int o=j*W+i2;if(zz<z[o]){z[o]=zz;id[o]=sid[i];}}}}
void zemin(const float*cam,int W,int H,float*z,float uzak){
 const float*p=cam,*r=cam+3,*u=cam+6,*f=cam+9;float F=cam[12];
 #define YK(X,Y) (.35f*sinf(X*.071f)*cosf(Y*.053f)+.12f*sinf(X*.31f+Y*.22f))
 for(int j=0;j<H;j++)for(int i=0;i<W;i++){float a=(i+.5f-W*.5f)/F,b=(H*.5f-j-.5f)/F;
  float dx=f[0]+a*r[0]+b*u[0],dy=f[1]+a*r[1]+b*u[1],dz=f[2]+a*r[2]+b*u[2];int o=j*W+i;
  float az=atan2f(dy,dx),tepe=uzak*(.045f+.02f*sinf(az*9)+.012f*sinf(az*23+1)+.006f*sinf(az*51));
  if(dz<-1e-4f){float t=-p[2]/dz;for(int k=0;k<4;k++){float h=YK((p[0]+t*dx),(p[1]+t*dy));t=(h-p[2])/dz;}z[o]=t<uzak?t:uzak;}
  else z[o]=(dz*uzak<tepe)?uzak:1e9f;}}
"""


def _lib():
    d = os.path.join(tempfile.gettempdir(), "mini_kalabalik"); os.makedirs(d, exist_ok=True); so = os.path.join(d, "k.so")
    open(os.path.join(d, "k.c"), "w").write(C)
    subprocess.run(["gcc", "-O3", "-ffast-math", "-shared", "-fPIC", "-o", so, os.path.join(d, "k.c"), "-lm"], check=True)
    return ctypes.CDLL(so)


def dizi(a, b, r0, r1, n):
    t = np.linspace(0, 1, n)[:, None]; a, b = np.array(a, float), np.array(b, float)
    return np.hstack([a + (b - a) * t, r0 + (r1 - r0) * t])


def govde(tur, faz, mizrak=True, savur=0.0):
    """Yerel koordinatta (x ileri, y sol, z yukarı) küreler. faz: adım açısı (radyan)."""
    P = []
    if tur in ("atli", "fil"):
        k = 1.0 if tur == "atli" else 1.75
        zp = 0.09 * k * math.sin(2 * faz); boy = 1.28 * k + zp
        P += [dizi((-.62 * k, 0, boy), (.55 * k, 0, boy + .05), .36 * k, .34 * k, 14)]
        if tur == "atli":
            P += [dizi((.62, 0, boy + .12), (1.12, 0, boy + .72), .22, .15, 6), dizi((1.12, 0, boy + .74), (1.5, 0, boy + .5), .14, .09, 4),
                  dizi((-.95, 0, boy + .1), (-1.35, 0, boy - .5 + .1 * math.sin(faz)), .08, .1, 5)]
        else:
            P += [dizi((1.2 * k, 0, boy + .35), (1.35 * k, 0, boy + .3), .5 * k, .46 * k, 3), dizi((1.62 * k, 0, boy), (1.8 * k, 0, .3), .2 * k, .1 * k, 22),
                  dizi((1.05 * k, .55 * k, boy + .3), (1.05 * k, .55 * k, boy - .25), .22 * k, .2 * k, 3), dizi((1.05 * k, -.55 * k, boy + .3), (1.05 * k, -.55 * k, boy - .25), .22 * k, .2 * k, 3)]
            for y in (-.24, .24): P += [dizi((1.6 * k, y * k, boy - .3), (2.15 * k, y * k, boy - .35), .06 * k, .03 * k, 6)]
        for x, y, s in ((.5, .17, 0), (.42, -.17, .6), (-.5, .17, math.pi), (-.58, -.17, math.pi + .6)):   # bacaklar: dörtnala sallanır
            a = (.75 if tur == "atli" else .3) * math.sin(faz + s); diz = (x * k + .45 * k * math.sin(a), y * k, boy - .3 * k - .45 * k * math.cos(a))
            ark = max(0, math.cos(faz + s)) * (.7 if tur == "atli" else .3)
            P += [dizi((x * k, y * k, boy - .25 * k), diz, .15 * k, .09 * k, 7), dizi(diz, (diz[0] + .5 * k * math.sin(a - ark), y * k, max(.05, diz[2] - .5 * k * math.cos(a - ark))), .085 * k, .06 * k, 9)]
        ust, x0 = boy + (.42 if tur == "atli" else .95), (0.0 if tur == "atli" else .5)
        if tur == "fil":                                   # sırtta kule + iki okçu
            for y in np.linspace(-.6, .6, 5): P += [dizi((-.7, y, boy + .75), (.35, y, boy + .75), .16, .16, 6), dizi((-.7, y, boy + 1.2), (.35, y, boy + 1.2), .08, .08, 8)]
            P += [dizi((-.3, .3, boy + 1.0), (-.3, .3, boy + 1.75), .2, .15, 9), dizi((-.1, -.3, boy + 1.0), (-.1, -.3, boy + 1.75), .2, .15, 9)]
        P += [dizi((x0, 0, ust), (x0 + .1, 0, ust + .55), .2, .2, 4), dizi((x0 + .13, 0, ust + .78), (x0 + .13, 0, ust + .98), .13, .05, 3)]
        if tur == "atli":
            for y in (-1, 1): P += [dizi((.05, .3 * y, ust), (.25, .42 * y, ust - .75), .11, .07, 5)]
            P += [dizi((.05, .33, ust + .1), (.2, .36, ust + .35), .3, .24, 2)]                              # kalkan
            if mizrak: P += [dizi((-.6, -.35, ust + .35 + savur), (2.6, -.3, ust + .5 - savur), .035, .03, 40)]
            else: P += [dizi((.2, -.3, ust + .45), (.45 + .5 * math.cos(savur), -.35, ust + .7 + .7 * math.sin(savur)), .06, .03, 10)]
    else:
        a = .5 * math.sin(faz)
        P += [dizi((0, 0, .95), (.05, 0, 1.42), .19, .2, 4), dizi((.06, 0, 1.66), (.06, 0, 1.95), .13, .09, 4)]
        for y, s in ((.1, 1), (-.1, -1)): P += [dizi((0, y, .9), (.75 * math.sin(a * s), y, .08), .12, .07, 7)]
        P += [dizi((.05, .22, 1.35), (.4, .15, 1.2), .08, .06, 4), dizi((.05, -.22, 1.35), (.45, -.12, 1.25), .08, .06, 4)]
        if mizrak: P += [dizi((-.3, -.15, 1.1), (1.5, -.12, 1.5), .035, .03, 24)]
    return np.vstack(P)


def yerlestir(b, rng):
    n, der, (ay, ax) = int(b["sayi"]), max(1, int(b.get("derinlik", 4))), b.get("aralik", [2.6, 3.6] if b["tur"] != "yaya" else [1.0, 1.4])
    en = math.ceil(n / der); i = np.arange(n); s, k = i % en, i // en
    y = (s - (en - 1) / 2) * ay; x = -k * ax; u = np.abs(s - (en - 1) / 2) / max(1, (en - 1) / 2); D = b.get("duzen", "hat")
    if D == "hilal": x = x + b.get("kavis", .45) * en * ay * .5 * u ** 2          # kanatlar ileride: hilal
    elif D == "kama": x = x - .6 * en * ay * .5 * u                               # uç ileride: kama
    elif D == "dagilik": x, y = x + rng.normal(0, ax * 1.2, n), y + rng.normal(0, ay * 1.2, n)
    elif D != "hat": raise ValueError("bilinmeyen düzen: " + D)
    p = np.stack([x + rng.normal(0, ax * .13, n), y + rng.normal(0, ay * .13, n)], 1); a = math.radians(b.get("yon", 0))
    return p @ np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]]) + np.array(b["merkez"], float)


def benzet(plan):
    """Her kare için (birlik, konum, yön, faz, yakin_dovus) — birbirine girmeyi önleyen basit itme + düşmana varınca dövüş."""
    rng = np.random.default_rng(plan.get("tohum", 1)); B = plan["birlikler"]
    P = np.vstack([yerlestir(b, rng) for b in B]).astype(float); kim = np.concatenate([[k] * int(b["sayi"]) for k, b in enumerate(B)]); N = len(P)
    ad = {b["ad"]: k for k, b in enumerate(B)}
    for b in B:
        if b.get("hedef") and b["hedef"] not in ad: raise ValueError("bilinmeyen hedef birlik: " + b["hedef"])
    yon = np.radians([B[k].get("yon", 0) for k in kim]).astype(float); hz = np.array([B[k].get("hiz", 0) for k in kim]) * rng.uniform(.88, 1.1, N)
    faz = rng.uniform(0, 2 * math.pi, N); cap = np.array([{"atli": 1.15, "yaya": .45, "fil": 2.4}[B[k]["tur"]] for k in kim]); dt = 1 / FPS; kareler = []; kavga = np.zeros(N, bool)
    for _ in range(int(plan.get("sure_kare", 81))):
        kareler.append((P.copy(), yon.copy(), faz.copy(), kavga.copy())); V = np.stack([np.cos(yon), np.sin(yon)], 1) * hz[:, None]
        for k, b in enumerate(B):
            if not b.get("hedef"): continue
            m, d = np.where(kim == k)[0], np.where(kim == ad[b["hedef"]])[0]
            F = P[d][None] - P[m][:, None]; u = np.linalg.norm(F, axis=2); e = u.argmin(1); u = u[np.arange(len(m)), e]; F = F[np.arange(len(m)), e] / np.maximum(u, .01)[:, None]
            yak = u < b.get("dur", 3.0); kavga[m] = yak; hd = np.arctan2(F[:, 1], F[:, 0]); fark = (hd - yon[m] + math.pi) % (2 * math.pi) - math.pi
            taban = math.radians(b.get("yon", 0)); yon[m] = np.clip(yon[m] + np.where(u < 12, np.clip(fark, -.1, .1), 0), taban - .5, taban + .5); V[m] *= np.where(yak, .08, 1)[:, None]
        P += V * dt
        for _t in range(4):                                # omuz omuza dizilir, iç içe geçmez
            F = P[:, None] - P[None]; u = np.linalg.norm(F, axis=2) + np.eye(N) * 99; R = cap[:, None] + cap[None]
            P += (F / np.maximum(u, .05)[..., None] * np.clip(R - u, 0, .8)[..., None] * .4).sum(1).clip(-.3, .3)
        faz += np.where(kavga, 5.0, np.array([{"atli": 13.0, "yaya": 8.5, "fil": 4.2}[B[k]["tur"]] for k in kim]) * np.clip(hz / np.array([{"atli": 9, "yaya": 1.6, "fil": 2.0}[B[k]["tur"]] for k in kim]), 0, 1.4)) * dt
    return kim, kareler


def kamera(k, t):
    i = lambda a: np.array(a[0], float) + (np.array(a[-1], float) - np.array(a[0], float)) * (t * t * (3 - 2 * t))
    p, h = i(k["yer"]), i(k["bakis"]); f = h - p; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r); u = np.cross(r, f)
    return np.concatenate([p, r, u, f, [W * k.get("mercek", 35) / 36.0]]).astype(np.float32)


def uret(plan, cikti, onizleme=None):
    L = _lib(); kim, K = benzet(plan); B = plan["birlikler"]; uzak = float(plan.get("uzak", 900)); ptr = lambda a: a.ctypes.data_as(ctypes.c_void_p)
    boru = lambda y, pf: subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", pf, "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", y], stdin=subprocess.PIPE)
    E, O = boru(cikti, "gray"), boru(onizleme, "bgr24") if onizleme else None; pal = np.array([[60, 60, 70], [60, 60, 200], [200, 110, 50], [80, 170, 220], [90, 180, 90]], np.float32); son = None
    for n, (P, yon, faz, kav) in enumerate(K):
        S, I = [], []
        for a in range(len(P)):
            b = B[kim[a]]; g = govde(b["tur"], faz[a], mizrak=not kav[a] and b.get("mizrak", True), savur=(math.sin(faz[a] * 1.3) * .9 if kav[a] else 0.0)); c, s = math.cos(yon[a]), math.sin(yon[a])
            o = g.copy(); o[:, 0], o[:, 1] = P[a, 0] + c * g[:, 0] - s * g[:, 1], P[a, 1] + s * g[:, 0] + c * g[:, 1]; S.append(o); I.append(np.full(len(o), kim[a] % 4 + 1, np.uint8))
        S = np.ascontiguousarray(np.vstack(S), np.float32); I = np.concatenate(I); cam = kamera(plan["kamera"], n / max(1, len(K) - 1)); z = np.empty((H, W), np.float32); kid = np.zeros((H, W), np.uint8)
        L.zemin(ptr(cam), W, H, ptr(z), ctypes.c_float(uzak)); L.ciz(ptr(S), len(S), ptr(cam), W, H, ptr(z), ptr(kid), ptr(I))
        yk = float(np.percentile(z, 1)) if son is None else son; son = yk                      # ölçek bütün klipte sabit (titreme olmasın)
        d = np.clip((1 / z - 1 / uzak) / (1 / max(yk, 1.5) - 1 / uzak), 0, 1); g8 = (np.where(z > 1e8, 0, .06 + .94 * d ** .75) * 255).astype(np.uint8); E.stdin.write(g8.tobytes())
        if O: O.stdin.write(np.clip(pal[kid] * (.35 + .9 * g8[..., None] / 255.0) + (z > 1e8)[..., None] * np.array([150, 120, 90]), 0, 255).astype(np.uint8).tobytes())
    for e in (E, O):
        if e: e.stdin.close(); e.wait()
    return len(P), len(K)


if __name__ == "__main__":
    n, k = uret(json.load(open(sys.argv[1])), *sys.argv[2:4]); print(f"KALABALIK_TAMAM {n} birey {k} kare")
