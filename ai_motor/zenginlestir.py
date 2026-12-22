"""BELGESEL ZENGİNLEŞTİRME (yönetmenden sonra, motordan önce): mevcut plana sinematik/belgesel katmanları ekler.

Eklenenler (hepsi isteğe bağlı ve hata güvenli; biri olmazsa film yine çıkar):
  1. DİYALOG SAHNELERİ: 1-3 kısa sahne (savaş divanı, haberci, savaş sonrası). Sözler mümkünse dönem kroniklerine
     dayanır; dayanağı doğrulanamayan satır "canlandırma" olarak işaretlenir (kurguda köşede CANLANDIRMA etiketi).
     Her satır: karakterin kendi sesi (Gemini TTS, karaktere özel ses) + karşılıklı çekim (omuz üstü, sol/sağ) başlangıç
     karesi + konuşan karakter videosu (konusma_uret.py, InfiniteTalk). Video üretilemezse kare + ses ile kurgulanır.
  2. ARŞİV: Wikimedia Commons'tan YALNIZ kamu malı / CC0 minyatür ve belgeler (lisans meta verisi denetlenir, Gemini
     görsel ilgisini onaylar) → Ken Burns + künye.
  3. KRONİK ALINTILARI: Google Arama ile doğrulanan dönem kaynağı alıntıları (doğrulanmayan atılır) → alıntı kartı.
  4. BÖLÜM KARTLARI: filmin perdeleri ("I · Fırat Kıyısında").
  5. GERÇEK ARAZİ: savaş alanının koordinatı + işaretler → arazi_3b.py (uydu yükseklik verisi) 3B uçuş.
  6. VURUŞ ANLARI: doruk anlarından önce müzik çekilir (sessizlik) + derin vuruş sesi (kurguda).
Yeni çekimler iş dosyasının SONUNA eklenir (mevcut NN_ dosya adları/kareler bozulmaz); bölümler filmde yerine girer.
Kullanım: python ai_motor/zenginlestir.py IS.json FILM.json ARASTIRMA.md CIKTI_DIZIN"""
import base64, json, os, re, shutil, sys, urllib.parse, urllib.request

BURASI = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(BURASI)
sys.path.insert(0, BURASI); sys.path.insert(0, REPO)
import yonetmen  # noqa: E402  (gemini(), KAYNAKLAR)

SESLER = ["Algenib", "Orus", "Alnilam", "Iapetus", "Rasalgethi", "Sadaltager"]   # anlatıcı Charon'dan farklı erkek sesler
UA = {"User-Agent": "TarihSahnesiBelgeselBot/1.0 (https://github.com/camkertenberkay53-cyber/mini-dunya)"}
ROMA = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII"]


def yaz(*a):
    print("ZENGIN:", *a, flush=True)


