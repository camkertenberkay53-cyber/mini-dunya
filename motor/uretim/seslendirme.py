"""M10 (ön ölçüm) — Seslendirme süresi ÖLÇÜMÜ: senaryo cümleleri gerçekten seslendirilir, süreleri ölçülür.

Sahne süreleri tahminle değil, bu ölçümle belirlenir. Ses üretimi eski botun mevcut kodudur (kaos/audio/tts.py),
değiştirilmeden çağrılır. Her ölçüm hangi motorla yapıldığını kaydeder (motor değişirse süreler değişir).

Faz-65: motor seçimi MOTOR_TTS ortam değişkeniyle: 'piper' (varsayılan; çevrimdışı testler) ya da 'edge'
(gerçek üretim: ücretsiz Microsoft sinirsel ses tr-TR-AhmetNeural, config.yaml voices.<konuşan>.edge). Edge ağ ya da
paket hatası verirse senaryonun TAMAMI Piper'la üretilir (bir videoda iki ses karışmaz) ve sonuçta 'yedek_nedeni'
yazar; sessiz taklit yoktur. Kurgu, planın kaydettiği motoru yedeksiz (yedek=False) ister: plan ile kurgu aynı
dosyaları kullanır (workflow ses önbelleğini plan job'undan kurgu job'una taşır).

python3 -m motor.uretim.seslendirme <senaryo.json>
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import soundfile as sf
import yaml

from motor import ayar

ONBELLEK = ayar.ONBELLEK / "seslendirme"


def okunus(c: dict) -> str:
    """Seslendirilecek metin: cümlenin 'okunus' alanı varsa o, yoksa metin (rakamlar yazıya çevrilir)."""
    from kaos.sinema.motor import okunus as rakam_yazi
    return rakam_yazi(c.get("okunus") or c["metin"])


MOTORLAR = ("edge", "piper", "chirp3hd", "elevenlabs", "gemini")
# Faz-68: yedek zinciri — HD motor (anahtar/kota/ağ hatası) → edge → piper. Bir videoda iki ses karışmaz: düşülen
# motorla senaryonun TAMAMI yeniden üretilir.
YEDEK = {"chirp3hd": ["edge", "piper"], "elevenlabs": ["edge", "piper"], "gemini": ["edge", "piper"], "edge": ["piper"],
         "piper": []}
# Faz-80: Gemini TTS (GEMINI_API_KEY; Türkçe destekli; üslup yönlendirilebilir). Önce Interactions API (yeni modeller),
# olmazsa generateContent (eski önizleme modelleri; kanalın eski botu bu yolla üretiyordu). Model adları GEMINI_TTS_MODELLERI.
GEMINI_TTS_MODELLERI = ("gemini-3.8-flash-tts", "gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts")
GEMINI_TABAN = "https://generativelanguage.googleapis.com/v1beta"
BELGESEL_USLUBU = ("Deneyimli bir Türk tarih belgeseli anlatıcısı: sıcak, tok ve güven veren bir ses; merak uyandıran, "
                   "acele etmeyen, doğal vurgulu ve akıcı anlatım. Abartılı oyunculuk yok.")
CHIRP_API = "https://texttospeech.googleapis.com/v1/text:synthesize"
ELEVEN_API = "https://api.elevenlabs.io/v1/text-to-speech/{ses}?output_format=pcm_24000"
HD_SR = 24000
_HTTP = None   # testte taklit edilir: (url, govde: dict, basliklar: dict) -> bytes
# Faz-65: süreç içinde yapışkan yedek — edge bir kez düştüyse aynı süreçteki sonraki ölçümler de Piper'la yapılır
# (senaryo kapısı, yeniden denemeler ve çekim planı aynı sesle ölçülür; düşen ağa her çağrıda yeniden gidilmez).
_DUSEN: dict[str, str] = {}


def tercih() -> str:
    """MOTOR_TTS ortam değişkeni (boş/yok → 'piper'). Tanınmayan değer açık hatadır."""
    m = (os.environ.get("MOTOR_TTS") or "piper").strip().lower()
    if m not in MOTORLAR:
        raise SystemExit(f"MOTOR_TTS='{m}' tanınmıyor (geçerli: {', '.join(MOTORLAR)})")
    return m


def uzun_tercihi() -> str:
    """Uzun belgesel: açık MOTOR_TTS_UZUN → ElevenLabs/Chirp anahtarları → açık MOTOR_TTS → ücretsiz Edge Neural.
    Edge başarısız olursa mevcut yedek zinciri tüm anlatımı Piper'la üretir. Shorts tercihi değişmez."""
    m = (os.environ.get("MOTOR_TTS_UZUN") or "").strip().lower()
    if m:
        if m not in MOTORLAR:
            raise SystemExit(f"MOTOR_TTS_UZUN='{m}' tanınmıyor (geçerli: {', '.join(MOTORLAR)})")
        return m
    if os.environ.get("ELEVENLABS_API_KEY") and os.environ.get("ELEVENLABS_VOICE_ID"):
        return "elevenlabs"
    if os.environ.get("GOOGLE_TTS_API_KEY"):
        return "chirp3hd"
    # Operatör MOTOR_TTS'yi açıkça seçtiyse (ör. piper) tercihini koru.
    acik_motor = (os.environ.get("MOTOR_TTS") or "").strip().lower()
    if acik_motor:
        return tercih()
    return "edge"


