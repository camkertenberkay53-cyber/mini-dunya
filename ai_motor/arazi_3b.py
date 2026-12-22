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
import io, json, math, os, subprocess, sys, urllib.request

import numpy as np

BURASI = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = int(os.environ.get("ARAZI_W", 1920)), int(os.environ.get("ARAZI_H", 1080)), 30
N = 2048                               # yükseklik/doku ızgarası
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
int main(int argc,char**argv){
  N=atoi(argv[1]); int W=atoi(argv[4]),H=atoi(argv[5]);
  tex=malloc((size_t)N*N*3); hm=malloc((size_t)N*N*4);
  FILE*f=fopen(argv[2],"rb"); fread(tex,1,(size_t)N*N*3,f); fclose(f);
  f=fopen(argv[3],"rb"); fread(hm,4,(size_t)N*N,f); fclose(f);
  unsigned char*img=malloc((size_t)W*H*3); int*yb=malloc(sizeof(int)*W);
  float cx,cy,ch,yaw,hor,F,haze;
  while(scanf("%f %f %f %f %f %f %f",&cx,&cy,&ch,&yaw,&hor,&F,&haze)==7){
    for(int y=0;y<H;y++){ float t=(float)y/H; float k=(y-hor+H*0.15f)/(H*0.9f); if(k<0)k=0; if(k>1)k=1;
      unsigned char r=(unsigned char)(38+150*k), g=(unsigned char)(92+120*k), b=(unsigned char)(170+70*k);
      (void)t; for(int x=0;x<W;x++){ unsigned char*p=img+((size_t)y*W+x)*3; p[0]=r;p[1]=g;p[2]=b; } }
    for(int x=0;x<W;x++) yb[x]=H;
    float hr=200,hg=215,hb=235;            /* ufuk pusu rengi */
    for(int x=0;x<W;x++){
      float off=atanf((x-W*0.5f)/F), a=yaw+off, ca=cosf(off), dx=cosf(a), dy=sinf(a);
      float z=1.0f, dz=0.25f;
      while(z<N*1.5f && yb[x]>0){
        float px=cx+dx*z, py=cy+dy*z;
        if(px<0||py<0||px>N-1||py>N-1){ z+=dz; dz*=1.004f; continue; }
        float zp=z*ca; float h=hs(px,py);
        int sy=(int)((ch-h)/zp*F+hor);
        if(sy<yb[x]){ float c[3]; ts(px,py,c); float m=1.0f-expf(-zp/haze); m=m*m*0.85f;
          float r=c[0]*(1-m)+hr*m, g=c[1]*(1-m)+hg*m, b=c[2]*(1-m)+hb*m; if(sy<0)sy=0;
          for(int y=sy;y<yb[x];y++){ unsigned char*p=img+((size_t)y*W+x)*3; p[0]=(unsigned char)r;p[1]=(unsigned char)g;p[2]=(unsigned char)b; }
          yb[x]=sy; }
        z+=dz; dz*=1.0035f;
      }
    }
    fwrite(img,1,(size_t)W*H*3,stdout); fflush(stdout);
  }
  return 0; }