PLAN = """You are the director of a high-end Turkish history documentary (Netflix "Rise of Empires" quality) about "{konu}".
Below are the verified research notes and the current numbered section list of the film. Design ADDITIONS that raise
documentary quality. Use Google Search to ground everything. Return ONLY JSON (no prose):
{{
 "konum": {{"lat": battlefield latitude, "lon": longitude, "ad": "Turkish place name", "yaricap_km": 6-15}},
 "isaretler": [{{"ad": "short Turkish label", "lat":..., "lon":..., "taraf": 0 or 1 or -1 (terrain feature)}}],
 "arazi_sonra": section index after which the 3D terrain flyover fits (when the battlefield is first described),
 "perdeler": [{{"once": section index where the act begins, "baslik": "short evocative Turkish act title"}}],
 "diyaloglar": [{{"sonra": section index, "mekan": "English: where the scene happens (e.g. inside the sultan's war tent at
     night, oil lamps, maps on a table)", "satirlar": [{{"karakter": character id from the list, "metin": "Turkish spoken line,
     max 18 words, period-appropriate but understandable", "dayanak": "chronicle that records these words (e.g. Tursun Bey,
     Tarih-i Ebü'l-Feth) or 'canlandırma' if dramatized"}}]}}],
 "alintilar": [{{"sonra": section index, "metin": "Turkish rendering of a REAL quote from a period chronicle or letter",
     "kaynak": "author, work"}}],
 "arsiv": [{{"sonra": section index, "arama": "English Wikimedia Commons search query for a period miniature, manuscript page,
     portrait or historic map", "aciklama": "Turkish caption"}}],
 "vurus": [section indices of the 3-5 most dramatic impact moments (charge contact, cannon volley, decisive turn)],
 "karakterler": [{{"id": "short_ascii_id", "ad": "Turkish full name", "unvan": "Turkish title", "kart": "English visual
     description for a portrait: age, face, beard, headwear, clothing colors, armor"}}]  (every person who speaks in the
     dialogues and is NOT already in the character list; use the same id in 'satirlar')
}}
Rules: 1-3 dialogue scenes with 2-4 lines each, between named historical commanders (from the character list, or added in 'karakterler'), placed at
turning points (war council, messenger news, aftermath). Dialogue must not state facts beyond the research notes.
Prefer words recorded in chronicles; otherwise mark 'canlandırma'. 0-3 quotes, ONLY real attested ones (if unsure, give
none). 2-4 archive items. 3-6 acts. Never place additions inside the first 8 sections (the cold open).
Characters: {karakterler}
RESEARCH NOTES:
{olgular}
SECTIONS:
{bolumler}"""

ALINTI_DOGRULA = """Using Google Search, check each numbered item: is the quoted content genuinely attested in the named
source (allowing for translation wording)? Items:
{maddeler}
Return ONLY a JSON list: [{{"no": n, "dogru": true/false, "kaynak": "corrected source attribution if needed"}}]"""


def json_al(metin):
    m = re.search(r"[\[{][\s\S]*[\]}]", metin)
    return json.loads(m.group(0)) if m else None


# ------------------------------------------------------------------ diyalog sesi (karaktere özel Gemini sesi)
def ses_uret(metin, ses, wav):
    if os.environ.get("ANLATIM_SAHTE"):                  # yerel test: sahte ses
        import numpy as np, soundfile as sf
        n = int(len(metin) / 14.0 * 24000); t = np.arange(n) / 24000
        sf.write(wav, (0.3 * np.sin(2 * np.pi * 120 * t)).astype("float32"), 24000); return True
    ak = "/root/.gemini_anahtar"
    if not os.environ.get("GEMINI_API_KEY") and os.path.exists(ak):
        os.environ["GEMINI_API_KEY"] = open(ak).read().strip()
    from pathlib import Path
    from motor.uretim import seslendirme
    uslup = ("Bir tarih filminde 15. yüzyıl Türk komutanı olarak konuş: ağırbaşlı, kararlı, alçak ve gerçekçi; "
             "oyunculuk doğal olsun, abartma; cümleyi bir sahne içinde söylüyormuş gibi.")
    try:
        seslendirme._gemini_istek(metin, ses, uslup, Path(wav)); return os.path.exists(wav)
    except Exception as e:
        yaz("diyalog sesi üretilemedi:", type(e).__name__, str(e)[:160]); return False


# ------------------------------------------------------------------ Wikimedia Commons (yalnız kamu malı/CC0)
def _get(url, zaman=60):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=zaman).read()


def lisans_uygun(meta):
    ad = ((meta.get("LicenseShortName") or {}).get("value") or "").lower()
    lisans = ((meta.get("License") or {}).get("value") or "").lower()
    return ("public domain" in ad or ad.startswith("pd") or "cc0" in ad or lisans.startswith("pd") or lisans == "cc0")


