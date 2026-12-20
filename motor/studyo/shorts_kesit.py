"""Faz-68 — uzun belgeselden otomatik 2–3 viral Shorts kesiti (sıfır ek görsel maliyeti).

Seçim: bölümler gerilim puanına göre sıralanır (rol: savas > sonuc > savas_oncesi > diğer; anahtar kelimeli SFX
türü ve soru/ünlem işareti ek puan). Her bölümde cümle sınırlarına oturan, 35–55 sn'lik pencere aranır; pencereler
çakışmaz. Biçim: 16:9 görüntü 9:16 tuvalin ortasına (bulanık, koyulaştırılmış arka plan dolgusu), çeviri değil özgün
ses; başta kanca başlığı (pencerenin ilk cümlesinden, en çok 6 kelime), alt bantta cümle altyazısı, sonda 2.5 sn
"Tam belgesel kanalda" kapanış kartı. Toplam süre her zaman ≤ 60 sn (Shorts sınırı).

python3 -m motor.studyo.shorts_kesit <iş klasörü> <uzun mp4> <çıktı klasörü>
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from motor.studyo import sfx

ROL_PUANI = {"savas": 3.0, "sonuc": 2.0, "savas_oncesi": 1.5, "etkiler": 1.0, "kanca": 1.0}
KAPANIS = "Tam belgesel kanalda"
KAPANIS_SN = 2.5
EN_AZ, EN_COK = 35.0, 55.0


def _bolumler(plan: dict, sen: dict) -> list[dict]:
    from motor.uretim.uzun_kurgu import bolum_sinirlari
    return bolum_sinirlari(plan, sen)


def pencereler(plan: dict, sen: dict, adet: int = 3, en_az: float = EN_AZ, en_cok: float = EN_COK) -> list[dict]:
    """[{bolum, bas, son, cumleler, puan}] — cümle sınırlarına oturan, çakışmayan, en yüksek puanlı pencereler."""
    cz = plan["ses"]["cizelge"]
    metin = {c["id"]: c["metin"] for c in sen["cumleler"]}
    bolum = {c["id"]: c.get("bolum") for c in sen["cumleler"]}
    roller = {b["id"]: b["roller"] for b in _bolumler(plan, sen)}

    def puan(cid):
        m = metin.get(cid, "")
        return len(sfx.turler(m)) * 0.6 + (0.4 if re.search(r"[?!]", m) else 0)

    adaylar = []
    for i in range(len(cz)):
        if i and bolum.get(cz[i - 1]["cumle"]) == bolum.get(cz[i]["cumle"]) and i % 2:
            continue   # bölüm içinde her cümleden değil, çift adımlarla aday (hız)
        bas = float(cz[i]["goruntu_bas_sn"])
        for j in range(i, len(cz)):
            son = float(cz[j]["goruntu_son_sn"])
            if son - bas > en_cok:
                break
            if son - bas >= en_az:
                b = bolum.get(cz[i]["cumle"])
                rp = max([ROL_PUANI.get(r, 0.5) for r in roller.get(b, [])] or [0.5])
                ids = [z["cumle"] for z in cz[i:j + 1]]
                adaylar.append({"bolum": b, "bas": round(bas, 2), "son": round(son, 2), "cumleler": ids,
                                "puan": round(rp + sum(puan(x) for x in ids) / len(ids), 3)})
                break
    adaylar.sort(key=lambda p: (-p["puan"], p["bas"]))
    secilen = []
    for p in adaylar:
        if all(p["son"] <= q["bas"] or p["bas"] >= q["son"] for q in secilen):
            secilen.append(p)
        if len(secilen) == adet:
            break
    return sorted(secilen, key=lambda p: p["bas"])


def kanca_metni(cumle: str, en_cok: int = 6) -> str:
    k = cumle.split()
    return " ".join(k[:en_cok]) + ("…" if len(k) > en_cok else "")


def _ass(pencere: dict, plan: dict, sen: dict, yol: Path, W: int, H: int) -> Path:
    from kaos.sinema import motor as sinema
    from motor.uretim.kurgu import ALTYAZI_DIKEY_ALT_PAY, ALTYAZI_KUTU_OPAKLIK, _alt_banda_tasi
    metin = {c["id"]: c["metin"] for c in sen["cumleler"]}
    cz = {z["cumle"]: z for z in plan["ses"]["cizelge"]}
    t0 = pencere["bas"]
    satir = []
    for cid in pencere["cumleler"]:
        z = cz[cid]
        satir += [(a - t0, b - t0, m) for a, b, m in sinema.altyazi_parcala(metin[cid], z["ses_bas_sn"], z["ses_sure_sn"])]
    sure = pencere["son"] - t0
    sinema.ass_yaz(satir, str(yol), W, H, kanca=kanca_metni(metin[pencere["cumleler"][0]]).upper(), kanca_sure=2.6,
                   son_yazi=KAPANIS, toplam=sure + KAPANIS_SN)
    _alt_banda_tasi(yol, H, ALTYAZI_DIKEY_ALT_PAY, ALTYAZI_KUTU_OPAKLIK, 1)
    return yol


def kes(video: Path, pencere: dict, plan: dict, sen: dict, hedef: Path, W: int = 1080, H: int = 1920) -> dict:
    from kaos import paths
    sure = pencere["son"] - pencere["bas"]
    if sure + KAPANIS_SN > 60.0:
        raise ValueError(f"kesit {sure + KAPANIS_SN:.1f} sn > 60 sn")
    ass = _ass(pencere, plan, sen, hedef.with_suffix(".ass"), W, H)
    fh = int(W * 9 / 16) // 2 * 2
    vf = (f"[0:v]split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=20:2,"
          f"eq=brightness=-0.18[bg];[b]scale={W}:{fh}[fg];[bg][fg]overlay=0:(H-h)/2*0.78,"
          f"tpad=stop_mode=clone:stop_duration={KAPANIS_SN},ass={ass}:fontsdir={os.path.dirname(paths.FONT)}[v]")
    gecici = hedef.with_suffix(".yapim.mp4")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{pencere['bas']:.3f}", "-t", f"{sure:.3f}", "-i", str(video),
                    "-filter_complex", vf, "-map", "[v]", "-map", "0:a:0?",
                    "-af", f"afade=t=in:d=0.3,afade=t=out:st={max(0, sure - 0.6):.3f}:d=0.6,apad=pad_dur={KAPANIS_SN}",
                    "-t", f"{sure + KAPANIS_SN:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(gecici)], check=True)
    gecici.replace(hedef)
    ass.unlink(missing_ok=True)
    return {"dosya": str(hedef), "bas": pencere["bas"], "son": pencere["son"], "sure_sn": round(sure + KAPANIS_SN, 2),
            "bolum": pencere["bolum"], "puan": pencere["puan"], "kanca": kanca_metni(sen["cumleler"][0]["metin"])}


def uret(is_: Path, video: Path, cikti: Path, adet: int = 3, W: int = 1080, H: int = 1920,
         en_az: float = EN_AZ, en_cok: float = EN_COK) -> dict:
    is_, cikti = Path(is_), Path(cikti)
    plan = json.loads((is_ / "cekim_plani.json").read_text())
    sen = json.loads((is_ / "senaryo.json").read_text())
    if plan.get("format") != "uzun":
        return {"durum": "atlandi", "neden": "yalnız uzun belgeselden kesit çıkarılır", "kesitler": []}
    ps = pencereler(plan, sen, adet, en_az, en_cok)
    cikti.mkdir(parents=True, exist_ok=True)
    kesitler, hatalar = [], []
    metin = {c["id"]: c["metin"] for c in sen["cumleler"]}
    for i, p in enumerate(ps, 1):
        try:
            r = kes(Path(video), p, plan, sen, cikti / f"{plan['konu']}_kesit{i}.mp4", W, H)
            r["kanca"] = kanca_metni(metin[p["cumleler"][0]])
            kesitler.append(r)
        except (subprocess.CalledProcessError, ValueError, OSError) as e:
            hatalar.append({"pencere": p, "neden": f"{type(e).__name__}: {str(e)[:200]}"})
    rapor = {"durum": "tamam" if len(kesitler) >= min(2, len(ps)) and kesitler else "hata",
             "kesitler": kesitler, "hatalar": hatalar,
             **({} if ps else {"neden": f"{en_az:.0f}–{en_cok:.0f} sn'lik uygun pencere bulunamadı"})}
    (cikti / f"{plan['konu']}_kesitler.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1))
    return rapor


if __name__ == "__main__":
    r = uret(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
    print(json.dumps(r, ensure_ascii=False, indent=1))
    sys.exit(0 if r["durum"] in ("tamam", "atlandi") else 1)
