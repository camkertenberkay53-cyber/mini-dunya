"""GERÇEK ARAZİ 3B UÇUŞU: savaş alanının gerçek yükseklik verisi (AWS Terrain Tiles / Terrarium: SRTM, GMTED vb.
açık veri) üzerinde sinematik kamera uçuşu + ordu/arazi işaretleri.
  - Yükseklik: koordinat çevresinde zoom-12 karo ızgarası (≈30 km). Ağ yoksa doğal görünümlü yapay arazi (film durmaz).
  - Doku: yükseklik + eğim + gölgeleme (alçak güneş, uzun gölgeler), ova yeşili → kayalık yamaç → açık doruk,
    ince doğal pürüz; ordu konumları dokuya yumuşak ışıltılı lekeler olarak işlenir (3B'de araziyi izler).
  - Çizim: C ile yazılmış ışın yürüten yükseklik alanı çizici (sütun başına önden arkaya, ikili doğrusal örnekleme,
    mesafe pusu/hava perspektifi, açık mavi gökyüzü) — 1920x1080, 30 fps.
  - Üst katman (cairo): sancaklı etiketler (perspektifle izdüşümü), başlık, 'temsilî konumlar · yükseklik abartılı' notu.
Kullanım: python ai_motor/arazi_3b.py SPEC.json CIKTI.mp4 [sure_sn]
SPEC: {"konum":{"lat","lon","ad","yaricap_km"}, "isaretler":[{"ad","lat","lon","taraf":0|1|-1}], "baslik": "..."}"""
import re, io, json, math, os, subprocess, sys, urllib.request

import numpy as np

BURASI = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = int(os.environ.get("ARAZI_W", 1920)), int(os.environ.get("ARAZI_H", 1080)), 30
N = int(os.environ.get("ARAZI_N", "3072"))   # yükseklik/doku ızgarası (uydu ≈ 8 m/piksel)
ABARTI = float(os.environ.get("ARAZI_ABARTI", "1.7"))
TARAF_RENK = {0: (0.85, 0.22, 0.18), 1: (0.25, 0.55, 0.85), -1: (0.95, 0.88, 0.70)}

C_KOD = r"""
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
static int N;
static unsigned char *tex; static float *hm;
static inline float hs(float x, float y){ if(x<0)x=0; if(y<0)y=0; if(x>N-1.001f)x=N-1.001f; if(y>N-1.001f)y=N-1.001f;
  int i=(int)x,j=(int)y; float fx=x-i,fy=y-j; const float*a=hm+j*N+i;
  return a[0]*(1-fx)*(1-fy)+a[1]*fx*(1-fy)+a[N]*(1-fx)*fy+a[N+1]*fx*fy; }
static inline void ts(float x, float y, float*o){ if(x<0)x=0; if(y<0)y=0; if(x>N-1.001f)x=N-1.001f; if(y>N-1.001f)y=N-1.001f;
  int i=(int)x,j=(int)y; float fx=x-i,fy=y-j; for(int c=0;c<3;c++){ const unsigned char*a=tex+(j*N+i)*3+c;
  o[c]=a[0]*(1-fx)*(1-fy)+a[3]*fx*(1-fy)+a[N*3]*(1-fx)*fy+a[N*3+3]*fx*fy; } }
static int golge(char**argv){                 /* güneş yönünde yükseklik alanında ışın yürüt → gölge maskesi */
  N=atoi(argv[2]); float sx=atof(argv[5]), sy=atof(argv[6]), tanE=atof(argv[7]);
  hm=malloc((size_t)N*N*4); FILE*f=fopen(argv[3],"rb"); if(fread(hm,4,(size_t)N*N,f)){} fclose(f);
  unsigned char*m=malloc((size_t)N*N);
  for(int y=0;y<N;y++) for(int x=0;x<N;x++){ float h0=hm[y*N+x]; unsigned char g=255; float st=1.0f;
    for(float k=1;k<600;k+=st){ float px=x+sx*k, py=y+sy*k; if(px<0||py<0||px>N-1||py>N-1) break;
      if(hs(px,py)>h0+k*tanE){ g=0; break; } st=1.0f+k*0.01f; }
    m[y*N+x]=g; }
  f=fopen(argv[4],"wb"); fwrite(m,1,(size_t)N*N,f); fclose(f); return 0; }
int main(int argc,char**argv){
  if(!strcmp(argv[1],"golge")) return golge(argv);
  N=atoi(argv[1]); int W=atoi(argv[4]),H=atoi(argv[5]);
  tex=malloc((size_t)N*N*3); hm=malloc((size_t)N*N*4);
  FILE*f=fopen(argv[2],"rb"); fread(tex,1,(size_t)N*N*3,f); fclose(f);
  f=fopen(argv[3],"rb"); fread(hm,4,(size_t)N*N,f); fclose(f);
  unsigned char*img=malloc((size_t)W*H*3); int*yb=malloc(sizeof(int)*W);
  float cx,cy,ch,yaw,hor,F,haze;
  while(scanf("%f %f %f %f %f %f %f",&cx,&cy,&ch,&yaw,&hor,&F,&haze)==7){
    for(int y=0;y<H;y++){ float k=(y-(hor-H*0.55f))/(H*0.55f); if(k<0)k=0; if(k>1)k=1; k=k*k;   /* açık mavi gök → ufukta sıcak pus */
      for(int x=0;x<W;x++){ float gl=expf(-powf((x-W*0.78f)/(W*0.35f),2)) * k * 0.35f;       /* güneş tarafı parıltı */
        unsigned char*p=img+((size_t)y*W+x)*3;
        p[0]=(unsigned char)fminf(255,52+160*k+60*gl); p[1]=(unsigned char)fminf(255,110+105*k+45*gl); p[2]=(unsigned char)fminf(255,190+42*k+10*gl); } }
    for(int x=0;x<W;x++) yb[x]=H;
    float hr=212,hg=214,hb=218;            /* ufuk pusu rengi */
    for(int x=0;x<W;x++){
      float off=atanf((x-W*0.5f)/F), a=yaw+off, ca=cosf(off), dx=cosf(a), dy=sinf(a);
      float z=1.0f, dz=0.25f;
      while(z<N*1.5f && yb[x]>0){
        float px=cx+dx*z, py=cy+dy*z;
        if(px<0||py<0||px>N-1||py>N-1){ z+=dz; dz*=1.004f; continue; }
        float zp=z*ca; float h=hs(px,py);
        int sy=(int)((ch-h)/zp*F+hor);
        if(sy<yb[x]){ float c[3]; ts(px,py,c); float m=1.0f-expf(-zp/haze); m=m*0.92f;
          float r=c[0]*(1-m)+hr*m, g=c[1]*(1-m)+hg*m, b=c[2]*(1-m)+hb*m; if(sy<0)sy=0;
          for(int y=sy;y<yb[x];y++){ unsigned char*p=img+((size_t)y*W+x)*3; p[0]=(unsigned char)r;p[1]=(unsigned char)g;p[2]=(unsigned char)b; }
          yb[x]=sy; }
        z+=dz; dz*=1.0022f;
      }
    }
    fwrite(img,1,(size_t)W*H*3,stdout); fflush(stdout);
  }
  return 0; }
"""


