"""Faz-72 örnek test render — TAMAMEN OFFLINE (ücretli/ağ çağrısı yok).

Gerçek `motor.uretim.kurgu.uret` (Shorts) yolu çalışır: Voice Director, ses karışımı (Cinematic Audio Director),
Mini Dünya renk profili + overlay, altyazı, FFmpeg kodlama, kalite kontrol ve yerel Whisper dinleme. Yalnız iki adım
taklit edilir: çekim render'ı (Godot/2.5D derinlik modeli yerine sentetik dönem resimlerinden FFmpeg Ken Burns) ve
3D plan denetimi (3D çekim yok). Ses: yerel Piper. SFX/overlay: sentetik (numpy/FFmpeg). LUT: depodaki Mini Dünya LUT'ları.

    python3 deneyler/faz72/ornek_render.py /tmp/f72_ornek
Çıktı: <dizin>/sonuc.json + video. Ölçümler: ses senkronu (break_hit çapraz korelasyon), kırılma ducking'i, clipping,
çekim başı görüntü farkı/ayrıntı oranı, overlay/LUT kullanımı, harita çekiminin korunması, süre maliyeti.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]
CALISMA = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/f72_ornek")
shutil.rmtree(CALISMA, ignore_errors=True)
CALISMA.mkdir(parents=True)
os.environ["MOTOR_ONBELLEK"] = str(CALISMA / "onbellek")
os.environ["VARLIK_KUTUPHANESI"] = str(CALISMA / "kutuphane")
os.environ["VARLIK_INDEKSI"] = str(CALISMA / "kutuphane" / "varlik_indeksi.json")
os.environ["VARLIK_KULLANIMI"] = str(CALISMA / "kullanim.json")
os.environ["BUTCE_DEFTERI"] = str(CALISMA / "butce.json")
os.environ.pop("DILLER", None)
sys.path.insert(0, str(KOK))

import urllib.request  # noqa: E402


def _ag_yok(*a, **k):
    raise RuntimeError("örnek render ağ çağrısı yapamaz (offline)")


urllib.request.urlopen = _ag_yok   # ücretli/ağ çağrısı kesin olarak engelli

import cv2  # noqa: E402
import numpy as np  # noqa: E402
import soundfile as sf  # noqa: E402

W, H, FPS, SR = 1080, 1920, 30, 48000
rng = np.random.default_rng(1473)


# ------------------------------------------------------------------ sentetik varlıklar (numpy + FFmpeg)

def sentetik_sfx(d: Path) -> None:
    d.mkdir(parents=True, exist_ok=True)
    sr = 48000

    def yaz(ad, y):
        sf.write(d / ad, (y / np.abs(y).max() * 0.9).astype(np.float32), sr)

    def t(s):
        return np.arange(int(s * sr)) / sr
    x = t(1.4)
    yaz("cinematic_boom_hook_impact.wav", np.sin(2 * np.pi * 48 * x) * np.exp(-x / 0.35) + 0.3 * rng.standard_normal(len(x)) * np.exp(-x / 0.05))
    x = t(2.2)
    yaz("riser_short_build.wav", np.sin(2 * np.pi * (200 + 400 * x / 2.2) * x) * (x / 2.2) ** 2)
    x = t(9.0)
    yaz("low_drone_heartbeat.wav", 0.6 * np.sin(2 * np.pi * 55 * x) + 0.4 * np.sin(2 * np.pi * 1.2 * x) ** 8 * np.sin(2 * np.pi * 60 * x))
    x = t(3.0)
    s = np.zeros(len(x))
    for k in np.arange(0.1, 2.8, 0.35):
        b = int(k * sr)
        m = min(len(s) - b, int(0.25 * sr))
        tt = np.arange(m) / sr
        s[b:b + m] += np.sin(2 * np.pi * rng.uniform(2200, 3800) * tt) * np.exp(-tt / 0.06)
    yaz("sword_metal_clash.wav", s)
    x = t(9.0)
    yaz("horse_army_march.ogg", rng.standard_normal(len(x)) * (0.5 + 0.5 * np.sin(2 * np.pi * 2.4 * x) ** 2) * 0.3)
    x = t(1.6)
    yaz("braam_break_hit.wav", (np.sin(2 * np.pi * 41 * x) + 0.5 * np.sin(2 * np.pi * 82 * x)) * np.exp(-x / 0.45) * np.minimum(x / 0.004, 1))
    x = t(10.0)
    yaz("calm_outro_ambience.wav", np.convolve(rng.standard_normal(len(x)), np.ones(400) / 400, "same") * 3)
    x = t(0.7)
    yaz("whoosh_transition.wav", rng.standard_normal(len(x)) * np.sin(np.pi * x / 0.7) ** 2)
    (d / "bozuk_impact.wav").write_bytes(b"RIFF0000WAVEbozuk")      # bozuk dosya: seçilmemeli


def sentetik_overlay(d: Path) -> None:
    d.mkdir(parents=True, exist_ok=True)
    img = np.zeros((H, W, 4), np.uint8)                              # toz: alfalı PNG
    for _ in range(2500):
        x, y = int(rng.uniform(0, W)), int(rng.uniform(0, H))
        cv2.circle(img, (x, y), int(rng.uniform(1, 4)), (200, 220, 235, int(rng.uniform(80, 255))), -1)
    img[..., 3] = cv2.GaussianBlur(img[..., 3], (5, 5), 0)
    cv2.imwrite(str(d / "dust_particles_alpha.png"), img)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",   # sis: alfasız video (screen)
                    f"color=c=black:s={W // 4}x{H // 4}:d=3,geq=lum='90*(0.5+0.5*sin(X/37+T*0.7)*cos(Y/53-T*0.4))':cb=128:cr=132",
                    "-vf", f"gblur=sigma=12,scale={W}:{H}", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                    str(d / "fog_mist_loop.mp4")], check=True)


def resim(ad: str, palet: tuple, figur: int) -> Path:
    """Sentetik 'dönem resmi': gökyüzü gradyanı, arazi, siluetler, tuval dokusu."""
    y = np.linspace(0, 1, H)[:, None, None]
    ust, alt_ = np.array(palet[0], float), np.array(palet[1], float)
    img = (ust * (1 - y) + alt_ * y).repeat(W, 1)
    ufuk = int(H * 0.55)
    img[ufuk:] = img[ufuk:] * 0.6 + np.array(palet[2], float) * 0.4
    for _ in range(figur):
        cx, cy = int(rng.uniform(80, W - 80)), int(rng.uniform(ufuk - 60, H - 300))
        s = rng.uniform(0.6, 1.6)
        cv2.ellipse(img, (cx, cy), (int(22 * s), int(70 * s)), 0, 0, 360, (40, 35, 30), -1)
        cv2.circle(img, (cx, cy - int(85 * s)), int(18 * s), (60, 50, 45), -1)
        cv2.line(img, (cx + int(20 * s), cy - int(40 * s)), (cx + int(70 * s), cy - int(150 * s)), (90, 90, 95), max(2, int(4 * s)))
    img += rng.normal(0, 6, img.shape)
    img = cv2.GaussianBlur(np.clip(img, 0, 255).astype(np.uint8), (3, 3), 0)
    p = CALISMA / "resim" / f"{ad}.png"
    p.parent.mkdir(exist_ok=True)
    cv2.imwrite(str(p), img)
    return p


def harita_resmi() -> Path:
    img = np.full((H, W, 3), (196, 222, 238), np.uint8)
    cv2.polylines(img, [np.array([[90, 300], [980, 420], [900, 1500], [140, 1400]])], True, (60, 80, 120), 6)
    cv2.line(img, (200, 900), (850, 950), (40, 40, 200), 8)
    for (x, y), ad in (((300, 880), "OTLUKBELI"), ((700, 1100), "TERCAN"), ((260, 1250), "ERZINCAN")):
        cv2.circle(img, (x, y), 14, (30, 30, 30), -1)
        cv2.putText(img, ad, (x + 24, y + 12), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (20, 20, 20), 4, cv2.LINE_AA)
    cv2.putText(img, "1473", (420, 220), cv2.FONT_HERSHEY_SIMPLEX, 3.0, (20, 20, 20), 6, cv2.LINE_AA)
    p = CALISMA / "resim" / "harita.png"
    p.parent.mkdir(exist_ok=True)
    cv2.imwrite(str(p), img)
    return p


def klip(resim_: Path, sure: float, hedef: Path, sabit: bool = False) -> Path:
    n = int(round(sure * FPS))
    vf = (f"scale={W}:{H},format=yuv420p" if sabit else
          f"scale={int(W * 1.1)}:{int(H * 1.1)},zoompan=z='1+0.06*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
          f"d={n}:s={W}x{H}:fps={FPS},format=yuv420p")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-loop", "1", "-i", str(resim_), "-vf", vf, "-frames:v", str(n),
                    "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                    str(hedef)], check=True)
    return hedef


# ------------------------------------------------------------------ senaryo + plan

def main() -> dict:
    t_bas = time.time()
    sentetik_sfx(CALISMA / "kutuphane" / "sfx_kutuphanesi")
    sentetik_overlay(CALISMA / "kutuphane" / "overlays")
    shutil.copytree(KOK / "motor/studyo/luts", CALISMA / "kutuphane" / "luts")
    from motor.uretim import kurgu, plan_denetim, render, sahne_bolucu, ses_yonetmeni, seslendirme
    m = ["Neden bir sultan tek günde her şeyini kaybetti?",
         "Bin dört yüz yetmiş üçte iki ordu Otlukbeli ovasında karşılaştı.",
         "Uzun Hasan'ın ordusu sessizce bekledi, gerilim tırmandı.",
         "Osmanlı topları ateş açtı, süvariler birden hücum etti.",
         "Akkoyunlu ordusu dağıldı, binlerce asker öldü.",
         "O gün Anadolu'nun kaderi yeniden yazıldı."]
    amac = ["kanca", "baglam", "gerilim", "olay", "donum", "final"]
    tur = ["gorsel25d", "harita", "gorsel25d", "gorsel25d", "gorsel25d", "gorsel25d"]
    sen = ses_yonetmeni.yonet({"format": "shorts", "kanca": "S1", "final": "S6", "konu": "otlukbeli-f72-ornek",
                               "cumleler": [{"id": f"S{i + 1}", "metin": x, "amac": a, "niyet": {"tur": t}}
                                            for i, (x, a, t) in enumerate(zip(m, amac, tur))]})
    sureler = seslendirme.olc(sen["cumleler"], motor="piper", yedek=False)
    cz = sahne_bolucu.zaman_cizelgesi(sen, sureler)
    toplam = round(sahne_bolucu.toplam_sure(cz) + 0.6, 3)
    paletler = [((70, 90, 150), (40, 110, 200), (40, 80, 120)), None, ((110, 80, 60), (70, 60, 50), (40, 50, 60)),
                ((60, 110, 190), (40, 90, 170), (30, 70, 120)), ((50, 70, 120), (40, 60, 110), (30, 40, 70)),
                ((140, 150, 170), (120, 140, 170), (70, 90, 110))]
    klasor = CALISMA / "is" / "otlukbeli-f72-ornek"
    klasor.mkdir(parents=True)
    cekimler, klip_yolu = [], {}
    for i, z in enumerate(cz):
        sure = round((cz[i + 1]["goruntu_bas_sn"] if i + 1 < len(cz) else toplam) - z["goruntu_bas_sn"], 3)
        cid = z["cumle"]
        cekimler.append({"id": cid, "cumle": cid, "cumleler": [cid], "tur": tur[i], "sure_sn": sure, "animasyonlar": []})
        r = harita_resmi() if tur[i] == "harita" else resim(cid, paletler[i], 6 if i in (3, 4) else 3)
        klip_yolu[cid] = str(klip(r, sure, CALISMA / f"cekim_{cid}.mp4", sabit=tur[i] == "harita"))
    plan = {"konu": "otlukbeli-f72-ornek", "format": "shorts", "cozunurluk": [W, H], "fps": FPS, "tohum": 1473,
            "cekimler": cekimler, "ses": {"motor": "piper", "cizelge": cz, "toplam_sn": toplam}}
    (klasor / "cekim_plani.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1))
    (klasor / "senaryo.json").write_text(json.dumps(sen, ensure_ascii=False, indent=1))
    (klasor / "uretim_ayari.json").write_text(json.dumps({"gorsel_motoru": "sinematik"}))
    (klasor / "gorsel_raporu.json").write_text(json.dumps({"sahne_plani": [{"gorsel_id": "S1", "olcek": "yakin"}]}))
    plan_denetim.denetle = lambda p: {"gecti": True, "hatalar": []}
    render.render = lambda py, cid: {"durum": "TAMAM", "video": klip_yolu[cid], "olculen": {
        "kare": int(round(next(c["sure_sn"] for c in cekimler if c["id"] == cid) * FPS)), "uretilen_kare": 0,
        "render_sn": 0.0, "kare_basina_sn_acilis_dahil": 0.0, "render_tepe_bellek_gb": 0.0, "karakter": 0,
        "cevre_varligi": 0}}
    t0 = time.time()
    sonuc = kurgu.uret(klasor)
    t_kurgu = time.time() - t0
    efektli = CALISMA / "otlukbeli_f72_ornek.mp4"
    shutil.copy2(sonuc["video"], efektli)
    sonuc["video"] = str(efektli)
    os.environ["VARLIK_MOTORU"] = "0"                                 # karşılaştırma: Faz-71 davranışı
    t1 = time.time()
    taban = kurgu.uret(klasor)
    t_taban = time.time() - t1
    os.environ.pop("VARLIK_MOTORU")
    video = Path(sonuc["video"])
    taban_kopya = CALISMA / "taban_faz71.mp4"
    shutil.copy2(taban["video"], taban_kopya)
    sonuc2 = kurgu.uret(klasor)                                       # yeniden çalıştırma: aynı seçimler + önbellek
    return olc(sonuc, sonuc2, taban, video, taban_kopya, klip_yolu, plan, sen, t_kurgu, t_taban, time.time() - t_bas)


def _kare(v, t):
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", str(v), "-frames:v", "1", "-f", "rawvideo",
                        "-pix_fmt", "rgb24", "-"], capture_output=True)
    return np.frombuffer(p.stdout[: W * H * 3], np.uint8).reshape(H, W, 3).astype(np.int16)


def _ses(v):
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(v), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True)
    return np.frombuffer(p.stdout, np.float32)


def olc(sonuc, sonuc2, taban, video, taban_v, klip_yolu, plan, sen, t_kurgu, t_taban, t_toplam) -> dict:
    v = sonuc["ses"]["varlik_sesleri"]
    kir = v["kirilma"]
    # 1) ses senkronu: final videodaki break_hit tepe zamanı (çapraz korelasyon, efektli − efektsiz fark sinyalinde)
    a, b = _ses(video), _ses(taban_v)
    n = min(len(a), len(b))
    fark = a[:n] - b[:n]
    t0 = kir["olay_sn"]
    w0, w1 = int((t0 - 0.3) * SR), int((t0 + 0.3) * SR)
    from motor.studyo import sinematik_ses, varlik_katalogu as vk
    hit = sinematik_ses.yukle(vk.tam_yol(next(x for x in vk.oku()["sesler"] if x["ad"] == kir["dosya"])), SR)
    hit_tepe = int(np.argmax(np.abs(hit[: SR // 2])))
    kor = np.correlate(fark[w0:w1], hit[: int(0.3 * SR)], "valid")
    bulunan = (w0 + int(np.argmax(np.abs(kor))) + hit_tepe) / SR
    # 2) ducking: alt katmanın kırılma penceresindeki düşüşü (efektsiz videoya göre, anlatım ortak)
    duck = kir["duck"]
    # 3) görüntü: çekim ortası kareler (altyazı bandı hariç üst %70)
    ust = slice(0, int(H * 0.7))
    cekim_olcum = []
    t = 0.0
    for c in plan["cekimler"]:
        orta = t + c["sure_sn"] / 2
        fa = _kare(video, orta)[ust]
        fb = _kare(taban_v, orta)[ust]
        oz = _kare(Path(klip_yolu[c["id"]]), c["sure_sn"] / 2)[ust]
        cekim_olcum.append({"cekim": c["id"], "tur": c["tur"],
                            "efektli_ozgun_ortalama_fark": round(float(np.abs(fa - oz).mean()), 2),
                            "efektsiz_ozgun_ortalama_fark": round(float(np.abs(fb - oz).mean()), 2)})
        t += c["sure_sn"]
    harita = next(x for x in cekim_olcum if x["tur"] == "harita")
    ge_r = sonuc["gorsel_efekt"]
    pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration,width,height",
                                    "-of", "json", str(video)], capture_output=True, text=True).stdout)
    sureler = {s["codec_type"]: float(s["duration"]) for s in pr["streams"]}
    r = {
        "video": str(video), "durum": sonuc["durum"], "kalite_kontrol": sonuc["kalite_kontrol"],
        "akis_sureleri_sn": sureler, "av_fark_sn": round(abs(sureler["video"] - sureler["audio"]), 3),
        "ses": {"clipping_ornek": sonuc["ses"]["kirpilan_ornek"], "tepe": sonuc["ses"]["tepe"],
                "katalog_efektleri": v["efektler"], "yerlesik_atlanan": v["yerlesik_atlanan"], "yedek": v["yedek"],
                "yerlesik_sfx": sonuc["ses"]["sfx"], "dramatik_sessizlik_vd": sonuc["ses"]["dramatik_sessizlik"],
                "kirilma": kir, "break_hit_olculen_tepe_sn": round(bulunan, 3),
                "break_hit_senkron_hatasi_ms": round(abs(bulunan - t0) * 1000, 1),
                "duck_suresi_ms": round((duck["son_sn"] - duck["bas_sn"]) * 1000)},
        "gorsel": {"cekimler": ge_r, "kare_olcumu": cekim_olcum,
                   "harita_korundu": harita["efektli_ozgun_ortalama_fark"] <= harita["efektsiz_ozgun_ortalama_fark"] + 0.5},
        "dinleme": {k: v_["benzerlik"] for k, v_ in sonuc["dinleme"].items()},
        "tekrar_calistirma": {"ayni_ses_secimi": [x["dosya"] for x in sonuc2["ses"]["varlik_sesleri"]["efektler"]]
                              == [x["dosya"] for x in v["efektler"]],
                              "efekt_onbellekten": all(x.get("onbellekten") for x in sonuc2["gorsel_efekt"]
                                                       if x.get("durum") == "uygulandi")},
        "sure": {"kurgu_varlik_motoru_acik_sn": round(t_kurgu, 1), "kurgu_varlik_motoru_kapali_sn": round(t_taban, 1),
                 "gorsel_efekt_asamasi_sn": sonuc["olculen"].get("gorsel_efekt_sn"),
                 "tekrar_calistirma_gorsel_efekt_sn": sonuc2["olculen"].get("gorsel_efekt_sn"),
                 "toplam_sn": round(t_toplam, 1)},
        "ucretli_cagri": 0,
    }
    (CALISMA / "sonuc.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
    return r


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=1)[:6000])