def konusan_sec(c: dict, konusan: str, cfg: dict) -> str:
    """Faz-68: birincil kaynak alıntısı cümlesi ('alinti') ayrı ses tonuyla (config voices.alinti) okunur."""
    return "alinti" if c.get("alinti") and "alinti" in cfg["voices"] and konusan == "anlatici" else konusan


def _hedefler(cumleler: list[dict], konusan: str, cfg: dict, motor: str) -> dict:
    """{cumle_id: (okunuş metni, wav yolu)}. Anahtar Faz-65 öncesiyle aynı (piper önbelleği geçerli kalır)."""
    h = {}
    for c in cumleler:
        metin = okunus(c)
        kon = konusan_sec(c, konusan, cfg)
        ses = {x: v for x, v in cfg["voices"][kon].items() if x not in ("chirp3hd", "elevenlabs", "gemini_belgesel")}
        if motor == "gemini":   # Faz-80: anahtar kendi ses/üslubunu taşır (üslup değişirse yeniden üretilir)
            ses = {"gemini": _gemini_ses(kon, cfg)}
            if c.get("ton") in TONLAR:   # AI film: bölüm duygusu (yoksa davranış aynen eskisi)
                ses["ton"] = c["ton"]
        if motor in ("chirp3hd", "elevenlabs"):   # Faz-68: HD motorun anahtarı kendi ses ayarını (+ ses kimliğini) taşır
            ses = {motor: cfg["voices"][kon].get(motor), "ses_kimligi": os.environ.get("ELEVENLABS_VOICE_ID")}
        proz = None
        anahtar_ = [metin, kon, ses, motor]
        if motor == "edge" and isinstance(c.get("ses"), dict):   # Faz-70: ses yönetmeni (rate/pitch, normalizesiz segment)
            from motor.uretim import ses_yonetmeni
            proz = ses_yonetmeni.edge_prozodisi(cfg["voices"][kon]["edge"], c["ses"])
            anahtar_ += ["yonetmen-1", proz]
        anahtar = hashlib.sha1(json.dumps(anahtar_, ensure_ascii=False).encode()).hexdigest()[:16]
        if motor == "gemini" and c.get("ton") in TONLAR:
            proz = {"ton": c["ton"]}
        h[c["id"]] = (metin, ONBELLEK / f"{anahtar}.wav", kon, proz)
    return h


_EDGE = None   # testte taklit edilir: (metin, voice, rate, pitch, mp3 yolu) -> None


