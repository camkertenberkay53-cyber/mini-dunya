"""GERÇEK ARAZİ ÜZERİNDE ORDU ANİMASYONU (kuş bakışı): uydu fotoğrafı + gerçek yükseklik üzerinde yürüyen/hücum eden
birlikler (binlerce küçük süvari/piyade), toz, top dumanı, araziye serili oklar, etiketler, bilgi kartları.
İki ölçek: savaş alanı (birkaç km) ve sefer haritası (yüzlerce km).
python arazi_ordu.py SPEC.json AD CIKTI.mp4 SURE_SN [--kare u1,u2,...]   (--kare: yalnız u anlarının JPG'si)"""
import json, math, os, subprocess, sys
import numpy as np
BURASI = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, BURASI)
import arazi_3b as A
(W, H), FPS, SS, N = map(int, os.environ.get("ORDU_BOY", "1920x1080").split("x")), 30, 2, int(os.environ.get("ARAZI_N", "3072"))
A.N = N
SP = 96                                                       # figür karesi
RENK = {0: (0.70, 0.13, 0.10), 1: (0.14, 0.30, 0.50), -1: (0.95, 0.88, 0.70)}
C = r"""
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
#define SP 96
static int N,W,H; static unsigned char*tex; static float*hm;
static inline float hs(float x,float y){ if(x<0)x=0; if(y<0)y=0; if(x>N-1.001f)x=N-1.001f; if(y>N-1.001f)y=N-1.001f;
 int i=(int)x,j=(int)y; float fx=x-i,fy=y-j; const float*a=hm+(size_t)j*N+i;
 return a[0]*(1-fx)*(1-fy)+a[1]*fx*(1-fy)+a[N]*(1-fx)*fy+a[N+1]*fx*fy; }
static inline void ts(float x,float y,float*o){ if(x<0)x=0; if(y<0)y=0; if(x>N-1.001f)x=N-1.001f; if(y>N-1.001f)y=N-1.001f;
 int i=(int)x,j=(int)y; float fx=x-i,fy=y-j; const unsigned char*a=tex+((size_t)j*N+i)*3;
 for(int c=0;c<3;c++) o[c]=a[c]*(1-fx)*(1-fy)+a[3+c]*fx*(1-fy)+a[N*3+c]*(1-fx)*fy+a[N*3+3+c]*fx*fy; }
static inline float rs(int x,int y){ unsigned h=(unsigned)x*374761393u+(unsigned)y*668265263u; h=(h^(h>>13))*1274126177u; return ((h^(h>>16))&0xffff)/65535.f; }
static inline float vn(float x,float y){ int i=(int)floorf(x),j=(int)floorf(y); float a=x-i,b=y-j; a=a*a*(3-2*a); b=b*b*(3-2*b);
 return rs(i,j)*(1-a)*(1-b)+rs(i+1,j)*a*(1-b)+rs(i,j+1)*(1-a)*b+rs(i+1,j+1)*a*b; }
typedef struct{float x,y,h,a,lift;int s;}Fig; typedef struct{float d;int i;}Sr;
static int cmp(const void*a,const void*b){ float d=((Sr*)b)->d-((Sr*)a)->d; return d>0?1:d<0?-1:0; }
int main(int c_,char**v){ N=atoi(v[1]); int OW=atoi(v[4]),OH=atoi(v[5]),SS=atoi(v[6]); W=OW*SS;H=OH*SS;
 tex=malloc((size_t)N*N*3); hm=malloc((size_t)N*N*4); FILE*f=fopen(v[2],"rb"); if(!fread(tex,1,(size_t)N*N*3,f))return 1; fclose(f);
 f=fopen(v[3],"rb"); if(!fread(hm,4,(size_t)N*N,f))return 1; fclose(f);
 f=fopen(v[7],"rb"); fseek(f,0,SEEK_END); long sz=ftell(f); rewind(f); unsigned char*sp=malloc(sz); if(!fread(sp,1,sz,f))return 1; fclose(f);
 unsigned char*img=malloc((size_t)W*H*3),*out=malloc((size_t)OW*OH*3); float*dep=malloc((size_t)W*H*4); float cam[9]; int n;
 while(fread(cam,4,9,stdin)==9 && fread(&n,4,1,stdin)==1){ Fig*g=malloc(sizeof(Fig)*(n+1)); if(n&&fread(g,sizeof(Fig),n,stdin)!=(size_t)n)break;
  float cx=cam[0],cy=cam[1],ch=cam[2],yaw=cam[3],hor=cam[4]*SS,F=cam[5]*SS,haze=cam[6],det=cam[7],fq=cam[8];
  #pragma omp parallel for schedule(dynamic,32)
  for(int x=0;x<W;x++){ int yb=H; float off=atanf((x-W*0.5f)/F),a=yaw+off,ca=cosf(off),dx=cosf(a),dy=sinf(a),z=1,dz=0.12f;
   while(z<N*1.6f&&yb>0){ float px=cx+dx*z,py=cy+dy*z; if(px<0||py<0||px>N-1||py>N-1){z+=dz;dz*=1.004f;continue;}
    float zp=z*ca,h=hs(px,py); int sy=(int)((ch-h)/zp*F+hor);
    if(sy<yb){ float c[3]; ts(px,py,c); float k=1; float w=det*expf(-zp/(haze*0.30f));
      if(w>0.02f){ float q=0.5f*vn(px*fq,py*fq)+0.3f*vn(px*fq*2.7f,py*fq*2.7f)+0.2f*vn(px*fq*6.1f,py*fq*6.1f); k=1+w*(q-0.5f)*0.9f;
        float b=vn(px*fq*1.3f+91,py*fq*1.3f+17); if(b>0.74f) k*=1-w*1.6f*(b-0.74f); }
      float m=(1-expf(-zp/haze))*0.85f; if(sy<0)sy=0;
      for(int y=sy;y<yb;y++){ size_t o=(size_t)y*W+x; dep[o]=zp; float cc[3]={208,212,216}; for(int q=0;q<3;q++){ float r=c[q]*k*(1-m)+cc[q]*m; img[o*3+q]=r>255?255:r<0?0:r; } }
      yb=sy; }
    z+=dz; dz*=1.0013f; }
   for(int y=0;y<yb;y++){ size_t o=(size_t)y*W+x; dep[o]=1e9; float k=(y-(hor-H*0.5f))/(H*0.5f); k=k<0?0:k>1?1:k; k*=k; img[o*3]=70+138*k; img[o*3+1]=122+90*k; img[o*3+2]=186+30*k; } }
  Sr*s=malloc(sizeof(Sr)*(n+1)); int m=0; float cyw=cosf(yaw),syw=sinf(yaw);
  for(int i=0;i<n;i++){ float dx=g[i].x-cx,dy=g[i].y-cy,d=dx*cyw+dy*syw; if(d>5){ s[m].d=d; s[m++].i=i; } }
  qsort(s,m,sizeof(Sr),cmp);
  for(int q=0;q<m;q++){ Fig*p=g+s[q].i; float d=s[q].d,dx=p->x-cx,dy=p->y-cy,yan=-dx*syw+dy*cyw,gz=hs(p->x,p->y);
   float X=W*0.5f+yan/d*F,Y=hor+(ch-gz-p->lift)/d*F,S=p->h/d*F; if(S<1.2f||X<-S||X>W+S||Y<-S||Y>H+S)continue;
   int xi=(int)X,yi=(int)(hor+(ch-gz)/d*F)-2; if(xi>=0&&xi<W&&yi>=0&&yi<H&&dep[(size_t)yi*W+xi]<d*0.975f-2)continue;
   int x0=(int)(X-S*0.5f),y0=(int)(Y-S*0.92f),L=(int)S+1; const unsigned char*t=sp+(size_t)p->s*SP*SP*4; float hz=(1-expf(-d/haze))*0.75f;
   float st=(float)SP/S; int bx=st>1.5f?(int)(st+0.5f):1; if(bx>10)bx=10;
   for(int j=0;j<L;j++){ int yy=y0+j; if(yy<0||yy>=H)continue; for(int i=0;i<L;i++){ int xx=x0+i; if(xx<0||xx>=W)continue;
     float r=0,gg=0,b=0,al=0; int say=0; int u0=(int)(i*st),v0=(int)(j*st);
     for(int vv=v0;vv<v0+bx;vv++)for(int uu=u0;uu<u0+bx;uu++){ say++; if(uu>=SP||vv>=SP)continue; const unsigned char*c=t+(vv*SP+uu)*4; r+=c[0];gg+=c[1];b+=c[2];al+=c[3]; }
     if(al<1)continue; float A_=p->a/say; r*=A_;gg*=A_;b*=A_; al*=A_/255; unsigned char*o=img+((size_t)yy*W+xx)*3;
     float hh=hz*al; r=r*(1-hz)+208*hh; gg=gg*(1-hz)+212*hh; b=b*(1-hz)+216*hh;
     o[0]=fminf(255,o[0]*(1-al)+r); o[1]=fminf(255,o[1]*(1-al)+gg); o[2]=fminf(255,o[2]*(1-al)+b); } } }
  free(s); free(g);
  #pragma omp parallel for
  for(int y=0;y<OH;y++)for(int x=0;x<OW;x++)for(int c=0;c<3;c++){ int t=0; for(int j=0;j<SS;j++)for(int i=0;i<SS;i++)t+=img[((size_t)(y*SS+j)*W+x*SS+i)*3+c]; out[((size_t)y*OW+x)*3+c]=t/(SS*SS); }
  fwrite(out,1,(size_t)OW*OH*3,stdout); fflush(stdout); }
 return 0; }
"""


