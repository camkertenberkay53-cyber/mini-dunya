"""YAPAY ZEKÂ YÖNETMEN: konu → araştırma → senaryo → çekim listesi → motor işi + film planı (+ bilgi ekranları).

1. Konu: verilmezse kanalın konu havuzundan (konu_havuzu.yaml yıldönümleri) yaklaşan ve daha önce çekilmemiş savaş.
2. Araştırma: Gemini + Google Arama dayanağı → doğrulanmış olgu listesi (tarih, yer, komutanlar, safhalar, tahmini sayılar).
3. Senaryo + çekim listesi: Gemini, yalnız bu olgulardan; JSON şemasıyla.
4. Kurallar (kodla zorlanır; LLM'e güvenilmez):
   - Kanca: ilk ~60 sn yalnız savaş görüntüsü (bilgi ekranı yok); film savaşla açılır.
   - Plan ritmi: aynı plan türü 3 kez üst üste gelmez (genis/orta/yakin dönüşümlü); düello = yakın+devam+geniş.
   - Süreklilik: karakter ve mekân KARTLARI ilgili her istemin içine kodla eklenir (aynı kıyafet, aynı arazi).
   - Çevre: boş ova yasak; her kare için ön/orta/arka plan zenginliği istenir.
   - Bilgi ekranı ≤ %10; her önemli karakterin İLK görünüşüne alt yazı (ad + unvan).
   - Kapasite: video klip sayısı MAX_VIDEO_KLIP ile sınırlı; kalan görsel anlar 'canlı kare' (ucuz, 2.5D hareket).
   - Kahraman çekim (Gemini Omni) en çok MAX_KAHRAMAN; önce kanca ve doruk anları.
Kullanım: python ai_motor/yonetmen.py ["Konu"]   →  ai_motor/isler/<ad>.json, ai_motor/isler/film/<ad>.json"""
import datetime, json, os, re, sys, time, urllib.error, urllib.request

BURASI = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.dirname(BURASI)
HEDEF_DK = float(os.environ.get("HEDEF_DK", "12"))
MAX_VIDEO_KLIP = int(os.environ.get("MAX_VIDEO_KLIP", "45"))
KISA = os.environ.get("KISA") == "1"                 # Shorts modu: ~45 sn, dikey 9:16, bilgi/harita yok
MAX_KAHRAMAN = int(os.environ.get("MAX_KAHRAMAN", "11"))
MODEL = os.environ.get("YONETMEN_MODEL", "gemini-flash-latest")
# aşırı yükte (503) sırayla denenecek yedek modeller
YEDEK_MODELLER = [m for m in os.environ.get("YONETMEN_YEDEK", "gemini-pro-latest,gemini-flash-lite-latest").split(",") if m]
PLAN_ON = {"genis": "Wide establishing shot", "hava": "Aerial drone shot", "orta": "Medium shot",
           "yakin": "Close-up shot", "detay": "Extreme close-up detail shot"}
CEVRE = "layered composition with rich foreground, midground and background detail, never an empty plain"


def anahtar():
    a = os.environ.get("GEMINI_API_KEY")
    if not a and os.path.exists("/root/.gemini_anahtar"):
        a = open("/root/.gemini_anahtar").read().strip()
    if not a:
        sys.exit("GEMINI_API_KEY yok")
    return a


KAYNAKLAR = []   # araştırma ve doğrulamada Google Arama dayanakları (video açıklamasına)