def derle():
    import hashlib
    exe = "/tmp/arazi_cizici_" + hashlib.md5(C_KOD.encode()).hexdigest()[:8]   # kod değişince yeniden derlenir
    if not os.path.exists(exe):
        open("/tmp/arazi_cizici.c", "w").write(C_KOD)
        subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-o", exe, "/tmp/arazi_cizici.c", "-lm"], check=True)
    return exe


# ------------------------------------------------------------------ gerçek veri (Web Mercator kutusu)
UYDU = os.environ.get("ARAZI_UYDU", "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg")
UYDU_KUNYE = "Uydu: Sentinel-2 cloudless – s2maps.eu, EOX IT Services GmbH (Copernicus Sentinel 2016 & 2017), CC BY 4.0"
DEM = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"


def merc(lat, lon, z):
    n = 256 * 2 ** z
    return (lon + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n


def mozaik(url, z, x0, y0, x1, y1, kanal=3):
    """[x0,x1)×[y0,y1) (zoom z piksel) kutusunu karolardan birleştirir (paralel indirme)."""
    from PIL import Image
    from concurrent.futures import ThreadPoolExecutor
    tx0, ty0, tx1, ty1 = int(x0 // 256), int(y0 // 256), int(x1 // 256), int(y1 // 256)
    buyuk = np.zeros(((ty1 - ty0 + 1) * 256, (tx1 - tx0 + 1) * 256, 3), np.uint8)
    hata = [0]

    def al(xy):
        x, y = xy
        for d in range(5):                                      # düşen karo haritada koyu kare bırakıyordu: 5 kez denenir
            try:
                r = urllib.request.Request(url.format(z=z, x=x, y=y), headers={"User-Agent": "TarihSahnesiBelgesel/1.0"})
                a = np.asarray(Image.open(io.BytesIO(urllib.request.urlopen(r, timeout=40).read())).convert("RGB"))
                buyuk[(y - ty0) * 256:(y - ty0 + 1) * 256, (x - tx0) * 256:(x - tx0 + 1) * 256] = a; return
            except Exception:
                import time; time.sleep(.6 * (d + 1))
        hata[0] += 1; print("KARO YOK", z, x, y, flush=True)
    isler = [(x, y) for y in range(ty0, ty1 + 1) for x in range(tx0, tx1 + 1)]
    with ThreadPoolExecutor(12) as ex:
        list(ex.map(al, isler))
    if hata[0] > len(isler) * 0.15:
        raise RuntimeError(f"{hata[0]}/{len(isler)} karo indirilemedi")
    ox, oy = int(x0 - tx0 * 256), int(y0 - ty0 * 256)
    return buyuk[oy:oy + int(y1 - y0), ox:ox + int(x1 - x0)]


def gercek_veri(lat, lon, yari_km):
    """(uydu RGB N×N, yükseklik metre N×N, metre/piksel, coğrafi→piksel) — aynı kutu."""
    import cv2
    m_px14 = 40075016.686 * math.cos(math.radians(lat)) / (256 * 2 ** 14)
    r14 = yari_km * 1000 / m_px14
    cx, cy = merc(lat, lon, 14)
    uydu = mozaik(UYDU, 14, cx - r14, cy - r14, cx + r14, cy + r14)
    c12x, c12y = merc(lat, lon, 12); r12 = r14 / 4
    ham = mozaik(DEM, 12, c12x - r12, c12y - r12, c12x + r12, c12y + r12).astype(np.float32)
    dem = ham[..., 0] * 256 + ham[..., 1] + ham[..., 2] / 256 - 32768
    uydu = cv2.resize(uydu, (N, N), interpolation=cv2.INTER_AREA if uydu.shape[0] > N else cv2.INTER_CUBIC)
    dem = cv2.resize(dem, (N, N), interpolation=cv2.INTER_CUBIC)
    m_px = 2 * yari_km * 1000 / N

    def piksel(la, lo):
        X, Y = merc(la, lo, 14); return (X - (cx - r14)) / (2 * r14) * N, (Y - (cy - r14)) / (2 * r14) * N
    return uydu, dem, m_px, piksel


def yapay_dem(seed=3):
    rng = np.random.default_rng(seed); from PIL import Image
    z = np.zeros((1024, 1024), np.float32)
    for o in range(7):
        f = 2 ** o; nz = rng.standard_normal((3 * f + 2, 3 * f + 2)).astype(np.float32)
        z += np.asarray(Image.fromarray(nz).resize((1024, 1024), Image.BICUBIC)) * (650 / f ** 1.15)
    z = z - z.min() + 1200
    return z, 29.0, None


def doku_uret(hm_m, m_px):
    """Yükseklik (metre) → gerçekçi renkli, gölgeli arazi dokusu (uint8 N×N×3)."""
    import cv2
    z = hm_m
    gy, gx = np.gradient(z / m_px)
    egim = np.sqrt(gx ** 2 + gy ** 2)
    gunes = np.array([-0.55, 0.45, 0.70]); gunes /= np.linalg.norm(gunes)   # güneybatıdan alçak güneş
    nrm = np.sqrt(1 + gx ** 2 + gy ** 2)
    isik = np.clip((-gx * gunes[0] - gy * gunes[1] + gunes[2]) / nrm, 0, 1)
    isik = 0.35 + 0.85 * isik
    zn = (z - np.percentile(z, 2)) / (np.ptp(z) + 1e-6); zn = np.clip(zn, 0, 1)
    rng = np.random.default_rng(5)
    gurultu = (0.7 * cv2.resize(rng.random((N // 48, N // 48)).astype(np.float32), (N, N), interpolation=cv2.INTER_CUBIC)
               + 0.3 * cv2.resize(rng.random((N // 12, N // 12)).astype(np.float32), (N, N), interpolation=cv2.INTER_CUBIC))
    ince = rng.random((N, N)).astype(np.float32)
    ova = np.array([0.42, 0.50, 0.28]); kuru = np.array([0.66, 0.60, 0.40]); kaya = np.array([0.55, 0.50, 0.44]); doruk = np.array([0.80, 0.78, 0.74])
    yaz_ot = ova + (kuru - ova) * np.clip(gurultu[..., None] * 1.3 - 0.2, 0, 1)        # ağustos: yer yer sararmış ot
    renk = np.where(zn[..., None] < 0.55, yaz_ot, yaz_ot + (doruk - yaz_ot) * ((zn[..., None] - 0.55) / 0.45))
    kayalik = np.clip((egim - 0.35) * 2.2, 0, 1)[..., None]
    renk = renk * (1 - kayalik) + kaya * kayalik
    renk = renk * isik[..., None] * (0.92 + 0.12 * ince[..., None])
    return np.clip(renk * 255, 0, 255).astype(np.uint8)


def uydu_doku(uydu, hm_m, m_px, golge):
    """Gerçek uydu fotoğrafı + rölyef gölgelemesi + güneş gölgeleri + ağustos tonlaması (hafif sıcak, kontrastlı)."""
    gy, gx = np.gradient(hm_m / m_px)
    gunes = np.array([-0.55, 0.45, 0.62]); gunes /= np.linalg.norm(gunes)
    nrm = np.sqrt(1 + gx ** 2 + gy ** 2)
    isik = np.clip((-gx * gunes[0] - gy * gunes[1] + gunes[2]) / nrm, 0, 1)
    carpan = (0.62 + 0.62 * isik) * (0.58 + 0.42 * golge)
    t = uydu.astype(np.float32) / 255
    t = t ** 0.92                                             # uydu görüntüsünü biraz aç
    lum = t.mean(axis=2, keepdims=True); t = lum + (t - lum) * 1.18   # doygunluk
    t = t * np.array([1.04, 1.0, 0.93])                       # ağustos sıcaklığı
    return np.clip(t * carpan[..., None] * 255, 0, 255).astype(np.uint8)


def ordu_isle(tex, noktalar, m_px):
    """Her ordu: düşmana dönük, sıra sıra birlik blokları (yüzlerce küçük asker noktası + taraf rengi şerit)."""
    import cv2
    t = tex.copy(); rng = np.random.default_rng(11)
    ordular = [(x, y, k) for x, y, k, _ in noktalar if k in (0, 1)]
    for (x, y, k) in ordular:
        karsi = [(a, b) for a, b, kk in ordular if kk != k]
        yon = math.atan2(karsi[0][1] - y, karsi[0][0] - x) if karsi else 0.0
        on = np.array([math.cos(yon), math.sin(yon)]); yan = np.array([-on[1], on[0]])
        blok_w, blok_d = 220 / m_px, 70 / m_px               # blok: 220 m cephe × 70 m derinlik
        renk = np.array(TARAF_RENK[k]) * 255
        for sira in range(3):
            for b in range(-4, 5):
                merkez = np.array([x, y]) + yan * b * blok_w * 1.25 - on * sira * blok_d * 2.2
                n_ = int(blok_w * blok_d * 0.9)
                u = rng.random(n_) - 0.5; v = rng.random(n_) - 0.5
                pts = merkez + np.outer(u * blok_w, yan) + np.outer(v * blok_d, on)
                for px, py in pts.astype(int):
                    if 1 <= px < N - 1 and 1 <= py < N - 1:
                        t[py, px] = (t[py, px] * 0.25).astype(np.uint8)          # asker (koyu nokta)
                a = (merkez + yan * blok_w * 0.5 + on * blok_d * 0.6).astype(int)
                c = (merkez - yan * blok_w * 0.5 + on * blok_d * 0.6).astype(int)
                cv2.line(t, tuple(int(v_) for v_ in a), tuple(int(v_) for v_ in c), tuple(int(v_) for v_ in renk), 2, cv2.LINE_AA)
    return t


def isaret_isle(tex, noktalar):
    """Ordu konumlarını dokuya ışıltılı, yumuşak lekeler olarak işler (arazinin üstünde 3B izler)."""
    import cv2
    t = tex.astype(np.float32)
    for (x, y, taraf) in noktalar:
        if taraf not in (0, 1):
            continue
        maske = np.zeros(tex.shape[:2], np.float32)
        cv2.circle(maske, (int(x), int(y)), 34, 1.0, -1, lineType=cv2.LINE_AA)
        maske = cv2.GaussianBlur(maske, (0, 0), 18)[..., None] * 0.75
        r = np.array(TARAF_RENK[taraf]) * 255
        t = t * (1 - maske) + r * maske
    return np.clip(t, 0, 255).astype(np.uint8)


def sade_isaretler(isaretler, en_cok_yer=1):
    """Ekranda okunabilirlik: her ordu için TEK işaret ('Osmanlı ordusu'), en çok birkaç yer adı; parantez içi açıklama atılır.
    (Provada 8 uzun etiket üst üste binmişti.)"""
    out, yer = [], []
    for taraf in (0, 1):
        ad = [s for s in isaretler if int(s.get("taraf", -1)) == taraf]
        if ad:
            ana = next((s for s in ad if re.search("kararg|merkez|ordu", s.get("ad", ""), re.I)), ad[0])
            a_ = ana.get("ad", "").split("(")[0].strip()
            out.append({**ana, "ad": a_ if len(ad) == 1 and len(a_) <= 32 else (a_.split() or [""])[0] + " ordusu"})
    for s in isaretler:
        if int(s.get("taraf", -1)) not in (0, 1) and len(yer) < en_cok_yer:
            yer.append({**s, "ad": s.get("ad", "").split("(")[0].strip()})
    return out + yer


def etiket_yeri(kutular, sx, sy, gw, w):
    """Etiket kutusu: noktanın üstünde, ekran içinde ve öncekilerle çakışmayan ilk yer. Dönüş: (kutu merkezi x, taban y)."""
    x = min(max(sx, gw / 2 + 50), w - gw / 2 - 50); y = max(sy - 82, 90)
    for _ in range(12):
        cak = [k for k in kutular if abs(y - k[1]) < 50 and abs(x - k[0]) < (gw + k[2]) / 2 + 34]
        if not cak:
            break
        y = min(k[1] for k in cak) - 52
        if y < 60:                                      # yukarıda yer kalmadı → noktanın altına
            y = max(k[1] for k in kutular) + 52
    kutular.append((x, y, gw))
    return x, y


def render(S, cikti, sure=9.0, kare=False):
    """kare=True: tek ham kare (ordu/etiket yok) + <cikti>.etiket.json → yapay zekâ gerçekçilik geçişi ve Wan dron çekimi için."""
    import cv2
    sys.path.insert(0, BURASI)
    ko = S["konum"]; lat, lon = float(ko["lat"]), float(ko["lon"])
    yari = float(os.environ.get("ARAZI_YARI_KM", max(10.0, float(ko.get("yaricap_km", 10)) * 1.3)))
    uydu = None
    try:
        uydu, hm, m_px, piksel = gercek_veri(lat, lon, yari)
        kaynak = UYDU_KUNYE + " · Yükseklik: AWS Terrain Tiles (SRTM)"
        olc = 1.0
    except Exception as e:
        print("gerçek uydu/yükseklik verisi alınamadı → yapay arazi:", type(e).__name__, str(e)[:120], flush=True)
        hm, m_px, piksel = yapay_dem(); kaynak = "temsilî arazi"
        olc = N / hm.shape[0]
        hm = cv2.resize(hm, (N, N), interpolation=cv2.INTER_CUBIC); m_px /= olc
    hm = cv2.GaussianBlur(hm, (0, 0), 1.0)
    merkez = np.array([N / 2, N / 2])
    noktalar = []
    for s in sade_isaretler(S.get("isaretler", [])):
        try:
            x, y = piksel(float(s["lat"]), float(s["lon"])) if piksel else (N / 2 + (hash(s["ad"]) % 400 - 200), N / 2 + (hash(s["ad"][::-1]) % 400 - 200))
            if piksel and uydu is None:
                x, y = x * olc, y * olc
            if 0 < x < N and 0 < y < N:
                noktalar.append((x, y, int(s.get("taraf", -1)), s.get("ad", "")))
        except Exception:
            continue
    hpx = (hm - hm.min()) / m_px * ABARTI                    # yükseklik, piksel biriminde (abartılı)
    tdir = "/tmp/arazi_veri"; os.makedirs(tdir, exist_ok=True)
    hpx.astype(np.float32).tofile(f"{tdir}/hm.f32")
    exe = derle()
    gx_, gy_ = 0.55, -0.45; nn = math.hypot(gx_, gy_)         # güneş yönü (güneybatı, yükseklik ~28°)
    subprocess.run([exe, "golge", str(N), f"{tdir}/hm.f32", f"{tdir}/golge.u8", f"{-gx_ / nn}", f"{-gy_ / nn}", "0.53"], check=True)
    golge = cv2.GaussianBlur(np.fromfile(f"{tdir}/golge.u8", np.uint8).reshape(N, N).astype(np.float32) / 255, (0, 0), 1.5)
    tex = uydu_doku(uydu, hm, m_px, golge) if uydu is not None else doku_uret(hm, m_px)
    if not kare:
        tex = ordu_isle(tex, noktalar, m_px) if uydu is not None else isaret_isle(tex, [(x, y, t) for x, y, t, _ in noktalar])
    tex.tofile(f"{tdir}/tex.rgb")

    # kamera yolu: güneyden yüksek irtifadan merkeze doğru alçalarak süzülme + hafif dönüş
    yk = float(ko.get("yaricap_km", 10)) * 1000 / m_px      # yarıçap (piksel)
    n = int(round(sure * FPS)); F = W / (2 * math.tan(math.radians(30)))
    def zemin(x, y):
        return float(hpx[int(np.clip(y, 0, N - 1)), int(np.clip(x, 0, N - 1))])
    kameralar = []
    for k in range(n):
        u = k / max(1, n - 1); e = u * u * (3 - 2 * u)
        aci = math.radians(100 - 35 * e)                      # merkeze göre kamera yönü (güneyden, yavaş dönüş)
        mesafe = yk * (1.9 - 0.9 * e)
        cx, cy = merkez[0] + math.cos(aci) * mesafe, merkez[1] + math.sin(aci) * mesafe
        ch = max(zemin(cx, cy), zemin(*merkez)) + yk * (1.15 - 0.55 * e)
        yaw = math.atan2(merkez[1] - cy, merkez[0] - cx)
        zt = math.hypot(*(merkez - (cx, cy)))
        hor = H * 0.60 - (ch - zemin(*merkez)) / zt * F       # merkez noktası ekranın biraz altında kalsın
        kameralar.append((cx, cy, ch, yaw, hor))

    def izdusum(x, y, kam):
        cx, cy, ch, yaw, hor = kam
        dx, dy = x - cx, y - cy
        ileri = dx * math.cos(yaw) + dy * math.sin(yaw); yan = -dx * math.sin(yaw) + dy * math.cos(yaw)
        if ileri < 20:
            return None
        return W / 2 + yan / ileri * F, hor + (ch - zemin(x, y)) / ileri * F

    SS = int(os.environ.get("ARAZI_SS", "2"))
    if kare:
        kam = kameralar[int(0.3 * (len(kameralar) - 1))]
        cx, cy, ch, yaw, hor = kam
        r = subprocess.run([exe, str(N), f"{tdir}/tex.rgb", f"{tdir}/hm.f32", str(W * SS), str(H * SS)],
                           input=f"{cx:.3f} {cy:.3f} {ch:.3f} {yaw:.5f} {hor * SS:.3f} {F * SS:.3f} {yk * 2.6:.2f}\n".encode(),
                           capture_output=True)
        rgb = np.frombuffer(r.stdout[:W * H * 3 * SS * SS], np.uint8).reshape(H * SS, W * SS, 3)
        rgb = cv2.resize(rgb, (W, H), interpolation=cv2.INTER_AREA)
        cv2.imwrite(cikti, rgb[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 95])
        et = []
        for (x, y, taraf, ad) in noktalar:
            q = izdusum(x, y, kam)
            if q and 0 < q[0] < W and 0 < q[1] < H:
                et.append({"ad": ad, "taraf": taraf, "x": q[0] / W, "y": q[1] / H})
        json.dump({"etiketler": et, "baslik": S.get("baslik") or ko.get("ad", ""), "lat": lat, "lon": lon, "kaynak": kaynak,
                   "en_boy": W / H}, open(cikti + ".etiket.json", "w"), ensure_ascii=False)
        return True
    from bilgi_ekrani import yazitiplerini_kur, metin, buyuk, BASLIK_FONT, METIN_FONT, KREM, ALTIN
    import cairo
    yazitiplerini_kur()                 # süper örnekleme (kenar yumuşatma, ince detay)
    girdi = "".join(f"{cx:.3f} {cy:.3f} {ch:.3f} {yaw:.5f} {hor * SS:.3f} {F * SS:.3f} {yk * 2.6:.2f}\n" for cx, cy, ch, yaw, hor in kameralar)
    cizici = subprocess.Popen([exe, str(N), f"{tdir}/tex.rgb", f"{tdir}/hm.f32", str(W * SS), str(H * SS)],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    cizici.stdin.write(girdi.encode()); cizici.stdin.close()
    tmp = cikti + ".tmp.mp4"
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-vf", "format=yuv420p", "-c:v", "libx264", "-crf", "16", "-preset", "medium", tmp],
                          stdin=subprocess.PIPE)
    vin = np.zeros((H, W), np.float32); yy, xx = np.mgrid[0:H, 0:W]
    vin = (1 - 0.35 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) ** 1.4).clip(0.45, 1)[..., None]
    for k in range(n):
        ham = cizici.stdout.read(W * H * 3 * SS * SS)
        if len(ham) < W * H * 3 * SS * SS:
            break
        rgb = np.frombuffer(ham, np.uint8).reshape(H * SS, W * SS, 3)
        if SS > 1:
            rgb = cv2.resize(rgb, (W, H), interpolation=cv2.INTER_AREA)
        bgra = np.empty((H, W, 4), np.uint8)
        bgra[..., :3] = np.clip(rgb[..., ::-1].astype(np.float32) * vin, 0, 255).astype(np.uint8); bgra[..., 3] = 255
        yuz = cairo.ImageSurface.create_for_data(memoryview(bgra), cairo.FORMAT_ARGB32, W, H)
        cr = cairo.Context(yuz)
        t = k / FPS
        gir = min(1, t / 0.8) * min(1, (sure - t) / 0.8)
        cx, cy, ch, yaw, hor = kameralar[k]
        kutular = []
        for (x, y, taraf, ad) in noktalar:                    # etiketlerin izdüşümü
            dx, dy = x - cx, y - cy
            ileri = dx * math.cos(yaw) + dy * math.sin(yaw); yan = -dx * math.sin(yaw) + dy * math.cos(yaw)
            if ileri < 20:
                continue
            sx = W / 2 + yan / ileri * F; sy = hor + (ch - zemin(x, y)) / ileri * F
            if not (-200 < sx < W + 200 and 0 < sy < H):
                continue
            a = gir * min(1, max(0, (t - 1.0) / 1.0))
            renk = TARAF_RENK.get(taraf, KREM)
            cr.set_source_rgba(*renk, 0.95 * a); cr.set_line_width(2.5)
            cr.select_font_face(METIN_FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(34)
            gw = cr.text_extents(ad).x_advance
            ux, uy = etiket_yeri(kutular, sx, sy, gw, W)
            cr.set_source_rgba(*renk, 0.95 * a); cr.move_to(sx, sy); cr.line_to(ux, uy + 12); cr.stroke()
            cr.arc(sx, sy, 5, 0, 2 * math.pi); cr.fill()
            cr.set_source_rgba(0.05, 0.04, 0.03, 0.62 * a); cr.rectangle(ux - gw / 2 - 16, uy - 35, gw + 32, 48); cr.fill()
            cr.set_source_rgba(*renk, 0.9 * a); cr.rectangle(ux - gw / 2 - 16, uy + 11, gw + 32, 3); cr.fill()
            metin(cr, ad, ux, uy, 34, METIN_FONT, KREM, a, "orta", True)
        metin(cr, buyuk(S.get("baslik") or ko.get("ad", "")), 90, H - 95, 46, BASLIK_FONT, KREM, gir, kalin=True, aralik=3)
        metin(cr, f"{lat:.3f}° K · {lon:.3f}° D", 92, H - 55, 24, METIN_FONT, ALTIN, gir * 0.9)
        for k_, sat_ in enumerate(reversed([f"Temsilî konumlar · yükseklik {ABARTI:.1f}× abartılı"] + kaynak.split(" · "))):
            metin(cr, sat_, W - 40, H - 22 - 20 * k_, 15, METIN_FONT, KREM, gir * 0.6, "sag")
        yuz.flush(); ff.stdin.write(bytes(bgra.data))
    ff.stdin.close(); ff.wait(); cizici.wait()
    if ff.returncode == 0:
        os.replace(tmp, cikti); return True
    return False


def etiket_bindir(video, etiket_json, cikti):
    """Yapay zekâ dron çekiminin üstüne etiketler: ilk karedeki konumlar optik akışla (Lucas-Kanade) kare kare izlenir,
    böylece etiket kamera hareketinde arazinin aynı noktasında kalır. Başlık, koordinat, künye."""
    import cv2, cairo
    sys.path.insert(0, BURASI)
    from bilgi_ekrani import yazitiplerini_kur, metin, buyuk, BASLIK_FONT, METIN_FONT, KREM, ALTIN
    yazitiplerini_kur()
    E = json.load(open(etiket_json))
    o = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                        "-of", "csv=p=0", video], capture_output=True, text=True).stdout.strip().split(",")
    w, h = int(o[0]), int(o[1]); fps = eval(o[2])
    # kaynak kare (en_boy) → bu videoya 'kapla + kırp' ile ölçeklenmişti: koordinatları dönüştür
    eb = float(E.get("en_boy", w / h)); s_ = max(w / eb, h)            # kaynak yükseklik ölçeği
    sw, sh = s_ * eb, s_
    noktalar = np.array([[(e["x"] * sw - (sw - w) / 2), (e["y"] * sh - (sh - h) / 2)] for e in E["etiketler"]], np.float32)
    oku = subprocess.Popen(["ffmpeg", "-v", "error", "-i", video, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    tmp = cikti + ".tmp.mp4"
    yaz_ = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{w}x{h}", "-r", f"{fps}",
                             "-i", "-", "-vf", "format=yuv420p", "-c:v", "libx264", "-crf", "15", "-preset", "medium", tmp],
                            stdin=subprocess.PIPE)
    onceki, k = None, 0
    gorunur = np.ones(len(noktalar), bool)
    olcek = 1.0                                       # kamera yaklaştıkça ordu lekeleri de büyür
    yon = {}                                           # her ordunun düşmana bakış yönü (ilk karedeki konumlardan)
    for a_, e_ in enumerate(E["etiketler"]):
        karsi = [b_ for b_, f_ in enumerate(E["etiketler"]) if f_["taraf"] in (0, 1) and f_["taraf"] != e_["taraf"]]
        if e_["taraf"] in (0, 1) and karsi:
            d_ = noktalar[karsi[0]] - noktalar[a_]; yon[a_] = math.atan2(d_[1], d_[0])
    while True:
        ham = oku.stdout.read(w * h * 3)
        if len(ham) < w * h * 3:
            break
        bgr = np.frombuffer(ham, np.uint8).reshape(h, w, 3)
        gri = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        if onceki is not None and len(noktalar):     # tüm görüntünün hareketi (yüzlerce köşe noktası, RANSAC benzerlik dönüşümü)
            oz = cv2.goodFeaturesToTrack(onceki, 600, 0.005, 12)
            if oz is not None and len(oz) >= 12:
                yeni, st, _ = cv2.calcOpticalFlowPyrLK(onceki, gri, oz, None, winSize=(31, 31), maxLevel=4)
                ok = st.reshape(-1).astype(bool)
                if ok.sum() >= 10:
                    M, _ = cv2.estimateAffinePartial2D(oz[ok], yeni[ok], method=cv2.RANSAC, ransacReprojThreshold=2.0)
                    if M is not None:
                        noktalar = cv2.transform(noktalar.reshape(-1, 1, 2), M).reshape(-1, 2).astype(np.float32)
                        olcek *= math.sqrt(abs(np.linalg.det(M[:, :2])))
        onceki = gri
        bgra = np.dstack([bgr, np.full((h, w), 255, np.uint8)]).copy()
        yuz = cairo.ImageSurface.create_for_data(memoryview(bgra), cairo.FORMAT_ARGB32, w, h); cr = cairo.Context(yuz)
        t = k / fps; a = min(1, max(0, (t - 0.6) / 0.8)); g = min(1, t / 0.6)
        kutular = []
        for a_, ((sx, sy), e) in enumerate(zip(noktalar, E["etiketler"])):     # ordu düzeni: sıra sıra birlik blokları
            if e["taraf"] not in (0, 1) or not (0 < sx < w and 0 < sy < h):
                continue
            renk = TARAF_RENK[e["taraf"]]; yn = yon.get(a_, 0.0)
            cr.save(); cr.translate(sx, sy); cr.scale(olcek, olcek * 0.45); cr.rotate(yn + math.pi / 2)   # zeminde, perspektifle basık
            for sira in range(3):
                for b_ in range(-3, 4):
                    bx, by = b_ * 26, sira * 22
                    cr.set_source_rgba(*renk, 0.55 * a); cr.rectangle(bx - 11, by - 7, 22, 14); cr.fill()
                    cr.set_source_rgba(0, 0, 0, 0.45 * a); cr.set_line_width(1.2); cr.rectangle(bx - 11, by - 7, 22, 14); cr.stroke()
            cr.set_source_rgba(*renk, 0.9 * a); cr.set_line_width(3)                                    # cephe yönü oku
            cr.move_to(-30, -26); cr.line_to(0, -46); cr.line_to(30, -26); cr.stroke()
            cr.restore()
        for (sx, sy), e, v in zip(noktalar, E["etiketler"], gorunur):
            if not v or not (0 < sx < w and 0 < sy < h):
                continue
            renk = TARAF_RENK.get(e["taraf"], KREM)
            cr.select_font_face(METIN_FONT, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); cr.set_font_size(34)
            gw = cr.text_extents(e["ad"]).x_advance
            ux, uy = etiket_yeri(kutular, float(sx), float(sy), gw, w)
            cr.set_source_rgba(*renk, 0.95 * a); cr.set_line_width(2.5); cr.move_to(sx, sy); cr.line_to(ux, uy + 12); cr.stroke()
            cr.arc(sx, sy, 6, 0, 2 * math.pi); cr.fill()
            cr.set_source_rgba(0.05, 0.04, 0.03, 0.62 * a); cr.rectangle(ux - gw / 2 - 16, uy - 35, gw + 32, 48); cr.fill()
            cr.set_source_rgba(*renk, 0.9 * a); cr.rectangle(ux - gw / 2 - 16, uy + 11, gw + 32, 3); cr.fill()
            metin(cr, e["ad"], ux, uy, 34, METIN_FONT, KREM, a, "orta", True)
        metin(cr, buyuk(E.get("baslik", "")), 90, h - 95, 46, BASLIK_FONT, KREM, g, kalin=True, aralik=3)
        metin(cr, f"{E['lat']:.3f}° K · {E['lon']:.3f}° D", 92, h - 55, 24, METIN_FONT, ALTIN, g * 0.9)
        satirlar = (["Temsilî canlandırma · konumlar yaklaşık"] if E.get("temsili") else
                    ["Temsilî konumlar · gerçek arazi üzerine canlandırma"] + E.get("kaynak", "").split(" · "))
        for k_, sat_ in enumerate(reversed(satirlar)):
            metin(cr, sat_, w - 40, h - 22 - 20 * k_, 15, METIN_FONT, KREM, g * 0.6, "sag")
        yuz.flush(); yaz_.stdin.write(bytes(bgra.data)); k += 1
    yaz_.stdin.close(); yaz_.wait(); oku.wait()
    if yaz_.returncode == 0 and k:
        os.replace(tmp, cikti); return True
    return False


if __name__ == "__main__":
    if sys.argv[1] == "--etiket":                     # arazi_3b.py --etiket VIDEO ETIKET.json CIKTI
        ok = etiket_bindir(*sys.argv[2:5]); print("ARAZI_TAMAM" if ok else "ARAZI_HATA", flush=True); sys.exit(0 if ok else 1)
    if sys.argv[1] == "--kare":                       # arazi_3b.py --kare SPEC.json CIKTI.jpg
        S = json.load(open(sys.argv[2]))
        oz = os.path.join(os.path.dirname(os.path.abspath(sys.argv[2])), "arazi_ozel.json")
        if os.path.exists(oz):                        # filme özel düzeltilmiş konum/işaretler (Drive film klasöründe) önceliklidir
            S = json.load(open(oz)); print("arazi_ozel.json kullanıldı", flush=True)
        ok = render(S, sys.argv[3], kare=True); print("ARAZI_TAMAM" if ok else "ARAZI_HATA", flush=True); sys.exit(0 if ok else 1)
    S = json.load(open(sys.argv[1]))
    ok = render(S, sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 9.0)
    print("ARAZI_TAMAM" if ok else "ARAZI_HATA", flush=True)
    sys.exit(0 if ok else 1)