def derle():
    import hashlib
    e = "/tmp/arazi_ordu_" + hashlib.md5(C.encode()).hexdigest()[:8]
    if not os.path.exists(e):
        open(e + ".c", "w").write(C)
        subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-fopenmp", "-o", e, e + ".c", "-lm"], check=True)
    return e


# ---------------------------------------------------------------- figürler (cairo)
def figurler():
    """Dizin: (tur, taraf, yon 0 sağ/1 sol, evre 0-3) → sıra; ayrıca toz, duman, alev, araba, top, çadır, sancak."""
    import cairo
    D, L = {}, []

    def yeni(ad, ciz, ayna=False):
        y = cairo.ImageSurface(cairo.FORMAT_ARGB32, SP, SP); cr = cairo.Context(y)
        if ayna:
            cr.translate(SP, 0); cr.scale(-1, 1)
        ciz(cr); y.flush()
        a = np.frombuffer(bytes(y.get_data()), np.uint8).reshape(SP, SP, 4)
        D[ad] = len(L); L.append(a[..., [2, 1, 0, 3]].copy())

    def elips(cr, x, y, rx, ry, r, a=1.0, aci=0.0):
        cr.save(); cr.translate(x, y); cr.rotate(aci); cr.scale(rx, ry); cr.arc(0, 0, 1, 0, 7); cr.restore(); cr.set_source_rgba(*r, a); cr.fill()

    def cizgi(cr, x, y, x2, y2, k, r, a=1.0):
        cr.set_line_cap(1); cr.set_line_width(k); cr.set_source_rgba(*r, a); cr.move_to(x, y); cr.line_to(x2, y2); cr.stroke()
    for tr in (0, 1):
        R = RENK[tr]; acik = tuple(min(1, c * 1.25 + 0.10) for c in R); metal = (0.72, 0.72, 0.70)
        for at_i, at in enumerate([(0.24, 0.15, 0.09), (0.40, 0.26, 0.15), (0.12, 0.10, 0.09), (0.62, 0.58, 0.52)]):
            for ev in range(4):
                def suvari(cr, ev=ev, at=at, at_i=at_i):
                    f = ev * math.pi / 2; elips(cr, 45, 87, 32, 6, (0, 0, 0), 0.38)
                    for bx, fz in ((26, 0), (31, 0.7), (58, 2.4), (63, 3.1)):
                        s = math.sin(f + fz) * 9; cizgi(cr, bx, 66, bx + s * 0.6, 76, 5, at); cizgi(cr, bx + s * 0.6, 76, bx + s, 87, 3.2, at)
                    elips(cr, 45, 61, 24, 10.5, at); elips(cr, 45, 57, 20, 5, tuple(min(1, c * 1.35) for c in at), 0.55)
                    cizgi(cr, 63, 57, 75, 42, 10, at); elips(cr, 80, 41, 9, 4.6, at, 1, 0.5); cizgi(cr, 22, 58, 12, 68, 5, tuple(c * 0.6 for c in at))
                    elips(cr, 44, 55, 11, 7, tuple(c * 0.8 for c in R)); elips(cr, 45, 41, 8.5, 13, R); elips(cr, 47, 38, 4, 8, acik, 0.7)
                    elips(cr, 46, 23, 6, 6.5, metal if at_i % 2 else (0.92, 0.90, 0.84)); cizgi(cr, 46, 17, 46, 12, 3, metal)
                    elips(cr, 38, 43, 7, 8, acik); elips(cr, 38, 43, 2.4, 2.8, metal)
                    cizgi(cr, 52, 52, 74, 6, 2.0, (0.32, 0.22, 0.13))
                    if at_i == 1:
                        cr.move_to(73, 7); cr.line_to(52, 10 + ev % 2 * 2); cr.line_to(70, 18); cr.close_path(); cr.set_source_rgba(*acik, 1); cr.fill()
                for yn in (0, 1): yeni(("suvari", tr, yn, at_i, ev), suvari, yn == 1)
        for v in range(4):
            for ev in range(2):
                def piyade(cr, v=v, ev=ev):
                    s = (ev * 2 - 1) * 4; elips(cr, 48, 88, 15, 5, (0, 0, 0), 0.38)
                    cizgi(cr, 45, 68, 43 - s, 87, 6, (0.25, 0.2, 0.18)); cizgi(cr, 51, 68, 53 + s, 87, 6, (0.25, 0.2, 0.18))
                    elips(cr, 48, 55, 11, 19, R if v % 2 else tuple(c * 0.85 for c in R)); elips(cr, 51, 51, 5, 12, acik, 0.6)
                    elips(cr, 48, 31, 7, 7.5, (0.72, 0.53, 0.40))
                    if tr == 0:
                        cr.move_to(41, 29); cr.line_to(43, 12); cr.line_to(54, 11); cr.line_to(55, 29); cr.close_path(); cr.set_source_rgb(0.95, 0.94, 0.90); cr.fill()
                    else:
                        elips(cr, 48, 25, 8, 6, metal)
                    cizgi(cr, 60, 74, 63, 8, 2.2, (0.35, 0.24, 0.14)); elips(cr, 40, 55, 7, 9, acik if v % 2 else metal, 0.9)
                for yn in (0, 1): yeni(("piyade", tr, yn, v, ev), piyade, yn == 1)

        def sancak(cr):
            elips(cr, 30, 90, 10, 3, (0, 0, 0), 0.4); cizgi(cr, 30, 90, 30, 4, 3.2, (0.38, 0.26, 0.14)); elips(cr, 30, 4, 3.5, 4, (0.90, 0.74, 0.35))
            cr.move_to(32, 9); cr.curve_to(48, 3, 60, 18, 84, 10); cr.line_to(74, 24); cr.line_to(84, 38); cr.curve_to(62, 44, 50, 30, 32, 38); cr.close_path()
            cr.set_source_rgb(*R); cr.fill_preserve(); cr.set_source_rgb(0.92, 0.78, 0.42); cr.set_line_width(2.5); cr.stroke()
        yeni(("sancak", tr), sancak)

        def cadir(cr):
            elips(cr, 50, 88, 42, 8, (0, 0, 0), 0.35)
            cr.move_to(8, 86); cr.line_to(16, 52); cr.line_to(48, 18); cr.line_to(80, 52); cr.line_to(88, 86); cr.close_path(); cr.set_source_rgb(0.90, 0.85, 0.74); cr.fill()
            cr.move_to(16, 52); cr.line_to(48, 18); cr.line_to(80, 52); cr.close_path(); cr.set_source_rgb(*R); cr.fill()
            cr.move_to(48, 18); cr.line_to(80, 52); cr.line_to(88, 86); cr.line_to(60, 86); cr.line_to(54, 52); cr.close_path(); cr.set_source_rgba(0, 0, 0, 0.18); cr.fill()
            cizgi(cr, 48, 19, 48, 4, 2.5, (0.9, 0.75, 0.4))
        yeni(("cadir", tr), cadir)

    def araba(cr):
        elips(cr, 48, 88, 44, 7, (0, 0, 0), 0.4); cr.rectangle(4, 46, 88, 30); cr.set_source_rgb(0.42, 0.29, 0.17); cr.fill()
        for x in range(4, 92, 11): cizgi(cr, x, 46, x, 76, 1.6, (0.2, 0.13, 0.08))
        cr.rectangle(4, 44, 88, 5); cr.set_source_rgb(0.60, 0.44, 0.28); cr.fill()
        for x in (24, 72):
            cr.arc(x, 77, 12, 0, 7); cr.set_source_rgb(0.22, 0.15, 0.09); cr.set_line_width(4.5); cr.stroke(); elips(cr, x, 77, 3, 3, (0.5, 0.4, 0.3))
    yeni(("araba",), araba)

    def top(cr):
        elips(cr, 48, 88, 34, 6, (0, 0, 0), 0.4); cizgi(cr, 20, 84, 46, 70, 7, (0.35, 0.24, 0.14)); cizgi(cr, 34, 68, 84, 52, 13, (0.52, 0.40, 0.18)); cizgi(cr, 36, 65, 84, 49, 3, (0.85, 0.72, 0.42))
        cr.arc(46, 76, 12, 0, 7); cr.set_source_rgb(0.2, 0.14, 0.08); cr.set_line_width(4.5); cr.stroke()
    for yn in (0, 1): yeni(("top", yn), top, yn == 1)
    for v_ in range(4):
        def cali(cr, r=np.random.default_rng(20 + v_), v_=v_):
            elips(cr, 52, 86, 34, 8, (0, 0, 0), 0.34)
            for _ in range(34):
                x, y = 48 + r.normal(0, 14), 70 + r.normal(0, 9); k = r.uniform(0.7, 1.15)
                elips(cr, x, min(y, 84), r.uniform(5, 11), r.uniform(4, 8), (0.30 * k, 0.31 * k, 0.17 * k) if v_ < 3 else (0.62 * k, 0.57 * k, 0.48 * k), 0.92)
        yeni(("cali", v_), cali)
    rng = np.random.default_rng(3); yy, xx = np.mgrid[0:SP, 0:SP]; import cv2
    for ad, r in (("toz", (196, 172, 132)), ("duman", (226, 224, 218))):
        for v in range(4):
            g = np.clip(1 - np.hypot(xx - 48, yy - 48) / 46, 0, 1)
            p = cv2.resize(rng.random((7, 7)).astype(np.float32), (SP, SP), interpolation=cv2.INTER_CUBIC) * 0.6 + cv2.resize(rng.random((15, 15)).astype(np.float32), (SP, SP), interpolation=cv2.INTER_CUBIC) * 0.4
            a = np.clip(g ** 1.1 * (0.25 + 1.3 * p), 0, 1); sh = 0.82 + 0.25 * p[..., None]
            D[(ad, v)] = len(L); L.append(np.dstack([np.clip(np.array(r) * sh, 0, 255) * a[..., None], a[..., None] * 255]).clip(0, 255).astype(np.uint8))
    g = np.clip(1 - np.hypot(xx - 48, yy - 48) / 40, 0, 1) ** 1.6
    D[("alev",)] = len(L); L.append(np.dstack([255 * g, 205 * g ** 1.4, 110 * g ** 2, 255 * g]).astype(np.uint8))
    return D, np.stack(L)