def gemini(istem, json_mu=True, arama=False):
    govde = {"contents": [{"parts": [{"text": istem}]}], "generationConfig": {"temperature": 0.6}}
    if arama:
        govde["tools"] = [{"google_search": {}}]
    elif json_mu:
        govde["generationConfig"]["responseMimeType"] = "application/json"
    son = None
    modeller = [MODEL] + [m for m in YEDEK_MODELLER if m != MODEL]
    for deneme in range(10):
        model = modeller[min(len(modeller) - 1, deneme // 2)]   # noqa   # her model 2 kez; ısrarlı aşırı yükte sıradaki modele           # 503 (aşırı yük) / 429 / 500 / ağ kopması → bekleyip yeniden dene (10 sn … ~5 dk)
        try:
            r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                                       data=json.dumps(govde).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": anahtar()})
            j = json.loads(urllib.request.urlopen(r, timeout=300).read())
            if not (j.get("candidates") or [{}])[0].get("content"):
                raise RuntimeError("boş yanıt")
            break
        except urllib.error.HTTPError as e:
            if e.code not in (404, 429, 500, 502, 503, 504) or (e.code == 404 and model == MODEL):
                raise
            son = e
        except (urllib.error.URLError, TimeoutError, ConnectionError, RuntimeError) as e:
            son = e
        if isinstance(son, urllib.error.HTTPError) and son.code == 404:      # model yok/kalkmış → beklemeden sıradakine
            modeller = [m for m in modeller if m != model] or modeller
            print(f"Gemini modeli bulunamadı [{model}] → yedek modele geçiliyor", flush=True)
            continue
        bekle = min(120, 10 * 2 ** (deneme % 4))
        print(f"Gemini geçici hata [{model}] ({son}); {bekle} sn sonra yeniden ({deneme + 1}/10)", flush=True)
        time.sleep(bekle)
    else:
        raise RuntimeError(f"Gemini 10 denemede yanıt vermedi: {son}")
    metin = "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"])
    if arama:                                   # Google Arama dayanakları → açıklama için kaynak listesi
        for c in (j["candidates"][0].get("groundingMetadata") or {}).get("groundingChunks", []):
            w = c.get("web") or {}
            if w.get("uri") and w.get("title") and w["title"] not in {k["baslik"] for k in KAYNAKLAR}:
                KAYNAKLAR.append({"baslik": w["title"], "uri": w["uri"]})
    if not json_mu:
        return metin
    metin = re.sub(r"^```(?:json)?\s*|\s*```$", "", metin.strip())
    return json.loads(metin)


def slug(s):
    t = s.lower().translate(str.maketrans("çğıöşüâî", "cgiosuai"))
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")[:40]


def harita_verisi(konu):
    """Kanalın doğrulanmış taktik harita verisi (motor/uretim/pilotlar/*/konu.json 'harita') varsa yolu ve evreleri."""
    import glob
    anahtar = slug(konu).split("_")[0]
    for yol in glob.glob(os.path.join(REPO, "motor", "uretim", "pilotlar", "*", "konu.json")):
        if anahtar and anahtar in slug(os.path.basename(os.path.dirname(yol))):
            v = json.load(open(yol)).get("harita")
            if v and v.get("evreler"):
                return os.path.relpath(yol, REPO), [(e["id"], e.get("baslik", ""), e.get("alt_baslik", "")) for e in v["evreler"]]
    return None, []


def konu_sec():
    import yaml
    y = yaml.safe_load(open(os.path.join(REPO, "konu_havuzu.yaml")))
    bugun = datetime.date.today(); adaylar = []
    for konu, t in (y.get("yildonumleri") or {}).items():
        if not re.search(r"muharebe|savaş|kuşatma|fethi", konu, re.I):
            continue
        if os.path.exists(os.path.join(BURASI, "isler", "film", slug(konu) + ".json")):
            continue                                           # daha önce çekildi
        ay, gun = [int(x) for x in t.split()[0].split("-")]
        d = datetime.date(bugun.year, ay, gun)
        if d < bugun:
            d = datetime.date(bugun.year + 1, ay, gun)
        adaylar.append(((d - bugun).days, konu))
    return sorted(adaylar)[0][1] if adaylar else sys.exit("konu havuzunda çekilmemiş savaş kalmadı")


ARASTIRMA = """Research the historical battle "{konu}" using reliable sources. Write a concise FACT SHEET in English:
date, exact place and terrain (hills, rivers, fortresses, forests nearby), the two sides and commanders (with titles and
years of rule), causes, army compositions and the range of modern historians' size estimates (say they are estimates),
the phases of the battle in order with tactics and movements, decisive moments, outcome and consequences, period-accurate
armor/weapons/banners of each side. Only well-established facts; mark disputed points as disputed."""

