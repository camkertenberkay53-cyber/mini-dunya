"""Kütüphane toplayıcı (GitHub Actions'ta çalışır): bir grubu indirir, katalog yazar.
Kaynaklar: Poly Haven (CC0), ambientCG (CC0), Sketchfab (yalnız CC0 ve CC-BY — ticari kullanım serbest; künye kaydedilir).
Kullanım: python topla.py GRUP CIKTI_KLASORU"""
import io, json, os, sys, time, urllib.parse, urllib.request, zipfile

GRUP, CIKTI = sys.argv[1], sys.argv[2]
G = json.load(open(os.path.join(os.path.dirname(__file__), "gruplar.json")))[GRUP]
UA = {"User-Agent": "mini-dunya-kutuphane (github.com/camkertenberkay53-cyber/mini-dunya)"}
SF = os.environ.get("SKETCHFAB", "")
SINIR_GB = float(os.environ.get("SINIR_GB", "9"))
SURE_SN = float(os.environ.get("SURE_DK", "200")) * 60   # süre bütçesi: aşılınca indirme durur, eldekiler yüklenir
BASLA = time.time()
os.makedirs(CIKTI, exist_ok=True)
KATALOG, HATA = [], []
ATLA = set(json.load(open(os.environ["ATLA"]))) if os.environ.get("ATLA") and os.path.exists(os.environ["ATLA"]) else set()
KOTA = {"ardisik": 0, "doldu": False}


class KotaDoldu(Exception):
    pass


def al(url, baslik=None, deneme=4):
    for i in range(deneme):
        try:
            h = dict(UA); h.update(baslik or {})
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=300) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 429 and "/download" in url:
                raise KotaDoldu()
            if e.code == 429:
                bekle = int(e.headers.get("Retry-After") or 0) or 20 * (i + 1)
                print(f"  429 hız sınırı, {min(bekle, 300)} sn bekleniyor", flush=True)
                time.sleep(min(bekle, 300)); continue
            if e.code in (401, 403, 404):
                raise
            time.sleep(5 * (i + 1))
        except Exception:  # noqa: BLE001
            time.sleep(5 * (i + 1))
    raise RuntimeError("indirilemedi: " + url[:120])


def jal(url, baslik=None):
    return json.loads(al(url, baslik))


def yaz(yol, veri):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    open(yol, "wb").write(veri)


def boyut_gb():
    t = 0
    for k, _, ds in os.walk(CIKTI):
        for d in ds:
            t += os.path.getsize(os.path.join(k, d))
    return t / 1e9


def dolu():
    if KOTA["doldu"]:
        return True
    if time.time() - BASLA > SURE_SN:
        print("süre bütçesi doldu"); return True
    return boyut_gb() > SINIR_GB


# ------------------------------------------------------------------ Poly Haven
def polyhaven():
    API = "https://api.polyhaven.com"
    tur, coz = G["tur"], G["coz"]
    liste = jal(f"{API}/assets?t={tur}")
    kats = set(G.get("kategoriler") or [])
    ids = [k for k, v in liste.items() if not kats or kats & set(v.get("categories", []))]
    ids.sort(key=lambda k: -liste[k].get("download_count", 0))
    print(f"polyhaven {tur}: {len(ids)} varlık")
    for k in ids:
        if dolu(): print("boyut sınırı"); break
        try:
            f = jal(f"{API}/files/{k}"); dosyalar = []
            if tur == "hdris":
                d = f["hdri"][coz if coz in f["hdri"] else sorted(f["hdri"])[0]]["hdr"]
                yaz(f"{CIKTI}/{k}/{k}.hdr", al(d["url"])); dosyalar.append(f"{k}.hdr")
            elif tur == "textures":
                for anahtar, ad in (("Diffuse", "diff"), ("nor_gl", "nor_gl"), ("arm", "arm"), ("Displacement", "disp"), ("Rough", "rough")):
                    if anahtar in f:
                        c = coz if coz in f[anahtar] else sorted(f[anahtar])[0]
                        bic = "jpg" if "jpg" in f[anahtar][c] else ("png" if "png" in f[anahtar][c] else None)
                        if bic:
                            yaz(f"{CIKTI}/{k}/{ad}.{bic}", al(f[anahtar][c][bic]["url"])); dosyalar.append(f"{ad}.{bic}")
            else:
                c = coz if coz in f["gltf"] else "1k"
                d = f["gltf"][c]["gltf"]
                ad = os.path.basename(d["url"])
                yaz(f"{CIKTI}/{k}/{ad}", al(d["url"])); dosyalar.append(ad)
                for alt, e in (d.get("include") or {}).items():
                    yaz(f"{CIKTI}/{k}/{alt}", al(e["url"]))
            v = liste[k]
            KATALOG.append({"kimlik": k, "ad": v.get("name"), "kaynak": "polyhaven", "tur": tur, "kategoriler": v.get("categories"),
                            "etiketler": v.get("tags"), "lisans": "CC0", "yazar": list((v.get("authors") or {}).keys()),
                            "url": f"https://polyhaven.com/a/{k}", "dosyalar": dosyalar})
        except Exception as e:  # noqa: BLE001
            HATA.append((k, str(e)[:150]))