# ---------------------------------------------------------------- arazi verisi (her ölçek)
def veri_al(lat, lon, yari_km):
    import cv2
    kos = math.cos(math.radians(lat)); c40 = 40075016.686
    zu = int(min(14, max(4, round(math.log2(c40 * kos / 256 / (2 * yari_km * 1000 / N))))))
    ze = int(min(12, zu))

    def kutu(z):
        r = yari_km * 1000 / (c40 * kos / (256 * 2 ** z)); cx, cy = A.merc(lat, lon, z); return cx - r, cy - r, cx + r, cy + r
    onb = f"/tmp/arazi_onbellek/{lat:.3f}_{lon:.3f}_{yari_km}_{N}.npz"
    if os.path.exists(onb):
        q = np.load(onb); uydu, dem = q["u"], q["d"]
    elif os.environ.get("ARAZI_SAHTE"):
        dem, _, _ = A.yapay_dem(); dem = cv2.resize(dem, (N, N), interpolation=cv2.INTER_CUBIC) * 0.35; uydu = None
    else:
        uydu = A.mozaik(A.UYDU, zu, *kutu(zu)); ham = A.mozaik(A.DEM, ze, *kutu(ze)).astype(np.float32)
        dem = ham[..., 0] * 256 + ham[..., 1] + ham[..., 2] / 256 - 32768
        uydu = cv2.resize(uydu, (N, N), interpolation=cv2.INTER_CUBIC); dem = cv2.resize(dem, (N, N), interpolation=cv2.INTER_CUBIC)
        os.makedirs(os.path.dirname(onb), exist_ok=True); np.savez(onb, u=uydu, d=dem)
    x0, y0, x1, y1 = kutu(10)

    def piksel(la, lo):
        X, Y = A.merc(la, lo, 10); return (X - x0) / (x1 - x0) * N, (Y - y0) / (y1 - y0) * N
    if uydu is not None: uydu = baraj_sil(uydu, piksel, 2 * yari_km * 1000 / N)
    return uydu, dem, 2 * yari_km * 1000 / N, piksel


