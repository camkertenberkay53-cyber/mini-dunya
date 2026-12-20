"""M10 + M12 + M13 — Kurgu: denetlenmiş çekim planından videoyu üretir ve ÖLÇER.

python3 -m motor.uretim.kurgu <klasor>   (klasörde senaryo.json ve uretim_hatti'nın yazdığı cekim_plani.json)

Akış:
1. Plan denetimi yeniden çalışır; hata varsa üretim yok.
2. Her 3D çekim ayrı render edilir (render.py: ölçüm + önbellek). Çekim başına süre ve bellek kaydedilir.
3. Çekimler kesmeyle uç uca eklenir (yeniden kodlama yok).
4. Ses: ölçülmüş seslendirme dosyaları zaman çizelgesindeki yerlerine konur; altına kodla üretilmiş (telifsiz)
   rüzgâr ve isteğe bağlı davul eklenir, konuşma sırasında kısılır. Hepsi eski botun mevcut fonksiyonlarıdır.
5. Altyazı (cümle cümle) ve ekran yazıları (metin_katmani) ASS katmanı olarak basılır.
6. Kalite kontrol: eski botun teknik kontrolü (çözünürlük, fps, süre, siyah/donuk kare, ses seviyesi) + her cümlenin
   seslendirmesinin yerel Whisper ile yazıya çevrilip metinle karşılaştırılması.
Konuya özel hiçbir şey yoktur: davul gibi ses seçimleri cümle amacına göre (kurallar/kurgu.yaml) yapılır.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import soundfile as sf

from motor import ayar
from motor.uretim import plan_denetim, render, seslendirme, veri

SR = 48000


def _wav(yol: str) -> np.ndarray:
    x, sr = sf.read(yol, dtype="float32")
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != SR:
        from scipy.signal import resample_poly
        g = math.gcd(sr, SR)
        x = resample_poly(x, SR // g, sr // g).astype(np.float32)
    return x


def _kayit(yol: str) -> np.ndarray | None:
    """motor/ köküne göre ses dosyası → mono, SR örnekleme (yoksa None)."""
    p = ayar.REPO / "motor" / yol
    if not p.exists():
        return None
    x, sr = sf.read(str(p), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if sr != SR:
        from math import gcd
        from scipy.signal import resample_poly
        g = gcd(SR, sr)
        x = resample_poly(x, SR // g, sr // g).astype(np.float32)
    return x / (np.abs(x).max() + 1e-6)


def _doldur(x: np.ndarray, n: int) -> np.ndarray:
    if len(x) >= n:
        return x[:n]
    cf = min(SR, len(x) // 4)
    y = x.copy()
    while len(y) < n:
        r = np.linspace(0, 1, cf, dtype=np.float32)
        y = np.concatenate([y[:-cf], y[-cf:] * (1 - r) + x[:cf] * r, x[cf:]])
    return y[:n]


def _eylem_sesleri(alt: np.ndarray, plan: dict, ks: dict, amac: dict, sinematik: bool = False) -> None:
    """Çekimdeki karakterlerin animasyon eylemlerine göre kayıt sesleri; tohumlu (aynı plan → aynı ses).
    Faz-73: sinematik (savaş/tarih belgeseli) finalinde kuş cıvıltısı yok — kapanışı düşük frekanslı rüzgâr ambiyansı taşır."""
    import glob
    an = veri.kural("animasyon")["animasyonlar"]
    rng = np.random.default_rng(int(plan.get("tohum", 1)))
    cz = {z["cumle"]: z for z in plan["ses"]["cizelge"]}
    t0 = 0.0
    for c in plan["cekimler"]:
        bas, son = t0, t0 + c["sure_sn"]
        t0 = son
        eylemler = {e for k in c.get("karakterler", []) for e in an.get(k["animasyon"], {}).get("eylemler", [])}
        for kural in ks.get("eylem_sesleri", []):
            if not eylemler & set(kural["eylemler"]):
                continue
            dosyalar = sorted(glob.glob(str(ayar.REPO / "motor" / kural["desen"])))
            if not dosyalar:
                continue
            t = bas + rng.uniform(0.1, kural["aralik_sn"])
            while t < son - 0.2:
                x = _kayit(str(Path(dosyalar[int(rng.integers(len(dosyalar)))]).relative_to(ayar.REPO / "motor")))
                b = int(t * SR)
                parca = x[: max(0, min(len(x), int((son - t) * SR), len(alt) - b))]
                alt[b:b + len(parca)] += parca * kural["duzey"] * float(rng.uniform(0.7, 1.0))
                t += kural["aralik_sn"] * float(rng.uniform(0.7, 1.4))
        kus = ks.get("kus")
        if kus and amac.get(c["cumleler"][0]) in kus.get("amaclar", []) and not (sinematik and amac.get(c["cumleler"][0]) == "final"):
            x = _kayit(kus["dosya"])
            if x is not None:
                t = bas + 0.3
                while t < son - 0.5:
                    b = int(t * SR)
                    parca = x[: max(0, min(len(x), len(alt) - b))]
                    alt[b:b + len(parca)] += parca * kus["duzey"]
                    t += kus["aralik_sn"] * float(rng.uniform(0.8, 1.3))


def sinematik_mi(klasor: Path) -> bool:
    """Faz-68: iş klasörünün görsel motoru (otonom_uret 'uretim_ayari.json' yazar; yoksa blender3d)."""
    p = Path(klasor) / "uretim_ayari.json"
    try:
        return json.loads(p.read_text()).get("gorsel_motoru") == "sinematik" if p.exists() else False
    except ValueError:
        return False


def _tepe_bellek_gb(cekimler: list[dict]) -> float | None:
    """Çekimler arasındaki ölçülmüş en yüksek RAM değerini döndürür.

    Bazı render yolları (özellikle Blender sahne yöneticisi) tepe bellek
    ölçümü sağlamaz ve None döndürür. Ölçülmeyen değerleri atla; hiçbir
    çekimde ölçüm yoksa None döndür, 0 GB gibi yanıltıcı bir değer üretme.
    """
    olculen = (c.get("tepe_bellek_gb") for c in cekimler if c.get("tepe_bellek_gb") is not None)
    return max(olculen, default=None)


def _atmosfer(plan: dict) -> dict:
    """Faz-75: planın formatına göre atmosfer ayarı (atmosfer.yaml; ATMOSFER=0 → {})."""
    from motor.studyo import atmosfer
    return atmosfer.ayar(plan)


def _ses_karisimi(plan: dict, senaryo: dict, sureler: dict, cikti: Path, sinematik: bool = False, secici=None) -> dict:
    from kaos.sinema import motor as sinema
    k = veri.kural("kurgu")
    cz = plan["ses"]["cizelge"]
    toplam = plan["ses"]["toplam_sn"]
    n = int(math.ceil(toplam * SR))
    from motor.uretim import ses_yonetmeni
    yonetmen = ses_yonetmeni.yonetmen_var(senaryo)
    anlatim_raporu = None
    if yonetmen:   # Faz-70: normalizesiz segmentler + gerçek sessizlik → FFmpeg concat → tek seferde loudnorm
        anlatim, anlatim_raporu = ses_yonetmeni.anlatim_izi(cz, {c: v["wav"] for c, v in sureler.items()}, n / SR, SR, cikti,
                                                            ANLATIM_LOUDNORM)
    else:
        anlatim = np.zeros(n, np.float32)
        for z in cz:
            x = _wav(sureler[z["cumle"]]["wav"])
            x = x / (np.abs(x).max() + 1e-6) * 0.89
            b = int(z["ses_bas_sn"] * SR)
            anlatim[b:b + len(x)] += x[: max(0, n - b)]
    # alt katman: kodla üretilmiş ses (eski botun _sentez'i 24 kHz üretir; 48 kHz'e çevrilir)
    alt = np.zeros(n, np.float32)
    from scipy.signal import resample_poly
    def sentez(tip, sure, tohum):
        y = sinema._sentez(tip, sure, tohum)
        return resample_poly(y, 2, 1).astype(np.float32) if sinema.SR * 2 == SR else y
    ks = k.get("kayit_sesleri") or {}
    atm = _atmosfer(plan) if sinematik else {}   # Faz-75: format bazlı atmosfer (yalnız sinematik)
    amb75, amb75_r = None, None
    if atm.get("ambiyans") and atm["ambiyans"].get("acik", True):
        try:
            from motor.studyo import ambiyans
            amb75, amb75_r = ambiyans.katman(plan, senaryo, anlatim, SR, atm["ambiyans"])
        except Exception as e:   # noqa: BLE001 — ambiyans katmanı kurguyu düşürmez
            amb75, amb75_r = None, {"durum": "hata", "neden": f"{type(e).__name__}: {str(e)[:160]}"}
    if amb75 is None or not atm["ambiyans"].get("eski_ruzgari_birak", True):
        amb = _kayit(ks["ambiyans"]["dosya"]) if ks.get("acik") and ks.get("ambiyans") else None
        if amb is not None:   # CC0 saha kaydı rüzgâr ambiyansı (döngü: uçlar 1 sn çapraz geçişle eklenir)
            alt += _doldur(amb, n) * ks["ambiyans"]["duzey"]
        else:
            alt += sentez("ruzgar", toplam, 7)[:n] * k["ruzgar_duzeyi"]
    amac = {c["id"]: c.get("amac") for c in senaryo["cumleler"]}
    if ks.get("acik"):
        _eylem_sesleri(alt, plan, ks, amac, sinematik)
    for z in cz:
        if amac.get(z["cumle"]) in k["davul_amaclari"]:
            b, s = int(z["goruntu_bas_sn"] * SR), z["goruntu_son_sn"] - z["goruntu_bas_sn"]
            y = sentez("davul", s, 11)
            alt[b:b + len(y)] += y[: max(0, n - b)] * k["davul_duzeyi"]
    efektler = []
    katalog_sesi, kirilma = None, None
    if sinematik:   # Faz-68: 3D eylem sesi olmayan sinematik üretimde anahtar kelimeli SFX (-24 dB, ducking altında)
        from motor.studyo import sfx
        atla, yon = set(), None
        if yonetmen:   # Faz-72: Cinematic Audio Director — katalogdaki yerel SFX (yoksa yerleşik sesler aynen)
            from motor.studyo import varlik_motoru
            ses_ayar = varlik_motoru.bolum("ses")
            kendi = secici is None and ses_ayar is not None
            sec = varlik_motoru.secici(plan.get("konu") or "kurgu") if kendi else (secici if ses_ayar is not None else None)
            if sec is not None:
                deneme = alt.copy()
                try:
                    from motor.studyo import sinematik_ses
                    yon = sinematik_ses.Yonetmen(plan, senaryo, SR, sec, ses_ayar)
                    atla = yon.uygula(deneme, anlatim)
                    alt[:] = deneme
                except Exception as e:   # noqa: BLE001 — ses motoru hatası kurguyu düşürmez: yerleşik sesler
                    yon, atla = None, set()
                    katalog_sesi = {"hata": f"{type(e).__name__}: {str(e)[:200]}"}
                if kendi:
                    sec.kaydet()
        efektler = sfx.ekle(alt, plan, senaryo, SR, atla=atla)
        if yon is not None:
            deneme = alt.copy()
            try:
                kirilma = yon.kirilma(deneme)
                alt[:] = deneme
            except Exception as e:   # noqa: BLE001
                kirilma = None
                yon.yedek.append({"kategori": "break_hit", "neden": f"{type(e).__name__}: {str(e)[:160]}"})
            katalog_sesi = {"efektler": yon.rapor, "kirilma": kirilma, "yedek": yon.yedek,
                            "yerlesik_atlanan": sorted(atla)}
    # Faz-72: katalogdan kırılma darbesi uygulandıysa onun hassas duck'ı geçerli; yoksa Voice Director'ın sessizliği
    sessizlik = ses_yonetmeni.dramatik_sessizlik(alt, plan, senaryo, SR) if yonetmen and not kirilma else []
    aktif = np.convolve((np.abs(anlatim) > 0.02).astype(np.float32), np.ones(int(0.25 * SR)), "same") > 0
    zarf = np.convolve(aktif.astype(np.float32), np.hanning(int(0.8 * SR)) / np.hanning(int(0.8 * SR)).sum(), "same")
    alt *= 1 - k["konusmada_kisma"] * np.clip(zarf, 0, 1)
    if amb75 is not None:   # Faz-75: kendi ducking'i ve orta bant bastırması uygulanmış ambiyans
        alt += amb75
    from motor.studyo import cok_dilli
    if cok_dilli.istenen_diller():   # Faz-68: dublaj için anlatımsız alt katman (müzik/ambiyans/SFX)
        sf.write(cikti / "alt_katman.flac", alt, SR)
    mix = anlatim + alt
    tp_r = None
    if atm.get("ses"):   # Faz-75: true peak tavanı (AAC payıyla) — limiter en çok N dB kısar, gerisi sabit kazanç
        from motor.studyo import ses_standardi
        a_ = atm["ses"]
        mix, tp_r = ses_standardi.tp_sinirla(mix, SR, float(a_.get("true_peak_dbtp", -1.0)) - float(a_.get("kodek_payi_db", 0.5)),
                                             float(a_.get("en_cok_gain_reduction_db", 3.0)), float(a_.get("atak_ms", 1.5)),
                                             float(a_.get("birakma_ms", 60)))
        tepe = float(np.abs(mix).max())
    else:
        tepe = float(np.abs(mix).max())
        if tepe > 0.95:
            mix *= 0.95 / tepe
    kirpma = int(np.count_nonzero(np.abs(mix) >= 0.999))   # Faz-72: clipping denetimi (0 olmalı)
    wav = cikti / "karisim.wav"
    sf.write(wav, mix, SR)
    return {"wav": str(wav), "tepe": round(min(tepe, 0.95), 3), "sure_sn": round(n / SR, 3), "kirpilan_ornek": kirpma,
            **({"sfx": efektler} if sinematik else {}),
            **({"varlik_sesleri": katalog_sesi} if katalog_sesi else {}),
            **({"ambiyans": amb75_r} if amb75_r else {}), **({"true_peak": tp_r} if tp_r else {}),
            **({"anlatim": {x: v for x, v in anlatim_raporu.items() if x != "yerlesim"}, "dramatik_sessizlik": sessizlik}
               if yonetmen else {})}


ANLATIM_LOUDNORM = {"I": -16, "TP": -1.5, "LRA": 11}   # Faz-70: Shorts anlatım izi (tek seferde, iki geçişli doğrusal)


ALTYAZI_DIKEY_ALT_PAY = 0.135   # Faz-68: Shorts altyazısı alt %12–15 boşlukla, YouTube alt arayüz butonlarının hemen üstünde
ALTYAZI_KUTU_OPAKLIK = 0.60     # Faz-68: yarı saydam koyu kutu (0.55–0.65); görseli kapatmaz
ALTYAZI_GOLGE = 1               # Faz-68: ince gölge


def _ass_alfa(opaklik: float) -> str:
    """ASS renk alfası saydamlıktır (00 opak, FF tam saydam): opaklık → &HAA000000 (siyah)."""
    return f"&H{int(round((1 - opaklik) * 255)):02X}000000"


def _alt_banda_tasi(ass: Path, H: int, pay: float, opaklik: float | None = None, golge: int | None = None) -> None:
    """kaos ass_yaz'ın 'Ana' stilini (o modül değiştirilmez) alta hizalı + MarginV = pay·H yapar. Faz-68: opaklik
    verilirse kutu (OutlineColour/BackColour, BorderStyle 3) yarı saydam koyu, golge verilirse gölge kalınlığı."""
    satirlar = ass.read_text(encoding="utf-8").split("\n")
    for i, x in enumerate(satirlar):
        if x.startswith("Style: Ana,"):
            alan = x.split(",")
            alan[18], alan[21] = "2", str(int(round(H * pay)))   # Alignment, MarginV (V4+ Styles biçimi)
            if opaklik is not None:
                alan[5] = alan[6] = _ass_alfa(opaklik)           # OutlineColour, BackColour (kutu rengi)
            if golge is not None:
                alan[17] = str(golge)                            # Shadow
            satirlar[i] = ",".join(alan)
    ass.write_text("\n".join(satirlar), encoding="utf-8")


def _konu(klasor: Path, plan: dict) -> dict:
    try:
        return json.loads((Path(klasor) / "konu.json").read_text())
    except (OSError, ValueError):
        return {"kimlik": plan.get("konu", "")}


_ASS_ETIKET = __import__("re").compile(r"\{[^}]*\}")


def _altyazi(plan: dict, senaryo: dict, cikti: Path, atm: dict | None = None, sureler: dict | None = None,
             konu: dict | None = None) -> Path:
    """Faz-75 (atm verilirse): gerçek TTS kelime zamanı olan cümlede kelime karaokesi; olmayan cümlede satır zamanları
    AYNEN kalır ve yalnız tarihî anahtar kelimeler statik altın renkle vurgulanır (sahte/yaklaşık karaoke yok)."""
    from kaos.sinema import motor as sinema
    W, H = plan["cozunurluk"]
    metin = {c["id"]: c["metin"] for c in senaryo["cumleler"]}
    # kanca cümlesi ilk çekim boyunca büyük harfle üstte de durur (ilk 2 saniyenin merak unsuru görsel olarak da taşınır)
    dikey = H > W
    # Faz-68: dikey (Shorts) — kanca üstte ayrı başlık olarak DEĞİL, diğer cümlelerle aynı alt bantta ve aynı stilde
    # (bir kez) gösterilir. Yatay: eski davranış (kanca ilk çekim boyunca üstte; altyazıda tekrar basılmaz).
    kanca = None if dikey else metin[senaryo["kanca"]]
    kanca_sure = plan["cekimler"][0]["sure_sn"] - 0.1
    av = (atm or {}).get("altyazi") or {}
    vurgu = bool(av) and av.get("vurgu", True) and av.get("acik", True)
    if vurgu:
        from motor.studyo import altyazi_vurgu
        turler = tuple(av.get("turler") or ("yil", "savas", "komutan"))
        anahtar = altyazi_vurgu.anahtarlar(konu or {"kimlik": plan.get("konu", "")}, turler)
        renk = av.get("vurgu_rengi", "#FFD166")
    satirlar, karaoke, vurgu_raporu = [], [], {"karaoke_cumle": [], "statik_vurgu_cumle": []}
    for z in plan["ses"]["cizelge"]:
        p = sinema.altyazi_parcala(metin[z["cumle"]], z["ses_bas_sn"], z["ses_sure_sn"])
        if kanca and z["cumle"] == senaryo["kanca"]:   # Faz-65: üst başlık görünürken aynı metin altyazıda basılmaz
            p = [x for x in p if x[0] >= kanca_sure]
        if vurgu:
            kel = altyazi_vurgu.gercek_kelime_zamanlari((sureler or {}).get(z["cumle"]), metin[z["cumle"]],
                                                         z["ses_sure_sn"]) if av.get("karaoke", True) else None
            if kel and not (kanca and z["cumle"] == senaryo["kanca"]):
                karaoke += altyazi_vurgu.karaoke_olaylari(kel, metin[z["cumle"]], z["ses_bas_sn"], anahtar, turler, renk)
                vurgu_raporu["karaoke_cumle"].append(z["cumle"])
                continue
            p2 = [(a, b, altyazi_vurgu.vurgula(m, anahtar, turler, renk)) for a, b, m in p]
            if any(x[2] != y[2] for x, y in zip(p, p2)):
                vurgu_raporu["statik_vurgu_cumle"].append(z["cumle"])
            p = p2
        satirlar += p
    ass = cikti / "altyazi.ass"
    sinema.ass_yaz(satirlar, str(ass), W, H, kanca=kanca, kanca_sure=kanca_sure)
    if karaoke:   # gerçek kelime zamanlı olaylar (solma yok: kelimeler arası titreme olmasın)
        with open(ass, "a", encoding="utf-8") as f:
            for a, b, m in karaoke:
                f.write(f"Dialogue: 0,{sinema._ass_zaman(a)},{sinema._ass_zaman(b)},Ana,,0,0,0,,{m}\n")
    if vurgu:
        (cikti / "altyazi_vurgu.json").write_text(json.dumps(vurgu_raporu, ensure_ascii=False, indent=1))
    if dikey:   # Faz-65/68: dikey (Shorts) — alt güvenli bant, yarı saydam kutu, ince gölge
        k = veri.kural("kurgu")
        _alt_banda_tasi(ass, H, float(k.get("altyazi_dikey_alt_pay", ALTYAZI_DIKEY_ALT_PAY)),
                        float(k.get("altyazi_kutu_opaklik", ALTYAZI_KUTU_OPAKLIK)), int(k.get("altyazi_golge", ALTYAZI_GOLGE)))
    # ekran yazıları (tarih, yer): çekim boyunca üstte, eski botun "Kanca" biçemiyle
    t = 0.0
    with open(ass, "a", encoding="utf-8") as f:
        for c in plan["cekimler"]:
            if c.get("metin_katmani"):
                f.write(f"Dialogue: 1,{sinema._ass_zaman(t + 0.1)},{sinema._ass_zaman(t + c['sure_sn'] - 0.05)},Kanca,,0,0,0,,"
                        f"{{\\fad(150,150)}}{c['metin_katmani']}\n")
            t += c["sure_sn"]
    duz = []   # karaoke kelime olayları aynı satır metninde birleşir (altyazı.json satır düzeyinde kalır)
    for a, b, m in sorted(satirlar + karaoke):
        m = _ASS_ETIKET.sub("", m)
        if duz and duz[-1][2] == m and abs(duz[-1][1] - a) < 0.02:
            duz[-1] = (duz[-1][0], b, m)
        else:
            duz.append((a, b, m))
    (cikti / "altyazi.json").write_text(json.dumps([{"bas": round(a, 2), "son": round(b, 2), "metin": m} for a, b, m in duz],
                                                   ensure_ascii=False, indent=1))
    return ass


def _dinle(sureler: dict, senaryo: dict) -> dict:
    """Her cümlenin seslendirmesi yerel Whisper ile yazıya çevrilir; okunuş metniyle benzerliği ölçülür."""
    from kaos.sinema import dinle
    r = {}
    for c in senaryo["cumleler"]:
        x, sr = sf.read(sureler[c["id"]]["wav"], dtype="float32")
        if sr != 16000:
            from scipy.signal import resample_poly
            g = math.gcd(sr, 16000)
            x = resample_poly(x, 16000 // g, sr // g).astype(np.float32)
        duyulan = dinle.yaziya_cevir(x, 16000)
        r[c["id"]] = {"beklenen": sureler[c["id"]]["metin"], "duyulan": duyulan,
                      "benzerlik": round(dinle.benzerlik(sureler[c["id"]]["metin"], duyulan), 3)}
    return r


def uret(klasor: Path) -> dict:
    t0 = time.time()
    plan_yolu = klasor / "cekim_plani.json"
    plan = json.loads(plan_yolu.read_text())
    if plan.get("format") == "uzun":   # Faz-62c: 16:9 uzun belgesel ayrı kurgu; Shorts yolu aşağıda değişmeden
        from motor.uretim import uzun_kurgu
        return uzun_kurgu.uret(klasor)
    senaryo = json.loads((klasor / "senaryo.json").read_text())
    den = plan_denetim.denetle(plan)
    if not den["gecti"]:
        return {"durum": "REDDEDİLDİ", "hatalar": den["hatalar"]}
    cikti = ayar.ONBELLEK / "kurgu" / plan["konu"]
    shutil.rmtree(cikti, ignore_errors=True)
    cikti.mkdir(parents=True)
    cekimler, klipler = [], []
    for c in plan["cekimler"]:
        t1 = time.time()
        r = render.render(str(plan_yolu), c["id"])
        if r["durum"] != "TAMAM":
            return {"durum": "HATA", "cekim": c["id"], "render": r}
        o = r["olculen"]
        # Sahne3D ölçümlerinde tepe bellek değeri desteklenmeyebilir (None).
        # Ölçülmeyen metriği uydurma 0 ile doldurma; raporda None olarak koru.
        bellek_gb = o.get("render_tepe_bellek_gb")
        cekimler.append({"cekim": c["id"], "kare": o["kare"], "uretilen_kare": o["uretilen_kare"], "render_sn": o["render_sn"],
                         "kare_basina_sn": o["kare_basina_sn_acilis_dahil"], "tepe_bellek_gb": bellek_gb,
                         "karakter": o.get("karakter"), "cevre": o.get("cevre_varligi"), "onbellekten": r.get("onbellekten", False),
                         "duvar_sn": round(time.time() - t1, 1)})
        klipler.append(r["video"])
        bellek_metni = f"{bellek_gb} GB" if bellek_gb is not None else "ölçülmedi"
        print(f"ÇEKİM {c['id']}: {o['kare']} kare, {o['render_sn']} sn, bellek {bellek_metni}", flush=True)
    t_render = time.time() - t0
    from motor.studyo import ai_klip   # Faz-68: planlamada üretilmiş AI video klipleri (yoksa 2.5D çekim kalır)
    klipler, ai_klipler = ai_klip.yerlestir(klasor, plan, klipler, cikti)
    sinematik = sinematik_mi(klasor)
    secici, gorsel_efekt_r, t_efekt = None, None, time.time()
    if sinematik:   # Faz-72: Mini Dünya renk profili + sahne overlay'i (harita/kart çekimine dokunulmaz)
        from motor.studyo import varlik_motoru
        secici = varlik_motoru.secici(plan["konu"])
        ov, lt = varlik_motoru.bolum("overlay"), varlik_motoru.bolum("lut")
        if secici is not None and (ov or lt):
            try:
                from motor.studyo import gorsel_efekt
                klipler, gorsel_efekt_r = gorsel_efekt.uygula(
                    klasor, plan, senaryo, klipler,
                    {"overlay": ov or {"acik": False}, "lut": lt or {"acik": False},
                     "kalite_korumasi": varlik_motoru.ayarlar().get("kalite_korumasi") or {},
                     "atmosfer": _atmosfer(plan)}, secici)
            except Exception as e:   # noqa: BLE001 — efekt motoru kurguyu düşürmez: özgün çekimler
                gorsel_efekt_r = [{"durum": "yedek_ozgun", "neden": f"{type(e).__name__}: {str(e)[:200]}"}]
    t_efekt = time.time() - t_efekt
    t2 = time.time()
    liste = cikti / "klipler.txt"
    liste.write_text("".join(f"file '{k}'\n" for k in klipler))
    goruntu = cikti / "goruntu.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(liste), "-c", "copy", str(goruntu)], check=True)
    # Faz-65: planın ölçtüğü motor (edge/piper) yedeksiz istenir; süreler plandan saparsa video kurulmaz
    sureler = seslendirme.olc(senaryo["cumleler"], motor=plan["ses"].get("motor", "piper"), yedek=False)
    uyusmaz = seslendirme.plana_uygun(sureler, plan["ses"]["cizelge"])
    if uyusmaz:
        return {"durum": "HATA", "neden": "seslendirme planla uyuşmuyor", "hatalar": uyusmaz}
    from motor.varlik import goruntu_yonu   # Faz-75b Hard QA: yan/ters ya da yanlış en-boylu çekim kurguya girmez
    yon_h = [x for k_ in klipler for x in goruntu_yonu.yon_denetle(Path(k_), plan["cozunurluk"])]
    if yon_h:
        return {"durum": "KALİTE KONTROLDEN KALDI", "neden": "görüntü yönü / en-boy bozuk (Hard QA)", "hatalar": yon_h}
    if sinematik and plan.get("format", "shorts") == "shorts":   # Faz-75b: savaş konusunda taktik harita zorunlu
        from motor.uretim import harita
        hz = harita.harita_zorunlulugu(plan, _konu(klasor, plan))
        if hz:
            return {"durum": "KALİTE KONTROLDEN KALDI", "neden": "taktik harita zorunluluğu (Hard QA)", "hatalar": hz}
    ses = _ses_karisimi(plan, senaryo, sureler, cikti, **({"sinematik": True, "secici": secici} if sinematik else {}))
    if secici is not None:
        secici.kaydet()
    atm = _atmosfer(plan) if sinematik else {}
    ass = _altyazi(plan, senaryo, cikti, **({"atm": atm, "sureler": sureler, "konu": _konu(klasor, plan)} if atm else {}))
    from kaos import paths
    final = cikti / f"{plan['konu']}.mp4"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(goruntu), "-i", ses["wav"],
                    "-map", "0:v:0", "-map", "1:a:0",   # çekim dosyalarındaki sessiz Godot ses izi değil, karışım
                    "-vf", f"ass={ass}:fontsdir={os.path.dirname(paths.FONT)}", "-c:v", "libx264", "-preset", "medium",
                    "-crf", "19", "-maxrate", "12M", "-bufsize", "24M", "-profile:v", "high", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2", "-shortest", str(final)], check=True)
    if atm.get("ses"):   # Faz-75: AAC kodlamasından SONRA gerçek dosyada true peak (≤ tavan; aşarsa yalnız ses yeniden)
        from motor.studyo import ses_standardi
        try:
            ses["nihai_true_peak"] = ses_standardi.nihai_dogrula(final, float(atm["ses"].get("true_peak_dbtp", -1.0)), "160k")
        except Exception as e:   # noqa: BLE001
            ses["nihai_true_peak"] = {"gecti": False, "hata": f"{type(e).__name__}: {str(e)[:160]}"}
    t_kurgu = time.time() - t2
    from kaos.sinema import motor as sinema
    kk = sinema.kalite_kontrol(str(final), plan["cozunurluk"][0], plan["cozunurluk"][1], plan["fps"], plan["ses"]["toplam_sn"])
    from motor.varlik import goruntu_yonu
    yon_f = goruntu_yonu.yon_denetle(final, plan["cozunurluk"])   # Faz-75b: final videoda da yön/en-boy
    if yon_f:
        kk = dict(kk, kritik=list(kk.get("kritik", [])) + yon_f, gecti=False)
    pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries",
                         "stream=nb_read_frames,r_frame_rate", "-of", "json", str(final)], capture_output=True, text=True)
    akis = json.loads(pr.stdout)["streams"][0]
    dinleme = _dinle(sureler, senaryo)
    sonuc = {
        "durum": "TAMAM" if kk.get("gecti") else "KALİTE KONTROLDEN KALDI",
        "video": str(final),
        "makine": {"cpu": open("/proc/cpuinfo").read().split("model name")[1].split("\n")[0].strip(": \t"), "cekirdek": os.cpu_count()},
        "olculen": {
            "toplam_duvar_sn": round(time.time() - t0, 1),
            "render_toplam_sn": round(sum(c["render_sn"] for c in cekimler), 1),
            "render_asamasi_duvar_sn": round(t_render, 1),
            "kurgu_sn": round(t_kurgu, 1),
            "kare_plan": sum(c["kare"] for c in cekimler),
            "kare_video": int(akis.get("nb_read_frames", 0)),
            "fps": akis.get("r_frame_rate"),
            "tepe_bellek_gb": _tepe_bellek_gb(cekimler),
            "video_mb": round(final.stat().st_size / 1e6, 2),
            **({"gorsel_efekt_sn": round(t_efekt, 1)} if sinematik else {}),
        },
        "cekimler": cekimler,
        "ses": ses,
        "kalite_kontrol": kk,
        "dinleme": dinleme,
        "seslendirme_motoru": next(iter(sureler.values()))["motor"],
        "ai_klipler": ai_klipler,
        **({"gorsel_efekt": gorsel_efekt_r} if gorsel_efekt_r is not None else {}),
    }
    (cikti / "uretim_raporu.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1))
    return sonuc


if __name__ == "__main__":
    r = uret(Path(sys.argv[1]))
    print(json.dumps({k: v for k, v in r.items() if k not in ("cekimler", "dinleme")}, ensure_ascii=False, indent=1))
    sys.exit(0 if r["durum"] == "TAMAM" else 1)