# ------------------------------------------------------------------ ambientCG
def ambientcg():
    coz = G["coz"]
    for kat in G["kategoriler"]:
        if dolu(): break
        try:
            q = urllib.parse.urlencode({"type": "Material", "category": kat, "limit": 40, "sort": "Popular",
                                        "include": "downloadData,tagData"})
            d = jal(f"https://ambientcg.com/api/v2/full_json?{q}")
        except Exception as e:  # noqa: BLE001
            HATA.append((kat, str(e)[:150])); continue
        for a in d.get("foundAssets", []):
            if dolu(): break
            k = a["assetId"]
            if os.path.exists(f"{CIKTI}/{k}"): continue
            try:
                ind = None
                for grp in a.get("downloadFolders", {}).get("default", {}).get("downloadFiletypeCategories", {}).get("zip", {}).get("downloads", []):
                    if grp.get("attribute") == coz: ind = grp; break
                if not ind: continue
                z = zipfile.ZipFile(io.BytesIO(al(ind["downloadLink"])))
                dosyalar = []
                for n in z.namelist():
                    if n.lower().endswith((".jpg", ".png")) and "preview" not in n.lower():
                        yaz(f"{CIKTI}/{k}/{os.path.basename(n)}", z.read(n)); dosyalar.append(os.path.basename(n))
                KATALOG.append({"kimlik": k, "ad": k, "kaynak": "ambientcg", "tur": "doku", "kategoriler": [kat],
                                "etiketler": a.get("tags"), "lisans": "CC0", "url": f"https://ambientcg.com/view?id={k}", "dosyalar": dosyalar})
            except Exception as e:  # noqa: BLE001
                HATA.append((k, str(e)[:150]))


# ------------------------------------------------------------------ Sketchfab (CC0 + CC-BY)
IZINLI = {"cc0": "CC0", "by": "CC-BY 4.0"}


def sketchfab():
    if not SF:
        raise SystemExit("SKETCHFAB gizli anahtarı yok")
    yetki = {"Authorization": "Token " + SF}
    gorulen = set()
    for sorgu in G["sorgular"]:
        if dolu(): print("boyut sınırı"); break
        alinan = 0
        for lis in ("by", "cc0"):
            if alinan >= G["adet"]: break
            q = urllib.parse.urlencode({"type": "models", "q": sorgu, "downloadable": "true", "license": lis,
                                        "sort_by": "-likeCount", "max_face_count": 600000, "count": 24})
            try:
                sonuc = jal(f"https://api.sketchfab.com/v3/search?{q}", yetki).get("results", [])
            except Exception as e:  # noqa: BLE001
                HATA.append((sorgu, str(e)[:150])); continue
            for m in sonuc:
                if alinan >= G["adet"] or dolu(): break
                uid = m["uid"]
                ls = ((m.get("license") or {}).get("slug") or lis)
                if uid in gorulen or uid in ATLA or ls not in IZINLI: continue
                gorulen.add(uid)
                try:
                    try:
                        ind = jal(f"https://api.sketchfab.com/v3/models/{uid}/download", yetki)
                        KOTA["ardisik"] = 0
                    except KotaDoldu:
                        KOTA["ardisik"] += 1; gorulen.discard(uid)
                        if KOTA["ardisik"] >= 3:
                            KOTA["doldu"] = True; print("SKETCHFAB_KOTA_DOLDU: indirme kotası doldu, eldekiler yüklenecek", flush=True)
                        time.sleep(30); continue
                    sec = ind.get("glb") or ind.get("gltf")
                    if not sec or sec.get("size", 0) > 150e6: continue
                    veri = al(sec["url"])
                    klasor = f"{CIKTI}/{uid}"
                    if "glb" in ind:
                        yaz(f"{klasor}/model.glb", veri); dosya = "model.glb"
                    else:
                        zipfile.ZipFile(io.BytesIO(veri)).extractall(klasor); dosya = "scene.gltf"
                    KATALOG.append({"kimlik": uid, "ad": m.get("name"), "kaynak": "sketchfab", "sorgu": sorgu, "kategori": GRUP,
                                    "etiketler": [t.get("name") for t in m.get("tags", [])][:15],
                                    "lisans": IZINLI[ls], "yazar": (m.get("user") or {}).get("username"),
                                    "yazar_ad": (m.get("user") or {}).get("displayName"),
                                    "url": m.get("viewerUrl"), "yuz": m.get("faceCount"), "begeni": m.get("likeCount"),
                                    "animasyonlu": bool(m.get("animationCount")), "dosyalar": [dosya],
                                    "kunye": f"\"{m.get('name')}\" by {(m.get('user') or {}).get('displayName')} ({m.get('viewerUrl')}) — {IZINLI[ls]}"})
                    alinan += 1
                    time.sleep(1.0)
                except Exception as e:  # noqa: BLE001
                    HATA.append((uid, str(e)[:150]))
        print(f"{time.strftime('%H:%M:%S')} {sorgu}: {alinan}  (toplam {len(KATALOG)}, {boyut_gb():.2f} GB)", flush=True)