BARAJ = [(39.10, 33.62, 48), (39.38, 33.42, 14), (39.68, 33.47, 14), (38.92, 35.30, 24), (38.85, 38.95, 75), (38.40, 38.55, 45), (37.62, 38.75, 62), (37.05, 37.95, 26), (41.25, 35.55, 42), (41.05, 36.10, 16),
         (40.90, 36.65, 26), (40.38, 36.95, 18), (40.22, 38.05, 26), (40.02, 31.80, 32), (40.02, 31.05, 26), (39.90, 41.0, 10), (40.35, 39.7, 12), (37.35, 41.80, 34), (38.80, 40.3, 28), (39.15, 40.4, 20)]


def baraj_sil(uydu, piksel, m_px):
    """20. yüzyıl baraj göllerini (Hirfanlı, Keban, Atatürk …) uydu görüntüsünden siler: 1402'de yoktular. Doğal göllere dokunmaz."""
    import cv2
    uydu = uydu.copy()
    for la, lo, km in BARAJ:
        x, y = piksel(la, lo); r = km * 1000 / m_px
        if not (-r < x < N + r and -r < y < N + r) or r < 3: continue
        x0, x1, y0, y1 = (int(np.clip(v, 0, N)) for v in (x - r, x + r, y - r, y + r)); b = uydu[y0:y1, x0:x1]
        if min(b.shape[:2]) < 8: continue
        f = b.astype(np.float32); yy, xx = np.mgrid[y0:y1, x0:x1]; ic = np.hypot(xx - x, yy - y) < r
        su = (f.mean(2) < 78) & (f[..., 2] > f[..., 1] * .98) & (f[..., 0] < f[..., 2] * 1.05) & ic; su = cv2.morphologyEx(su.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        if not su.any(): continue
        su = cv2.dilate(su, np.ones((7, 7), np.uint8)); w = (1 - su).astype(np.float32); sg = max(6., r / 9)
        pay = cv2.GaussianBlur(f * w[..., None], (0, 0), sg); bol = cv2.GaussianBlur(w, (0, 0), sg)[..., None] + 1e-4; dolu = pay / bol
        for k_ in (3, 9): p2, b2 = cv2.GaussianBlur(f * w[..., None], (0, 0), sg * k_), cv2.GaussianBlur(w, (0, 0), sg * k_)[..., None] + 1e-4; dolu = np.where(bol < .04, p2 / b2, dolu); bol = np.maximum(bol, b2 * (bol < .04))
        ince = f - cv2.GaussianBlur(f, (0, 0), 5); ince = np.clip(np.roll(ince, int(r * .45), 0), -12, 12) * np.roll(w, int(r * .45), 0)[..., None]   # komşu arazinin dokusu
        m = cv2.GaussianBlur(su.astype(np.float32), (0, 0), 1.2)[..., None]; uydu[y0:y1, x0:x1] = np.clip(f * (1 - m) + (dolu + ince) * m, 0, 255).astype(np.uint8)
    return uydu


def bozkir(dem, m_px, g, uydu=None, tohum=11):
    """1402 bozkırı: gerçek yükselti + dere yatakları + ot, çalı, taş dokusu. Uydudan yalnız geniş renk alınır; bugünün yolu, evi, tarlası görünmez."""
    import cv2
    r = np.random.default_rng(tohum)

    def gur(m, k=1):                                         # m metrelik lekeler (0 ort., 1 sapma)
        n = max(4, int(N * m_px / m)); n = min(n, N); q = cv2.resize(r.standard_normal((n, max(4, n // k))).astype(np.float32), (N, N), interpolation=cv2.INTER_CUBIC if n < N else cv2.INTER_NEAREST); return q / (q.std() + 1e-6)
    alc = lambda sg: cv2.resize(cv2.GaussianBlur(cv2.resize(dem, (N // 4, N // 4), interpolation=cv2.INTER_AREA), (0, 0), max(.8, sg / m_px / 4)), (N, N), interpolation=cv2.INTER_CUBIC)
    d1 = cv2.GaussianBlur(dem, (0, 0), max(1., 12 / m_px)); cukur = alc(70.) - d1; genis = alc(420.) - d1        # +: çukur / vadi tabanı
    kr = cukur / (cukur.std() + 1e-6); vad = np.clip(genis / (genis.std() * 2.2 + 1e-6) + .10 * gur(160), -1, 1); dere = np.clip((kr - 1.55 + .22 * gur(45)) / 1.2, 0, 1)
    gy, gx = np.gradient(cv2.GaussianBlur(dem, (0, 0), max(1., 8 / m_px)) / m_px); eg = np.hypot(gx, gy)
    ust = lambda a, b, k: a * (1 - k[..., None]) + np.array(b, np.float32) * k[..., None]
    t = np.empty((N, N, 3), np.float32); t[:] = (164, 140, 98)                                                      # kuru ot
    t = ust(t, (186, 166, 128), np.clip(.30 + .24 * gur(420) + .16 * gur(120) - .35 * vad, 0, .85))               # açık toprak
    t = ust(t, (122, 113, 74), np.clip(.16 + .55 * vad + .16 * gur(260) + .12 * gur(60), 0, .75))                   # yeşile çalan ot
    t = ust(t, (150, 138, 120), np.clip((eg - .20) * 3.2 + .12 * gur(40), 0, .75))                                  # taşlı yamaç
    t = ust(t, (88, 84, 56), dere * .62)
    if uydu is not None:                                     # bölgenin gerçek geniş rengi (1 km'den ince ayrıntı atılır)
        k = cv2.GaussianBlur(cv2.resize(uydu, (N // 16, N // 16), interpolation=cv2.INTER_AREA).astype(np.float32), (0, 0), 700 / m_px / 16); k = k / k.mean((0, 1)); t *= np.clip(cv2.resize(k, (N, N), interpolation=cv2.INTER_CUBIC), .82, 1.2)
    ince = 1 + .055 * gur(26) + .060 * gur(11) + .055 * gur(max(5., m_px * 1.8)) + .025 * gur(m_px)
    cal = gur(max(7., m_px * 1.9)); yog = np.clip(.45 + .5 * vad + .35 * gur(180) + .5 * dere, 0, 1.5); m = np.clip((cal - 2.35 + .75 * yog) * 1.6, 0, 1)   # çalı öbekleri ve gölgeleri
    ince *= (1 - .42 * np.roll(np.roll(m, 1, 1), -1, 0)); t = ust(t * ince[..., None], (74, 72, 44), m * .72)
    gu = np.array([-.55, .45, .62]); gu /= np.linalg.norm(gu); sg = 1.9; isik = np.clip((-gx * sg * gu[0] - gy * sg * gu[1] + gu[2]) / np.sqrt(1 + (gx * sg) ** 2 + (gy * sg) ** 2), 0, 1) / gu[2]
    return np.clip(t * (np.clip(.30 + .70 * isik, .35, 1.45) * (.62 + .38 * g))[..., None], 0, 255).astype(np.uint8)


def ara(yol, t):
    """yol: [[u,x,y],...] parçalı doğrusal, köşeleri yumuşak."""
    y = np.array(yol, float); return np.array([np.interp(t, y[:, 0], y[:, 1]), np.interp(t, y[:, 0], y[:, 2])])


class Sahne:
    def __init__(s, S, sure):
        import cv2
        s.S, s.sure = S, sure; k = S["konum"]; s.genis = S.get("olcek") == "sefer"
        uydu, dem, s.m_px, s.piksel = veri_al(k["lat"], k["lon"], k["yari_km"])
        dem = np.maximum(dem, 0) if s.genis else dem
        dem = cv2.GaussianBlur(dem, (0, 0), 1.4 if not s.genis else 0.8); s.ab = float(S.get("abarti", 14 if s.genis else 1.5))
        s.hpx = ((dem - dem.min()) / s.m_px * s.ab).astype(np.float32); s.exe = derle(); s.d = f"/tmp/arazi_ordu_{os.getpid()}"; os.makedirs(s.d, exist_ok=True)
        s.hpx.tofile(s.d + "/hm"); ge = A.derle(); nn = math.hypot(0.55, 0.45)
        kg = max(1, N // 2048); ng = N // kg                # gölge yarım/üçte bir ızgarada hesaplanır (6144'te dakikalar sürüyordu), sonra büyütülür
        (s.hpx if kg == 1 else cv2.resize(s.hpx, (ng, ng), interpolation=cv2.INTER_AREA) / kg).astype(np.float32).tofile(s.d + "/hmg")
        subprocess.run([ge, "golge", str(ng), s.d + "/hmg", s.d + "/g", f"{-0.55 / nn}", f"{0.45 / nn}", "0.62"], check=True)
        g = np.fromfile(s.d + "/g", np.uint8).reshape(ng, ng).astype(np.float32) / 255
        g = cv2.GaussianBlur(g if kg == 1 else cv2.resize(g, (N, N), interpolation=cv2.INTER_CUBIC), (0, 0), 1.6)
        if S.get("zemin") == "bozkir": t = bozkir(dem, s.m_px, g, uydu)
        elif uydu is None:
            t = A.doku_uret(dem, s.m_px)
        else:
            t = A.uydu_doku(uydu, dem * (s.ab if s.genis else 1.2), s.m_px, 0.45 + 0.55 * g if s.genis else g)
            t = cv2.addWeighted(t, 1.5, cv2.GaussianBlur(t, (0, 0), 2.2), -0.5, 0)              # keskinlik
            if not s.genis:                                # ağustos bozkırı: yeşili samana çek, doygunluğu kıs
                g_ = cv2.cvtColor(t, cv2.COLOR_RGB2GRAY); sm = cv2.merge([cv2.convertScaleAbs(g_, alpha=k_, beta=b_) for k_, b_ in ((1.22, 14), (1.08, 10), (0.80, 6))]); t = cv2.addWeighted(t, 0.45, sm, 0.55, 0)
            if s.genis: t = cv2.convertScaleAbs(t, alpha=1.08, beta=10)
        t.tofile(s.d + "/tex"); s.D, L = figurler(); L.tofile(s.d + "/sp")
        s.F0 = s.F = W / (2 * math.tan(math.radians(float(S.get("gorus", 50)) / 2))); s.rng = np.random.default_rng(S.get("tohum", 5))
        for b in S.get("birlikler", []): s.kur(b)
        s.cali = []
        if not s.genis:                                    # bozkır çalıları ve kayalar: ölçek duygusu, kamera hareketinde derinlik
            q = s.rng.normal(0, 1300 / s.m_px, (3400, 2)) + s.yer(S["kamera"]["bak"][0]); kume = np.sin(q[:, 0] * 0.021) + np.cos(q[:, 1] * 0.017) + s.rng.normal(0, 0.7, len(q))
            s.cali = [(x, y, s.rng.uniform(7, 19) / s.m_px, 1.0, 0, s.D[("cali", int(s.rng.integers(0, 4)))]) for (x, y), k_ in zip(q, kume) if k_ > 0.35]

    def yer(s, p):
        """[x,y] → piksel: savaş alanında şema birimi (konu.json 10x10), seferde [enlem, boylam]."""
        if s.genis: return np.array(s.piksel(p[0], p[1]))
        return np.array(s.piksel(39.985 + (p[1] - 1.9) * 0.00607, 40.0 + (p[0] - 5) * 0.0079))

    def zemin(s, x, y): return float(s.hpx[int(np.clip(y, 0, N - 1)), int(np.clip(x, 0, N - 1))])

    def kur(s, b):
        """Birlik içi figür yerleri (metre): cephe boyunca bloklar."""
        ar, gen, der = b.get("ara", 15.0), b.get("cephe", 7), b.get("derin", 2); sut, sir = b.get("blok", [11, 4]); P = []
        for d in range(der):
            for g in range(gen):
                for i in range(sut):
                    for j in range(sir): P.append(((g - (gen - 1) / 2) * (sut + 2.5) * ar + (i - (sut - 1) / 2) * ar, -(d * (sir + 2.5) + j) * ar * 1.25))
        P = np.array(P, float); b["_p"] = P + s.rng.normal(0, ar * (0.22 if b["tur"] == "suvari" else 0.12), P.shape); n = len(P)
        b["_v"] = s.rng.integers(0, 4, n); b["_f"] = s.rng.random(n); b["_k"] = s.rng.normal(0, 1, (n, 2))

    def kamera(s, u):
        k = s.S["kamera"]; e = u
        def al(ad): v = k[ad]; return v if not isinstance(v, list) else v[0] + (v[1] - v[0]) * e
        m = k["bak"]; m = s.yer(m[0]) + (s.yer(m[-1]) - s.yer(m[0])) * e
        r = al("uzak") * 1000 / s.m_px; aci = math.radians(al("yon")); eg = math.radians(al("egim")); s.F = s.F0 * math.cos(eg)   # kesme izdüşümü: ölçek bakış uzaklığına göre
               # yon: kameranın merkeze göre yönü (90=güney)
        cx, cy = m[0] + math.cos(aci) * r * math.cos(eg), m[1] + math.sin(aci) * r * math.cos(eg)
        zm = s.zemin(*m); s._zm = zm if not hasattr(s, "_zm") else s._zm * 0.97 + zm * 0.03; zm = s._zm
        ch = max(zm + r * math.sin(eg), s.zemin(cx, cy) + 12); yaw = math.atan2(m[1] - cy, m[0] - cx)
        return cx, cy, ch, yaw, H * 0.54 - (ch - zm) / math.hypot(m[0] - cx, m[1] - cy) * s.F

    def iz(s, x, y, kam, lift=0.0):
        cx, cy, ch, yaw, hor = kam; dx, dy = x - cx, y - cy; d = dx * math.cos(yaw) + dy * math.sin(yaw)
        if d < 5: return None
        return W / 2 + (-dx * math.sin(yaw) + dy * math.cos(yaw)) / d * s.F, hor + (ch - s.zemin(x, y) - lift) / d * s.F

    def figur(s, u, kam):
        D, out, t = s.D, list(s.cali), u * s.sure; m = s.m_px; yaw = kam[3]; sag = np.array([-math.sin(yaw), math.cos(yaw)])
        for bi, b in enumerate(s.S.get("birlikler", [])):
            yol = [[q[0], *s.yer(q[1:])] for q in b["yol"]]; c = ara(yol, u); c2 = ara(yol, min(1, u + 0.01)); c1 = ara(yol, max(0, u - 0.01)); hiz = np.hypot(*(c2 - c1)) * m / (0.02 * s.sure)
            bak = b.get("bak", 0); on = np.array([math.sin(math.radians(bak)), -math.cos(math.radians(bak))]); yan = np.array([-on[1], on[0]])
            P = b["_p"].copy(); da = b.get("dagil"); al = np.ones(len(P)) * b.get("alfa", 1.0); hz = np.full(len(P), hiz)
            if da:                                            # dağılma/bozgun: [baş u, son u, saçılma m, kaçış dx, dy m]
                q = np.clip((u - da[0] - b["_f"] * 0.15) / max(1e-3, da[1] - da[0]), 0, 1); P = P + b["_k"] * (q ** 1.2 * da[2])[:, None]
                kac = np.array([da[3], -da[4]]) if len(da) > 3 else np.zeros(2)
            W_ = c + (np.outer(P[:, 0], yan) + np.outer(P[:, 1], on)) / m
            if da: W_ = W_ + np.outer(q * (0.6 + 0.8 * b["_f"]), kac) / m; hz = np.maximum(hz, (q > 0.02) * (q < 1) * 60)
            if b.get("dus"): al = al * (1 - np.clip((u - b["dus"][0] - b["_f"] * 0.3) / 0.05, 0, 1) * (b["_f"] < b["dus"][1]))
            yuru = hz > 3; boy = b.get("boy", 36.0) / m; dir_ = 1 if (c2 - c1) @ sag >= -1e-6 and (np.hypot(*(c2 - c1)) > 1e-6 or on @ sag >= 0) else 0
            geri = da and len(da) > 3
            for i in range(len(P)):
                if al[i] < 0.02: continue
                yn = 0 if dir_ else 1
                if geri and q[i] > 0.05: yn = 0 if kac @ sag > 0 else 1
                if b["tur"] == "suvari":
                    ev = int(t * 7 + b["_f"][i] * 4) % 4 if yuru[i] else int(b["_f"][i] * 4); ad = ("suvari", b["taraf"], yn, int(b["_v"][i]), ev); ziplama = abs(math.sin(t * 11 + b["_f"][i] * 6)) * 0.05 * boy if yuru[i] else 0
                elif b["tur"] == "araba": ad = ("araba",); ziplama = 0
                elif b["tur"] == "top": ad = ("top", yn); ziplama = 0
                elif b["tur"] == "cadir": ad = ("cadir", b["taraf"]); ziplama = 0
                else: ad = ("piyade", b["taraf"], yn, int(b["_v"][i]), int(t * 4 + b["_f"][i] * 2) % 2 if yuru[i] else 0); ziplama = 0
                out.append((W_[i, 0], W_[i, 1], boy * (0.93 + 0.14 * b["_f"][i]), al[i], ziplama, D[ad]))
                if b["tur"] == "suvari" and yuru[i] and i % 3 == 0 and not s.genis:                    # nal tozu: geride büyüyüp sönen
                    fz = (t * 0.5 + b["_f"][i] * 7) % 1; ge = (c1 - c2) / (np.hypot(*(c2 - c1)) + 1e-9) if hiz > 3 else -kac / (np.hypot(*kac) + 1e-9) if geri else np.zeros(2)
                    out.append((W_[i, 0] + ge[0] * fz * 110 / m, W_[i, 1] + ge[1] * fz * 110 / m, (22 + 85 * fz) / m, 0.26 * (1 - fz) * min(1, fz * 5) * al[i], (6 + 14 * fz) / m, D[("toz", i % 4)]))
            if b.get("sancak", 1) and b["tur"] in ("suvari", "piyade"):
                for g in (-0.36, -0.12, 0.12, 0.36) if b.get("cephe", 7) > 2 else (0,):
                    o = c + yan * g * b.get("cephe", 7) * 13.5 * b.get("ara", 15) / m; out.append((o[0], o[1], boy * 2.6, 1.0 if not da else float(1 - np.clip((u - da[0]) * 4, 0, 1)), 0, D[("sancak", b["taraf"])]))
        for a in s.S.get("ates", []):                          # top/tüfek hattı: alev + büyüyen duman
            p0, p1 = s.yer(a["hat"][0]), s.yer(a["hat"][1]); r = np.random.default_rng(9); dn = np.array(a.get("yon", [0, 1])) * [1, -1]
            for i in range(a.get("adet", 90)):
                ts = a["u"][0] + (a["u"][1] - a["u"][0]) * r.random(); q = p0 + (p1 - p0) * r.random(); v = r.random(2); g = (u - ts) * s.sure
                if g < 0: continue
                if g < 0.13: out.append((*(q + dn * 14 / m), 44 / m, 1.0, 10 / m, D[("alev",)]))
                om = 5.5
                if g < om:
                    f = g / om; mes = (1 - math.exp(-g * 2.2)) * (55 + 60 * v[0]); out.append((q[0] + dn[0] * mes / m + f * 60 * v[1] / m, q[1] + dn[1] * mes / m, (26 + 150 * f ** 0.6) / m, 0.62 * (1 - f) ** 1.2, (8 + 45 * f) / m, D[("duman", i % 4)]))
        return out

    def ustu(s, cr, u, kam):
        from bilgi_ekrani import metin, buyuk, sayi_bicim, BASLIK_FONT, METIN_FONT, KREM, ALTIN
        import cairo
        t = u * s.sure; gir = min(1, t / 0.6) * min(1, (s.sure - t) / 0.4 + 0.15); yum = lambda x: (lambda q: q * q * (3 - 2 * q))(min(1, max(0, x)))
        for o in s.S.get("oklar", []):                         # araziye serili, uçtan uca ilerleyen ok
            P = np.array([s.yer(p) for p in o["yol"]]); k = len(P); f = yum((u - o["u"][0]) / (o["u"][1] - o["u"][0]))
            if f <= 0.01: continue
            tt = np.linspace(0, k - 1, 90); sp = []
            for a in tt:                                       # Catmull-Rom
                i = min(int(a), k - 2); w = a - i; p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, k - 1)]
                sp.append(0.5 * (2 * p1 + (p2 - p0) * w + (2 * p0 - 5 * p1 + 4 * p2 - p3) * w * w + (3 * p1 - p0 - 3 * p2 + p3) * w ** 3))
            sp = np.array(sp); uz = np.r_[0, np.cumsum(np.hypot(*np.diff(sp, axis=0).T))]; hed = uz[-1] * f; son = np.array([np.interp(hed, uz, sp[:, 0]), np.interp(hed, uz, sp[:, 1])])
            g = o.get("kalin", 0.011) * uz[-1] if "kalin_m" not in o else o["kalin_m"] / s.m_px; bas = min(hed * 0.5, g * 3.6); q = np.linspace(0, max(1e-3, hed - bas), 70)
            q = np.stack([np.interp(q, uz, sp[:, 0]), np.interp(q, uz, sp[:, 1])], 1); d = np.gradient(q, axis=0); d /= np.hypot(*d.T)[:, None] + 1e-9; nr = np.stack([-d[:, 1], d[:, 0]], 1)
            gn = g * (0.55 + 0.45 * np.linspace(0, 1, 70))[:, None]; yd = son - q[-1]; yd = yd / (np.hypot(*yd) + 1e-9); yn = np.array([-yd[1], yd[0]])
            R = RENK[o["taraf"]] if o["taraf"] in (0, 1) else (0.80, 0.62, 0.20); a = gir * o.get("alfa", 0.82); sil = o.get("kopar")
            if sil: a *= 1 - 0.75 * yum((u - sil) / 0.12)
            pol = [*(q + nr * gn), q[-1] + yn * g * 2.3, son, q[-1] - yn * g * 2.3, *(q - nr * gn)[::-1]]; lift = s.m_px and (0.004 * uz[-1])
            pr = [s.iz(*p, kam, lift) for p in pol]
            if any(p is None for p in pr): continue
            for ofs, rr, aa in ((5, (0, 0, 0), 0.4 * a), (0, R, a)):
                cr.move_to(pr[0][0], pr[0][1] + ofs); [cr.line_to(p[0], p[1] + ofs) for p in pr[1:]]; cr.close_path(); cr.set_source_rgba(*rr, aa)
                cr.fill() if ofs else cr.fill_preserve()
            cr.set_source_rgba(1, 0.93, 0.78, 0.85 * a); cr.set_line_width(2.4); cr.set_line_join(1); cr.stroke()
        for z in s.S.get("seritler", []):                       # mesafe şeridi (iki nokta arası ölçü)
            f = yum((u - z["u"]) / 0.12); p, q = s.iz(*s.yer(z["a"]), kam), s.iz(*s.yer(z["b"]), kam)
            if f <= 0 or not p or not q: continue
            q2 = (p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f); cr.set_source_rgba(1, 0.86, 0.40, f); cr.set_line_width(5); cr.move_to(*p); cr.line_to(*q2); cr.stroke()
            for w in (p, q2): cr.move_to(w[0] - 26, w[1]); cr.line_to(w[0] + 26, w[1]); cr.stroke()
            metin(cr, z["ad"], (p[0] + q[0]) / 2 + 40, (p[1] + q[1]) / 2 + 14, 44, BASLIK_FONT, (1, 0.90, 0.60), f, kalin=True)
        kutu = []
        for e in s.S.get("etiketler", []):
            if "birlik" in e:
                b = s.S["birlikler"][e["birlik"]]; x, y = ara([[q[0], *s.yer(q[1:])] for q in b["yol"]], u); lf = b.get("boy", 24) * 1.6 / s.m_px
            else: (x, y), lf = s.yer(e["yer"]), 0
            p = s.iz(x, y, kam, lf); a = gir * yum((u - e.get("u", 0.03)) / 0.08)
            if "son" in e: a *= 1 - yum((u - e["son"]) / 0.08)
            if not p or a <= 0.01 or not (-60 < p[0] < W + 60 and 20 < p[1] < H - 20): continue
            R = RENK.get(e.get("taraf", -1)); by = e.get("punto", 32); cr.select_font_face(METIN_FONT, 0, 1); cr.set_font_size(by); gw = cr.text_extents(e["ad"]).x_advance
            if e.get("nokta"): cr.arc(*p, 7, 0, 7); cr.set_source_rgba(1, 0.95, 0.82, a); cr.fill_preserve(); cr.set_source_rgba(0.1, 0.06, 0.03, a); cr.set_line_width(2.5); cr.stroke()
            dy = e.get("dy", -74); bx = min(max(p[0] + e.get("dx", 0), gw / 2 + 40), W - gw / 2 - 40); yy = p[1] + dy
            if abs(dy) > 40: cr.set_source_rgba(*R, 0.95 * a); cr.set_line_width(2.5); cr.move_to(*p); cr.line_to(bx, yy + 12); cr.stroke()
            cr.set_source_rgba(0.05, 0.04, 0.03, 0.68 * a); cr.rectangle(bx - gw / 2 - 16, yy - by, gw + 32, by * 1.42); cr.fill()
            cr.set_source_rgba(*R, a); cr.rectangle(bx - gw / 2 - 16, yy + by * 0.42, gw + 32, 4); cr.fill(); metin(cr, e["ad"], bx, yy + 2, by, METIN_FONT, KREM, a, "orta", True)
        for i, k in enumerate(s.S.get("kartlar", [])):          # bilgi kartları (sayarak artan rakam)
            a = yum((u - k["u"]) / 0.08); n = len(s.S["kartlar"]); gw = 760; x = W / 2 + (i - (n - 1) / 2) * (gw + 60); y = 330 + 26 * (1 - a)
            if a <= 0: continue
            cr.rectangle(x - gw / 2, y, gw, 250); cr.set_source_rgba(0.05, 0.04, 0.03, 0.74 * a); cr.fill_preserve(); cr.set_source_rgba(*ALTIN, 0.9 * a); cr.set_line_width(2.5); cr.stroke()
            metin(cr, k["ust"], x, y + 58, 30, METIN_FONT, ALTIN, a, "orta", True, en_cok=gw - 60)
            v = k["sayi"] * yum((u - k["u"]) / 0.2); metin(cr, sayi_bicim(round(v / 500) * 500 if v < k["sayi"] else v) + k.get("ek", ""), x, y + 150, 84, BASLIK_FONT, KREM, a, "orta", True)
            metin(cr, k["alt"], x, y + 208, 28, METIN_FONT, KREM, 0.9 * a, "orta", en_cok=gw - 60)
        gr = cairo.LinearGradient(0, H - 210, 0, H); gr.add_color_stop_rgba(0, 0, 0, 0, 0); gr.add_color_stop_rgba(1, 0, 0, 0, 0.62 * gir); cr.set_source(gr); cr.rectangle(0, H - 210, W, 210); cr.fill()
        cr.set_source_rgba(*ALTIN, gir); cr.rectangle(90, H - 138, 5, 84); cr.fill()
        metin(cr, buyuk(s.S["baslik"]), 114, H - 100, 42, BASLIK_FONT, KREM, gir, kalin=True, aralik=2, en_cok=min(1300, W - 180)); metin(cr, s.S.get("alt", ""), 114, H - 60, 27, METIN_FONT, ALTIN, gir)
        for j, z in enumerate([] if W < H else ["Uydu: Sentinel-2 cloudless, EOX (Copernicus 2016), CC BY 4.0 · Yükseklik: SRTM / AWS", "Temsilî canlandırma · konumlar yaklaşık"]): metin(cr, z, W - 40, H - 26 - 20 * j, 15, METIN_FONT, KREM, gir * 0.6, "sag")

    def ciz(s, cikti, kareler=None):
        import cairo, cv2
        from bilgi_ekrani import yazitiplerini_kur
        yazitiplerini_kur(); n = max(2, int(round(s.sure * FPS))); us = kareler or [k / (n - 1) for k in range(n)]
        p = subprocess.Popen([s.exe, str(N), s.d + "/tex", s.d + "/hm", str(W), str(H), str(SS), s.d + "/sp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        ff = None if kareler else subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf", "noise=c0s=3:c0f=t+u,format=yuv420p", "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-r", str(FPS), cikti + ".tmp.mp4"], stdin=subprocess.PIPE)
        yy, xx = np.mgrid[0:H, 0:W]; vin = ((1 - 0.30 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) ** 1.5).clip(0.45, 1) * 255).astype(np.uint8); vin = cv2.merge([vin] * 3)
        r0 = s.S["kamera"]["uzak"]; r0 = max(r0) if isinstance(r0, list) else r0; haze = r0 * 1000 / s.m_px * float(s.S.get("pus", 5.0 if s.genis else 3.6))
        for u in us:
            if kareler and hasattr(s, "_zm"): del s._zm
            kam = s.kamera(u); fg = s.figur(u, kam); a = np.zeros(len(fg), np.dtype([("f", "<f4", 5), ("s", "<i4")]))
            if fg: a["f"] = [q[:5] for q in fg]; a["s"] = [q[5] for q in fg]
            p.stdin.write(np.array([*kam, s.F, haze, 0.0 if s.genis else 1.0, s.m_px / 9.0], "<f4").tobytes() + np.array([len(fg)], "<i4").tobytes() + a.tobytes()); p.stdin.flush()
            q = np.frombuffer(p.stdout.read(W * H * 3), np.uint8).reshape(H, W, 3); q = cv2.multiply(q, vin, scale=1 / 255)
            b = cv2.cvtColor(q, cv2.COLOR_RGB2BGRA); y = cairo.ImageSurface.create_for_data(memoryview(b), cairo.FORMAT_ARGB32, W, H); s.ustu(cairo.Context(y), u, kam); y.flush()
            if kareler: cv2.imwrite(f"{cikti}_{u:.2f}.jpg", b[..., :3], [1, 92])
            else: ff.stdin.write(b.tobytes())
        p.stdin.close(); p.wait()
        import shutil; shutil.rmtree(s.d, ignore_errors=True)
        if ff:
            ff.stdin.close()
            if ff.wait() == 0: os.replace(cikti + ".tmp.mp4", cikti)
            return ff.returncode == 0
        return True


if __name__ == "__main__":
    S = json.load(open(sys.argv[1]))[sys.argv[2]]; k = [float(x) for x in sys.argv[6].split(",")] if "--kare" in sys.argv else None
    ok = Sahne(S, float(sys.argv[4])).ciz(sys.argv[3], k); print("ORDU_TAMAM" if ok else "ORDU_HATA", flush=True); sys.exit(0 if ok else 1)