def gorsel_ilgili(yol, aciklama):
    """Gemini: görsel gerçekten bu konuyla ilgili dönem eseri/belgesi mi? (anahtar yoksa ya da hata → kabul)"""
    try:
        govde = {"contents": [{"parts": [
            {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(open(yol, "rb").read()).decode()}},
            {"text": f"Is this image a historical artwork, manuscript page, portrait or historic map suitable to illustrate: "
                     f"'{aciklama}'? It must not be a modern photo, a modern drawing, a video-game image or text-only scan. "
                     "Answer ONLY JSON {\"uygun\": true/false, \"neden\": \"short\"}"}]}],
            "generationConfig": {"responseMimeType": "application/json"}}
        r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{yonetmen.MODEL}:generateContent",
                                   data=json.dumps(govde).encode(),
                                   headers={"Content-Type": "application/json", "x-goog-api-key": yonetmen.anahtar()})
        j = json.loads(urllib.request.urlopen(r, timeout=120).read())
        c = json.loads("".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"]))
        return bool(c.get("uygun")), c.get("neden", "")
    except Exception as e:
        return True, f"denetlenemedi ({type(e).__name__})"


def arsiv_indir(arama, aciklama, hedef):
    q = urllib.parse.urlencode({"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
                                "gsrsearch": f"{arama} filetype:bitmap", "gsrlimit": 12, "prop": "imageinfo",
                                "iiprop": "url|extmetadata|size", "iiurlwidth": 2400})
    try:
        sayfalar = (json.loads(_get("https://commons.wikimedia.org/w/api.php?" + q)).get("query") or {}).get("pages", {})
    except Exception as e:
        yaz("Commons araması başarısız:", type(e).__name__); return None
    adaylar = []
    for p in sorted(sayfalar.values(), key=lambda x: x.get("index", 99)):
        ii = (p.get("imageinfo") or [{}])[0]; meta = ii.get("extmetadata") or {}
        if not lisans_uygun(meta) or min(ii.get("width", 0), ii.get("height", 0)) < 700:
            continue
        sanatci = re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value") or "").strip()[:60]
        tarih = re.sub(r"<[^>]+>", "", (meta.get("DateTimeOriginal") or {}).get("value") or "").strip()[:30]
        adaylar.append({"url": ii.get("thumburl") or ii.get("url"), "sayfa": ii.get("descriptionurl", ""),
                        "baslik": p.get("title", ""), "sanatci": sanatci, "tarih": tarih,
                        "lisans": (meta.get("LicenseShortName") or {}).get("value", "")})
    for a in adaylar[:5]:
        try:
            open(hedef, "wb").write(_get(a["url"], 120))
            from PIL import Image
            Image.open(hedef).convert("RGB").save(hedef, quality=94)
        except Exception:
            continue
        uygun, neden = gorsel_ilgili(hedef, aciklama)
        if uygun:
            return a
        yaz("arşiv adayı reddedildi:", a["baslik"][:60], neden[:80])
    if os.path.exists(hedef):
        os.remove(hedef)
    return None


# ------------------------------------------------------------------ ana akış
def zenginlestir(is_yol, film_yol, md_yol, cikti):
    os.makedirs(cikti, exist_ok=True)
    J, F = json.load(open(is_yol)), json.load(open(film_yol))
    if F.get("zengin"):
        if os.environ.get("ZENGIN_YENIDEN") == "1" and all(os.path.exists(y + ".yedek") for y in (is_yol, film_yol)):
            # film planı temiz hâline döner; önceki turda iş dosyasına eklenen çekimler indisleriyle korunur →
            # üretilmiş kare/klip dosya adları (NN_) çakışmaz, yeniden üretim gerekmez
            # (iş dosyası olduğu gibi kalır: önceki eklemeler aynı indiste, aynı adla yeniden kullanılır)
            shutil.copy(film_yol + ".yedek", film_yol)
            F = json.load(open(film_yol))
            yaz("önceki zenginleştirme geri alındı, yeniden yapılıyor")
        else:
            yaz("bu plan zaten zenginleştirilmiş, atlandı"); return
    else:
        for y in (is_yol, film_yol):                         # geri dönüş için yedek
            shutil.copy(y, y + ".yedek")
    B = F["bolumler"]; konu = F.get("aciklama") or J.get("baslik") or J["ad"]

    def ekle_cekim(c):
        """Aynı adlı çekim zaten varsa (önceki turdan, çıktısı hazır) onun indisini kullan; yoksa sona ekle."""
        for i, x in enumerate(J["cekimler"]):
            if x.get("ad") == c["ad"]:
                return i
        J["cekimler"].append(c); return len(J["cekimler"]) - 1
    kar = {k["id"]: k for k in J.get("karakterler", [])}
    olgular = open(md_yol).read()[:9000] if md_yol and os.path.exists(md_yol) else ""
    ozet = "\n".join(f"{i}. [{b['tip']}] {(b.get('anlatim') or '')[:110]}" for i, b in enumerate(B))
    karl = "; ".join(f"{k['id']} = {k.get('ad', k['id'])}" for k in kar.values())
    try:
        P = json_al(yonetmen.gemini(PLAN.format(konu=konu, karakterler=karl, olgular=olgular, bolumler=ozet), json_mu=False, arama=True)) or {}
    except Exception as e:
        yaz("plan alınamadı, zenginleştirme yok:", type(e).__name__, str(e)[:160]); sys.exit(2)
    json.dump(P, open(os.path.join(cikti, "zengin_plan.json"), "w"), ensure_ascii=False, indent=1)   # inceleme için ham plan
    for k_ in P.get("karakterler") or []:                # planda olmayan konuşan karakterler (kimlik portresi de üretilir)
        if k_.get("id") and k_.get("ad") and k_["id"] not in kar:
            k_ = {"id": k_["id"], "ad": k_["ad"], "unvan": k_.get("unvan", ""), "kart": k_.get("kart", "")}
            kar[k_["id"]] = k_; J.setdefault("karakterler", []).append(k_)

    def kid_bul(x):                                    # Gemini karakteri kimlik yerine adıyla yazabilir
        x = (x or "").strip().lower()
        if x in kar:
            return x
        for k_, v_ in kar.items():
            ad_ = v_.get("ad", "").lower()
            if x and (x == ad_ or x in ad_ or ad_ in x or x.split()[0] == ad_.split()[0]):
                return k_
        return None
    for d in P.get("diyaloglar") or []:
        for s_ in d.get("satirlar", []):
            s_["karakter"] = kid_bul(s_.get("karakter")) or s_.get("karakter")
    n = len(B); ilk = 8
    dogru_yer = lambda i: isinstance(i, int) and ilk <= i < n          # noqa: E731
    ekler = []          # (konum, sıra, [bölümler]) — 'sonra' i → i+1 konumuna eklenir; 'once' i → i konumuna

    # 1) kronik alıntıları: doğrulanmayan atılır
    al = [a for a in (P.get("alintilar") or []) if dogru_yer(a.get("sonra")) and a.get("metin") and a.get("kaynak")]
    if al:
        try:
            d = json_al(yonetmen.gemini(ALINTI_DOGRULA.format(maddeler="\n".join(
                f"{k}. \"{a['metin']}\" — {a['kaynak']}" for k, a in enumerate(al))), json_mu=False, arama=True)) or []
            ok = {int(x["no"]): x for x in d if x.get("dogru")}
            al = [dict(a, kaynak=ok[k].get("kaynak") or a["kaynak"]) for k, a in enumerate(al) if k in ok]
        except Exception:
            al = []
        for a in al:
            ekler.append((a["sonra"] + 1, 2, [{"tip": "alinti", "metin": a["metin"], "kaynak": a["kaynak"],
                                               "anlatim": a["metin"], "alinti": True, "sure": 6}]))
        yaz(f"{len(al)} doğrulanmış kronik alıntısı")

    # 2) diyaloglar: karakter sesi + karşılıklı çekim kareleri + konuşan video işi (iş dosyasının sonuna)
    ses_ata = {}; dsay = 0
    for k, d in enumerate((P.get("diyaloglar") or [])[:3]):
        sat = [s for s in d.get("satirlar", []) if s.get("karakter") in kar and (s.get("metin") or "").strip()][:4]
        if len(sat) < 2 or not dogru_yer(d.get("sonra")):
            yaz(f"diyalog {k} atlandı: {len(sat)} geçerli satır, sonra={d.get('sonra')} "
                f"(karakterler: {[x.get('karakter') for x in d.get('satirlar', [])]})")
            continue
        konusanlar = list(dict.fromkeys(s["karakter"] for s in sat))
        taraf = {kid: ("left third of the frame, facing right" if m % 2 == 0 else "right third of the frame, facing left")
                 for m, kid in enumerate(konusanlar)}
        mekan = d.get("mekan") or "inside a large period military tent, oil lamps, campaign maps on a wooden table"
        # sahne açılışı: iki komutanın birlikte göründüğü kuruluş karesi
        acilis_i = ekle_cekim({"ad": f"dk{k}", "plan": "orta", "sadece_kare": True, "karakterler": konusanlar[:2],
                              "kare_istem": (f"Medium wide shot, {mekan}. " + " ".join(
                                  f"{kar[c]['ad']}: {kar[c].get('kart', '')}." for c in konusanlar[:2]) +
                                  " Tense quiet conversation, warm practical light, deep shadows, " + yonetmen.CEVRE)})
        bol = {"tip": "diyalog", "acilis": f"{acilis_i:02d}_kare.jpg", "satirlar": []}
        for m, s in enumerate(sat):
            kid = s["karakter"]
            if kid not in ses_ata:
                ses_ata[kid] = SESLER[len(ses_ata) % len(SESLER)]
            wav = os.path.join(cikti, f"diyalog_{k}_{m}.wav")
            if not (os.path.exists(wav) or ses_uret(s["metin"].strip(), ses_ata[kid], wav)):
                continue
            ad = f"d{k}_{m}"
            karsi = next((c for c in konusanlar if c != kid), None)
            kare_istem = (f"Cinematic over-the-shoulder close-up, {mekan}. {kar[kid]['ad']} speaking, positioned in the "
                          f"{taraf[kid]}, mouth slightly open mid-sentence, intense restrained expression, eyes on the other man. "
                          f"{kar[kid]['ad']}: {kar[kid].get('kart', '')}. "
                          + (f"Out-of-focus shoulder and back of the head of {kar[karsi]['ad']} in the foreground. " if karsi else "")
                          + "Shallow depth of field, warm lamp light on the face, deep shadows, 35mm film still.")
            ci = ekle_cekim({"ad": ad, "plan": "yakin", "karakterler": [kid], "kare_istem": kare_istem, "konusma": wav,
                                  "istem": (f"{kar[kid]['ad']} speaks with restrained intensity, natural lip movement, subtle head "
                                            "and hand gestures, natural blinking, flickering lamp light, slight handheld camera, "
                                            "live-action historical film, 35mm film look.")})
            bol["satirlar"].append({"dosya": ad, "kare": f"{ci:02d}_kare.jpg", "ses": wav,
                                    "metin": s["metin"].strip(), "karakter": kar[kid]["ad"],
                                    "canlandirma": not s.get("dayanak") or "canland" in s.get("dayanak", "").lower(),
                                    "dayanak": s.get("dayanak", "")})
        if len(bol["satirlar"]) >= 2:
            ekler.append((d["sonra"] + 1, 1, [bol])); dsay += 1
    yaz(f"{dsay} diyalog sahnesi, sesler: {ses_ata}")

    # 3) arşiv görselleri (kamu malı)
    asay = 0
    for k, a in enumerate((P.get("arsiv") or [])[:4]):
        if not dogru_yer(a.get("sonra")) or not a.get("arama"):
            continue
        hedef = os.path.join(cikti, f"arsiv_{k}.jpg")
        bilgi = arsiv_indir(a["arama"], a.get("aciklama", ""), hedef)
        if not bilgi:
            continue
        kunye = " · ".join(x for x in (a.get("aciklama", ""), bilgi["sanatci"], bilgi["tarih"]) if x)
        ekler.append((a["sonra"] + 1, 3, [{"tip": "arsiv", "gorsel": os.path.basename(hedef), "kunye": kunye[:120],
                                           "lisans": "Kamu malı · Wikimedia Commons", "sure": 6, "anlatim": ""}]))
        F.setdefault("arsiv_kaynaklari", []).append({"dosya": os.path.basename(hedef), "sayfa": bilgi["sayfa"],
                                                     "lisans": bilgi["lisans"], "baslik": bilgi["baslik"]})
        asay += 1
    yaz(f"{asay} arşiv görseli (kamu malı)")

    # 4) gerçek arazi uçuşu
    ko = P.get("konum") or {}
    if isinstance(ko.get("lat"), (int, float)) and isinstance(ko.get("lon"), (int, float)):
        yer = P.get("arazi_sonra") if dogru_yer(P.get("arazi_sonra")) else ilk
        spec = {"konum": ko, "isaretler": (P.get("isaretler") or [])[:8], "baslik": ko.get("ad", "")}
        # gerçek coğrafya → gerçekçi kare (ön çekim) → Wan dron çekimi; olmazsa kurgu 3B uçuşu çizer
        ekle_cekim({"ad": "arazi", "plan": "genis", "arazi": spec,
                              "istem": ("Slow cinematic aerial drone flight forward over the mountain valley, gentle descent, "
                                        "steady gimbal, real landscape, drifting light haze, cloud shadows moving slowly across the "
                                        "hills, the river glinting in the sun. Camera: slow aerial push forward. Live-action "
                                        "documentary aerial footage, 35mm film look, natural colors.")})
        ekler.append((yer + 1, 0, [{"tip": "arazi", "dosya": "arazi", **spec, "sure": 7, "anlatim": ""}]))
        yaz("arazi uçuşu:", ko)

    # 5) perde (bölüm) kartları
    perde = sorted({p["once"]: p for p in (P.get("perdeler") or []) if dogru_yer(p.get("once")) and p.get("baslik")}.values(),
                   key=lambda p: p["once"])[:6]
    for m, p in enumerate(perde):
        ekler.append((p["once"], -1, [{"tip": "bolum", "no": ROMA[m], "baslik": p["baslik"], "sure": 3.5, "anlatim": ""}]))

    # 6) vuruş anları (kurgu: önce sessizlik, sonra derin vuruş)
    for i in (P.get("vurus") or [])[:5]:
        if dogru_yer(i):
            B[i]["vurus"] = True

    # yerleştirme: sondan başa (indisler kaymasın); aynı konumda sıra değeri küçük olan önce
    for konum, _, yeni in sorted(ekler, key=lambda x: (-x[0], -x[1])):
        B[konum:konum] = yeni
    F["bolumler"] = B; F["zengin"] = {"diyalog": dsay, "arsiv": asay, "alinti": len(al), "perde": len(perde),
                                      "sesler": ses_ata}
    json.dump(J, open(is_yol, "w"), ensure_ascii=False, indent=1)
    json.dump(F, open(film_yol, "w"), ensure_ascii=False, indent=1)
    yaz("TAMAM", json.dumps(F["zengin"], ensure_ascii=False), f"bölüm {n} → {len(B)}, çekim {len(J['cekimler'])}")


if __name__ == "__main__":
    zenginlestir(*sys.argv[1:5])