def _edge_yonetmen(metin: str, voice: str, proz: dict, wav: Path) -> None:
    """Faz-70: edge_tts.Communicate(metin, voice, rate=, pitch=) — SSML gömülmez; çıktı yalnız baş/son sessizliği
    kırpılır, NORMALİZE EDİLMEZ (ana ses normalizasyonu kurguda tek seferde)."""
    import asyncio
    import subprocess
    import numpy as np
    from kaos.audio import tts
    mp3 = wav.with_suffix(".yon.mp3")
    if _EDGE is not None:
        _EDGE(metin, voice, proz["rate"], proz["pitch"], mp3)
    else:
        import edge_tts as et

        async def bir():
            await et.Communicate(tts._clean(metin), voice, rate=proz["rate"], pitch=proz["pitch"]).save(str(mp3))
        son = None
        for _ in range(3):
            try:
                asyncio.run(bir())
                son = None
                break
            except Exception as e:   # noqa: BLE001
                son = e
        if son is not None:
            raise RuntimeError(f"Edge TTS başarısız: {son}")
    ara = wav.with_suffix(".yon.wav")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(mp3), "-ar", str(tts.SR), "-ac", "1", str(ara)], check=True)
    x, sr = sf.read(str(ara), dtype="float32")
    sf.write(str(wav), np.clip(tts._trim(x, sr=sr), -1, 1), sr)
    ara.unlink(missing_ok=True)
    mp3.unlink(missing_ok=True)


def _http(url: str, govde: dict, basliklar: dict, zaman_asimi: float = 120) -> bytes:
    if _HTTP is not None:
        return _HTTP(url, govde, basliklar)
    import urllib.request
    req = urllib.request.Request(url, data=json.dumps(govde).encode(), method="POST",
                                 headers={"Content-Type": "application/json", **basliklar})
    with urllib.request.urlopen(req, timeout=zaman_asimi) as r:
        return r.read()


def _hd_uret(motor: str, metin: str, ses: dict, wav: Path) -> None:
    """Chirp 3 HD (texttospeech v1 text:synthesize, API anahtarı) ya da ElevenLabs (PCM 24 kHz) → mono WAV.
    Anahtar yoksa açık hata (yedek zinciri edge'e düşer); anahtar mesaja yazılmaz."""
    import base64
    import numpy as np
    from motor.orkestrasyon import butce, maliyet
    tahmin_usd = len(metin) * maliyet.ses_fiyati(motor)
    tahmin_tl = butce.cagri_oncesi("ses", motor, tahmin_usd)  # yalnız maliyet takibi; haftalık kilit yok
    try:
        _hd_istek(motor, metin, ses, wav)
    except Exception as e:
        maliyet.aktif().basarisiz("ses", "ses", motor, tahmin_usd, type(e).__name__, tahmin_tl)
        raise
    maliyet.aktif().ses("ses", motor, len(metin), tahmin_tl)