SENARYO = """You are the director and head writer of a Turkish history YouTube channel making a cinematic, live-action-looking
documentary (NOT a video game look) about "{konu}". Use ONLY these facts:
{olgular}

Write about {sn} sections (~{dk:.0f} minutes total). Narration is TURKISH, documentary style, vivid but accurate, max 24 words
per section. Structure: COLD OPEN battle hook (first 8-10 sections pure battle action, no info screens) → title →
background/causes → armies → battle phases with tactics → decisive moment → outcome/legacy. Use open loops.
Return ONLY JSON:
{{"baslik":"Turkish film title","shorts_baslik":"short Turkish title","tarih_yer":"e.g. 11 Ağustos 1473 · Erzincan",
 "karakterler":[{{"id":"fatih","ad":"Fatih Sultan Mehmed","unvan":"Osmanlı Padişahı (1451–1481)","kart":"English visual description: age, face, beard, clothing, colors, armor, headwear"}}],
 "mekanlar":[{{"id":"vadi","kart":"English description of the terrain with fortress/forest/river/rocks, season, weather (clear daylight)"}}],
 "ordular":[{{"ad":"side name in Turkish","komutan":"...","asker":[min,max],"notlar":["3 short Turkish notes"]}}],
 "bolumler":[{{"tip":"klip|kare|bilgi|harita","anlatim":"Turkish narration or empty","ton":"gergin|destansi|huzunlu|sakin|merak|zafer",
   "sahne_turu":"one of: {sahne_turleri}",
   "plan":"genis|hava|orta|yakin|detay","mekan":"mekan id","karakterler":["ids visible"],
   "gorsel":"English: exactly what the camera sees (period-accurate details)",
   "hareket":"English: what MOVES in the shot — people, horses, banners, dust, smoke — with speed and direction (empty for kare)",
   "kamera":"one of: slow push in|pull back|pan left|pan right|tracking shot alongside|crane up|low-angle handheld|orbit|fixed camera",
   "kahraman":true/false, "devam":true/false, "bilgi":"baslik|ordu|null", "evreler":["map phase ids, only for harita"]}}]}}
{harita_notu}
{kisa_notu}
SCALE & REALISM: armies were tens of thousands strong — in every 'genis'/'hava' battle shot, 'gorsel' must state the
scale ("thousands of riders stretching to the horizon", "dense formations filling the valley") and place the mass in the
mid/background (crowds look real at distance); close shots show 2-6 people with real dirt, sweat and worn gear.
Rules: 'klip' = moving video shot (battle, charges, duels, cannons); 'kare' = still cinematic photograph for calmer moments
(maps of terrain, portraits, aftermath, camps); 'bilgi' only for the title card and the army comparison (max 2-3 total).
Alternate shot sizes; include at least one 1-vs-1 duel as a LONG CONTINUOUS TAKE: 3-4 consecutive 'yakin' klip sections
(all but the first have devam=true; each continues the action of the previous one) followed by a 'genis' klip.
Use the same long-take technique (2-3 devam sections) for one cavalry charge tracked by the camera. kahraman=true only for the most spectacular moments a viewer must not miss."""


KAMERA = json.load(open(os.path.join(BURASI, "kutuphane", "kamera.json"), encoding="utf-8"))


def kamera_sec(b):
    """Sahne türüne göre (hareket, mercek, süre). Tür yoksa yönetmenin yazdığı kamera kalır."""
    k = KAMERA.get(b.get("sahne_turu"))
    return (k["kamera"], k["mercek"], sum(k["sure"]) / 2) if k else (b.get("kamera") or "slow cinematic push in", "35mm", 5)