"""


def derle():
    exe = "/tmp/arazi_cizici"
    if not os.path.exists(exe):
        open("/tmp/arazi_cizici.c", "w").write(C_KOD)
        subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-o", exe, "/tmp/arazi_cizici.c", "-lm"], check=True)
    return exe


# ------------------------------------------------------------------ yükseklik verisi
def karo(lat, lon, z):
    n = 2 ** z; x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def dem_indir(lat, lon, z=12, k=4):
    from PIL import Image
    fx, fy = karo(lat, lon, z); x0, y0 = int(fx) - k // 2, int(fy) - k // 2
    buyuk = np.zeros((256 * k, 256 * k), np.float32)
    for j in range(k):
        for i in range(k):
            url = f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x0 + i}/{y0 + j}.png"
            a = np.asarray(Image.open(io.BytesIO(urllib.request.urlopen(url, timeout=30).read())).convert("RGB")).astype(np.float32)
            buyuk[j * 256:(j + 1) * 256, i * 256:(i + 1) * 256] = a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
    m_px = 40075016.686 * math.cos(math.radians(lat)) / (2 ** z) / 256      # metre/piksel
    # coğrafi → piksel dönüşümü (işaretler için)
    def piksel(la, lo):
        X, Y = karo(la, lo, z); return (X - x0) * 256, (Y - y0) * 256
    return buyuk, m_px, piksel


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


def render(S, cikti, sure=9.0):
    import cv2, cairo
    sys.path.insert(0, BURASI)
    ko = S["konum"]; lat, lon = float(ko["lat"]), float(ko["lon"])
    try:
        hm, m_px, piksel = dem_indir(lat, lon)
        kaynak = "Yükseklik: AWS Terrain Tiles (SRTM ve diğer açık veriler)"
    except Exception as e:
        print("gerçek yükseklik verisi alınamadı → yapay arazi:", type(e).__name__, flush=True)
        hm, m_px, piksel = yapay_dem(); kaynak = "temsilî arazi"
    olc = N / hm.shape[0]
    hm = cv2.resize(hm, (N, N), interpolation=cv2.INTER_CUBIC); m_px /= olc
    hm = cv2.GaussianBlur(hm, (0, 0), 1.2)
    tex = doku_uret(hm, m_px)
    merkez = np.array([N / 2, N / 2])
    noktalar = []
    for s in S.get("isaretler", []):
        try:
            x, y = piksel(float(s["lat"]), float(s["lon"])) if piksel else (N / 2 + (hash(s["ad"]) % 400 - 200), N / 2 + (hash(s["ad"][::-1]) % 400 - 200))
            if piksel:
                x, y = x * olc, y * olc
            if 0 < x < N and 0 < y < N:
                noktalar.append((x, y, int(s.get("taraf", -1)), s.get("ad", "")))
        except Exception:
            continue
    tex = isaret_isle(tex, [(x, y, t) for x, y, t, _ in noktalar])
    hpx = (hm - hm.min()) / m_px * ABARTI                    # yükseklik, piksel biriminde (abartılı)
    tdir = "/tmp/arazi_veri"; os.makedirs(tdir, exist_ok=True)
    tex.tofile(f"{tdir}/tex.rgb"); hpx.astype(np.float32).tofile(f"{tdir}/hm.f32")
    exe = derle()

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
    girdi = "".join(f"{cx:.3f} {cy:.3f} {ch:.3f} {yaw:.5f} {hor:.3f} {F:.3f} {yk * 2.2:.2f}\n" for cx, cy, ch, yaw, hor in kameralar)

    from bilgi_ekrani import yazitiplerini_kur, metin, buyuk, BASLIK_FONT, METIN_FONT, KREM, ALTIN
    yazitiplerini_kur()
    cizici = subprocess.Popen([exe, str(N), f"{tdir}/tex.rgb", f"{tdir}/hm.f32", str(W), str(H)],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    cizici.stdin.write(girdi.encode()); cizici.stdin.close()
    tmp = cikti + ".tmp.mp4"
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS),
                           "-i", "-", "-vf", "format=yuv420p", "-c:v", "libx264", "-crf", "16", "-preset", "medium", tmp],
                          stdin=subprocess.PIPE)
    vin = np.zeros((H, W), np.float32); yy, xx = np.mgrid[0:H, 0:W]
    vin = (1 - 0.35 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) ** 1.4).clip(0.45, 1)[..., None]
    for k in range(n):
        ham = cizici.stdout.read(W * H * 3)
        if len(ham) < W * H * 3:
            break
        rgb = np.frombuffer(ham, np.uint8).reshape(H, W, 3)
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
            uy = sy - 82                                      # etiketler üst üste binmesin: yukarı kaydır
            while any(abs(uy - ky) < 44 and abs(sx - kx) < 260 for kx, ky in kutular):
                uy -= 46
            kutular.append((sx, uy))
            cr.move_to(sx, sy); cr.line_to(sx, uy + 12); cr.stroke()
            cr.arc(sx, sy, 5, 0, 2 * math.pi); cr.fill()
            metin(cr, ad, sx, uy, 30, METIN_FONT, KREM if taraf == -1 else renk, a, "orta", True)
        metin(cr, buyuk(S.get("baslik") or ko.get("ad", "")), 90, H - 95, 46, BASLIK_FONT, KREM, gir, kalin=True, aralik=3)
        metin(cr, f"{lat:.3f}° K · {lon:.3f}° D", 92, H - 55, 24, METIN_FONT, ALTIN, gir * 0.9)
        metin(cr, f"Temsilî konumlar · yükseklik {ABARTI:.1f}× abartılı · {kaynak}", W - 60, H - 40, 20, METIN_FONT, KREM,
              gir * 0.6, "sag")
        yuz.flush(); ff.stdin.write(bytes(bgra.data))
    ff.stdin.close(); ff.wait(); cizici.wait()
    if ff.returncode == 0:
        os.replace(tmp, cikti); return True
    return False


if __name__ == "__main__":
    S = json.load(open(sys.argv[1]))
    ok = render(S, sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 9.0)
    print("ARAZI_TAMAM" if ok else "ARAZI_HATA", flush=True)
    sys.exit(0 if ok else 1)
