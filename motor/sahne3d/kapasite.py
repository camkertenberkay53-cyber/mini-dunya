"""Faz-77 — üretim kapasitesi: 45 sn Shorts / 15 dk belgesel için 3D render süresi tahmini (kontrolsüz uzun render
başlatmadan önce). Tahmin yalnız ÖLÇÜLEN kare süresinden yapılır; ölçüm yoksa açıkça 'varsayım' yazılır.

    python3 -m motor.sahne3d.kapasite --bicim shorts --olc            # GPU'da 2 karelik final sondası + tahmin
    python3 -m motor.sahne3d.kapasite --bicim uzun --plan <iş>/cekim_plani.json --kare-sn 4.2

3D payı: plan varsa sahne3d yönlendirme tablosundaki çekim süreleri; yoksa biçimin kuralı
(Shorts: varsayılan 3D hedefi %35 → ≈16 sn; uzun belgesel: dinamik hedef %40 → ≈360 sn / 15 dk).
Bu oranlar kapasite tahmini içindir, süre kotası değildir. Üretimde gerçek 3D süresi çekim planından okunur.
Harita / 2.5D / TTS / kurgu süresi 3D'den ayrı, kaba bir pay olarak eklenir (ölçülmediği açıkça yazılır)."""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

BICIM = {   # hedef süre (sn), çözünürlük, yalnız plan yokken kullanılan 3D hedef payı, 3D dışı iş payı (dk, varsayım)
    "shorts": {"sure_sn": 45, "cozunurluk": [1080, 1920], "pay_3d": 0.35, "diger_dk": 6},
    "uzun": {"sure_sn": 900, "cozunurluk": [1920, 1080], "pay_3d": 0.40, "diger_dk": 45},
}
FPS = 24
COLAB_OTURUM_DK = 180   # ücretsiz Colab GPU: pratikte tek oturumda güvenle ~3 saat (kota değişken)


def plan_3d(plan_yolu: Path) -> dict:
    """Plan + yönlendirme tablosundan 3D çekim sayısı ve toplam süresi (sn)."""
    from motor.sahne3d import yonlendirme
    plan = json.loads(Path(plan_yolu).read_text())
    y = yonlendirme._tablo(str(plan_yolu), plan)
    c = list((y.get("cekimler") or {}).values())
    return {"cekim": len(c), "sure_sn": round(sum(float(x["sure_sn"]) for x in c), 2),
            "toplam_sn": round(sum(float(x.get("sure_sn", 0)) for x in plan.get("cekimler", [])), 2),
            "tekrar": y.get("tekrar") or yonlendirme.tekrar_raporu(y.get("cekimler") or {})}


def sonda(set_adi: str, cozunurluk: list, kok: Path, motor: str = "CYCLES", zaman_asimi: int = 900) -> dict:
    """Final profilde 2 anahtar kare: kurulum (sahne + simülasyon) ve kare başına render süresi ÖLÇÜLÜR."""
    from motor.sahne3d import render_blender
    r = render_blender.calistir(set_adi, "final", kare=2, cikti=Path(kok) / f"{set_adi}_sonda", sure_sn=6.0,
                                cozunurluk=cozunurluk, motor_zorla=motor, zaman_asimi=zaman_asimi)
    if r.get("durum") not in ("TAMAM", "QA_RED"):
        return {"gecti": False, "durum": r.get("durum"), "asama": r.get("asama"),
                "son_satirlar": (r.get("son_satirlar") or r.get("hatalar") or [])[-6:]}
    ks = r["sure"]["kare_render_sn"]
    return {"gecti": True, "motor": motor, "kare_sn": round(max(ks), 2),
            "kurulum_sn": round(float(r["sure"]["blender_sn"]) - sum(ks), 1), "cozunurluk": cozunurluk}