def _hd_istek(motor: str, metin: str, ses: dict, wav: Path) -> None:
    import base64
    import numpy as np
    if motor == "chirp3hd":
        k = os.environ.get("GOOGLE_TTS_API_KEY")
        if not k:
            raise RuntimeError("GOOGLE_TTS_API_KEY yok")
        y = json.loads(_http(CHIRP_API, {"input": {"text": metin},
                                         "voice": {"languageCode": ses.get("dil", "tr-TR"), "name": ses["voice"]},
                                         "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": HD_SR}},
                             {"x-goog-api-key": k}))
        ham = base64.b64decode(y["audioContent"])
        if ham[:4] == b"RIFF":   # LINEAR16 yanıtı WAV başlığı taşır
            ham = ham[44:]
    else:
        k, sid = os.environ.get("ELEVENLABS_API_KEY"), os.environ.get("ELEVENLABS_VOICE_ID")
        if not (k and sid):
            raise RuntimeError("ELEVENLABS_API_KEY / ELEVENLABS_VOICE_ID yok")
        ham = _http(ELEVEN_API.format(ses=sid), {"text": metin, "model_id": ses.get("model", "eleven_multilingual_v2")},
                    {"xi-api-key": k})
    x = np.frombuffer(ham[: len(ham) // 2 * 2], dtype="<i2").astype("float32") / 32768.0
    if len(x) < HD_SR // 10:
        raise RuntimeError(f"{motor}: ses boş/çok kısa ({len(x)} örnek)")
    sf.write(str(wav), x, HD_SR)


EN_USLUP = ("An experienced English-language history documentary narrator: warm, deep and confident; measured, "
            "clear pace with natural emphasis; serious but engaging. No over-acting.")


def _ingilizce() -> bool:
    return (os.environ.get("ANLATIM_DIL") or "tr").strip().lower() == "en"


def _tts_istemi(uslup: str, metin: str) -> str:
    """Faz-95: generateContent istemi metnin DİLİNE göre (eskiden sabit 'Türkçe seslendir' → İngilizce metin Türkçe
    okunuyordu)."""
    if _ingilizce():
        return f"{uslup}\nRead the following text aloud in ENGLISH, exactly as written, in this style. Say nothing " \
               f"else, do not translate:\n\n{metin}"
    return f"{uslup}\nŞu metni Türkçe, bu üslupla seslendir; başka hiçbir şey söyleme:\n\n{metin}"


# AI film anlatıcısı için bölüm duygusu → Gemini TTS üslup eki (yalnız cümlede "ton" varsa kullanılır)
TONLAR = {
    "gergin": "Bu bölümde gerilim yüksek: biraz daha hızlı, alçak ve baskılı bir sesle, nefes nefese olmadan.",
    "destansi": "Bu bölüm destansı: güçlü, geniş, vurgulu ve ağırbaşlı oku; önemli kelimelerde hafif duraksa.",
    "huzunlu": "Bu bölüm hüzünlü: yavaş, yumuşak, ağır ve saygılı bir tonla oku.",
    "sakin": "Bu bölüm bilgilendirici ve sakin: net, dengeli, akıcı bir belgesel tonuyla oku.",
    "merak": "Bu bölüm merak uyandırıyor: gizemli, hafif fısıltıya yakın, cümle sonunda askıda bırakan bir tonla oku.",
    "zafer": "Bu bölüm zafer anı: coşkulu ama ölçülü, yükselen bir enerjiyle oku.",
}


def _gemini_ses(kon: str, cfg: dict) -> tuple[str, str]:
    v = cfg["voices"].get(kon) or {}
    a = cfg["voices"].get("anlatici") or {}
    ses = (v.get("gemini_belgesel") or {}).get("voice") or v.get("gemini") or a.get("gemini") or "Charon"
    if _ingilizce():   # Faz-95: İngilizce kanalda üslup da İngilizce (Türkçe üslup metni sesi Türkçeye çekiyordu)
        return ses, EN_USLUP
    uslup = (v.get("gemini_belgesel") or {}).get("style") or BELGESEL_USLUBU
    return ses, uslup


def _wav_veya_pcm(ham: bytes, sr: int = HD_SR):
    import io
    import numpy as np
    if ham[:4] == b"RIFF":
        x, sr = sf.read(io.BytesIO(ham), dtype="float32")
        if x.ndim > 1:
            x = x.mean(axis=1)
        return x, sr
    return np.frombuffer(ham[: len(ham) // 2 * 2], dtype="<i2").astype("float32") / 32768.0, sr


def _gemini_istek(metin: str, ses: str, uslup: str, wav: Path) -> str:
    """Tek cümle → WAV. Dönüş: kullanılan model. Interactions API: metin AYNEN okunur, üslup speech_metadata ile;
    generateContent: üslup istemin başında (eski botun çalışan biçimi)."""
    import base64
    import numpy as np
    k = os.environ.get("GEMINI_API_KEY")
    if not k:
        raise RuntimeError("GEMINI_API_KEY yok")
    modeller = [m.strip() for m in (os.environ.get("GEMINI_TTS_MODELLERI") or "").split(",") if m.strip()] \
        or list(GEMINI_TTS_MODELLERI)
    son = None
    for model in modeller:
        govdeler = []
        if "2.5" not in model:
            for ann in ([{"type": "speech_metadata", "style": uslup}], None):
                icerik = {"type": "text", "text": metin, **({"annotations": ann} if ann else {})}
                govdeler.append(("i", f"{GEMINI_TABAN}/interactions",
                                 {"model": model, "input": [{"type": "user_input", "content": [icerik]}],
                                  "response_format": {"type": "audio"},
                                  "generation_config": {"speech_config": [{"voice": ses}]}}))
        # Faz-133: üslup talimatı metnin içinde gönderilince model talimatı da sesli okuyabiliyordu ("…bu üslupla
        # seslendir…" — Kapıkulu Süvarileri Shorts'u). Talimat artık sistem talimatında; okunacak metin yalnız metin.
        govdeler.append(("g", f"{GEMINI_TABAN}/models/{model}:generateContent",
                         {"systemInstruction": {"parts": [{"text": _tts_istemi(uslup, "(kullanıcının metni)")}]},
                          "contents": [{"parts": [{"text": metin}]}],
                          "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {
                              "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": ses}}}}}))
        # sistem talimatını kabul etmeyen model için: üslupsuz düz metin (talimat yine metne KONMAZ)
        govdeler.append(("g", govdeler[-1][1], {k_: v_ for k_, v_ in govdeler[-1][2].items()
                                                if k_ != "systemInstruction"}))
        for tur, url, govde in govdeler:
            try:
                y = json.loads(_http(url, govde, {"x-goog-api-key": k}, zaman_asimi=180))
            except Exception as e:   # noqa: BLE001 — sıradaki biçim/model denenir; son hata raporlanır
                son = f"{model}/{tur}: {type(e).__name__}: {str(e)[:160]}"
                continue
            veri = None
            if tur == "i":
                for st in y.get("steps") or []:
                    for c in st.get("content") or []:
                        if c.get("type") == "audio" and c.get("data"):
                            veri = c["data"]
                veri = veri or (y.get("output_audio") or {}).get("data")
            else:
                for c in (y.get("candidates") or [{}])[0].get("content", {}).get("parts") or []:
                    veri = veri or (c.get("inlineData") or {}).get("data")
            if not veri:
                son = f"{model}/{tur}: yanıtta ses yok"
                continue
            x, sr = _wav_veya_pcm(base64.b64decode(veri))
            if len(x) < sr // 10:
                son = f"{model}/{tur}: ses boş/çok kısa"
                continue
            sf.write(str(wav), np.asarray(x, dtype="float32"), sr)
            return model
    raise RuntimeError(f"Gemini TTS başarısız: {son}")