def derle(K, konu, ad):
    kart_k = {k["id"]: k for k in K.get("karakterler", [])}
    kart_m = {m["id"]: m["kart"] for m in K.get("mekanlar", [])}
    harita_yol, evreler = harita_verisi(konu)
    gecerli = {e[0] for e in evreler}
    B = []
    for b in K["bolumler"]:
        if b.get("tip") == "harita":
            ev = [e for e in (b.get("evreler") or []) if e in gecerli]
            if not (harita_yol and ev):
                b["tip"] = "kare"; b["plan"] = "hava"           # doğrulanmış harita yoksa havadan arazi karesi
            else:
                b["evreler"] = ev[:2]
        if KISA and b.get("tip") in ("bilgi", "harita"):
            continue                                            # Shorts: bilgi ekranı/harita yok
        if b.get("tip") in ("klip", "kare", "bilgi", "harita"):
            B.append(b)
    # kanca: ilk 8 bölümde bilgi yok (bilgi ekranları sona/araya taşınır)
    ilk, kalan = [b for b in B[:8] if b["tip"] not in ("bilgi", "harita")], [b for b in B[:8] if b["tip"] in ("bilgi", "harita")] + B[8:]
    B = ilk + kalan
    # bilgi ≤ %10
    bilgi_say = 0; tavan = max(2, len(B) // 10); B2 = []
    for b in B:
        if b["tip"] == "bilgi":
            bilgi_say += 1
            if bilgi_say > tavan:
                b["tip"] = "kare"
        B2.append(b)
    B = B2
    # plan ritmi: 3 aynı plan üst üste → ortadakini değiştir
    for i in range(2, len(B)):
        if B[i]["tip"] not in ("bilgi", "harita") and B[i].get("plan") == B[i - 1].get("plan") == B[i - 2].get("plan") and not B[i].get("devam"):
            B[i]["plan"] = "orta" if B[i].get("plan") in ("genis", "hava") else "genis"
    # kapasite: video klip sayısı sınırı (kanca ve kahraman öncelikli kalır)
    klipler = [i for i, b in enumerate(B) if b["tip"] == "klip"]
    if len(klipler) > MAX_VIDEO_KLIP:
        oncelik = sorted(klipler, key=lambda i: (not (i < 10 or B[i].get("kahraman") or B[i].get("devam")), i))
        for i in oncelik[MAX_VIDEO_KLIP:]:
            if not B[i].get("devam"):
                B[i]["tip"] = "kare"
    # kahraman sınırı
    k_say = 0
    for i, b in enumerate(B):
        if b.get("kahraman") and b["tip"] == "klip":
            k_say += 1
            if k_say > MAX_KAHRAMAN:
                b["kahraman"] = False

    cekimler, bolumler, gorulen = [], [], set()
    harita_zemin = None
    if any(b["tip"] == "harita" for b in B):
        # haritanın zemini: savaş alanının fotoğraf gerçekliğinde kuşbakışı görüntüsü (tek kare, tüm harita bölümlerinde)
        ana_mekan = next(iter(kart_m.values()), "")
        cekimler.append({"ad": "harita_zemin", "sadece_kare": True,
                         "kare_istem": ("Straight top-down orthographic satellite-style aerial photograph of the battlefield terrain, "
                                        f"{ana_mekan}, realistic relief with hills, valleys, a river, forests, dirt roads, small villages, "
                                        "late summer colors, soft long shadows, no people, no armies, no text, no labels, ultra detailed")})
        harita_zemin = f"{len(cekimler) - 1:02d}_kare.jpg"
    for i, b in enumerate(B):
        anl = (b.get("anlatim") or "").strip()
        if b["tip"] == "bilgi":
            spec = os.path.join("ai_motor", "isler", "bilgi", f"{ad}_{b.get('bilgi') or 'baslik'}.json")
            bolumler.append({"tip": "bilgi", "spec": spec, "sure": 6 if b.get("bilgi") != "ordu" else 9, "anlatim": anl,
                             "zemin": "00_kare.jpg"})
            continue
        if b["tip"] == "harita":
            bolumler.append({"tip": "harita", "konu": harita_yol, "evreler": b["evreler"], "sure": 8, "anlatim": anl,
                             "zemin": harita_zemin})
            continue
        isim = f"s{i:03d}"
        kartlar = " ".join(f"{kart_k[c]['ad']}: {kart_k[c]['kart']}." for c in b.get("karakterler", []) if c in kart_k)
        mekan = kart_m.get(b.get("mekan"), "")
        kare_istem = (("Vertical 9:16 portrait framing, subject centered, " if KISA else "") +
                      f"{PLAN_ON.get(b.get('plan'), 'Medium shot')} in clear natural daylight, {b.get('gorsel', '')}. "
                      f"Setting: {mekan}. {kartlar} {CEVRE}. Shot on {kamera_sec(b)[1]} lens.").strip()
        c = {"ad": isim, "plan": "genis" if b.get("plan") == "hava" else b.get("plan", "orta"), "kare_istem": kare_istem,
             # Wan I2V: görüntü sahneyi zaten tanımlar → istem önce HAREKET + KAMERA, sonra kısa sahne özeti ve sinematik etiketler
             "istem": (f"{b.get('hareket') or 'subtle natural motion of people, cloth and dust'}. "
                       f"Camera: {kamera_sec(b)[0]}. {b.get('gorsel', '')[:220]}. "
                       "Real-time natural speed, realistic motion blur, natural daylight, live-action historical epic film, "
                       "35mm film look, subtle film grain, crisp detail.")}
        if b.get("karakterler"):
            c["karakterler"] = [x for x in b["karakterler"] if x in kart_k]   # ön çekim: kimlik uyarlama (referans portre)
        if b["tip"] == "kare":
            c["sadece_kare"] = True
        if b.get("devam") and cekimler and not cekimler[-1].get("sadece_kare"):
            c.pop("kare_istem"); c["girdi"] = "ONCEKI_SON_KARE"
        if b.get("kahraman"):
            c["kahraman"] = True
        cekimler.append(c)
        bol = {"tip": b["tip"], "anlatim": anl, "ton": b.get("ton", "")}
        if b["tip"] == "klip":
            bol["dosya"] = isim
        else:
            bol.update({"kare": f"{len(cekimler) - 1:02d}_kare.jpg", "sure": min(kamera_sec(b)[2], 7), "hareket": ["ic", "sag", "dis", "sol"][i % 4]})
        yeni = [kart_k[x] for x in b.get("karakterler", []) if x in kart_k and x not in gorulen]
        if yeni and b["tip"] == "klip":
            bol["alt_yazi"] = {"ad": yeni[0]["ad"], "unvan": yeni[0].get("unvan", "")}; gorulen.add(yeni[0]["id"])
        bolumler.append(bol)

    is_ = {"ad": ad, "baslik": K.get("baslik", konu), "cozunurluk": "704*1280" if KISA else "1280*704", "dikey": KISA, "secim": "akilli",
           "negatif": ("CGI, 3d render, strategy video game, unreal engine, plastic armor, clean pristine costumes, "
                       "sliding horses, floating feet, repetitive identical soldiers, duplicated crowd, "
                       "modern clothing, cars, glass buildings, text, watermark, logo, cartoon, anime, video game render, "
                       "plastic look, blurry, deformed hands, extra limbs, morphing, duplicate faces, low quality, static image, "
                       "yellow tint, sepia, orange haze, fog, washed out, low contrast, empty plain"),
           "karakterler": [{"id": k["id"], "ad": k.get("ad", k["id"]), "kart": k.get("kart", "")} for k in K.get("karakterler", [])],
           "cekimler": cekimler}
    # kare dosya adları motorun sırasıyla (çekim indeksi) eşleşir
    film = {"ad": ad, "aciklama": K.get("baslik", konu), "shorts_baslik": K.get("shorts_baslik", ""),
            "muzik_istemi": "epic cinematic historical battle score, orchestral, deep war drums, low brass, strings ostinato, "
                            "ney flute, distant choir, dark tension rising to a powerful climax, instrumental",
            "muzik_db": -14, "duck_db": -10, "bolumler": bolumler}
    bilgi_dir = os.path.join(BURASI, "isler", "bilgi"); os.makedirs(bilgi_dir, exist_ok=True)
    tarih = K.get("tarih_yer", "")
    json.dump({"sablon": "baslik", "sure": 6, "ust": tarih.split("·")[0].strip(), "baslik": K.get("baslik", konu),
               "alt": tarih.split("·")[1].strip() if "·" in tarih else ""},
              open(os.path.join(bilgi_dir, f"{ad}_baslik.json"), "w"), ensure_ascii=False, indent=1)
    if K.get("ordular"):
        renk = [[0.78, 0.3, 0.3], [0.42, 0.66, 0.52]]
        json.dump({"sablon": "ordu", "sure": 9, "baslik": "İki Ordu",
                   "taraflar": [dict(o, renk=renk[k % 2]) for k, o in enumerate(K["ordular"][:2])],
                   "kaynak": "Asker sayıları tarihçilerin tahmin aralıklarıdır; kaynaklarda farklı rakamlar geçer."},
                  open(os.path.join(bilgi_dir, f"{ad}_ordu.json"), "w"), ensure_ascii=False, indent=1)
    return is_, film


DOGRULA = """Fact-check this Turkish narration of a documentary about "{konu}" using Google Search. For EACH numbered line,
decide if it is historically accurate. Fix only real errors or unsupported claims (wrong dates, names, kinship, invented
numbers stated as certain → add 'tahminen' or remove the number). Keep the style, Turkish, max 24 words, same meaning.
Lines:
{satirlar}
Return ONLY a JSON list of corrections: [{{"no": n, "yeni": "corrected Turkish line", "neden": "short reason"}}] ([] if all fine)."""



DOKTOR = """You are a senior script editor for top history-documentary YouTube channels. Improve ONLY the Turkish
'anlatim' lines of this script for audience retention WITHOUT changing any fact, number, name or date and without adding
new facts. Apply: (1) the opening drops the viewer into a tense moment and delays context (no 'bu videoda' / no greeting);
(2) a re-hook / open loop roughly every 8-10 sections ("ama asıl sürpriz henüz gelmemişti" style, varied, never cliché
repetition); (3) concrete sensory details over abstract statements; (4) each line speakable in about 5-6 seconds
(max {kel} words), natural spoken Turkish, no listy phrasing; (5) disputed numbers phrased as estimates; (6) a strong
closing line. Keep empty lines empty. Also set "ton" for each section (gergin|destansi|huzunlu|sakin|merak|zafer).
Return ONLY JSON: {{"satirlar":[{{"no":index,"anlatim":"...","ton":"..."}}]}} for ALL sections in order.
SCRIPT:
{satirlar}"""


def doktor(K):
    """Senaryo doktoru: izleyici tutma (kanca, yeniden kanca, açık döngü, tempo) için anlatımı cilalar; olgu değişmez.
    Ardından dogrula() yine çalışır → cilalanmış metin de kaynaklarla denetlenir."""
    B = K.get("bolumler", [])
    try:
        sat = "\n".join(f"{i}. [{b.get('tip')}/{b.get('plan', '')}] {b.get('anlatim') or ''}" for i, b in enumerate(B))
        cevap = gemini(DOKTOR.format(satirlar=sat, kel=14 if KISA else 24))
        n = 0
        for x in cevap.get("satirlar", []):
            i = int(x.get("no", -1))
            if 0 <= i < len(B):
                if (B[i].get("anlatim") or "").strip() and (x.get("anlatim") or "").strip():
                    B[i]["anlatim"] = x["anlatim"].strip(); n += 1
                if x.get("ton"):
                    B[i]["ton"] = x["ton"]
        print(f"DOKTOR: {n} anlatım satırı cilalandı", flush=True)
    except Exception as e:
        print("DOKTOR çalışmadı (senaryo olduğu gibi):", type(e).__name__, str(e)[:160], flush=True)
    return K

def dogrula(K, konu):
    """Doğrulama turu: her anlatım cümlesi Google Arama dayanaklı Gemini ile kontrol edilir; yalnız hatalı olanlar düzeltilir."""
    B = K.get("bolumler", [])
    sat = [(i, b["anlatim"]) for i, b in enumerate(B) if (b.get("anlatim") or "").strip()]
    duzeltmeler = []
    for k in range(0, len(sat), 30):
        parca = sat[k:k + 30]
        try:
            m = gemini(DOGRULA.format(konu=konu, satirlar="\n".join(f"{i}: {t}" for i, t in parca)), json_mu=False, arama=True)
            m = re.sub(r"^[\s\S]*?(\[[\s\S]*\])[\s\S]*$", r"\1", m.strip())
            for d in json.loads(m):
                i = int(d["no"])
                if 0 <= i < len(B) and d.get("yeni"):
                    duzeltmeler.append({"no": i, "eski": B[i]["anlatim"], "yeni": d["yeni"], "neden": d.get("neden", "")})
                    B[i]["anlatim"] = d["yeni"]
        except Exception as e:
            print("doğrulama parçası atlandı:", type(e).__name__, str(e)[:120], flush=True)
    K["dogrulama"] = duzeltmeler
    print(f"DOGRULAMA: {len(duzeltmeler)} cümle düzeltildi", flush=True)
    for d in duzeltmeler[:12]:
        print(f"  [{d['no']}] {d['eski'][:70]} → {d['yeni'][:70]} ({d['neden'][:60]})", flush=True)
    return K


def dersler():
    """Kanalın hata defteri (kutuphane/dersler.json): her senaryo isteminin sonuna eklenir ki aynı hata tekrarlanmasın."""
    D = json.load(open(os.path.join(BURASI, "kutuphane", "dersler.json"), encoding="utf-8"))
    return "\n\nLESSONS FROM OUR EARLIER FILMS (mandatory, they override anything above that conflicts):\n" + "\n".join(f"- {x}" for a in ("metin", "bilgi_ekrani", "goruntu") for x in D[a])


def main():
    konu = sys.argv[1] if len(sys.argv) > 1 else konu_sec()
    ad = slug(konu) + ("_shorts" if KISA else "")
    print("KONU:", konu, "(SHORTS 9:16)" if KISA else "", flush=True)
    olgular = gemini(ARASTIRMA.format(konu=konu), json_mu=False, arama=True)
    os.makedirs(os.path.join(BURASI, "isler", "arastirma"), exist_ok=True)
    open(os.path.join(BURASI, "isler", "arastirma", ad + ".md"), "w").write(olgular)
    sn = int(HEDEF_DK * 60 / 6.5)
    _, ev = harita_verisi(konu)
    notu = ("Verified tactical MAP phases are available; use 'tip':'harita' sections (4-6 total, during the battle phases) "
            "with 'evreler' chosen from: " + "; ".join(f"{i}={b} ({a})" for i, b, a in ev)) if ev else \
           "No verified map data: do not use 'harita' sections."
    kisa = ""
    if KISA:                                   # YouTube Shorts: ~45 sn dikey, tek nefeste izlenen sinematik an
        sn, notu = int(os.environ.get("KISA_BOLUM", "8")), "No 'harita' and no 'bilgi' sections."
        kisa = ("THIS IS A 45-SECOND VERTICAL (9:16) YOUTUBE SHORT, NOT THE FULL FILM. Exactly {n} sections, about 5-6 seconds each. "
                "Section 1 is the single most spectacular battle moment with a hook narration (a shocking fact or a question) "
                "in the first 3 seconds. Mostly 'klip' (at most 2 'kare'), shot sizes 'orta'/'yakin'/'genis' framed for a tall "
                "vertical screen (subject centered, strong foreground). Narration max 14 words per section, fast and punchy. "
                "The last section ends with a strong line that makes viewers want the full documentary. "
                "Ignore the duel/charge long-take rule below except for at most one 2-section devam pair.").format(n=sn)
    K = gemini(SENARYO.format(konu=konu, olgular=olgular[:12000], sn=sn, dk=HEDEF_DK, harita_notu=notu, kisa_notu=kisa, sahne_turleri="|".join(KAMERA)) + dersler())
    K = doktor(K)
    K = dogrula(K, konu)
    is_, film = derle(K, konu, ad)
    json.dump(K.get("dogrulama", []), open(os.path.join(BURASI, "isler", "arastirma", ad + "_dogrulama.json"), "w"), ensure_ascii=False, indent=1)
    json.dump(is_, open(os.path.join(BURASI, "isler", ad + ".json"), "w"), ensure_ascii=False, indent=1)
    film["kaynaklar"] = KAYNAKLAR[:15]
    json.dump(film, open(os.path.join(BURASI, "isler", "film", ad + ".json"), "w"), ensure_ascii=False, indent=1)
    with open(os.path.join(BURASI, "isler", "arastirma", ad + "_kaynaklar.txt"), "w") as f:   # video açıklamasına
        f.write("Kaynaklar:\n" + "".join(f"- {k['baslik']}\n" for k in KAYNAKLAR[:15]))   # (arama bağlantıları geçici: yalnız site adı)
    v = sum(1 for c in is_["cekimler"] if not c.get("sadece_kare"))
    print(f"YONETMEN_TAMAM {ad}: {len(film['bolumler'])} bölüm, {v} video klip, "
          f"{len(is_['cekimler']) - v} canlı kare, {sum(1 for c in is_['cekimler'] if c.get('kahraman'))} kahraman", flush=True)


if __name__ == "__main__":
    main()