def tahmin(bicim: str, kare_sn: float | None, kurulum_sn: float = 60.0, sure_3d_sn: float | None = None,
           cekim_3d: int | None = None, oturum_dk: float = COLAB_OTURUM_DK) -> dict:
    b = BICIM[bicim]
    s3 = float(sure_3d_sn if sure_3d_sn is not None else b["sure_sn"] * b["pay_3d"])
    n = int(cekim_3d if cekim_3d is not None else max(1, math.ceil(s3 / (5.0 if bicim == "shorts" else 7.0))))
    kare = int(round(s3 * FPS))
    out = {"bicim": bicim, "hedef_sure_sn": b["sure_sn"], "cozunurluk": b["cozunurluk"], "fps": FPS,
           "sure_3d_sn": round(s3, 1), "cekim_3d": n, "kare_3d": kare,
           "kaynak_3d": "plan" if sure_3d_sn is not None else "kural payı (plan yok)"}
    if not kare_sn:
        out.update(karar="OLCUM_GEREKLI", aciklama="kare süresi ölçülmedi — GPU'da --olc ile 2 karelik sonda gerekli; "
                   "ölçümsüz süre tahmini verilmez")
        return out
    render_dk = (n * kurulum_sn + kare * kare_sn) / 60
    toplam_dk = render_dk + b["diger_dk"]
    out.update(kare_sn=kare_sn, kurulum_sn=kurulum_sn, render_3d_dk=round(render_dk, 1),
               diger_dk_varsayim=b["diger_dk"], toplam_dk=round(toplam_dk, 1), oturum_dk=oturum_dk,
               oturum_sayisi=max(1, math.ceil(toplam_dk / oturum_dk)))
    if toplam_dk <= oturum_dk:
        out.update(karar="TEK_OTURUM", aciklama=f"≈{toplam_dk:.0f} dk — tek Colab oturumunda üretilebilir")
    elif toplam_dk <= oturum_dk * 4:
        out.update(karar="COK_OTURUM", aciklama=f"≈{toplam_dk:.0f} dk — {out['oturum_sayisi']} oturuma bölünmeli: "
                   "çekim önbelleği Drive'da (MOTOR_ONBELLEK) tutulursa her oturum kaldığı yerden devam eder")
    else:
        out.update(karar="GERCEKCI_DEGIL", aciklama=f"≈{toplam_dk / 60:.1f} saat — bu ayarlarla Colab'da gerçekçi değil "
                   "(3D payı/çözünürlük/örnek düşürülmeli ya da daha güçlü GPU)")
    return out


def main(argv=None) -> int:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--bicim", choices=list(BICIM), required=True)
    a.add_argument("--plan", default=None, help="cekim_plani.json (3D çekim süreleri plandan)")
    a.add_argument("--kare-sn", type=float, default=None, help="ölçülmüş final kare süresi (sn)")
    a.add_argument("--kurulum-sn", type=float, default=60.0)
    a.add_argument("--olc", action="store_true", help="GPU'da 2 karelik final sondasıyla kare süresini ölç")
    a.add_argument("--set", default="acik_arazi")
    a.add_argument("--oturum-dk", type=float, default=COLAB_OTURUM_DK)
    a.add_argument("--cikti", default="/tmp/motor_onbellek/sahne3d_kapasite")
    a.add_argument("--json", default=None, help="sonucu bu dosyaya da yaz")
    x = a.parse_args(argv)
    p = plan_3d(Path(x.plan)) if x.plan else None
    s = None
    if x.olc:
        s = sonda(x.set, BICIM[x.bicim]["cozunurluk"], Path(x.cikti))
        print(json.dumps({"sonda": s}, ensure_ascii=False), flush=True)
    kare_sn = (s or {}).get("kare_sn") or x.kare_sn
    kur = (s or {}).get("kurulum_sn") or x.kurulum_sn
    t = tahmin(x.bicim, kare_sn, kur, p["sure_sn"] if p else None, p["cekim"] if p else None, x.oturum_dk)
    if p:
        t["tekrar"] = p["tekrar"]
    if s:
        t["sonda"] = s
    print(json.dumps(t, ensure_ascii=False, indent=1))
    if x.json:
        Path(x.json).write_text(json.dumps(t, ensure_ascii=False, indent=1))
    return 0 if t["karar"] in ("TEK_OTURUM", "COK_OTURUM") else 1


if __name__ == "__main__":
    sys.exit(main())