def _uret(motor: str, eksik: list[tuple], cfg: dict, konusan: str) -> None:
    from kaos.audio import tts
    if motor == "gemini":   # Faz-80: cümle başına bir istek (sahne zamanlaması cümleye bağlı)
        from concurrent.futures import ThreadPoolExecutor
        from motor.orkestrasyon import butce, maliyet

        def tek(x):   # Faz-84: 4'lü paralel (uzun videoda ~200 cümle sırayla çok yavaştı); ilk hata yükselir
            cid, m, wav, kon, _p = x
            ses, uslup = _gemini_ses(kon, cfg)
            if isinstance(_p, dict) and _p.get("ton") in TONLAR:
                uslup = f"{uslup} {TONLAR[_p['ton']]}"
            tahmin_usd = len(m) * maliyet.ses_fiyati("gemini")
            tahmin_tl = butce.cagri_oncesi("ses", "gemini", tahmin_usd)
            try:
                _gemini_istek(m, ses, uslup, wav)
            except Exception as e:
                maliyet.aktif().basarisiz("ses", "ses", "gemini", tahmin_usd, type(e).__name__, tahmin_tl)
                raise
            maliyet.aktif().ses("ses", "gemini", len(m), tahmin_tl)
        with ThreadPoolExecutor(max_workers=int(os.environ.get("TTS_ESZAMANLI", "4"))) as ex:
            list(ex.map(tek, eksik))
        return
    if motor in ("chirp3hd", "elevenlabs"):
        for cid, m, wav, kon, _p in eksik:
            ses = cfg["voices"][kon].get(motor)
            if not ses:
                raise RuntimeError(f"config.yaml voices.{kon}.{motor} yok")
            _hd_uret(motor, m, ses, wav)
        return
    if motor == "edge":   # Faz-70: yönetmenli cümleler kendi rate/pitch'iyle, normalizesiz
        for cid, m, wav, kon, p in [x for x in eksik if x[4]]:
            _edge_yonetmen(m, cfg["voices"][kon]["edge"]["voice"], p, wav)
        eksik = [x for x in eksik if not x[4]]
        if not eksik:
            return
    satirlar = [((i, 0), kon, m, "normal") for i, (_, m, _, kon, _p) in enumerate(eksik)]
    if motor == "piper":
        cikti = tts.piper_tts(satirlar, cfg, str(ONBELLEK), str(ayar.REPO / "models"))
    else:
        cikti = tts.edge_tts(satirlar, cfg, str(ONBELLEK))
    for i, (_, _, wav, _k, _p) in enumerate(eksik):
        Path(cikti[(i, 0)]).replace(wav)
        Path(cikti[(i, 0)]).with_suffix(".mp3").unlink(missing_ok=True)   # edge ara dosyası