# ------------------------------------------------------------------ Objaverse (Sketchfab arşivi, Hugging Face; kota yok)
def objaverse():
    import gzip, re
    dizin = [json.loads(x) for x in gzip.open(os.environ["OV_DIZIN"], "rt")]
    print("dizin:", len(dizin))
    gorulen = set()
    for sorgu in G["sorgular"]:
        if dolu(): break
        kel = [k for k in re.split(r"[\s]+", sorgu.lower()) if k]
        aday = [v for v in dizin if all(k in v["metin"] for k in kel) and v["uid"] not in ATLA and v["uid"] not in gorulen
                and 0 < v["yuz"] <= 600000]
        aday.sort(key=lambda v: -v["begeni"])
        alinan = 0
        for v in aday:
            if alinan >= G["adet"] or dolu(): break
            gorulen.add(v["uid"])
            try:
                veri = al("https://huggingface.co/datasets/allenai/objaverse/resolve/main/" + v["yol"])
                if len(veri) > 150e6: continue
                yaz(f"{CIKTI}/{v['uid']}/model.glb", veri)
                KATALOG.append({"kimlik": v["uid"], "ad": v["ad"], "kaynak": "objaverse(sketchfab)", "sorgu": sorgu, "kategori": GRUP,
                                "etiketler": v["etiketler"], "lisans": v["lisans"], "yazar": v["yazar"], "yazar_ad": v["yazar_ad"],
                                "url": v["url"], "yuz": v["yuz"], "begeni": v["begeni"], "animasyonlu": bool(v["anim"]), "dosyalar": ["model.glb"],
                                "kunye": f"\"{v['ad']}\" by {v['yazar_ad'] or v['yazar']} ({v['url']}) — {v['lisans']}"})
                alinan += 1
            except Exception as e:  # noqa: BLE001
                HATA.append((v["uid"], str(e)[:150]))
        print(f"{time.strftime('%H:%M:%S')} {sorgu}: {alinan}/{len(aday)} aday  (toplam {len(KATALOG)}, {boyut_gb():.2f} GB)", flush=True)


kaynak = G["kaynak"]
if kaynak == "sketchfab" and os.environ.get("OV_DIZIN"):
    kaynak = "objaverse"
{"polyhaven": polyhaven, "ambientcg": ambientcg, "sketchfab": sketchfab, "objaverse": objaverse}[kaynak]()
json.dump(KATALOG, open(f"{CIKTI}/katalog_{GRUP}.json", "w"), ensure_ascii=False, indent=1)
if any(k.get("kunye") for k in KATALOG):
    open(f"{CIKTI}/KUNYE.txt", "w").write("\n".join(k["kunye"] for k in KATALOG if k.get("kunye")))
print(f"SONUC {GRUP}: {len(KATALOG)} varlık, {boyut_gb():.2f} GB, {len(HATA)} hata")
for h in HATA[:30]: print("  hata", h)
