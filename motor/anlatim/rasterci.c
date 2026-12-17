/* Faz-152: CPU üçgen rasterleyici — derinlik tamponu + perspektif-doğru öznitelik (gölge haritası koordinatı).
 * Python (ctypes) çağırır; GPU yok. Derleme: gcc -O3 -march=native -ffast-math -shared -fPIC
 *
 * tri:   n × 9 float  (sx0, sy0, z0, sx1, sy1, z1, sx2, sy2, z2)   ekran px + kamera derinliği (z > 0)
 * renk:  n × 3 float  (r, g, b) 0..1   (yüz başına, ışık hesaplanmış)
 * isik:  n × 9 float  (lx, ly, lz) × 3 köşe — ışık uzayı koordinatları (gölge haritası pikseli + derinlik) ya da NULL
 * zbuf:  w×h float (giriş: zemin derinliği / sonsuz) ; cbuf: w×h×3 float ; golge_harita: gw×gh float (ışık derinliği)
 * mod 0: renk geçişi (zbuf+cbuf yazılır, gölge testi yapılır); mod 1: yalnız derinlik (gölge haritası üretimi)
 */
#include <math.h>
#include <stddef.h>

static inline float minf(float a, float b) { return a < b ? a : b; }
static inline float maxf(float a, float b) { return a > b ? a : b; }

void rasterle(const float *tri, const float *renk, const float *isik, int n, int w, int h,
              float *zbuf, float *cbuf, const float *gharita, int gw, int gh, float bias, float golge_koyu, int mod)
{
    for (int t = 0; t < n; t++) {
        const float *p = tri + t * 9;
        float x0 = p[0], y0 = p[1], z0 = p[2], x1 = p[3], y1 = p[4], z1 = p[5], x2 = p[6], y2 = p[7], z2 = p[8];
        if (z0 <= 0.01f || z1 <= 0.01f || z2 <= 0.01f) continue;
        float alan = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0);
        if (fabsf(alan) < 1e-6f) continue;
        int minx = (int)maxf(0.f, floorf(minf(x0, minf(x1, x2))));
        int maxx = (int)minf((float)(w - 1), ceilf(maxf(x0, maxf(x1, x2))));
        int miny = (int)maxf(0.f, floorf(minf(y0, minf(y1, y2))));
        int maxy = (int)minf((float)(h - 1), ceilf(maxf(y0, maxf(y1, y2))));
        if (minx > maxx || miny > maxy) continue;
        float iz0 = 1.f / z0, iz1 = 1.f / z1, iz2 = 1.f / z2;
        const float *L = isik ? isik + t * 9 : NULL;
        float r = 0, g = 0, b = 0;
        if (mod == 0) { r = renk[t * 3]; g = renk[t * 3 + 1]; b = renk[t * 3 + 2]; }
        float inv = 1.f / alan;
        for (int y = miny; y <= maxy; y++) {
            float py = y + 0.5f;
            for (int x = minx; x <= maxx; x++) {
                float px = x + 0.5f;
                float w0 = ((x1 - px) * (y2 - py) - (x2 - px) * (y1 - py)) * inv;
                float w1 = ((x2 - px) * (y0 - py) - (x0 - px) * (y2 - py)) * inv;
                float w2 = 1.f - w0 - w1;
                if (w0 < 0 || w1 < 0 || w2 < 0) continue;
                float iz = w0 * iz0 + w1 * iz1 + w2 * iz2;
                float z = 1.f / iz;
                size_t k = (size_t)y * w + x;
                if (z >= zbuf[k]) continue;
                zbuf[k] = z;
                if (mod == 1) continue;
                float f = 1.f;
                if (L && gharita) {   /* perspektif-doğru ışık uzayı koordinatı */
                    float a0 = w0 * iz0 * z, a1 = w1 * iz1 * z, a2 = w2 * iz2 * z;
                    float lx = a0 * L[0] + a1 * L[3] + a2 * L[6];
                    float ly = a0 * L[1] + a1 * L[4] + a2 * L[7];
                    float lz = a0 * L[2] + a1 * L[5] + a2 * L[8];
                    int gx = (int)lx, gy = (int)ly;
                    if (gx >= 0 && gy >= 0 && gx < gw && gy < gh && lz - bias > gharita[(size_t)gy * gw + gx]) f = golge_koyu;
                }
                cbuf[k * 3] = r * f; cbuf[k * 3 + 1] = g * f; cbuf[k * 3 + 2] = b * f;
            }
        }
    }
}