def olc(cumleler: list[dict], konusan: str = "anlatici", motor: str | None = None, yedek: bool = True) -> dict:
    """Dönüş: {cumle_id: {"sure_sn", "harf_sn", "motor", "wav", ("yedek_nedeni")}}.
    motor None → tercih() (MOTOR_TTS). yedek=True ve motor 'edge' ise edge hatasında bütün cümleler Piper'la üretilir."""
    motor = motor or tercih()
    if motor not in MOTORLAR:
        raise SystemExit(f"'{motor}' seslendirme motoru tanınmıyor (geçerli: {', '.join(MOTORLAR)})")
    cfg = yaml.safe_load((ayar.REPO / "config.yaml").read_text())
    ONBELLEK.mkdir(parents=True, exist_ok=True)
    sira = [motor] + (list(YEDEK[motor]) if yedek else [])
    neden = None
    while yedek and len(sira) > 1 and sira[0] in _DUSEN:
        neden = _DUSEN[sira[0]]
        sira = sira[1:]
    for m in sira:
        hedef = _hedefler(cumleler, konusan, cfg, m)
        eksik = [(cid, metin, wav, kon, p) for cid, (metin, wav, kon, p) in hedef.items() if not wav.exists()]
        if eksik:
            try:
                _uret(m, eksik, cfg, konusan)
            except Exception as e:   # noqa: BLE001 — ağ/paket/ffmpeg: yedeğe düşülür, son motorda yükselir
                if m == sira[-1]:
                    raise
                neden = _DUSEN[m] = f"{m}: {type(e).__name__}: {str(e)[:200]}"
                print(f"seslendirme: {neden} — senaryonun tamamı {sira[-1]} ile üretiliyor", file=sys.stderr, flush=True)
                continue
        sonuc = {}
        ses_ = {c["id"]: c.get("ses") for c in cumleler}
        for cid, (metin, wav, _kon, proz) in hedef.items():
            x, sr = sf.read(str(wav))
            r = {"metin": metin, "wav": str(wav), "sure_sn": round(len(x) / sr, 3)}
            if isinstance(ses_.get(cid), dict):   # Faz-70: gerçekte aktarılan prozodi (dürüst rapor)
                from motor.uretim import ses_yonetmeni
                r["prozodi"] = ses_yonetmeni.uygulama_raporu(m, ses_[cid], proz)
            r["harf_sn"] = round(len(metin.replace(" ", "")) / max(r["sure_sn"], 0.1), 1)
            r["motor"] = m
            if neden:
                r["yedek_nedeni"] = neden
            sonuc[cid] = r
        return sonuc
    raise AssertionError("ulaşılamaz")


def plana_uygun(sureler: dict, cizelge: list[dict], tolerans_sn: float = 0.05) -> list[str]:
    """Kurgu kapısı: kurguda okunan ses dosyalarının süresi planın zaman çizelgesiyle aynı olmalı (aksi hâlde cümleler
    kayar ya da üst üste biner). Dönüş: uyuşmazlıklar."""
    h = []
    for z in cizelge:
        r = sureler.get(z["cumle"])
        if r is None:
            h.append(f"{z['cumle']}: seslendirme yok")
        elif abs(r["sure_sn"] - z["ses_sure_sn"]) > tolerans_sn:
            h.append(f"{z['cumle']}: seslendirme {r['sure_sn']} sn, plan {z['ses_sure_sn']} sn ({r['motor']})")
    return h


if __name__ == "__main__":
    s = json.loads(Path(sys.argv[1]).read_text())
    r = olc(s["cumleler"])
    for cid, x in r.items():
        print(cid, x["sure_sn"], "sn", x["harf_sn"], "harf/sn", x["metin"])
    print("toplam", round(sum(x["sure_sn"] for x in r.values()), 2))
