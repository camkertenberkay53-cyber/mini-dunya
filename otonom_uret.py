"""Otonom üretim adaptörü (Faz-62b) — depo kökünde: motor/orkestrasyon katmanı üretim modüllerini (kurgu, harita,
planlayıcı) içe aktaramaz (Faz-54 mimari kuralı); bu adaptör ikisini birbirine bağlayan tek yerdir.

Akış: konu başlığı → doğrulanmış araştırma → Gemini senaryo + çekim planı →
Commons 2.5D görselleri + harita + 3D → (paralel) render → Piper TTS → FFmpeg kurgu → .mp4.

YouTube'a ya da başka bir yere YÜKLEME YAPMAZ. Mock'a geçmez: anahtar yoksa, Gemini başarısızsa, plan kapıdan geçmezse
açık hata koduyla durur. Korunan modüller (motor/uretim/*, kaos/*) yalnızca ÇAĞRILIR, değiştirilmez.

Akış (alt komutlar; CI'da ayrı işler):
  planla  1) Konu şablonu: motor/uretim/pilotlar/<kimlik>/konu.json (dönemler, harita evreleri). Faz-66: pilotu
             olmayan konu, araştırmadan SONRA motor.uretim.konu_profili ile deterministik olarak profillenir
             (<is>/_profil/<kimlik>/: konu.json, profil_meta.json, uc_boyut_katalogu.json, profil_raporu.json) ve
             üretim hazırlık kapısından (profil_denetle) geçmezse üretim durur (kod 2). Pilotlar için profil üretilmez.
          2) Araştırma: Wikipedia TR/EN + OpenAlex keşfi, kaynak doğrulama, havuz (canli_dry_run ile aynı motor).
             Havuzdaki 'dogrulanmis' ve 'tartismali' kayıtlar arastirma.json kartlarına dönüşür (Gemini hafızası
             araştırma sayılmaz). Kart ↔ havuz kimlik eşlemesi kart_eslemesi.json'da tutulur.
          3) 2.5D görseller (Faz-62d): Gemini sahne konularına göre (uzunda bölüm taslağından) alt konu sorguları
             üretir (kişiler, ordular, silahlar, mekân/harita, dönem sanatı); motor.varlik.commons_toplayici indirir
             (SHA-1 doğrulamalı; daha önce seçilen dosya hariç tutulur). Lisans: CC0 / PD ya da atıflı CC-BY / CC-BY-SA
             (yazar, lisans, kaynak metadata'da; insan onayı yok, 'otomatik_toplayici' olarak açıkça işaretli).
             Bir görsel bir videoda en çok bir kez; en az 3 (Shorts) / 12 (uzun) benzersiz görsel yoksa üretim durur.
          4) Senaryo: motor.uretim.senaryo_uretici.istem (render'ın anladığı niyet sözlüğü) + görsel tür kuralları
             (harita evreleri, toplanan 2.5D görsel kimlikleri, hedef karışım) → GeminiLLMProvider (anahtar başlıkta,
             503 + zaman aşımı yedeği). Yanıt sozlesme.senaryo_denetle + anlati.shorts_denetle kapılarından geçer;
             hatalar geri beslenerek en çok 3 deneme.
          5) motor.uretim.uretim_hatti.planla → cekim_plani.json; 3D çekimler paralel parçalara bölünür (parcalar.json).
  render  Bir parçanın 3D çekimlerini render.render ile çizer (önbellek: ONBELLEK/uretim/<konu>/).
  kurgu   motor.uretim.kurgu.uret: önbellekteki 3D çekimler + harita + 2.5D → TTS → FFmpeg → kalite kontrol → .mp4.

Biçimler (Faz-62c): 'shorts' (1080×1920, ≤10 cümle; davranışı Faz-62b ile aynı), 'uzun' (1920×1080, 15–20 dk,
6–8 bölüm, bölüm bölüm Gemini + gerçek TTS süre kapısı) ve 'her_ikisi' (aynı araştırma havuzu ve aynı Commons görselleri
iki senaryoya da girer; Gemini görsel sorgusu bir kez yapılır).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from pathlib import Path

KOK = Path(__file__).resolve().parent
sys.path.insert(0, str(KOK))
PILOTLAR = KOK / "motor" / "uretim" / "pilotlar"
GORSEL_KOK = KOK / "assets" / "tarihi_gorsel"
IZINLI = ("CC0-1.0", "PD-Old", "PD-Art")            # atıf istemeyen
# Faz-62d: CC-BY-x ve CC-BY-SA-x — atıf (yazar, lisans, kaynak) zorunlu; CC-BY-NC / CC-BY-ND kabul edilmez
EN_AZ_GORSEL = {"shorts": 3, "uzun": 12}         # Faz-62d: render'a geçmeden indirilmiş + kullanılmış benzersiz görsel
MODLAR = {"shorts": ("shorts",), "uzun": ("uzun",), "her_ikisi": ("shorts", "uzun")}
HEDEF_KARISIM = {"harita": 0.3, "gorsel25d": 0.35, "3d": 0.35}   # Faz-64: Shorts 3D çeşitlilik eşiği ≥4 3D çekim ister
HEDEF_KARISIM_SAHNE3D = {"harita": 0.1, "gorsel25d": 0.3, "3d": 0.6}   # Faz-77b: 45 sn'de ≥25 sn 3D
PLAN_YENIDEN_DENEME = 2   # Faz-64: Shorts planı tekrar/çeşitlilik kapısına takılırsa senaryo hatalar geri beslenerek
EN_COK_GORSEL = 12
# Faz-62c uzun belgesel
UZUN_HEDEF_SN = [900, 1200]          # Faz-79: yayın çıktısı 15–20 dk; plan 930 sn (15,5 dk)
UZUN_PLAN_SN = 930                   # Faz-77: bölüm hedeflerinin toplamı ≈15.5 dk
UZUN_KART = 80                       # uzun anlatı daha çok doğrulanmış bilgi ister (Shorts 30 kartla aynı kalır)
EN_COK_GORSEL_UZUN = 48
EN_COK_GEMINI_CAGRI = 32             # uzun senaryo için toplam çağrı tavanı (sonsuz yeniden deneme yok)
KELIME_HIZI = 2.3                    # ilk bölüm için kelime/sn tahmini; sonra ölçülen TTS'den güncellenir
ACIKLAMA_KURALI = ("'aciklama' ZORUNLUDUR ve niyetin kendi alanıdır (gorsel25d nesnesinin İÇİNE yazılmaz): sahnenin "
                   "görsel kompozisyonunu ve çekim tarifini anlatır — görselde ne/kim görünüyor, kadrajın odağı, kamera "
                   "hareketi (ör. \"Bellini portresi: sultanın profiline yavaş yakınlaşma\"). Anlatı cümlesini tekrarlama; "
                   "görselde olmayan bir şey yazma.")
HAREKETLER = ("zoom_in", "zoom_out", "push_in", "pull_back", "pan_sol", "pan_sag", "pan_yukari", "pan_asagi", "capraz", "sabit")
GORSEL_EN_COK_KULLANIM = 1          # Faz-62d: bir görsel dosyası bir videoda en çok bir kez
# Faz-67: görsel motoru. 'sinematik' (CLI/workflow varsayılanı): sahneler stil kilitli AI dönem görseli + taktik harita;
# 3D karakter, rol kataloğu ve 3D çeşitlilik kapıları uygulanmaz. 'blender3d': Faz-66c'ye kadarki 3D hat (aynen).
# Python API'de (planla/senaryo_uret/...) geriye dönük uyumluluk için varsayılan 'blender3d'.
GORSEL_MOTORLARI = ("sinematik", "blender3d")
VARSAYILAN_GORSEL_MOTORU = "sinematik"
SINEMATIK_KARISIM = {"harita": 0.35, "gorsel25d": 0.65}
SINEMATIK_SAHNE = {"shorts": 5, "uzun": 30}       # üretilecek aday sahne görseli (senaryo bunlardan seçer)
# Faz-71: Shorts = 5 dramatik sahne. Sıra anlatı yayıdır.
SHORTS_DRAMATIK_SAHNELER = (
    ("kanca", "Hook — the single most striking, curiosity-raising moment of the event", "olay"),
    ("dugum", "Knot / map-like setting — wide establishing view of the terrain, positions and the stakes", "baglam"),
    ("gerilim", "Tension — armies or rivals closing in, the moment just before the clash", "gerilim"),
    ("kirilma", "Clash / turning point — the decisive collision or break that changes the outcome", "olay"),
    ("sonuc", "Outcome — aftermath and consequence, quiet and resonant", "final"),
)
SINEMATIK_HAREKETLER = ("push_in", "pan_sag", "zoom_out", "pan_sol", "zoom_in", "pan_yukari")


class UretimHatasi(Exception):
    def __init__(self, asama: str, mesaj: str, kod: int = 1):
        super().__init__(f"{asama}: {mesaj}")
        self.asama, self.kod = asama, kod


def log(asama: str, mesaj: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] [{asama}] {mesaj}", flush=True)


def kisa_ad(metin: str) -> str:
    a = unicodedata.normalize("NFKD", metin.replace("ı", "i").replace("İ", "I")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", a).strip("-")


# ------------------------------------------------------------------ 1) konu şablonu

def sablon_bul(konu: str, pilotlar: Path = PILOTLAR) -> Path:
    """Konu başlığının ilk anlamlı sözcüğü pilot kimliğinin ilk parçasıyla eşleşen şablon klasörü."""
    ilk = kisa_ad(konu).split("-")[0]
    adaylar = sorted(p for p in pilotlar.iterdir() if (p / "konu.json").exists() and p.name.split("-")[0] == ilk)
    if not adaylar:
        mevcut = ", ".join(sorted(p.name for p in pilotlar.iterdir() if (p / "konu.json").exists()))
        raise UretimHatasi("sablon", f"'{konu}' için konu şablonu yok (motor/uretim/pilotlar/<kimlik>/konu.json; "
                                     f"mevcut: {mevcut}). Harita ve dönem kitleri olmadan çekim kurulamaz.", 2)
    return adaylar[0]


def hedef_sure(bicim: str) -> list:
    """Faz-77: üretim hedef süresi format.yaml'dan (shorts 40–50 sn ≈ 45; uzun 14–16 dk ≈ 15); yoksa eski sabitler."""
    from motor.uretim import veri
    try:
        h = veri.kural("format")["profiller"][bicim].get("hedef_sure_sn")
    except (KeyError, TypeError):
        h = None
    return list(h) if h else (list(UZUN_HEDEF_SN) if bicim == "uzun" else [45, 60])


def konu_kur(sablon: Path, konu: str, mod: str) -> dict:
    k = json.loads((sablon / "konu.json").read_text())
    if mod == "uzun":
        return dict(k, kimlik=f"{k['kimlik']}-oto-uzun", format="uzun", baslik=konu, hedef_sure_sn=hedef_sure("uzun"),
                    notlar=list(k.get("notlar", [])) + ["Faz-62c otonom uzun belgesel: bölüm bölüm Gemini senaryo, "
                                                        "doğrulanmış havuz, Commons CC0/PD görseller, sınırlı 3D."])
    k = dict(k, kimlik=f"{k['kimlik']}-oto", format=mod, baslik=konu, hedef_sure_sn=hedef_sure("shorts"))
    k["notlar"] = list(k.get("notlar", [])) + ["Faz-62b otonom üretim: senaryo Gemini, araştırma doğrulanmış havuz, "
                                               "2.5D görseller Commons (CC0/PD, insan onayı yok)."]
    return k


# ------------------------------------------------------------------ 2) araştırma havuzu → kartlar

_GUVEN = {"dogrulanmis": "kesin", "tartismali": "tartismali"}
_KAYNAK_TURU = {"ansiklopedi": "ansiklopedi"}


def kartlar_kur(havuz: dict, konu_kimlik: str, en_cok: int = 30) -> tuple[dict, dict]:
    """(arastirma.json, kart_eslemesi). Yalnızca doğrulanmış / tartışmalı kayıtlar; belirsizler senaryoya girmez."""
    secili = [k for k in havuz["kayitlar"] if k["durum"] in _GUVEN and k.get("kaynaklar")]
    secili.sort(key=lambda k: (k["durum"] != "dogrulanmis", -k.get("bagimsiz_kaynak_sayisi", 0), k["id"]))
    secili = secili[:en_cok]
    kaynak_no: dict[str, str] = {}
    kaynaklar, kartlar, esleme = [], [], {}
    for i, k in enumerate(secili, 1):
        kids = []
        for x in k["kaynaklar"]:
            if x["id"] not in kaynak_no:
                kaynak_no[x["id"]] = f"K{len(kaynak_no) + 1}"
                kaynaklar.append({"id": kaynak_no[x["id"]], "baslik": (x.get("eser") or x["id"])[:200],
                                  "url": x.get("url") or "", "tur": _KAYNAK_TURU.get(x.get("tur"), "ikincil")})
            if kaynak_no[x["id"]] not in kids:
                kids.append(kaynak_no[x["id"]])
        cid = f"C{i}"
        guven = _GUVEN[k["durum"]]
        if guven == "kesin" and len(kids) < 2:   # kurallar/arastirma.yaml: tek kaynaklı iddia en çok 'makul'
            guven = "makul"
        kart = {"id": cid, "iddia": k["iddia"], "guven": guven, "kaynaklar": kids}
        if k.get("tek_kaynak_uyarisi") or k.get("celiski"):
            kart["not"] = "tek kaynak" if k.get("tek_kaynak_uyarisi") else "kaynaklar arasında farklı değer"
        kartlar.append(kart)
        esleme[cid] = {"havuz_id": k["id"], "durum": k["durum"], "kaynak_idleri": [x["id"] for x in k["kaynaklar"]]}
    if not kartlar:
        raise UretimHatasi("arastirma", "havuzda doğrulanmış ya da tartışmalı kayıt yok; senaryo yazılamaz")
    return {"surum": 1, "konu": konu_kimlik, "kaynaklar": kaynaklar, "kartlar": kartlar}, esleme


def havuz_kur(konu: str, arama: list[str] | None = None) -> dict:
    """arama: Wikipedia'da önce denenecek madde adları (Faz-97; soru biçimli başlıklarda yanlış madde bulunmasın)."""
    from motor.orkestrasyon import canli_dry_run as cdr
    from motor.orkestrasyon.kaynak_kesif import havuz_olustur
    kesif = cdr._kesif()
    if arama:
        kesif.ipuclari = list(arama)
    kaynaklar = kesif.kesfet(konu)
    ana = [k for k in kaynaklar if not k.get("aday")]
    if not ana:
        raise UretimHatasi("arastirma", f"'{konu}' için ana kaynak (Wikipedia) bulunamadı; log={kesif.log}")
    oa = cdr._openalex()
    kaynaklar += oa.kesfet(konu, [k["baslik"] for k in ana if k.get("dil") == "en"])
    log("arastirma", f"{len(ana)} ana madde, toplam {len(kaynaklar)} kaynak; doğrulama başlıyor")
    havuz = havuz_olustur(konu, kaynaklar, cdr._dogrulayici(), ilerleme=log)
    # Faz-66: ana maddenin Wikipedia koordinatı (varsa; TR önce) — dinamik konu profili meta'sına girer
    konum = next(({"enlem": k["koordinat"]["enlem"], "boylam": k["koordinat"]["boylam"], "kaynak": k["id"]}
                  for k in sorted(ana, key=lambda x: (x.get("dil") != "tr", x["id"])) if k.get("koordinat")), None)
    if konum:
        havuz["konum"] = konum
    return havuz


# ------------------------------------------------------------------ Gemini yardımcıları

def gemini(anahtar: str, sure_butcesi: float):
    from motor.orkestrasyon.gemini import URETIM_TEKRAR_PROFILI, GeminiLLMProvider
    # Faz-77b: 503/429/zaman aşımında en çok 3 tekrar, üstel geri çekilme (4→8→16 sn; 429: 5→10→20 sn; tavan 30 sn)
    return GeminiLLMProvider(zaman_asimi=90.0, sure_butcesi=sure_butcesi, ilerleme=log, en_az_aralik=1.0,
                             anahtar=anahtar, anahtar_kaynagi="GEMINI_API_KEY", **URETIM_TEKRAR_PROFILI)


def json_ayikla(ham: str):
    ham = (ham or "").strip()
    ham = re.sub(r"^```(?:json)?\s*|\s*```$", "", ham)
    try:
        return json.loads(ham)
    except json.JSONDecodeError:
        m = re.search(r"(\{.*\}|\[.*\])", ham, re.S)
        if m:
            return json.loads(m.group(1))
        raise


# ------------------------------------------------------------------ Faz-63: yapılandırılmış çıktı + normalizasyon

# Gemini responseJsonSchema'nın desteklediği JSON Schema anahtarları (REST GenerationConfig). Diğerleri (pattern,
# minLength, default, $schema, $defs...) gönderilmez; $ref'ler açılır, const → enum, oneOf → anyOf.
API_SEMA_ANAHTARLARI = {"type", "format", "title", "description", "enum", "items", "prefixItems", "minItems", "maxItems",
                        "minimum", "maximum", "anyOf", "properties", "additionalProperties", "required"}


def api_semasi(sema, tanimlar: dict | None = None):
    """Yerel JSON Schema → Gemini'nin kabul ettiği alt küme. Yerel şema değişmez (kopya döner); yerel doğrulama
    (sozlesme) tam şemayla yine çalışır — API şeması yalnız yapısal güvencedir."""
    if tanimlar is None:
        tanimlar = sema.get("$defs", {}) if isinstance(sema, dict) else {}
    if isinstance(sema, list):
        return [api_semasi(x, tanimlar) for x in sema]
    if not isinstance(sema, dict):
        return sema
    if "$ref" in sema:
        return api_semasi(tanimlar[sema["$ref"].rsplit("/", 1)[-1]], tanimlar)
    cikti = {}
    for k, v in sema.items():
        if k == "const":
            cikti["enum"] = [v]
            continue
        k = "anyOf" if k == "oneOf" else k
        if k not in API_SEMA_ANAHTARLARI:
            continue
        if k == "properties":
            cikti[k] = {ad: api_semasi(x, tanimlar) for ad, x in v.items()}
        elif k in ("items", "additionalProperties", "anyOf", "prefixItems"):
            cikti[k] = api_semasi(v, tanimlar)
        else:
            cikti[k] = v
    return cikti


def shorts_api_semasi() -> dict:
    """Shorts senaryo şeması (motor/uretim/semalar/senaryo.schema.json — yalnız OKUNUR) → API alt kümesi."""
    from motor.uretim import sozlesme
    return api_semasi(sozlesme.sema("senaryo"))


def _nesne(ozellik: dict, zorunlu: list[str]) -> dict:
    return {"type": "object", "properties": ozellik, "required": zorunlu, "additionalProperties": False}


_S = {"type": "string"}
TASLAK_API_SEMASI = _nesne({
    "baslik": _S,
    "bolumler": {"type": "array", "minItems": 1, "items": _nesne({
        "baslik": _S,
        "roller": {"type": "array", "minItems": 1, "items": {"type": "string", "enum": [
            "kanca", "baglam", "taraflar", "savas_oncesi", "savas", "sonuc", "etkiler", "kapanis"]}},
        "ozet": _S, "kartlar": {"type": "array", "items": _S}, "hedef_sn": {"type": "number"}},
        ["baslik", "roller", "ozet", "kartlar", "hedef_sn"])}}, ["baslik", "bolumler"])
BOLUM_API_SEMASI = _nesne({"cumleler": {"type": "array", "minItems": 1, "items": _nesne({
    "metin": _S, "kartlar": {"type": "array", "items": _S}, "olgusal": {"type": "boolean"}, "okunus": _S,
    "niyet": _nesne({"tur": {"type": "string", "enum": ["harita", "gorsel25d", "3d"]}, "evre": _S, "metin": _S,
                     "metin_katmani": _S, "gorsel_id": _S, "aciklama": _S,
                     "hareket": {"type": "string", "enum": list(HAREKETLER)}, "katalog": _S,
                     "olcek": {"type": "string", "enum": ["stratejik_genel", "ordu_hareketi", "taktik_detay"]}}, ["tur"])},
    ["metin", "kartlar", "olgusal", "niyet"])}}, ["cumleler"])

SARMALAYICI = "senaryo"
_ID_DESEN = re.compile(r"^S(\d+)$")   # senaryo.schema.json cumleler[].id deseni: ^S[0-9]+$


_GECERLI_ID = re.compile(r"^S[0-9]+$")            # senaryo.schema.json cumleler[].id deseni
_DONUSEBILIR_ID = re.compile(r"^[sScC]([0-9]+)$")   # Faz-63d: s1 / c1 / C1 → S1 (S1 zaten geçerli)
_RAKAM_ID = re.compile(r"^[0-9]+$")                 # "12" → S12


def id_adayi(i) -> str | None:
    """Tanımlı ve güvenli kimlik biçimlerinin S<n> karşılığı; bilinmeyen/bozuk biçim için None (dönüştürülmez).
    Kabul: s<n>, c<n>, C<n> (n rakam), rakamlı metin "<n>", negatif olmayan tam sayı <n>. Rakamlar aynen korunur
    (c08 → S08). Reddedilen örnekler: 'abc', 'S-1', '', ' s3', 's1a', 1.0, True, -1."""
    if isinstance(i, bool):
        return None
    if isinstance(i, int):
        return f"S{i}" if i >= 0 else None
    if not isinstance(i, str):
        return None
    m = _DONUSEBILIR_ID.match(i)
    if m:
        return f"S{m.group(1)}"
    return f"S{i}" if _RAKAM_ID.match(i) else None


def _dolu(x) -> bool:
    return isinstance(x, str) and bool(x.strip())


def gorsel25d_aciklamasi(niyet: dict, gorseller: list[dict] | None) -> tuple[str | None, str | None]:
    """Faz-63e: 2.5D niyetinin çekim metni ('aciklama', NİYET düzeyinde — şemada gorsel25d nesnesi içinde bu alan yok
    ve additionalProperties: false). Dönüş (metin, kaynak). Yalnız mevcut veriden, uydurmadan:
      1) niyet.aciklama dolu → aynen ('mevcut');
      2) niyet.metin dolu → ekleme yok (planlayıcı c['metin'] = metin; doğrulayıcı da kabul eder) ('metin');
      3) yanlış yere konmuş gorsel25d.aciklama ya da düz biçimdeki iç açıklama → o metin ('ic');
      4) indirilen görselin kaydındaki açıklama (Commons/sorgu meta verisi; görselde ne olduğu) ('gorsel_kaydi');
      yoksa (None, None): doğrulayıcı açık hata verir. Cümle (anlatı) metni kullanılmaz: o görsel tarif değildir."""
    if _dolu(niyet.get("aciklama")):
        return niyet["aciklama"], "mevcut"
    if _dolu(niyet.get("metin")):
        return None, "metin"
    ic = niyet.get("gorsel25d") if isinstance(niyet.get("gorsel25d"), dict) else {}
    if _dolu(ic.get("aciklama")):
        return ic["aciklama"].strip(), "ic"
    gid = ic.get("gorsel_id") or niyet.get("gorsel_id")
    for g in gorseller or []:
        if g.get("gorsel_id") == gid and _dolu(g.get("aciklama")):
            return g["aciklama"].strip()[:120], "gorsel_kaydi"
    return None, None


def normalize_senaryo(veri, kanca_final: bool = True, gorseller: list[dict] | None = None):
    """Şema doğrulamasından hemen önce deterministik normalizasyon (kopya döner; girdi değişmez):
    - dict değilse aynen döner (doğrulayıcı açık hata verir).
    - Kökte YALNIZCA 'senaryo' anahtarı varsa ve değeri dict ise içi köke çıkar (iç içe sarmalayıcı da aynı kuralla);
      yanında başka kök anahtar varsa açılmaz.
    - 'cumleler' içinde dict olmayan ya da 'metin'i eksik/boş/metin-dışı bir öğe varsa HİÇBİR onarım yapılmaz
      (ID, kanca/final dahil); doğrulayıcı hangi öğe olduğunu açıkça söyler.
    - Faz-63d kimlik standardizasyonu: geçerli S<n> kimlikleri önceliklidir ve hiç değişmez. Tanımlı güvenli biçimler
      (s<n>, c<n>, C<n>, "<n>", tam sayı <n>; bkz. id_adayi) S<n> olur (rakamlar aynen). Bilinmeyen/bozuk biçimler
      ('abc', 'S-1', '' ...) dönüştürülmez; doğrulayıcı açık hata verir.
    - Hedefi dolu olan dönüşebilir kimlikler ve 'id' alanı olmayan (ya da None olan) öğeler, liste sırasıyla,
      mevcut ve dönüşen kimliklerle çakışmayan en küçük boş S<n> kimliğini alır (şema deseni ^S[0-9]+$).
    - Faz-63c: kanca_final=True ise 'kanca' = ilk cümlenin, 'final' = son cümlenin KİMLİĞİ (şemada ve anlati/kurgu'da
      bu alanlar cümle kimliğidir, metin değil). Cümle metni ve sırası değişmez; liste boşsa dokunulmaz.
    - Faz-63e: gorseller verilirse 2.5D niyetinde eksik/boş 'aciklama' (niyet düzeyi) gorsel25d_aciklamasi ile
      yalnız mevcut veriden tamamlanır; yanlış yerdeki gorsel25d.aciklama niyet düzeyine taşınır. Veri yoksa eklenmez.
    - Bilinmeyen alanlar silinmez; işlem idempotenttir."""
    import copy
    if not isinstance(veri, dict):
        return veri
    v = copy.deepcopy(veri)
    for _ in range(4):   # iç içe sarmalayıcı (tek anahtarlı) — sınırlı derinlik
        if set(v) == {SARMALAYICI} and isinstance(v[SARMALAYICI], dict):
            v = v[SARMALAYICI]
        else:
            break
    cs = v.get("cumleler")
    if not isinstance(cs, list):
        return v
    if any(not isinstance(c, dict) or not isinstance(c.get("metin"), str) or not c["metin"].strip() for c in cs):
        return v   # bozuk öğe: onarım yok, doğrulayıcı hangi öğe olduğunu açıkça söyler
    # Faz-63d kimlik standardizasyonu (deterministik, liste sırasıyla):
    # 1) geçerli S<n> kimlikleri ÖNCELİKLİ ve dokunulmaz (sonra gelseler bile ayrılır)
    kullanilan = {c["id"] for c in cs if isinstance(c.get("id"), str) and _GECERLI_ID.match(c["id"])}
    atanacak = []
    for c in cs:
        i = c.get("id")
        if i is None:                                     # 3) eksik kimlik → aşağıda en küçük boş S<n>
            atanacak.append(c)
            continue
        if isinstance(i, str) and _GECERLI_ID.match(i):
            continue
        aday = id_adayi(i)
        if aday is None:                                  # bilinmeyen/bozuk biçim: dönüştürülmez, doğrulayıcı yakalar
            continue
        if aday in kullanilan:                            # 2) çakışma → eksik kimlik gibi, çakışmasız S<n>
            atanacak.append(c)
            continue
        c["id"] = aday
        kullanilan.add(aday)
    n = 0
    for c in atanacak:                                    # liste sırasıyla en küçük boş S<n>
        n += 1
        while f"S{n}" in kullanilan:
            n += 1
        c["id"] = f"S{n}"
        kullanilan.add(c["id"])
    if gorseller is not None:
        for c in cs:
            n = c.get("niyet")
            if not isinstance(n, dict) or n.get("tur") != "gorsel25d" or _dolu(n.get("aciklama")):
                continue
            metin, kaynak = gorsel25d_aciklamasi(n, gorseller)
            if kaynak in ("ic", "gorsel_kaydi") and (n.get("aciklama") is None or isinstance(n.get("aciklama"), str)):
                n["aciklama"] = metin
                if kaynak == "ic":
                    del n["gorsel25d"]["aciklama"]   # taşındı (şema iç nesnede bu alana izin vermez)
    if kanca_final and cs:
        v["kanca"], v["final"] = cs[0]["id"], cs[-1]["id"]
    return v


def harita_kurali(konu: dict) -> str:
    from motor.uretim import kunye
    return kunye.harita_kurali(konu)


def kunye_kurali(konu: dict) -> str:
    """Faz-74: iyi bilinen muharebenin kesin yılı/günü ve gerçek tarafları (künyesi yoksa '')."""
    from motor.uretim import kunye
    return kunye.kural_metni(konu)


def kaynak_ihtiyati_kurali(ara: dict, bicim: str | None = None) -> str:
    """Faz-63c: tartışmalı kartlara dayanan iddialar için anlatım disiplini. İfade listesi doğrulayıcının kullandığı
    kurallar/dil_tr.yaml temkin_ifadeleri'nden gelir (orada olmayan bir ifade sozlesme kapısından geçmez)."""
    from motor.uretim import veri
    temkin = veri.kural("dil_tr")["temkin_ifadeleri"]
    oncelikli = [x for x in ("bazı kaynaklara göre", "kaynaklara göre", "rivayet", "anlatılır", "iddia edilir") if x in temkin]
    tartismali = [c["id"] for c in ara.get("kartlar", []) if c.get("guven") in ("tartismali", "belirsiz")]
    satir = ["KAYNAK İHTİYATI (zorunlu):",
             "- 'tartismali' (ya da 'belirsiz') karta dayanan iddia için KESİN HÜKÜM KURMA; cümle şu ihtiyatlı "
             "ifadelerden birini AYNEN içersin: " + ", ".join(f'"{x}"' for x in oncelikli + [t for t in temkin if t not in oncelikli])
             + " (ör. \"Bazı kaynaklara göre…\", \"…rivayet edilir.\", \"Kaynaklara göre…\").",
             "- Kaynaklar farklı değer veriyorsa (kart notu: 'kaynaklar arasında farklı değer') farklılığı açıkça söyle.",
             "- 'kesin' ve 'makul' kartlara dayanan, güçlü kanıtlı iddiaları gereksiz yere belirsizleştirme: bu cümlelerde "
             "ihtiyat ifadesi KULLANMA."]
    # Faz-64d: doğrulayıcı ifadeyi küçük harfli metinde ARAR (kurallar/dil_tr.yaml); çekimli türevler eşleşmez ve
    # Python'da 'İ'.lower() noktalı i üretir: cümle başındaki "İddia edilir" eşleşmez.
    satir.append("- İfade listedeki biçimiyle geçmeli: 'söyleniyor', 'anlatılıyor', 'iddiaya göre', 'tahmin ediliyor', "
                 "'rivayete göre' gibi TÜREVLER sayılmaz ('rivayet' içeren her biçim sayılır). 'İ' ile başlayan ifadeyi "
                 "cümle başına koyma (\"İddia edilir ki…\" yerine \"…olduğu iddia edilir.\").")
    if bicim == "shorts":
        satir.append("- SHORTS: önce doğrulanmış ('kesin'/'makul') kartlara dayan; 'tartismali' karta yalnız anlatı "
                     "gerçekten gerektiriyorsa ve ihtiyat ifadesiyle dayan.")
    satir.append(f"- Bu araştırmadaki tartışmalı kartlar: {', '.join(tartismali)}." if tartismali else
                 "- Bu araştırmada tartışmalı kart yok.")
    for c in ara.get("kartlar", []):   # Faz-64d: tartışmalı kartları içerikleriyle vurgula
        if c.get("guven") in ("tartismali", "belirsiz"):
            satir.append(f"  ⚠ {c['id']} [{c['guven'].upper()}] — ihtiyatlı anlat: {c.get('iddia', '')}")
    return "\n".join(satir)


# ------------------------------------------------------------------ 3) Commons 2.5D görselleri

def gorsel_sorgu_istemi(konu: str, ara: dict, adet: int = EN_COK_GORSEL, sahneler: list[str] | None = None) -> str:
    """Faz-62d: sorgular konu adından değil SAHNE KONULARINDAN türetilir (kişiler, ordular, silahlar, mekânlar, haritalar,
    dönem sanatı); her sorgu farklı bir dosyaya gider."""
    iddialar = "\n".join(f"- {c['iddia']}" for c in ara["kartlar"][:20])
    sahne = "\n".join(f"- {x}" for x in (sahneler or [])) or "(sahne listesi yok: doğrulanmış bilgilerden çıkar)"
    return f"""Konu: "{konu}". Bu belgeselin sahneleri için Wikimedia Commons'ta aranacak tarihî görsel sorguları üret.
SAHNE KONULARI:
{sahne}
Doğrulanmış bilgiler:
{iddialar}
KURALLAR:
- Sorguyu yalnızca konu/savaş adıyla ("{konu}") KURMA; o adla Commons'ta çok az dosya var. Her sahne için o sahnede
  görünmesi gereken ALT KONULARI ara: kişiler (ör. "Mehmed II", "Uzun Hasan", "Bayezid II portrait"), ordular
  (ör. "Janissaries", "Ottoman sipahi", "Turkoman cavalry"), silahlar (ör. "Ottoman artillery", "15th century cannon"),
  mekânlar ve haritalar (ör. "Anatolia historical map", "Tabriz", "Erzincan"), dönem sanatı (ör. "Ottoman miniature",
  "Tabriz miniature", "Persian miniature 15th century"), olay türü (ör. "15th century battle").
- Her öğe FARKLI bir görsel hedeflesin (aynı eseri iki sorguyla isteme); sorgular İngilizce, 2–5 kelime.
- Kaynak: dönem minyatürleri, gravürler, tarihî portre resimleri, eski haritalar, müze nesneleri, tarihî yapı fotoğrafları.
  Lisans: kamu malı ya da CC0 tercih; CC-BY / CC-BY-SA de olur (atıf kaydedilir). Modern illüstrasyon, oyun görseli,
  film karesi İSTEME.
Yanıt YALNIZCA JSON dizi: {adet} öğe, her öğe {{"gorsel_id": "kısa-kimlik", "sahne": "hangi sahne konusu",
"sorgu": "İngilizce Commons araması", "yedek_sorgular": ["…", "…"], "tur": "insan_portre|mimari|cok_figurlu|genel",
"aciklama": "Türkçe kısa açıklama (ne görünüyor)"}}. gorsel_id yalnız küçük harf, rakam ve tire; hepsi farklı."""


def lisans_uygun(k: dict) -> tuple[bool, str]:
    """CC0 / PD; ya da CC-BY* (CC-BY-SA dahil) + tam atıf (yazar bilinmeli, lisans ve kaynak URL'si)."""
    lis = str(k.get("lisans_turu") or "")
    if lis in IZINLI:
        return True, "serbest"
    if re.fullmatch(r"CC-BY(-SA)?(-[\d.]+)?", lis.upper()):   # NC / ND ekli lisanslar burada da reddedilir
        atif = k.get("atif") or {}
        eksik = [a for a in ("yazar", "lisans", "kaynak") if not str(atif.get(a) or "").strip()]
        if str(atif.get("yazar") or "").strip().lower() in ("bilinmiyor", "unknown", ""):
            eksik.append("yazar bilinmiyor")
        return (not eksik), ("atıflı" if not eksik else f"atıf eksik ({', '.join(eksik)})")
    return False, f"lisans {lis or '?'} kabul edilmiyor (CC0, PD, CC-BY, CC-BY-SA; NC/ND hayır)"


def gorselleri_topla(konu_kimlik: str, sorgular: list[dict], hedef: Path = GORSEL_KOK, topla=None,
                    en_cok: int = EN_COK_GORSEL) -> list[dict]:
    """Sorguları indirir. Kabul: CC0/PD ya da atıflı CC-BY/CC-BY-SA (lisans_uygun) + tarihi_gorsel kapısı.
    Aynı Commons dosyası (başlık ya da SHA-256) ikinci kez alınmaz: sonraki sorgular önceki seçimleri hariç tutar."""
    from motor.varlik import commons_toplayici, tarihi_gorsel
    topla = topla or commons_toplayici.topla
    hedef.mkdir(parents=True, exist_ok=True)
    alinan, basliklar, shalar, kimlikler = [], set(), set(), set()

    def sil(gid):
        for uz in (".jpg", ".jpeg", ".png", ".tif", ".json"):
            (hedef / f"{gid}{uz}").unlink(missing_ok=True)

    for i, s in enumerate(sorgular[:en_cok], 1):
        if not isinstance(s, dict) or not s.get("sorgu"):
            continue
        gid = f"{konu_kimlik}-{kisa_ad(str(s.get('gorsel_id') or i))[:40] or i}"
        if gid in kimlikler:
            gid = f"{gid}-{i}"
        s2 = {"gorsel_id": gid, "sorgu": s.get("sorgu"), "yedek_sorgular": list(s.get("yedek_sorgular") or [])[:3],
              "tur": s.get("tur") if s.get("tur") in ("insan_portre", "mimari", "cok_figurlu") else None,
              "en_az_px": 1500, "eser_adi": s.get("aciklama"), "haric": sorted(basliklar)}
        try:
            k = topla(s2, hedef)
        except Exception as e:   # noqa: BLE001 — tek görselin bulunamaması üretimi durdurmaz; raporlanır
            log("gorsel", f"✗ {gid}: {type(e).__name__}: {str(e)[:160]}")
            continue
        uygun, neden = lisans_uygun(k)
        if not uygun:
            log("gorsel", f"✗ {gid}: {neden}; kullanılmaz")
            sil(gid)
            continue
        baslik, sha = (k.get("toplama") or {}).get("baslik"), k.get("sha256")
        if (baslik and baslik in basliklar) or (sha and sha in shalar):
            log("gorsel", f"✗ {gid}: aynı dosya daha önce alındı ({baslik}); tekrar kullanılmaz")
            sil(gid)
            continue
        try:
            tarihi_gorsel.dogrulanmis_dosya(gid)
        except Exception as e:   # noqa: BLE001
            log("gorsel", f"✗ {gid}: lisans/dosya kapısı: {str(e)[:160]}")
            continue
        basliklar.update([baslik] if baslik else [])
        shalar.update([sha] if sha else [])
        kimlikler.add(gid)
        alinan.append({"gorsel_id": gid, "aciklama": s.get("aciklama") or k.get("eser_adi"), "lisans": k["lisans_turu"],
                       "kaynak_url": k.get("kaynak_url"), "tur": k.get("gorsel_turu"), "sahne": s.get("sahne"),
                       "commons_baslik": baslik, **({"atif": k["atif"]} if k.get("atif") else {})})
        log("gorsel", f"✓ {gid}: {k['lisans_turu']} ({neden}) {k.get('cozunurluk')} — {baslik}")
    return alinan


def gorsel_kapisi(bicim: str, gorseller: list[dict], senaryo: dict | None = None) -> list[str]:
    """Faz-62d: render'a geçmeden önce (1) en az EN_AZ_GORSEL[bicim] benzersiz görsel indirilmiş, (2) senaryo bunları
    benzersiz kullanıyor (bir görsel bir kez) ve en az o kadar farklı görsel içeriyor olmalı."""
    en_az = EN_AZ_GORSEL[bicim]
    h = []
    ids = {g["gorsel_id"] for g in gorseller}
    if len(ids) < en_az:
        h.append(f"{bicim}: {len(ids)} benzersiz tarihî görsel indirildi; en az {en_az} gerekli (render'a geçilmez)")
    if senaryo is not None:
        kul = [(c["niyet"].get("gorsel25d") or {}).get("gorsel_id") for c in senaryo["cumleler"]
               if c["niyet"]["tur"] == "gorsel25d"]
        tekrar = sorted({x for x in kul if kul.count(x) > 1})
        if tekrar:
            h.append(f"{bicim}: aynı görsel birden fazla cümlede: {tekrar}")
        if len(set(kul)) < en_az:
            h.append(f"{bicim}: senaryoda {len(set(kul))} farklı tarihî görsel; en az {en_az} gerekli")
    return h


# ------------------------------------------------------------------ 4) senaryo

ANA_FIKIR_HATASI = "Shorts senaryosunun tek bir 'ana_fikir' cümlesi olmalı"   # anlati.shorts_denetle (değişmez)
ANA_FIKIR_KURALI = ("ANA FİKİR (zorunlu): senaryo JSON'unun KÖKÜNDE tam olarak BİR 'ana_fikir' alanı olmalı — videonun "
                    "tek ana fikrini özetleyen TEK bir Türkçe cümle (metin, en az 10 karakter; liste ya da cümle kimliği "
                    "değil). Ne 0 ne 2: 'ana_fikir' alanı hiç eksik olamaz ve ikinci bir ana fikir yazılmaz. Hiçbir "
                    "cümlenin 'amac'ı, niyet türü ya da rolü 'ana_fikir' DEĞİLDİR (amaçlar yalnız amaç sırasındakiler).")


def ana_fikir_sayimi(s) -> dict:
    """Faz-67b: senaryodaki ana fikir işaretleri — kök alanın durumu ve 'ana_fikir' olarak işaretlenmiş cümleler."""
    if not isinstance(s, dict):
        return {"kok": "yok", "cumleler": []}
    k = s.get("ana_fikir")
    kok = ("gecerli" if isinstance(k, str) and len(k.strip()) >= 10 else
           "yok" if k in (None, "") else f"gecersiz ({type(k).__name__})")
    isaretli = [c.get("id") or "?" for c in (s.get("cumleler") or []) if isinstance(c, dict) and (
        "ana_fikir" in (c.get("amac"), c.get("tur"), c.get("rol"), (c.get("niyet") or {}).get("tur")) or c.get("ana_fikir"))]
    return {"kok": kok, "cumleler": isaretli}


def ana_fikir_geri_beslemesi(onceki) -> str:
    """Faz-67b: ana_fikir hatasında önceki senaryodaki sayımı söyleyen yerel düzeltme yönü."""
    say = ana_fikir_sayimi(onceki)
    n = (1 if say["kok"] == "gecerli" else 0) + len(say["cumleler"])
    return (f"- ANA FİKİR DÜZELTMESİ: önceki senaryoda {n} ana fikir işareti var (kök 'ana_fikir' alanı: {say['kok']}; "
            f"'ana_fikir' olarak işaretlenmiş cümle sayısı: {len(say['cumleler'])}"
            + (f" — {', '.join(say['cumleler'])}" if say["cumleler"] else "") + "). TAM OLARAK 1 olmalı: kökte tek bir "
            "'ana_fikir' cümlesi yaz" + (", bu cümlelerdeki 'ana_fikir' işaretini kaldırıp amaç sırasındaki uygun amacı ver"
                                         if say["cumleler"] else "") + "; başka hiçbir cümleyi değiştirme.")


# Faz-67c: sinematik Shorts'ta yapay alt süre (45 sn), cümle sayısı (10) ve cümle başına kelime (14) sınırı yok.
# Tek teknik sınır YouTube Shorts'un 60 sn üst sınırı; 20 sn altı yalnızca boş/yarım anlatıyı yakalar.
SINEMATIK_SHORTS_SURE = (20.0, 60.0)
SINEMATIK_SURE_KURALI = ("ANLATIM (sinematik Shorts): akıcı, vurucu, doğal bir belgesel anlatımı yaz. Cümle sayısı ve "
                         "cümle uzunluğu SERBEST; anlatımı yapay olarak uzatma ya da doldurma. Tek teknik sınır: ölçülen "
                         f"seslendirme toplamı en çok {SINEMATIK_SHORTS_SURE[1]:.0f} sn (YouTube Shorts üst sınırı); "
                         "30–45 sn'lik sıkı bir anlatım idealdir.")


ALINTI_KURALI = ("ALINTI (isteğe bağlı, en çok 1): kartlarda AYNEN geçen tarihî bir söz, ferman ya da kitabe metni varsa o "
                 "cümleye \"alinti\": {\"metin\": \"<karttaki sözün kendisi>\", \"kaynak\": \"<kim/ne, kısa>\"} ekle; bu cümle "
                 "parşömen/taş yazıt kartıyla ve farklı ses tonuyla gösterilir. Kartta olmayan söz UYDURMA; yoksa ekleme.")


def sinematik_istem(temel: str) -> str:
    """Faz-67c: ortak Shorts isteminin (senaryo_uretici.istem — blender3d ile ortak, değişmez) cümle/kelime satırını
    sinematik serbest anlatım satırıyla değiştirir; satır bulunamazsa geçersiz kılma notu eklenir."""
    from motor.uretim import veri
    k = veri.kural("shorts")["cumle"]
    eski = f"- En çok {k['en_cok']} cümle, cümle başına en çok {k['en_cok_kelime']} kelime."
    yeni = "- Cümle sayısı ve uzunluğu serbest (doğal belgesel üslubu); yalnız toplam seslendirme 60 sn'yi aşmasın."
    if eski in temel:
        return temel.replace(eski, yeni)
    return temel + "\n" + yeni + " (Bu kural önceki cümle/kelime sınırlarının yerine geçer.)"


def sinematik_kurallari(konu: dict, gorseller: list[dict], ara: dict | None = None) -> str:
    """Faz-67 sinematik Shorts istemi: yalnız 'harita' ve 'gorsel25d' (AI dönem sahnesi); 3D yok.
    Faz-69: harita yalnız coğrafya/ordu hareketi/kuşatma anlatıya katkı sağlıyorsa (kalite.harita_gerekli); ölçek zorunlu."""
    from motor.studyo import kalite
    evreler = (konu.get("harita") or {}).get("evreler") or []
    if (ara or {}).get("kartlar") and evreler and not kalite.harita_gerekli(konu, ara):
        evreler = []   # biyografi / antlaşma / iç siyaset / tek mekân: gereksiz harita yok
    satir = ["GÖRSEL TÜR KURALLARI (zorunlu; SİNEMATİK MOD): niyet.tur yalnızca 'harita' ya da 'gorsel25d' olabilir. "
             "'3d' niyeti YASAK (bu üretimde 3D karakter yoktur).",
             ("Hedef karışım: " + ", ".join(f"{t} ≈%{int(v * 100)}" for t, v in SINEMATIK_KARISIM.items())
              + ". Savaş, kuşatma, ilerleyiş, cephe değişimi anlatan cümlelerde ÖNCE 'harita' kullan; kişi, ordu, mekân, "
                "atmosfer ve sonuç cümlelerinde 'gorsel25d' dönem sahnesi.") if evreler else
             "Bütün cümlelerde 'gorsel25d' dönem sahnesi kullan."]
    if evreler:
        satir.append("harita niyeti: {\"tur\": \"harita\", \"evre\": <evre kimliği>, \"metin\": <BENZERSİZ harita başlığı>, "
                     "\"olcek\": <ölçek>} — yalnız coğrafi konum, sınır değişimi, kuşatma ya da ordu hareketi anlatan "
                     "cümlede; aynı evre ikinci kez ancak FARKLI 'metin' ile; evreler: "
                     + "; ".join(f"{e['id']} = {e.get('baslik', '')}" for e in evreler))
        satir.append(HARITA_OLCEK_KURALI)
    else:
        satir.append("Bu konuda harita anlatıya katkı sağlamıyor (ya da evre yok): 'harita' niyeti KULLANMA.")
    satir.append("gorsel25d niyeti: {\"tur\": \"gorsel25d\", \"gorsel25d\": {\"gorsel_id\": <kimlik>}, \"aciklama\": "
                 "<çekim tarifi>} — " + ACIKLAMA_KURALI + " Kamera hareketini YAZMA (motor anlatıya göre atar). Yalnızca "
                 f"şu dönem sahneleri (cümleyle ilgili olanı seç; HER GÖRSEL EN ÇOK BİR KEZ; en az {EN_AZ_GORSEL['shorts']} "
                 "farklı görsel kullan): " + "; ".join(f"{g['gorsel_id']} = {g['aciklama']}" for g in gorseller))
    satir.append(SINEMATIK_SURE_KURALI)   # Faz-67c: alt süre / cümle / kelime baskısı yok, yalnız 60 sn üst sınırı
    satir.append(kanca_kurali())
    satir.append(ANA_FIKIR_KURALI)   # Faz-67b
    satir.append(ALINTI_KURALI)      # Faz-68
    return "\n".join(satir)


def gorsel_kurallari(konu: dict, gorseller: list[dict], motor: str = "blender3d", ara: dict | None = None) -> str:
    if motor == "sinematik":
        return sinematik_kurallari(konu, gorseller, ara)
    evreler = (konu.get("harita") or {}).get("evreler") or []
    satir = ["GÖRSEL TÜR KURALLARI (zorunlu): niyet.tur yalnızca '3d', 'harita' ya da 'gorsel25d' olabilir."]
    hedef = ", ".join(f"{t} ≈%{int(v * 100)}" for t, v in (HEDEF_KARISIM_SAHNE3D if sahne3d_modu() else HEDEF_KARISIM).items())
    satir.append(f"Hedef karışım (cümle sayısına göre): {hedef}. Aynı tür üç cümleden fazla art arda gelmesin.")
    if evreler:
        satir.append("harita niyeti: {\"tur\": \"harita\", \"evre\": <evre kimliği>, \"metin\": <BENZERSİZ harita başlığı>, "
                     "\"metin_katmani\": <kısa yazı>} — aynı evre ikinci kez ancak FARKLI 'metin' ile; evreler: "
                     + "; ".join(f"{e['id']} = {e.get('baslik', '')}" for e in evreler))
    else:
        satir.append("Bu konuda harita evresi yok: 'harita' niyeti KULLANMA.")
    if gorseller:
        satir.append("gorsel25d niyeti: {\"tur\": \"gorsel25d\", \"gorsel25d\": {\"gorsel_id\": <kimlik>}, \"aciklama\": "
                     "<çekim tarifi>} — " + ACIKLAMA_KURALI + " Yalnızca şu "
                     f"görseller (anlatılan cümleyle ilgili olanı seç; HER GÖRSEL EN ÇOK BİR KEZ; en az "
                     f"{EN_AZ_GORSEL['shorts']} farklı görsel kullan): "
                     + "; ".join(f"{g['gorsel_id']} = {g['aciklama']}" for g in gorseller))
    else:
        satir.append("Kullanılabilir tarihî görsel yok: 'gorsel25d' niyeti KULLANMA.")
    if sahne3d_modu():   # Faz-77b: eski oyuncu kütüphanesi yok → 3D sahneler sahne3d set/aksiyon/mekân/kamera ile
        satir.append(sahne3d_kurali(konu))
        a, b = konu["hedef_sure_sn"]
        satir.append(f"SÜRE: ölçülen seslendirme toplamı {a}–{b} sn olmalı; 10–11 cümle, cümle başına 10–14 kelime "
                     f"(kanca hariç); '3d' cümleleri 12–16 kelime olsun ki 3D toplamı en az {EN_AZ_3D_SN:.0f} sn tutsun.")
        satir.append(kanca_kurali())
        return "\n".join(satir)
    satir.append("3d niyeti yukarıdaki rol/eylem/arazi kurallarına uyar; belirli kişiler temsilî karakterle gösterilir.")
    satir.append(ROL_KURALI)
    kat = rol_katalogu(konu)
    satir.append(rol_katalogu_kurali(kat, mesafe_kisitlari(konu, kat)))
    satir.append(f"3D ÇEŞİTLİLİK (zorunlu): en az {_shorts_3d_esik()[0]} 3D çekim gerekir (en az {EN_AZ_3D_CUMLE} AYRI "
                 "'3d' cümle yaz — bir cümlenin iki çekime bölünmesi ayrı cümle sayılmaz; uzun 3D cümle iki çekim olur); "
                 f"3D cümlelerde 'mesafe' en az {_shorts_3d_esik()[1]} farklı değer almalı "
                 "(en az biri 'orta', biri 'uzak'); eylemleri çeşitlendir. Bu şart her düzeltme turunda da geçerlidir.")
    satir.append(aci_kovasi_kurali())
    a, b = konu["hedef_sure_sn"]
    satir.append(f"SÜRE: ölçülen seslendirme toplamı {a}–{b} sn olmalı; bunun için 9–10 cümle, cümle başına 10–14 kelime yaz "
                 f"(kanca hariç).")
    satir.append(kanca_kurali())
    return "\n".join(satir)


# ------------------------------------------------------------------ Faz-77b sahne3d planlama modu
EN_AZ_3D_SN = 25.0              # 45 sn Shorts'ta en az 25 sn gerçek 3D (sahne3d) görüntü
SAHNE3D_SAHNE = (3, 5)          # Shorts: 3–5 ayrı 3D sahne (her sahne: set + aksiyon + mekân + kamera + hareket)


def sahne3d_modu() -> bool:
    from motor.sahne3d import yonlendirme
    return yonlendirme.plan_modu()["mod"] == "sahne3d"


def sahne3d_kurali(konu: dict) -> str:
    from motor.sahne3d import yonlendirme
    from motor.uretim import veri
    kat = yonlendirme.katalog()
    kam = veri.kural("kamera")["cekimler"]
    a, b = SAHNE3D_SAHNE
    return "\n".join([
        f"3D SAHNE (zorunlu): '3d' niyeti Blender 3D sahne yönetmeniyle çekilir. Senaryoda {a}–{b} AYRI 3D sahne "
        f"kur (sahne kimliği 'A','B','C'…); her sahne en az bir '3d' cümlesi, toplam en az {_shorts_3d_esik()[0]} '3d' "
        f"cümle; '3d' cümlelerinin seslendirme toplamı en az {EN_AZ_3D_SN:.0f} sn (videonun yarısından fazlası 3D).",
        "3d niyeti biçimi: {\"tur\": \"3d\", \"mesafe\": \"orta\"|\"uzak\", \"aciklama\": <aksiyonun görsel tarifi>, "
        "\"sahne3d\": {\"sahne\": \"A\", \"set\": <set>, \"aksiyon\": <aksiyon>, \"mekan\": <kısa mekân tarifi>, "
        "\"kamera\": <kamera türü>, \"hareket\": <kısa hareket tarifi>}}. 'roller' YAZMA (oyuncu kütüphanesi yok).",
        "Setler ve aksiyonları (YALNIZ bunlar): " + "; ".join(
            f"{s} = {v['aciklama']} [aksiyon: {', '.join(v['aksiyonlar']) or '-'}]" for s, v in kat.items()),
        "Kamera türleri (mesafe → tür): " + "; ".join(
            f"{k} ({'/'.join(m for m in x['mesafeler'] if m != 'yakin')}, {x['hareket']})" for k, x in kam.items()
            if set(x["mesafeler"]) - {"yakin"}),
        "3D ÇEŞİTLİLİK: 3D cümlelerde 'mesafe' hem 'orta' hem 'uzak' olsun; ardışık 3D cümleler farklı kamera türü ve "
        "hareketi kullansın; aynı sahne (set+aksiyon) en çok iki cümlede. Fotoğraf (gorsel25d) 3D sayılmaz."])


# Faz-64c: rolsüz 3D niyeti planda oyuncusuz (kamerasız) çekime dönüşür; senaryo kapısında yakalanır.
ROL_KURALI = ("3D ROL (zorunlu): 'tur': '3d' olan HER cümlede 'roller' boş olamaz; her öğede oyuncuya dönüşecek 'rol' "
              "yazılır (ör. Osmanlı süvarileri = {\"rol\": \"suvari\", \"donem\": \"osmanli-15yy\", \"adet\": 6}; "
              "Akkoyunlu okçuları = {\"rol\": \"okcu\", \"donem\": \"akkoyunlu-15yy\", \"adet\": 4}). Rol yazamıyorsan "
              "o cümle için 'harita' ya da 'gorsel25d' seç.")
# Faz-64c/69c: kanca üst sınırı kurallar/shorts.yaml'dan (Faz-69c: 2.8 sn — soru/çelişki kancaları Türkçe Edge-TTS ile
# 2.2–2.6 sn sürebiliyor); istem 2.3 sn hedefle ve 3–4 kelimeyle daha kısa kanca ister.
KANCA_HEDEF_SN = 2.3
KANCA_KELIME = "3–4"


# ------------------------------------------------------------------ Faz-69 hikâye anlatımı (Shorts + uzun)

DOLGU_IFADELERI = ("aslında", "kısacası", "işte", "bu noktada", "o dönemde", "bir anlamda", "şunu söylemek gerekir",
                   "gerçekten de", "tabii ki", "elbette")
OZET_ACILISLARI = ("kısacası", "özetle", "sonuç olarak", "toparlarsak", "özetlemek gerekirse")
HIKAYE_SHORTS = (
    "HİKÂYE (zorunlu): İLK cümle (ilk 2–3 sn) izleyiciyi durduran bir SORU, ÇELİŞKİ ya da ŞAŞIRTICI OLGU olsun; kancada en "
    "çok bir sayı/yıl. Peş peşe yıl, tarih ya da kuru ansiklopedik sayı YIĞMA (bir cümlede en çok iki sayı; iki ardışık "
    "cümle sayı listesi olmasın). Akış merak → gerilim → kırılma anı → sonuç. FİNAL yalnız özet DEĞİL: akılda kalacak vurucu "
    "bir sonuç ya da tarihî ironi bırak (\"kısacası/özetle\" ile başlama). Ardışık cümleler aynı kalıpla başlamasın; "
    "dolgu ifadesi (" + ", ".join(DOLGU_IFADELERI[:6]) + ") kullanma. Kesin olmayan sayı/iddiayı \"kaynaklara göre…\" ya "
    "da \"tahminen…\" ile dengeli söyle.")
HIKAYE_UZUN = (
    "BÖLÜM HİKÂYE YAPISI (zorunlu): her bölüm SORU/GİZEM ile açılır → GELİŞME/KRİZ → KIRILMA ANI → son cümle bir sonraki "
    "bölüme MERAK KÖPRÜSÜ kurar (son bölüm hariç). Peş peşe yıl/sayı yığma; ardışık cümleler aynı kalıpla başlamasın; "
    "dolgu ifadesi kullanma; kesin olmayan sayıyı \"kaynaklara göre…\" ya da \"tahminen…\" ile ver.")


KONUSMA_DILI = (
    "KONUŞMA DİLİ (zorunlu): metin OKUNMAK için değil DİNLENMEK için yazılır. Ansiklopedi dili yok: uzun, çok yan cümleli "
    "ve virgül zinciriyle uzayan cümleleri kısa, ritmik, nefes alan cümlelere böl (bir cümlede tek düşünce; uzunluk "
    "serbest ama dinleyici tek nefeste izleyebilsin). Edilgen ve resmî kalıplar yerine canlı, somut anlatım. Ton sürekli bağıran fragman tonu DEĞİL: sakin "
    "akışla başla, gerilime ve kırılma anına doğal biçimde yüksel, sonra sükûnetle bitir. Ünlemi abartma.")


# Faz-70: yumuşak (üslup/süre) kapı hataları — 3 deneme + hedefli onarım sonrasında yalnız bunlar kaldıysa üretim
# durmaz: en az hatalı deneme seçilir, uyarılar kalite raporuna yazılır. Yapısal hatalar (şema, görsel/evre kimliği,
# ana fikir, JSON, 60 sn Shorts sınırı, boş senaryo) her zaman durdurur.
YUMUSAK_HATALAR = (
    re.compile(r"^kanca seslendirmesi [\d.]+ sn sürüyor \(ölçülen\); en çok [\d.]+ sn$"),
    re.compile(r"^kancayı kısalt: "),
    re.compile(r"^açılış kancası [\d.]+ sn sürüyor \(ölçülen\); en çok [\d.]+ sn$"),
    re.compile(r"^\S+: '(?:tartismali|belirsiz)' karta \(\S+\) dayanıyor ama kesin dille anlatılmış$"),
    re.compile(r"^kancada merak işareti yok"),
    re.compile(r"^\S+: kancada sayı/yıl yığını"),
    re.compile(r"^\S+: final yalnız özetliyor"),
    re.compile(r"^\S+: cümlede \d+ sayı/yıl — kuru sayı yığını"),
    re.compile(r"^\S+–\S+: ardışık cümleler yıl/sayı listesi"),
)


def yumusak_mi(hata: str) -> bool:
    return any(p.match(hata) for p in YUMUSAK_HATALAR)


def _sayilar(metin: str) -> list[str]:
    return re.findall(r"\d+(?:[.,]\d+)*", metin or "")


def anlati_kontrolu(s: dict) -> dict:
    """Faz-69: belirlenimci anlatı denetimi → {'hatalar': [...], 'uyarilar': [...]}. Hatalar: kancada sayı/yıl yığını,
    yalnız özetleyen final açılışı, sayı listesine dönen cümle/ardışık cümleler. Uyarılar: aynı kalıpla başlayan
    ardışık cümleler, dolgu ifadeleri. (Sinematikte hatalar senaryo kapısında geri beslenir; diğer yollarda raporlanır.)"""
    h, u = [], []
    cs = [c for c in s.get("cumleler") or [] if isinstance(c, dict)]
    if not cs:
        return {"hatalar": h, "uyarilar": u}
    kanca = next((c for c in cs if c.get("id") == s.get("kanca")), cs[0])
    if len(_sayilar(kanca.get("metin"))) >= 2:
        h.append(f"{kanca.get('id')}: kancada sayı/yıl yığını ({', '.join(_sayilar(kanca.get('metin')))}); soru, çelişki ya da "
                 "şaşırtıcı tek bir olguyla başla")
    final = next((c for c in cs if c.get("id") == s.get("final")), cs[-1])
    if str(final.get("metin", "")).strip().lower().startswith(OZET_ACILISLARI):
        h.append(f"{final.get('id')}: final yalnız özetliyor; vurucu bir sonuç ya da tarihî ironiyle bitir")
    for i, c in enumerate(cs):
        n = len(_sayilar(c.get("metin")))
        if n >= 3:
            h.append(f"{c.get('id')}: cümlede {n} sayı/yıl — kuru sayı yığını; en çok ikisini bırak")
        elif i and n >= 2 and len(_sayilar(cs[i - 1].get("metin"))) >= 2:
            h.append(f"{cs[i - 1].get('id')}–{c.get('id')}: ardışık cümleler yıl/sayı listesi; birini anlatıya çevir")
        bas = [w.lower() for w in re.findall(r"\w+", c.get("metin", ""))[:2]]
        if i and len(bas) == 2 and bas == [w.lower() for w in re.findall(r"\w+", cs[i - 1].get("metin", ""))[:2]]:
            u.append(f"{cs[i - 1].get('id')}–{c.get('id')}: aynı kalıpla başlıyor ('{' '.join(bas)}')")
        dol = [d for d in DOLGU_IFADELERI if re.search(r"(^|\W)" + re.escape(d) + r"(\W|$)", c.get("metin", "").lower())]
        if dol:
            u.append(f"{c.get('id')}: dolgu ifadesi ({', '.join(dol)})")
    return {"hatalar": h, "uyarilar": u}


HARITA_OLCEK_KURALI = ("Harita ölçeği ('olcek' alanı, zorunlu): stratejik_genel (geniş coğrafi bağlam, sınırlar, sefer "
                       "yolu) | ordu_hareketi (orduların yer değiştirmesi, ilerleme/çekilme) | taktik_detay (savaş alanında "
                       "kanat/merkez çatışması, kuşatma hattı).")


def harita_olcekleri(sen: dict, konu: dict) -> dict:
    """Faz-69: harita niyetlerinde geçersiz/eksik 'olcek' belirlenimci doldurulur: ilk evre → stratejik_genel, son evre →
    taktik_detay, diğerleri → ordu_hareketi. Senaryo kopyası döner."""
    from motor.uretim.planlayici import HARITA_OLCEKLERI
    ids = [e["id"] for e in (konu.get("harita") or {}).get("evreler") or []]
    o = json.loads(json.dumps(sen))
    for c in o.get("cumleler") or []:
        n = c.get("niyet") or {}
        if n.get("tur") == "harita" and n.get("olcek") not in HARITA_OLCEKLERI:
            e = n.get("evre")
            n["olcek"] = ("stratejik_genel" if ids and e == ids[0] and len(ids) > 1 else
                          "taktik_detay" if ids and e == ids[-1] else "ordu_hareketi")
    return o


def kanca_kurali() -> str:
    """Üst sınır kurallar/shorts.yaml'dan okunur (değiştirilmez); hedef onun altında güvenlik payı bırakır."""
    from motor.uretim import veri
    ust = float(veri.kural("shorts")["kanca"]["en_cok_sure_sn"])
    hedef = min(KANCA_HEDEF_SN, ust)
    return (f"KANCA (ilk cümle): EN FAZLA {KANCA_KELIME} kelime; ölçülen seslendirmesi {hedef:.1f} saniyenin ALTINDA olmalı "
            f"(üst sınır {ust:.1f} sn, aşılırsa senaryo reddedilir). Uzun sayı/yıl ve çok heceli sözcük yerine kısa bir soru "
            "ya da çarpıcı tek bir ifade kullan. İLK 2.5 SANİYE GERİLİM/KARAR KANCASI: kuru tarih ya da ansiklopedi "
            "tanımıyla AÇMA ('1071 yılında...', 'X tarihinde doğdu', '... bir savaştır' YASAK); doğrudan bir kırılma anı, "
            "ikilem ya da çarpıcı sonuçla aç (ör. 'Bir imparator nasıl esir düştü?').")


# Faz-64e: rolün ADININ dolu olması yetmez; planlayıcı oyuncuyu secici.sec(rol, dönem, mesafe, eylem, nesne) ile
# kurar (rol = derlenmiş takımların 'rol' alanı, dönem = takımın kit dönemi; eylem animasyonla, mesafe kaliteyle
# sınanır). Katalog ve kapı AYNI fonksiyonu (planlayici.oyuncu_sec) çağırır: ölçülen, varsayılan değil.
KATALOG_MESAFELERI = ("orta", "uzak")


def _eylemler() -> list[str]:
    from motor.uretim import veri
    return sorted({e for a in veri.kural("animasyon")["animasyonlar"].values() for e in a.get("eylemler", [])})


# Faz-66c: oyuncu kurulabilmesi yetmez — çekim planı uyum kuralı (motor/uretim/uyum.py: odak karakterin animasyonu
# istenen eylemin ya da kurallardaki yedek eylemin animasyonu olmalı) da tutmalı. Koreografi (cekim_kur) tek başına
# 'kilic_saldirisi' yapan odağı rakip yokken bekleme animasyonuna çevirir (gerçek koşu: odak animasyonu Idle_Shield_Loop).
_UYUM_ONBELLEK: dict = {}


def _odak_uyumu(niyet: dict, donem: str | None, karsi: list[str] | None = None) -> tuple[bool, str]:
    """(uyumlu mu, odak animasyonu ya da neden): planlayici.cekim_kur ile GERÇEKTEN kurulan çekimde uyum.py eylem kuralı."""
    from motor.uretim import planlayici, secici, veri
    e = niyet.get("eylem")
    if not e:
        return True, ""
    anahtar = (json.dumps(niyet, sort_keys=True, ensure_ascii=False), donem, tuple(karsi or ()),
               id(planlayici.cekim_kur), id(planlayici.oyuncu_sec), id(veri.takimlar), id(secici.eylem_animasyonlari))
    if anahtar not in _UYUM_ONBELLEK:
        c, eks, _ = planlayici.cekim_kur({"id": "KAT", "cumle": "KAT", "sure_sn": 4.0, "amac": "olay", "niyet": niyet},
                                         donem, 9 / 16, [], 1, karsi_donemler=list(karsi or []) or None)
        if not c.get("karakterler"):
            sonuc = (False, "; ".join(eks) or "çekim kurulamadı")
        else:
            anim = c["karakterler"][c.get("meta", {}).get("odak_indeks", 0)]["animasyon"]
            kabul = [e] + sorted(set(veri.kural("animasyon").get("eylem_yedekleri", {}).get(e, [])) - {e})
            sonuc = (any(anim in secici.eylem_animasyonlari(x) for x in kabul), anim)
        _UYUM_ONBELLEK[anahtar] = sonuc
    return _UYUM_ONBELLEK[anahtar]


def _kurulur(niyet: dict, donem: str | None, karsi: list[str] | None = None) -> bool:
    from motor.uretim import planlayici
    return bool(planlayici.oyuncu_sec(niyet, donem)[0]) and _odak_uyumu(niyet, donem, karsi)[0]


def rol_katalogu(konu: dict) -> dict[str, dict[str, list[str]]]:
    """{dönem: {rol: [oyuncuya dönüşebildiği VE uyum kuralından geçen eylemler]}} — konunun dönemleri, orta ya da uzak."""
    from motor.uretim import veri
    roller = sorted({t["rol"] for t in veri.takimlar().values()})
    karsi = list(konu.get("donemler") or [])
    kat: dict[str, dict[str, list[str]]] = {}
    for d in konu.get("donemler") or []:
        for r in roller:
            ok = [e for e in _eylemler() if any(_kurulur(
                {"tur": "3d", "eylem": e, "mesafe": m, "roller": [{"rol": r, "donem": d}]}, d, karsi)
                for m in KATALOG_MESAFELERI)]
            if ok:
                kat.setdefault(d, {})[r] = ok
    return kat


EN_AZ_3D_CUMLE = 3   # Faz-66c: tek 3D cümlenin bölünmesi (S7a/S7b) açı kovası çeşitliliğine yetmez


def aci_kovasi_kurali() -> str:
    """Faz-66c: çeşitlilik kapısının açı kovası eşiği + kamera türlerinin kovaları ve desteklediği mesafeler
    (kurallar/kamera.yaml; planlayici._aci_kovasi ile aynı sınıflama). Niyetin 'kamera' alanı planlayıcıda tercihtir."""
    from motor.uretim import planlayici, veri
    esik = int(veri.kural("cesitlilik")["en_az_farkli_aci_kovasi"])
    grup: dict[str, list[str]] = {}
    for ad, x in veri.kural("kamera")["cekimler"].items():
        grup.setdefault(planlayici._aci_kovasi(float(x["aci_derece"])), []).append(f"{ad} ({'/'.join(x['mesafeler'])})")
    return (f"KAMERA AÇISI (zorunlu çeşitlilik): 3D çekimler en az {esik} farklı açı kovasından olmalı. Her 3D cümlenin "
            "'kamera' alanına, cümlenin 'mesafe'sini destekleyen ve öteki 3D cümlelerden FARKLI kovadan bir tür yaz "
            "(parantezde desteklenen mesafeler): " + "; ".join(f"{kv}: {', '.join(v)}" for kv, v in grup.items()))


def plan_geri_beslemesi(hatalar: dict) -> list[str]:
    """Faz-66c: çekim planı kapısı hataları senaryoya geri beslenirken somut, silmesiz düzeltme yönü eklenir."""
    satir = [f"ÇEKİM PLANI KAPISI ({x}): {y}" for x, ys in hatalar.items() for y in ys][:12]
    metin = " ".join(satir)
    if "aci_kovasi" in metin:
        satir.append(f"ÇEKİM PLANI YÖNÜ (cesitlilik): 3D cümle silme; en az {EN_AZ_3D_CUMLE} AYRI 3D cümle tut ve 3D "
                     "cümlelerin 'kamera' alanına KAMERA AÇISI listesinden FARKLI açı kovalarından tür yaz")
    if re.search(r"farklı (hareket|plan|yukseklik) sayısı", metin):
        satir.append("ÇEKİM PLANI YÖNÜ (cesitlilik): 3D cümleleri silmeden mesafe/eylem/kamera çeşitliliğini artır; "
                     "gerekirse 3D cümle ekle")
    uyumsuz = sorted({m.group(1) for y in hatalar.get("uyum", []) for m in [re.match(r"(S\d+)\b.*eylem '", y)] if m},
                     key=lambda x: int(x[1:]))
    if uyumsuz:
        satir.append(f"ÇEKİM PLANI YÖNÜ (uyum): {', '.join(uyumsuz)} cümlesinin eylemi planlanan odak animasyonuyla "
                     "uyuşmuyor; 3D ROL KATALOĞU'ndaki uyumlu bir eylemle değiştir (sahneyi silme)")
    return satir


def mesafe_kisitlari(konu: dict, kat: dict[str, dict[str, list[str]]]) -> dict[tuple[str, str, str], str]:
    """Faz-66b: katalogdaki (dönem, rol, eylem) yalnız TEK mesafede kuruluyorsa o mesafe. Katalog orta ∪ uzak birleşimi
    olduğundan 'uzak'ta kurulamayan eylem de listede görünür (gerçek koşu: suvari + uzak + suvari_yuruyus)."""
    from motor.uretim import planlayici
    out = {}
    for d, roller in kat.items():
        for r, ey in roller.items():
            for e in ey:
                ok = [m for m in KATALOG_MESAFELERI if _kurulur(
                    {"tur": "3d", "eylem": e, "mesafe": m, "roller": [{"rol": r, "donem": d}]}, d,
                    list(konu.get("donemler") or []))]
                if len(ok) == 1:
                    out[(d, r, e)] = ok[0]
    return out


def rol_katalogu_kurali(kat: dict[str, dict[str, list[str]]], kisit: dict | None = None) -> str:
    if not kat:
        return "3D ROL KATALOĞU: bu konu için oyuncuya dönüşebilen rol yok — '3d' niyeti KULLANMA."
    kisit = kisit or {}
    satir = ["3D ROL KATALOĞU (TAM LİSTE; yalnız bunlar oyuncuya dönüşür — listede olmayan rol, dönem ya da "
             "rol-eylem eşleşmesi YAZMA; 'donem' alanına aşağıdaki dönem kimliğini aynen yaz):"]
    for d, roller in kat.items():
        for r, ey in roller.items():
            ad = [f"{e} (yalnız {kisit[(d, r, e)]})" if (d, r, e) in kisit else e for e in ey]
            satir.append(f"- donem '{d}', rol '{r}': eylem ∈ {{{', '.join(ad)}}}")
    if kisit:
        satir.append("  '(yalnız orta)' / '(yalnız uzak)' işaretli eylem YALNIZ o 'mesafe' ile yazılır.")
    return "\n".join(satir)


def _katla(x: str) -> str:
    """Büyük/küçük harf ve Türkçe harf farkını katlar ('Süvari' → 'suvari', 'Osmanlı-15yy' → 'osmanli-15yy')."""
    x = x.strip().replace("İ", "i").replace("I", "ı").lower().translate(str.maketrans("çğıöşü", "cgiosu"))
    return re.sub(r"[\s_]+", "_", x)


def rol_adlarini_esle(s: dict, konu: dict) -> list[str]:
    """Güvenli eşleme: yalnız harf/aksan/büyük-küçük farkıyla katalogdaki bir rol ya da konu dönemine BİREBİR denk gelen
    adlar düzeltilir (uydurma eş anlamlı yok: 'sipahi' → 'suvari' YAPILMAZ). Dönüş: yapılan eşlemeler."""
    from motor.uretim import veri
    roller = {_katla(r): r for r in {t["rol"] for t in veri.takimlar().values()}}
    donemler = {_katla(d): d for d in konu.get("donemler") or []}
    yapilan = []
    for c in s.get("cumleler") or []:
        n = c.get("niyet") or {}
        if n.get("tur") != "3d" or not isinstance(n.get("roller"), list):
            continue
        for r in n["roller"]:
            if not isinstance(r, dict):
                continue
            for alan, sozluk in (("rol", roller), ("donem", donemler)):
                v = r.get(alan)
                if isinstance(v, str) and v not in sozluk.values() and _katla(v) in sozluk:
                    r[alan] = sozluk[_katla(v)]
                    yapilan.append(f"{c.get('id')}: {alan} '{v}' → '{r[alan]}'")
    return yapilan


def oyuncu_hatalari(s: dict, konu: dict, kat: dict | None = None) -> list[str]:
    """Her 3D rol öğesi planlayıcıda (planlayici.oyuncu_sec, plan ile aynı dönem varsayılanı) oyuncuya dönüşmeli.
    Faz-66c: roller kuruluyorsa cümlenin çekimi de kurulur ve odak animasyonu çekim planı uyum kuralından geçmeli."""
    from motor.uretim import planlayici
    donem = (konu.get("donemler") or [None])[0]   # uretim_hatti.planla ile aynı varsayılan dönem
    h = []
    for c in s.get("cumleler") or []:
        n = c.get("niyet") or {}
        if n.get("tur") != "3d" or not isinstance(n.get("roller"), list):
            continue
        once = len(h)
        for i, r in enumerate(n["roller"]):
            if not isinstance(r, dict) or not isinstance(r.get("rol"), str) or not r["rol"].strip():
                continue   # rol_hatalari raporlar
            secilen, eksik = planlayici.oyuncu_sec(dict(n, roller=[r]), donem)
            if secilen:
                continue
            kat = rol_katalogu(konu) if kat is None else kat
            rd = r.get("donem") or donem
            if rd not in kat:
                ipucu = f"geçerli dönemler: {sorted(kat)}"
            elif r["rol"] not in kat[rd]:
                ipucu = f"'{rd}' döneminde geçerli roller: {sorted(kat[rd])}"
            else:
                ipucu = f"'{rd}' / '{r['rol']}' için geçerli eylemler: {', '.join(kat[rd][r['rol']])}"
                mes = n.get("mesafe", "orta")   # Faz-66b: katalog orta ∪ uzak; mesafeye özgü yön ver
                karsi = list(konu.get("donemler") or [])
                burada = [e for e in kat[rd][r["rol"]] if _kurulur(dict(n, eylem=e, roller=[r]), donem, karsi)]
                if mes != "orta" and _kurulur(dict(n, mesafe="orta", roller=[r]), donem, karsi):
                    ipucu += (f"; '{n.get('eylem')}' '{mes}' mesafede kurulamıyor ama 'orta'da kuruluyor: SAHNEYİ "
                              f"SİLME — 'mesafe'yi 'orta' yap (başka 'uzak' 3D cümle kalıyorsa) ya da '{mes}' mesafede "
                              f"kurulan bir eylem seç: {', '.join(burada) or '-'}")
                elif burada != kat[rd][r["rol"]]:
                    ipucu += f"; '{mes}' mesafede kurulanlar: {', '.join(burada) or '-'} — sahneyi silme, eylemi değiştir"
            h.append(f"{c.get('id')}: 3D roller[{i}] ('{r['rol']}', {rd}) oyuncuya dönüşmüyor — "
                     f"{eksik[0] if eksik else 'uygun karakter yok'}; {ipucu}" + YEREL_DUZELTME)
        gecerli_rol = [r for r in n["roller"] if isinstance(r, dict) and isinstance(r.get("rol"), str) and r["rol"].strip()]
        if len(h) == once and gecerli_rol and n.get("eylem"):
            karsi = list(konu.get("donemler") or [])
            ok, anim = _odak_uyumu(n, donem, karsi)
            if not ok:
                odak = next((r for r in gecerli_rol if r.get("odak")), gecerli_rol[0])
                kat = rol_katalogu(konu) if kat is None else kat
                rd = odak.get("donem") or donem
                aday = [e for e in kat.get(rd, {}).get(odak["rol"], [])
                        if _kurulur(dict(n, eylem=e, roller=[odak]), donem, karsi)]
                h.append(f"{c.get('id')}: 3D eylem '{n['eylem']}' kuruluyor ama odak animasyonu '{anim}' bu eyleme uymuyor "
                         f"(çekim planı uyum kuralı); '{rd}' / '{odak['rol']}' için '{n.get('mesafe', 'orta')}' mesafede "
                         f"uyumlu eylemler: {', '.join(aday) or '-'}" + YEREL_DUZELTME)
    return h


def rol_hatalari(s: dict) -> list[str]:
    """3D niyetinde oyuncuya dönüşecek rol yoksa hata (boş 'roller', boş/eksik 'rol')."""
    h = []
    for c in s.get("cumleler") or []:
        n = c.get("niyet") or {}
        if n.get("tur") != "3d":
            continue
        roller = n.get("roller")
        if not isinstance(roller, list) or not roller:
            h.append(f"{c.get('id')}: 3D niyetinde 'roller' boş; oyuncuya dönüşecek en az bir 'rol' yaz "
                     "(ör. {\"rol\": \"suvari\", \"donem\": \"osmanli-15yy\"}) ya da harita/gorsel25d seç")
            continue
        for i, r in enumerate(roller):
            if not isinstance(r, dict) or not isinstance(r.get("rol"), str) or not r["rol"].strip():
                h.append(f"{c.get('id')}: 3D niyetinde roller[{i}].rol boş; oyuncuya dönüşecek rolü yaz "
                         "(ör. 'suvari', 'okcu')")
    return h


def senaryo_denetle(s: dict, ara: dict, konu: dict, gorseller: list[dict], olc=None, motor: str = "blender3d") -> list[str]:
    from motor.uretim import anlati, kunye, seslendirme, sozlesme
    h = sozlesme.senaryo_denetle(s, ara)
    if h:
        return h
    h += kunye.senaryo_hatalari(s, konu)   # Faz-74: muharebenin kesin yılı ve gerçek tarafları
    sinematik = motor == "sinematik"
    gecerli = {g["gorsel_id"] for g in gorseller}
    evreler = {e["id"] for e in (konu.get("harita") or {}).get("evreler") or []}
    haritalar: dict = {}
    for c in s["cumleler"]:
        n = c["niyet"]
        if n["tur"] == "gorsel25d" and (n.get("gorsel25d") or {}).get("gorsel_id") not in gecerli:
            h.append(f"{c['id']}: gorsel25d.gorsel_id listede yok (geçerli: {sorted(gecerli)})")
        elif n["tur"] == "gorsel25d" and not (n.get("aciklama") or n.get("metin")):
            h.append(f"{c['id']}: gorsel25d niyetinde 'aciklama' zorunlu (çekim metni)")
        if n["tur"] == "harita" and n.get("evre") not in evreler:
            h.append(f"{c['id']}: harita evresi geçersiz (geçerli: {sorted(evreler)})")
        elif n["tur"] == "harita":   # Faz-64: aynı evre + aynı başlık = birebir aynı harita çekimi (plan_denetim tekrarı)
            imza = (n.get("evre"), (n.get("metin") or "").strip())
            if imza in haritalar:
                h.append(f"{c['id']}: {haritalar[imza]} ile aynı harita (evre {imza[0]}, aynı başlık) — farklı 'metin' "
                         "başlığı ver ya da başka evre/görsel kullan")
            haritalar.setdefault(imza, c["id"])
        if n["tur"] == "bilgi_karti":
            h.append(f"{c['id']}: bilgi_karti kullanılmaz; 3d, harita ya da gorsel25d seç")
    if sinematik:   # Faz-67: 3D yok; rol/oyuncu/3D sayı ve mesafe kapıları uygulanmaz
        h += [f"{c['id']}: sinematik modda '3d' niyeti kullanılamaz; 'gorsel25d' dönem sahnesi ya da 'harita' seç"
              for c in s["cumleler"] if c["niyet"]["tur"] == "3d"]
        h += [x for x in gorsel_kapisi(s.get("format") or "shorts", gorseller, s) if "indirildi" not in x]
        from motor.studyo import kalite   # Faz-69: gereksiz harita ve anlatı (kanca/final/sayı yığını) kapıları
        if evreler and (ara or {}).get("kartlar") and not kalite.harita_gerekli(konu, ara) and not kunye.savas_konusu_mu(konu):
            h += [f"{c['id']}: harita bu konunun anlatısına katkı sağlamıyor (coğrafi/ordu hareketi dili yok); "
                  "'gorsel25d' dönem sahnesi kullan" for c in s["cumleler"] if c["niyet"]["tur"] == "harita"]
        if (s.get("format") or "shorts") == "shorts" and kunye.savas_konusu_mu(konu) and \
                not any(c["niyet"]["tur"] == "harita" for c in s["cumleler"]):   # Faz-75b: savaşta harita zorunlu
            h.append("savaş konusu: en az bir cümlenin niyeti 'harita' olmalı (taktik harita zorunlu)")
        h += anlati_kontrolu(s)["hatalar"]
        if h:
            return h
        return _sure_ve_anlati(s, konu, olc, sinematik=True)
    s3 = sahne3d_modu()
    if s3:   # Faz-77b: oyuncu kütüphanesi yok → rol/oyuncu yerine sahne3d set/aksiyon/sahne kapısı
        h += sahne3d_hatalari(s, konu)
    else:
        h += rol_hatalari(s)
        h += oyuncu_hatalari(s, konu)   # Faz-64e: rol adı dolu ama planlayıcı kuramıyorsa plan aşamasına geçmez
    h += [x for x in gorsel_kapisi(s.get("format") or "shorts", gorseller, s) if "indirildi" not in x]
    en_az_3d, en_az_mesafe = _shorts_3d_esik()
    mesafeler = {c["niyet"].get("mesafe", "orta") for c in s["cumleler"] if c["niyet"]["tur"] == "3d"}
    uc_d_cumle = sum(1 for c in s["cumleler"] if c["niyet"]["tur"] == "3d")
    if uc_d_cumle < EN_AZ_3D_CUMLE:   # Faz-66c: bölünmüş tek cümle (S7a/S7b) açı kovası çeşitliliğine yetmez
        h.append(f"{uc_d_cumle} ayrı 3D cümle; Shorts en az {EN_AZ_3D_CUMLE} ayrı 3D cümle ister (bir cümlenin "
                 "çekimlere bölünmesi sayılmaz; farklı mesafe ve kamera açısıyla 3D cümle ekle)" + SILME_YASAGI)
    if len(mesafeler) < en_az_mesafe:
        h.append(f"3D cümlelerde {len(mesafeler)} farklı mesafe ({', '.join(sorted(mesafeler)) or '-'}); çeşitlilik için en az "
                 f"{en_az_mesafe} (en az biri 'orta', biri 'uzak')" + SILME_YASAGI)
    if h:
        return h
    h = _sure_ve_anlati(s, konu, olc)
    if h:
        return h
    from motor.uretim import sahne_bolucu   # planla ile aynı ölçüm: ölçülen seslendirme + duraklamalar
    sureler = (olc or seslendirme.olc)(s["cumleler"])
    uc_d = sum(1 for t in sahne_bolucu.cekimlere_bol(s, sahne_bolucu.zaman_cizelgesi(s, sureler)) if t["niyet"]["tur"] == "3d")
    if s3:
        sn3 = uc_d_suresi(s, sureler)
        if sn3 + 1e-6 < EN_AZ_3D_SN:
            return [f"3D görüntü toplamı {sn3:.1f} sn; Shorts en az {EN_AZ_3D_SN:.0f} sn 3D ister (fotoğraf/harita "
                    "sayılmaz): bir 2.5D/harita cümlesini '3d' sahneye çevir ya da 3D cümleleri biraz uzat" + SILME_YASAGI]
    if uc_d < en_az_3d:
        return [f"{uc_d} 3D çekim; Shorts çeşitlilik kapısı (en az {en_az_3d} farklı kamera hareketi) için en az {en_az_3d} "
                "3D çekim gerekli: 3D cümle ekle (farklı mesafe ve eylemle)" + SILME_YASAGI]
    return []


def uc_d_suresi(s: dict, sureler: dict) -> float:
    """Faz-77b: ölçülen seslendirme zaman çizelgesinde niyeti '3d' olan cümlelerin görüntü süresi toplamı (sn)."""
    from motor.uretim import sahne_bolucu
    tur = {c["id"]: c["niyet"]["tur"] for c in s["cumleler"]}
    return round(sum(z["goruntu_son_sn"] - z["goruntu_bas_sn"] for z in sahne_bolucu.zaman_cizelgesi(s, sureler)
                     if tur.get(z["cumle"]) == "3d"), 3)


def sahne3d_hatalari(s: dict, konu: dict) -> list[str]:
    """Faz-77b: '3d' cümlelerinin sahne3d karşılığı (set/aksiyon, metinden ya da konudan çözülebilir) ve 3–5 ayrı sahne.
    Yalnız niyet türü '3d' olan cümleler sayılır (fotoğraf/2.5D 3D yerine geçmez)."""
    from motor.sahne3d import yonlendirme
    konu_metni = " ".join(str(konu.get(x, "")) for x in ("baslik", "kimlik", "aciklama"))
    h, sahneler = [], []
    for c in s["cumleler"]:
        n = c["niyet"]
        if n["tur"] != "3d":
            continue
        set_, ak, e = yonlendirme.niyet_cozumu(n, c.get("metin", ""), konu_metni)
        h += [f"{c['id']}: {x}" for x in e]
        if set_:
            sahneler.append((n.get("sahne3d") or {}).get("sahne") or f"{set_}/{ak or c['id']}")
    a, b = SAHNE3D_SAHNE
    farkli = len(dict.fromkeys(sahneler))
    if farkli < a:
        h.append(f"{farkli} ayrı 3D sahne; Shorts {a}–{b} ayrı 3D sahne ister (her sahneye ayrı 'sahne3d.sahne' kimliği, "
                 "set/aksiyon ve kamera ver)" + SILME_YASAGI)
    elif farkli > b:
        h.append(f"{farkli} ayrı 3D sahne; Shorts en çok {b} (bazı 3D cümleleri aynı sahne kimliğinde birleştir)")
    return h


def _sure_ve_anlati(s: dict, konu: dict, olc=None, sinematik: bool = False) -> list[str]:
    """Ölçülen TTS ile anlatı (kanca) ve toplam süre kapısı (her iki görsel motorunda aynı)."""
    from motor.uretim import anlati, sahne_bolucu, seslendirme
    sureler = (olc or seslendirme.olc)(s["cumleler"])
    hatalar, _ = anlati.shorts_denetle(s, sureler, sinematik=True) if sinematik else anlati.shorts_denetle(s, sureler)
    if hatalar:
        if any("kanca seslendirmesi" in x for x in hatalar):   # Faz-64c: geri beslemede somut kısaltma yönü
            hatalar = hatalar + [KANCA_KISALT]
        return hatalar
    toplam = sahne_bolucu.toplam_sure(sahne_bolucu.zaman_cizelgesi(s, sureler))
    if sinematik:   # Faz-67c: yalnız Shorts teknik üst sınırı (60 sn); alt sınır yalnız boş/yarım anlatı için
        a, b = SINEMATIK_SHORTS_SURE
        if toplam > b:
            return [f"ölçülen toplam süre {toplam:.1f} sn; YouTube Shorts üst sınırı {b:.0f} sn aşıldı: anlatımı biraz "
                    "kısalt (bir cümleyi sadeleştir ya da en az gerekli cümleyi çıkar; kanca ve finali koru)"]
        if toplam < a:
            return [f"ölçülen toplam süre {toplam:.1f} sn; anlatım çok kısa (en az {a:.0f} sn): olayı bir-iki doğal "
                    "cümleyle derinleştir"]
        return []
    a, b = konu["hedef_sure_sn"]
    if not a <= toplam <= b:
        yon = "cümleleri uzat ya da cümle ekle (en çok 10 cümle, cümle başına en çok 14 kelime)" if toplam < a else \
              ("cümleleri kısalt ya da bir cümle çıkar" if sinematik else
               "cümleleri kısalt ya da 3D olmayan bir cümle çıkar (3D cümleleri silme)")
        return [f"ölçülen toplam süre {toplam:.1f} sn; hedef {a}–{b} sn: {yon}"]
    return []


def _shorts_3d_esik() -> tuple[int, int]:
    """(en az 3D çekim, en az farklı 3D mesafe): çeşitlilik kapısının kendi eşiklerinden (kurallar/cesitlilik.yaml).
    Hareket eşiği n ise n farklı hareket için en az n 3D çekim; plan ölçeği eşiği mesafe çeşitliliğiyle gelir."""
    from motor.uretim import veri
    k = veri.kural("cesitlilik")
    return int(k["en_az_farkli_hareket"]), int(k["en_az_farkli_plan_olcegi"])


# Faz-64d: hedefli cümle onarımı. Doğrulayıcı (sozlesme) DEĞİŞMEZ; yalnız onun tartışmalı-dil hatası tek başına
# kaldığında, diğer cümleler / niyetler / kanca korunarak yalnız hatalı cümle(ler)in METNİ Gemini'ye yeniden yazdırılır.
HEDEFLI_ONARIM_EN_COK = 2
_TEMKIN_HATASI = re.compile(r"^(\S+): '(?:tartismali|belirsiz)' karta \((\S+)\) dayanıyor ama kesin dille anlatılmış$")
ONARIM_API_SEMASI = _nesne({"cumleler": {"type": "array", "minItems": 1, "items": _nesne(
    {"id": _S, "metin": _S}, ["id", "metin"])}}, ["cumleler"])


def temkin_hatali_cumleler(hatalar: list[str]) -> dict[str, list[str]] | None:
    """Hataların TAMAMI tartışmalı-dil hatasıysa {cümle kimliği: [kart kimlikleri]}; başka hata varsa None."""
    hedef: dict[str, list[str]] = {}
    for x in hatalar:
        m = _TEMKIN_HATASI.match(x)
        if not m:
            return None
        hedef.setdefault(m.group(1), []).append(m.group(2))
    return hedef or None


def temkin_var(metin: str) -> bool:
    """sozlesme.senaryo_denetle ile aynı ölçüt (küçük harfli metinde temkin ifadesi)."""
    from motor.uretim import veri
    return any(t in metin.lower() for t in veri.kural("dil_tr")["temkin_ifadeleri"])


def onarim_istemi(s: dict, hedef: dict[str, list[str]], ara: dict) -> str:
    from motor.uretim import veri
    kartlar = {c["id"]: c for c in ara.get("kartlar", [])}
    en_cok = veri.kural("shorts")["cumle"]["en_cok_kelime"]
    baglam = "\n".join(f"{c['id']}: {c['metin']}" for c in s["cumleler"])
    yaz = []
    for c in s["cumleler"]:
        if c["id"] in hedef:
            dayanak = "; ".join(f"{k} [{kartlar.get(k, {}).get('guven', '?')}]: {kartlar.get(k, {}).get('iddia', '')}"
                                for k in hedef[c["id"]])
            yaz.append(f"- {c['id']}: \"{c['metin']}\" — dayandığı tartışmalı kart(lar): {dayanak}")
    return f"""Aşağıdaki Türkçe Shorts senaryosunda YALNIZCA listelenen cümle(ler) tartışmalı bir karta dayandığı hâlde kesin
dille anlatılmış. Yalnız bu cümle(ler)i ihtiyatlı dille YENİDEN YAZ; diğer cümlelere dokunma.
Kurallar:
- Anlam ve olgular aynı kalır; yeni bilgi ekleme, bilgi çıkarma. Yalnız kesinlik ihtiyatla değiştirilir.
- Doğal bir Türkçe cümle kur; ifadeyi mekanik olarak başa yapıştırma. En çok {en_cok} kelime.
{kaynak_ihtiyati_kurali(ara)}
Senaryonun tamamı (bağlam; değiştirme):
{baglam}
Yeniden yazılacak cümle(ler):
{chr(10).join(yaz)}
Yanıt YALNIZCA JSON: {{"cumleler": [{{"id": "<cümle kimliği>", "metin": "<yeni metin>"}}]}}"""


KANCA_KISALT = f"kancayı kısalt: {KANCA_KELIME} kelimeye indir, hedef {KANCA_HEDEF_SN} sn altı"
_KANCA_SURE_HATASI = re.compile(r"^kanca seslendirmesi [\d.]+ sn sürüyor \(ölçülen\); en çok [\d.]+ sn$")


def yalniz_kanca_suresi(hatalar: list[str]) -> bool:
    """Faz-69c: hataların tamamı kanca süresi (+ kısaltma yönü) ise hedefli kanca onarımı yapılır."""
    return any(_KANCA_SURE_HATASI.match(x) for x in hatalar) and all(
        _KANCA_SURE_HATASI.match(x) or x == KANCA_KISALT for x in hatalar)


def kanca_onarim_istemi(s: dict) -> str:
    from motor.uretim import veri
    ust = float(veri.kural("shorts")["kanca"]["en_cok_sure_sn"])
    k = next(c for c in s["cumleler"] if c["id"] == s["kanca"])
    baglam = "\n".join(f"{c['id']}: {c['metin']}" for c in s["cumleler"])
    return f"""Aşağıdaki Türkçe Shorts senaryosunda YALNIZCA kanca cümlesi ({k['id']}) seslendirmede çok uzun sürüyor
(üst sınır {ust:.1f} sn). Yalnız bu cümleyi KISALTARAK yeniden yaz; diğer cümlelere dokunma.
Kurallar:
- Kancayı {KANCA_KELIME} KELİMEYE kısalt (zorunlu); ölçülen seslendirmesi {KANCA_HEDEF_SN} saniyenin altında olsun.
- Soru, çelişki ya da şaşırtıcı olgu korunur (merak işareti: soru, sayı ya da 'ama/bile/yalnızca/neden/nasıl' gibi).
- Uzun sayı/yıl ve çok heceli sözcük kullanma; yeni bilgi ekleme, olguyu değiştirme.
Senaryonun tamamı (bağlam; değiştirme):
{baglam}
Kısaltılacak kanca:
- {k['id']}: "{k['metin']}"
Yanıt YALNIZCA JSON: {{"cumleler": [{{"id": "{k['id']}", "metin": "<{KANCA_KELIME} kelimelik yeni kanca>"}}]}}"""


def kanca_onar(saglayici, s: dict, d: int) -> tuple[dict | None, list[str]]:
    """Faz-69c: hedefli kanca onarımı ('deneme<d>-onarim'). Yalnız kanca metni değişir; en çok 4 kelime."""
    ham = saglayici.tamamla(kanca_onarim_istemi(s), "senaryo",
                            {"bolum": f"deneme{d}-onarim", "yanit_semasi": ONARIM_API_SEMASI})
    try:
        veri_ = json_ayikla(ham)
    except (json.JSONDecodeError, TypeError) as e:
        return None, [f"kanca onarımı yanıtı JSON değil: {e}"]
    yeni = [x for x in (veri_.get("cumleler") if isinstance(veri_, dict) else None) or []
            if isinstance(x, dict) and x.get("id") == s["kanca"] and str(x.get("metin") or "").strip()]
    if len(yeni) != 1:
        return None, [f"kanca onarımı yalnız {s['kanca']} cümlesini döndürmeli"]
    m = str(yeni[0]["metin"]).strip()
    if len(m.split()) > 4:
        return None, [f"{s['kanca']}: onarılan kanca {len(m.split())} kelime (en çok 4)"]
    o = json.loads(json.dumps(s))
    for c in o["cumleler"]:
        if c["id"] == s["kanca"]:
            c["metin"] = m
            c.pop("okunus", None)
    return o, []


def hedefli_onar(saglayici, s: dict, hedef: dict[str, list[str]], ara: dict, d: int) -> tuple[dict | None, list[str]]:
    """Dönüş: (onarılmış senaryo, []) ya da (None, nedenler). Yalnız hedef cümlelerin 'metin'i değişir ('okunus'
    eski metne aitse düşürülür); id, kartlar, amaç, niyet (kamera/3D/harita), kanca ve final aynen korunur."""
    from motor.uretim import veri
    en_cok = veri.kural("shorts")["cumle"]["en_cok_kelime"]
    ham = saglayici.tamamla(onarim_istemi(s, hedef, ara), "senaryo",
                            {"bolum": f"deneme{d}-onarim", "yanit_semasi": ONARIM_API_SEMASI})
    try:
        veri_ = json_ayikla(ham)
    except (json.JSONDecodeError, TypeError) as e:
        return None, [f"hedefli onarım yanıtı JSON değil: {e}"]
    yeni = {}
    for x in (veri_.get("cumleler") if isinstance(veri_, dict) else None) or []:
        if isinstance(x, dict) and isinstance(x.get("id"), str) and isinstance(x.get("metin"), str) and x["metin"].strip():
            yeni[x["id"]] = x["metin"].strip()
    neden = []
    if set(yeni) != set(hedef):
        neden.append(f"hedefli onarım cümle kümesi uymuyor (istenen {sorted(hedef)}, gelen {sorted(yeni)})")
    for cid, m in sorted(yeni.items()):
        if cid in hedef and not temkin_var(m):
            neden.append(f"{cid}: onarılan metinde hâlâ ihtiyat ifadesi yok")
        if cid in hedef and len(m.split()) > en_cok:
            neden.append(f"{cid}: onarılan metin {len(m.split())} kelime (en çok {en_cok})")
    if neden:
        return None, neden
    o = json.loads(json.dumps(s))
    for c in o["cumleler"]:
        if c["id"] in yeni:
            c["metin"] = yeni[c["id"]]
            c.pop("okunus", None)
    return o, []


# Faz-66b: geri besleme mesajlarının kendisi de silmeye değil yerel düzeltmeye yönlendirir (kural/eşik değişmez)
SILME_YASAGI = (" — 3D cümleleri silme ya da 2.5D/haritaya çevirme; önceki turun 3D sahnelerini koru, eksikse 3D cümle "
                "ekle")
YEREL_DUZELTME = " — sahneyi SİLME: yalnız bu cümlenin mesafe/eylem/rol alanını katalogdan düzelt"


def _uc_d_sayisi(s: dict | None) -> int:
    cs = (s or {}).get("cumleler") if isinstance(s, dict) else None
    return sum(1 for c in cs or [] if isinstance(c, dict) and (c.get("niyet") or {}).get("tur") == "3d")


def hatali_cumleler(hatalar: list[str]) -> list[str]:
    """Hata mesajlarında adı geçen cümle kimlikleri (S5, alt çekim S3a → S3), sayı sırasıyla."""
    ids = {m for h in hatalar for m in re.findall(r"(?<![A-Za-z0-9])(S\d+)(?:[a-z])?(?![0-9])", h)}
    return sorted(ids, key=lambda x: int(x[1:]))


GERI_BESLEME_KURALLARI = [
    "Bu tur bir DÜZELTME turudur: hatayı en az değişiklikle gider; senaryoyu baştan yazma.",
    "3D cümleleri SİLMEK, 3D cümle sayısını AZALTMAK ya da 3D cümleleri 2.5D/harita cümlesine ÇEVİRMEK doğrulama "
    "hatasının çözümü DEĞİLDİR ve YASAKTIR.",
    "Shorts 3D çeşitlilik şartı bu turda da korunur: en az {en_az_3d} 3D çekim; 3D cümlelerde en az {en_az_mesafe} "
    "farklı 'mesafe' — en az biri 'orta', en az biri 'uzak'; en az {en_az_cumle} AYRI 3D cümle ve en az {en_az_aci} "
    "farklı kamera açısı kovası (KAMERA AÇISI listesi).",
    "Geçersiz rol/eylem/mesafe kombinasyonunda sahne SİLİNMEZ; sırayla: (1) 'uzak' mesafede kurulamıyorsa önce "
    "'mesafe'yi 'orta' yap (ama bu son 'uzak' 3D cümleyse 'uzak' kalsın ve 2. adıma geç); (2) eylem geçersizse aynı "
    "dönem ve rol için 3D ROL KATALOĞU'ndaki (mesafe işaretine uyan) bir eylemi seç; (3) gerekirse aynı tarafın "
    "katalogdaki başka bir rolünü seç.",
    "Hatalı sahnenin tarihî anlatı amacını (metin, kartlar, amac) koru; yalnız gereken niyet alanlarını değiştir.",
    "Yeni rol, eylem, animasyon, kamera, karakter, varlık ya da katalogda olmayan bir kombinasyon UYDURMA.",
    "Hata mesajında adı geçmeyen cümleleri (metin, niyet, mesafe, rol, eylem) AYNEN koru; önceki turda geçen sahneleri "
    "değiştirme.",
    "Bir düzeltme başka bir kuralı bozarsa onu da düzelt; ama yeni hatayı sahne silerek ya da zorunlu sayıları "
    "azaltarak çözme.",
]


GERI_BESLEME_SINEMATIK = [
    "Bu tur bir DÜZELTME turudur: hatayı en az değişiklikle gider; senaryoyu baştan yazma.",
    "Sinematik modda '3d' niyeti yoktur; yalnız 'harita' ve listedeki 'gorsel25d' dönem sahneleri.",
    "Hata mesajında adı geçmeyen cümleleri (metin, niyet, görsel) AYNEN koru; görsel ve harita uydurma.",
    "Kökteki 'baslik', 'kanca', 'final' ve TEK 'ana_fikir' alanlarını yanıtta mutlaka tekrar yaz (ana_fikir tam olarak 1).",
]


def geri_besleme_kurali(hatalar: list[str], onceki: dict | None, motor: str = "blender3d") -> str:
    """Faz-66b: Shorts geri besleme turunun zorunlu kuralları + (varsa) önceki senaryo ve korunacak/düzeltilecek
    cümleler. İlk turda (hata yok) boş döner: ilk istem değişmez."""
    if not hatalar:
        return ""
    from motor.uretim import veri
    en_az_3d, en_az_mesafe = _shorts_3d_esik()
    ek = {"en_az_cumle": EN_AZ_3D_CUMLE, "en_az_aci": int(veri.kural("cesitlilik")["en_az_farkli_aci_kovasi"])}
    satir = ["GERİ BESLEME KURALLARI (zorunlu):"] + (["- " + k for k in GERI_BESLEME_SINEMATIK] if motor == "sinematik" else [
        "- " + k.format(en_az_3d=en_az_3d, en_az_mesafe=en_az_mesafe, **ek) for k in GERI_BESLEME_KURALLARI])
    hatali = hatali_cumleler(hatalar)
    cs = (onceki or {}).get("cumleler") if isinstance(onceki, dict) else None
    if isinstance(cs, list) and cs:
        uc_d = [c for c in cs if isinstance(c, dict) and (c.get("niyet") or {}).get("tur") == "3d"]
        kimlik = [c.get("id") for c in cs if isinstance(c, dict)]
        if motor != "sinematik":
            satir.append(f"- Önceki turda {len(uc_d)} 3D cümle vardı (" + ", ".join(
                f"{c.get('id')}: {(c.get('niyet') or {}).get('mesafe', 'orta')}" for c in uc_d) +
                f"); bu tur en az {len(uc_d)} 3D cümle kalır.")
        if hatali:
            satir.append(f"- DÜZELTİLECEK cümleler: {', '.join(hatali)}. KORUNACAK cümleler (aynen): "
                         f"{', '.join(x for x in kimlik if x not in hatali) or '-'}.")
        if motor == "sinematik" and ANA_FIKIR_HATASI in hatalar:   # Faz-67b
            satir.append(ana_fikir_geri_beslemesi(onceki))
        satir.append("ÖNCEKİ SENARYO (temel al; yalnız düzeltilecek cümleleri değiştir):")
        govde = {"cumleler": [{a: c.get(a) for a in ("id", "metin", "amac", "kartlar", "niyet") if a in c}
                              for c in cs if isinstance(c, dict)]}
        if motor == "sinematik":   # Faz-67b: kök alanlar düşmesin (kök 'ana_fikir' eksik kalınca anlatı kapısı durur)
            govde = {**{a: onceki[a] for a in ("baslik", "ana_fikir", "kanca", "final") if onceki.get(a)}, **govde}
        satir.append(json.dumps(govde, ensure_ascii=False))
    else:
        if motor == "sinematik" and ANA_FIKIR_HATASI in hatalar:
            satir.append(ana_fikir_geri_beslemesi(onceki))
        if hatali:
            satir.append(f"- DÜZELTİLECEK cümleler: {', '.join(hatali)}.")
    return "\n".join(satir)


def senaryo_uret(saglayici, konu: dict, ara: dict, gorseller: list[dict], deneme: int = 3, olc=None,
                 ilk_hatalar: list[str] | None = None, onceki: dict | None = None,
                 motor: str = "blender3d") -> tuple[dict, list[dict]]:
    """onceki: önceki tur senaryosu (Faz-66b: plan kapısı geri beslemesinde planla verir); düzeltme turlarında istemde
    temel alınır ki geçerli 3D sahneler korunsun."""
    from motor.uretim import senaryo_uretici
    hatalar: list[str] = list(ilk_hatalar or [])   # Faz-64: önceki planın kapı hataları geri beslenebilir
    gecmis = []
    ek = () if motor == "blender3d" else (motor,)   # blender3d çağrı imzası Faz-66c ile aynı kalır
    adaylar: list[tuple] = []                       # Faz-70: (hata sayısı, deneme, senaryo, hatalar)
    tolerans = motor == "sinematik"
    son_ana_fikir = (onceki.get("ana_fikir").strip() if motor == "sinematik" and isinstance(onceki, dict)
                     and ana_fikir_sayimi(onceki)["kok"] == "gecerli" else None)
    for d in range(1, deneme + 1):
        temel = senaryo_uretici.istem(konu, ara, hatalar)
        istem = ((sinematik_istem(temel) if motor == "sinematik" else temel) + "\n"
                 + gorsel_kurallari(konu, gorseller, *ek, **({"ara": ara} if ek else {})) + "\n"
                 + kaynak_ihtiyati_kurali(ara, "shorts")
                 + (("\n" + kunye_kurali(konu)) if motor == "sinematik" and kunye_kurali(konu) else "")   # Faz-74
                 + (("\n" + harita_kurali(konu)) if motor == "sinematik" and harita_kurali(konu) else "")   # Faz-75b
                 + ("\n" + HIKAYE_SHORTS + "\n" + KONUSMA_DILI if motor == "sinematik" else "")   # Faz-69/70
                 + analitik_kurali())
        gb = geri_besleme_kurali(hatalar, onceki, *ek)   # Faz-66b: düzeltme turunda 3D koruma + yerel düzeltme
        if gb:
            istem += "\n" + gb
        ham = saglayici.tamamla(istem, "senaryo", {"bolum": f"deneme{d}", "yanit_semasi": shorts_api_semasi()})
        try:
            s = json_ayikla(ham)
        except (json.JSONDecodeError, TypeError) as e:
            hatalar = [f"yanıt JSON değil: {e}"]
            gecmis.append({"deneme": d, "hatalar": hatalar})
            continue
        s = normalize_senaryo(s, gorseller=gorseller)   # Faz-63: şema doğrulamasından ÖNCE (ve surum/konu
        #                                                 eklenmeden önce: wrapper açılabilsin); Faz-63e: 2.5D çekim metni
        if isinstance(s, dict):   # Faz-64e: yalnız harf/aksan farkı olan rol/dönem adları katalogla eşlenir
            for x in rol_adlarini_esle(s, konu):
                log("senaryo", f"deneme {d}: rol eşlemesi {x}")
        if isinstance(s, dict):
            s.setdefault("surum", 1)
            s["konu"] = konu["kimlik"]
            s.setdefault("format", konu["format"])
            if motor == "sinematik":   # Faz-69: dinamik tempo süre kapısında da hesaba katılır (60 sn tavanı korunur)
                s["tempo"] = "dinamik"
                if isinstance(s.get("cumleler"), list) and all(isinstance(c, dict) for c in s["cumleler"]):
                    from motor.uretim import ses_yonetmeni   # Faz-70: prozodi ölçülen süreye (kapıya) yansısın
                    s = ses_yonetmeni.yonet(s)
            if motor == "sinematik":   # Faz-67b: düzeltme turunda düşen kök ana fikir, bu çağrının önceki turundan
                say = ana_fikir_sayimi(s)   # (aynı Gemini yanıtı) yalnız hiçbir işaret yoksa ve tek adaysa korunur
                if say["kok"] == "yok" and not say["cumleler"] and son_ana_fikir:
                    s["ana_fikir"] = son_ana_fikir
                    log("senaryo", f"deneme {d}: kök 'ana_fikir' yanıtta yoktu; önceki turun ana fikri korundu")
                elif say["kok"] == "gecerli":
                    son_ana_fikir = s["ana_fikir"].strip()
        hatalar = senaryo_denetle(s, ara, konu, gorseller, olc, *ek) if isinstance(s, dict) else ["yanıt nesne değil"]
        if isinstance(s, dict) and isinstance(s.get("cumleler"), list) and _uc_d_sayisi(s) >= _uc_d_sayisi(onceki):
            onceki = s   # Faz-66b: sonraki düzeltme turu bunu temel alır; 3D'si azalan senaryo referans olmaz
        gecmis.append({"deneme": d, "hatalar": hatalar[:20]})
        log("senaryo", f"deneme {d}: {len(hatalar)} hata" + (f" — {hatalar[:3]}" if hatalar else ""))
        if not hatalar:
            return s, gecmis
        if isinstance(s, dict) and s.get("cumleler"):
            adaylar.append((len(hatalar), d, s, list(hatalar)))
        hedef = temkin_hatali_cumleler(hatalar)   # Faz-64d: yalnız 1–2 cümle ihtiyat diline takıldıysa hedefli onarım
        if hedef and len(hedef) <= HEDEFLI_ONARIM_EN_COK:
            onarilan, neden = hedefli_onar(saglayici, s, hedef, ara, d)
            h2 = senaryo_denetle(onarilan, ara, konu, gorseller, olc, *ek) if onarilan is not None else neden
            gecmis[-1]["hedefli_onarim"] = {"cumleler": sorted(hedef), "hatalar": h2[:20]}
            log("senaryo", f"deneme {d} hedefli onarım ({', '.join(sorted(hedef))}): {len(h2)} hata")
            if onarilan is not None and not h2:
                return onarilan, gecmis
            if onarilan is not None:
                adaylar.append((len(h2), d, onarilan, list(h2)))
        elif isinstance(s, dict) and s.get("kanca") and yalniz_kanca_suresi(hatalar):   # Faz-69c: yalnız kanca uzun
            onarilan, neden = kanca_onar(saglayici, s, d)
            h2 = senaryo_denetle(onarilan, ara, konu, gorseller, olc, *ek) if onarilan is not None else neden
            gecmis[-1]["hedefli_onarim"] = {"cumleler": [s["kanca"]], "tur": "kanca", "hatalar": h2[:20]}
            log("senaryo", f"deneme {d} kanca onarımı ({s['kanca']}): {len(h2)} hata")
            if onarilan is not None and not h2:
                return onarilan, gecmis
            if onarilan is not None:
                adaylar.append((len(h2), d, onarilan, list(h2)))
    if tolerans:   # Faz-70: yalnız yumuşak hatalar kaldıysa en az hatalı deneme (uyarıyla) — yapısal hatada durur
        yumusak = sorted((a for a in adaylar if a[3] and all(yumusak_mi(x) for x in a[3])), key=lambda a: (a[0], a[1]))
        if yumusak:
            n, d_, s_, h_ = yumusak[0]
            gecmis.append({"tolere": True, "deneme": d_, "uyarilar": h_[:20]})
            log("senaryo", f"yalnız üslup/süre uyarıları kaldı; deneme {d_} ({n} uyarı) seçildi — üretim sürüyor")
            return s_, gecmis
    raise UretimHatasi("senaryo", f"{deneme} denemede kapıdan geçen senaryo üretilemedi: {hatalar[:8]}")


# ------------------------------------------------------------------ 5) çekim planı ve paralel parçalar

RENDER_MALIYETI = {"3d": 60.0, "harita": 7.0, "gorsel25d": 5.0}   # duvar sn / video sn (ölçülen yaklaşık oranlar)


def parcalara_bol(plan: dict, parca_sayisi: int) -> list[dict]:
    """Çekimleri en çok `parca_sayisi` paralel parçaya dengeli böler (en pahalı işler önce).
    Shorts: yalnız 3D (Faz-62b ile aynı; harita/2.5D kurguda çizilir). Uzun: bütün türler maliyet ağırlığıyla
    (15–20 dk'lık harita + 2.5D çizimi de paralel yürür)."""
    uzun = plan.get("format") == "uzun"
    secili = [c for c in plan["cekimler"] if uzun or c["tur"] == "3d"]
    maliyet = {c["id"]: c["sure_sn"] * (RENDER_MALIYETI.get(c["tur"], 5.0) if uzun else 1.0) for c in secili}
    secili.sort(key=lambda c: (-maliyet[c["id"]], c["id"]))
    n = max(1, min(parca_sayisi, len(secili)))
    parcalar = [{"parca": i, "cekimler": [], "sure_sn": 0.0, "maliyet": 0.0} for i in range(n)]
    for c in secili:
        p = min(parcalar, key=lambda x: (x["maliyet"], x["parca"]))
        p["cekimler"].append(c["id"])
        p["sure_sn"] = round(p["sure_sn"] + c["sure_sn"], 2)
        p["maliyet"] = round(p["maliyet"] + maliyet[c["id"]], 1)
    if not uzun:
        for p in parcalar:
            p.pop("maliyet")
    return parcalar


def _sahne3d_katalogu_final() -> list[dict]:
    """Uzun video 3D seçenekleri: yalnız FINAL set QA'sından geçen Blender setleri ve çeşitli kamera planları."""
    from motor.sahne3d import yonlendirme, varlik_deposu
    from motor.uretim import veri

    kamera = veri.kural("kamera")["cekimler"]
    # Kamera/mesafe eşleşmeleri doğrudan kamera.yaml'dan doğrulanır. Aynı fiziksel aksiyon farklı sinematik
    # ölçek ve hareketlerle ayrı çekim seçeneği olabilir; katalog öğeleri tekrarlandığında scene kimliği farklıdır.
    varyantlar = {
        "kosan_suvari": [("yan_takip", "orta"), ("capraz_yorunge", "uzak"),
                         ("arkadan_uzak", "uzak"), ("drone_gecis", "uzak"), ("tele_kalabalik", "uzak")],
        "yuruyen_ordu": [("kurulus_genis", "uzak"), ("tele_kalabalik", "uzak"),
                         ("yuksek_genis", "uzak"), ("yan_takip", "uzak")],
        "mancinik_atisi": [("alcak_yaklasma", "orta"), ("el_kamerasi", "orta"),
                           ("yuksek_genis", "uzak"), ("drone_gecis", "uzak")],
        "yuruyus": [("orta_konusma", "orta"), ("alcak_yaklasma", "orta"),
                    ("capraz_yorunge", "orta"), ("kurulus_genis", "uzak")],
        "gemi_seferi": [("drone_gecis", "uzak"), ("yuksek_genis", "uzak"),
                        ("yan_takip", "uzak"), ("capraz_yorunge", "uzak")],
    }
    out = []
    for set_id, bilgi in yonlendirme.katalog().items():
        hazir = varlik_deposu.set_hazir_mi(set_id, final=True)
        if not hazir.get("hazir"):
            continue
        for aksiyon in bilgi.get("aksiyonlar") or []:
            for kamera_id, mesafe in varyantlar.get(aksiyon, []):
                kc = kamera.get(kamera_id)
                if not kc or mesafe not in (kc.get("mesafeler") or []):
                    continue
                kimlik = f"3D-{set_id}-{aksiyon}-{kamera_id}"
                sahne = f"{set_id}_{aksiyon}_{kamera_id}"
                hareket = kc.get("hareket")
                aciklama = f"{bilgi['aciklama']}; aksiyon: {aksiyon}; {kamera_id}: {kc.get('aciklama', hareket or '')}"
                niyet = {
                    "tur": "3d",
                    "mesafe": mesafe,
                    "sahne3d": {
                        "set": set_id,
                        "aksiyon": aksiyon,
                        "sahne": sahne,
                        "mekan": bilgi["aciklama"],
                        "kamera": kamera_id,
                        **({"hareket": hareket} if hareket else {}),
                    },
                }
                out.append({"katalog": kimlik, "aciklama": aciklama, "niyet": niyet})
    return out


def _sablon_katalog(sablon: Path) -> list[dict]:
    """Uzun format 3D kataloğu.

    Blender sahne3d planlayıcısında yalnız gerçek kaynaklı modellerle FINAL QA'dan geçen setler sunulur.
    Böylece düşük kaliteli üretim yedekleri senaryoya hiç seçenek olarak verilmez; kota olmadan farklı kamera
    planları kullanılabilir. Eski planlayıcı geriye uyumlu pilot kataloğunu korur.
    """
    try:
        from motor.sahne3d import yonlendirme
        if yonlendirme.plan_modu().get("mod") == "sahne3d":
            return _sahne3d_katalogu_final()
    except Exception as e:  # noqa: BLE001
        log("3d", f"Final sahne kataloğu oluşturulamadı; 3D niyeti sunulmayacak: {type(e).__name__}: {str(e)[:160]}")
        return []
    if not (sablon / "senaryo.json").exists():
        k = sablon / "uc_boyut_katalogu.json"
        return json.loads(k.read_text()) if k.exists() else []
    sen = json.loads((sablon / "senaryo.json").read_text())
    return [{"katalog": f"3D-{c['id']}", "aciklama": c["metin"], "niyet": c["niyet"]}
            for c in sen["cumleler"] if c["niyet"]["tur"] == "3d"]


# ------------------------------------------------------------------ Faz-67 sinematik görsel motoru

def stil_bilgisi(k: dict, meta: dict | None = None) -> dict:
    """Stil kilidi girdisi (deterministik): yıl, yer, taraf adları, olay türü — profil meta'sından ya da (pilotta)
    konu.json'dan (harita tarafları, özet/başlıktaki yıl)."""
    meta = meta or {}
    yil = (meta.get("tarih") or {}).get("yil")
    if yil is None:
        m = re.search(r"(MÖ\s*)?(\d{3,4})(?!\d)", f"{k.get('ozet', '')} {k.get('baslik', '')}")
        yil = (-int(m.group(2)) if m.group(1) else int(m.group(2))) if m else None
    taraflar = [t["ad"] for t in (meta.get("taraflar") or [])] or \
               [t.get("ad") for t in ((k.get("harita") or {}).get("taraflar") or {}).values() if t.get("ad")]
    return {"baslik": k.get("baslik", ""), "yil": yil, "yer": meta.get("yer") or k.get("baslik", ""),
            "taraflar": taraflar, "olay_turu": (meta.get("olay_turu") or {}).get("tur", "kara"),
            "donem": f"{yil}" if yil is not None else "bilinmiyor"}


def shorts_dramatik_kurali(adet: int) -> str:
    """Faz-71: Shorts'ta 5 sahnelik dramatik yay (Hook, Düğüm/Harita, Gerilim, Çatışma/Kırılma, Sonuç)."""
    if adet != len(SHORTS_DRAMATIK_SAHNELER):
        return ""
    s = "; ".join(f"{i}) {ad}: {tarif} ('sahne': {sahne})" for i, (ad, tarif, sahne) in
                  enumerate(SHORTS_DRAMATIK_SAHNELER, 1))
    return ("\nSHORTS DRAMATİK YAPI (Faz-71): tam olarak bu 5 sahne, bu sırayla — " + s +
            ". Düğüm sahnesi gerçek harita ÇİZMEZ (harita ayrı motorla eklenir): araziyi ve konumları geniş planda gösterir.")


def sahne_plani_istemi(konu: dict, ara: dict, adet: int, stil: dict, bicim: str | None = None) -> str:
    kartlar = "\n".join(f"- {c['iddia']} [{c['guven']}]" for c in ara["kartlar"][:20])
    return f"""Konu: "{konu['baslik']}". Bu tarih belgeselinin SAHNE GÖRSELLERİNİ planla: tam olarak {adet} farklı dönem
sahnesi. Görseller bir yapay zekâ görsel modeliyle üretilecek; aşağıdaki STİL KİLİDİ her sahneye aynen eklenecek.
{stil['metin']}
Yalnızca bu doğrulanmış/tartışmalı bilgilere dayan (tartışmalı bilgiyi kesin sahne olarak çizme):
{kartlar}
Kurallar: her sahne farklı bir an/mekân/ölçek; yaşayan kişi, yazı, harita, gemi (olay deniz değilse) yok; yer, taraf ve
dönem doğru; belirli tarihî kişiler temsilî, yüzü ayrıntısız. 'olcek': genis | orta | yakin (en az biri her biri).
YÖNETMENLİK (Faz-69): her sahneye 'kamera_acisi' ({", ".join(KAMERA_ACILARI)}), 'isik_atmosfer' (kısa İngilizce
hava/atmosfer: ör. "dawn mist", "dust and smoke"; stil kilidinin ışığını DEĞİŞTİRMEZ) ve 'anlati_amaci' (Türkçe, bu
sahne anlatıda ne işe yarar) ver. Dramatik devamlılık için iki ardışık sahne aynı açıda olabilir; üç ardışık aynı açı
KULLANMA.{shorts_dramatik_kurali(adet) if bicim == "shorts" else ""}
Yanıt YALNIZCA JSON listesi: [{{"gorsel_id": "sahne-01", "aciklama": "<Türkçe kısa sahne tarifi>",
"istem_en": "<İngilizce, ayrıntılı görsel tarifi: kim/ne, nerede, ne yapıyor, kostüm/silah/mimari>",
"olcek": "genis|orta|yakin", "sahne": "baglam|olay|gerilim|final|komutan_tanitimi|kusatma",
"kamera_acisi": "<yukarıdakilerden biri>", "isik_atmosfer": "<kısa>", "anlati_amaci": "<kısa>",
"commons_sorgu": "<İngilizce Commons arama sorgusu (yedek)>"}}]"""


KAMERA_ACILARI = ("extreme_close_up", "close_up", "medium_shot", "wide_shot", "extreme_wide", "over_the_shoulder",
                  "low_angle", "high_angle", "character_focus")
ACI_OLCEK = {"extreme_close_up": "yakin", "close_up": "yakin", "character_focus": "yakin", "medium_shot": "orta",
             "over_the_shoulder": "orta", "low_angle": "orta", "high_angle": "orta", "wide_shot": "genis",
             "extreme_wide": "genis"}
ACI_METNI = {"extreme_close_up": "extreme close-up", "close_up": "close-up", "medium_shot": "medium shot",
             "wide_shot": "wide shot", "extreme_wide": "extreme wide establishing shot",
             "over_the_shoulder": "over-the-shoulder shot", "low_angle": "low-angle shot", "high_angle": "high-angle shot",
             "character_focus": "character-focused portrait composition"}
# 3+ ardışık aynı açıda üçüncü sahneye önerilen karşıt açı (ölçek de değişir: yakın ↔ geniş)
ACI_ALTERNATIF = {"yakin": ("wide_shot", "medium_shot"), "orta": ("wide_shot", "close_up"), "genis": ("medium_shot", "close_up")}


def yonetmenlik_duzelt(sahneler: list[dict]) -> list[dict]:
    """Faz-69: 3+ ardışık aynı kamera açısında üçüncüye (ve sonrakine) karşıt açı önerir; kayda 'aci_onerisi'
    yazar. İki ardışık aynı açıya izin verilir (dramatik devamlılık). Yerinde değiştirir, değişiklik listesini döner."""
    degisen = []
    for i in range(2, len(sahneler)):
        a = [sahneler[j].get("kamera_acisi") for j in (i - 2, i - 1, i)]
        if a[0] and a[0] == a[1] == a[2]:
            olcek = ACI_OLCEK[a[2]]
            yeni = next(x for x in ACI_ALTERNATIF[olcek] if x != a[1])
            sahneler[i].update(kamera_acisi=yeni, olcek=ACI_OLCEK[yeni], aci_onerisi=f"{a[2]} → {yeni} (3 ardışık aynı açı)")
            degisen.append({"gorsel_id": sahneler[i]["gorsel_id"], "eski": a[2], "yeni": yeni})
    return degisen


def sahneleri_normalle(ham, on: str, adet: int) -> list[dict]:
    """Gemini sahne listesini doğrular: zorunlu alanlar, benzersiz kimlik (<önek>-sahne-NN), ölçek sözlüğü.
    Faz-69: kamera_acisi (bilinmiyorsa yok sayılır), isik_atmosfer, anlati_amaci; açı verilmişse ölçek açıdan türetilir,
    3+ ardışık aynı açı düzeltilir ve açı + atmosfer görsel istemine (istem_en) eklenir."""
    out, gor = [], set()
    for i, x in enumerate(ham if isinstance(ham, list) else [], 1):
        if not isinstance(x, dict) or not str(x.get("istem_en") or "").strip() or not str(x.get("aciklama") or "").strip():
            continue
        gid = f"{on}-sahne-{len(out) + 1:02d}"
        if gid in gor:
            continue
        gor.add(gid)
        aci = x.get("kamera_acisi") if x.get("kamera_acisi") in KAMERA_ACILARI else None
        out.append({"gorsel_id": gid, "aciklama": str(x["aciklama"]).strip()[:200], "istem_en": str(x["istem_en"]).strip()[:900],
                    "olcek": ACI_OLCEK[aci] if aci else (x.get("olcek") if x.get("olcek") in ("genis", "orta", "yakin") else "orta"),
                    "sahne": str(x.get("sahne") or "baglam"), "commons_sorgu": str(x.get("commons_sorgu") or "").strip()[:150],
                    **({"kamera_acisi": aci} if aci else {}),
                    **({"isik_atmosfer": str(x["isik_atmosfer"]).strip()[:80]} if x.get("isik_atmosfer") else {}),
                    **({"anlati_amaci": str(x["anlati_amaci"]).strip()[:120]} if x.get("anlati_amaci") else {})})
        if len(out) >= adet:
            break
    yonetmenlik_duzelt(out)
    for x in out:   # açı ve atmosfer görsel istemine (stil kilidi ışığı değişmez)
        ek = ([f"Camera: {ACI_METNI[x['kamera_acisi']]}."] if x.get("kamera_acisi") else []) + \
             ([f"Atmosphere: {x['isik_atmosfer']}."] if x.get("isik_atmosfer") else [])
        if ek:
            x["istem_en"] = (x["istem_en"] + " " + " ".join(ek))[:1000]
    return out


def commons_yedegi(bilgi: dict, topla=None, hedef: Path | None = None):
    """AI başarısızsa YALNIZ ilgili + lisanslı Commons görseli: sorgu sahnenin yedek sorgusu, zorunlu kelimeler konunun
    yeri ve taraflarıdır (başka döneme/olaya ait görsel elenir; commons_toplayici.baglam_disi + ilgisizlik)."""
    from motor.varlik import commons_toplayici, tarihi_gorsel
    topla = topla or commons_toplayici.topla
    hedef = hedef or GORSEL_KOK
    zorunlu = sorted({w for w in [bilgi.get("yer", "")] + list(bilgi.get("taraflar") or []) for w in [w.strip()] if len(w) >= 3})

    def yedek(sahne: dict) -> dict | None:
        if not sahne.get("commons_sorgu") or not zorunlu:
            return None
        try:
            k = topla({"gorsel_id": sahne["gorsel_id"], "sorgu": sahne["commons_sorgu"], "en_az_px": 1500,
                       "eser_adi": sahne.get("aciklama"), "zorunlu_kelimeler": zorunlu}, hedef)
            if not lisans_uygun(k)[0]:
                return None
            tarihi_gorsel.dogrulanmis_dosya(sahne["gorsel_id"])
            return k
        except Exception as e:   # noqa: BLE001 — bulunamaması normal; sahne başarısız kalır (sahte başarı yok)
            log("gorsel", f"✗ {sahne['gorsel_id']}: Commons yedeği yok ({type(e).__name__}: {str(e)[:120]})")
            return None
    return yedek


def sinematik_gorseller(g, konu: dict, ara: dict, bicim: str, stil: dict, bilgi: dict, uretici, topla=None,
                        adet: int | None = None, hedef: Path | None = None) -> tuple[list[dict], dict]:
    """Sahne planı (Gemini metin) → stil kilitli AI görselleri (ai_gorsel) → gorselleri_topla biçiminde liste + rapor."""
    from motor.varlik import ai_gorsel
    hedef = hedef or GORSEL_KOK
    adet = adet or SINEMATIK_SAHNE[bicim]
    try:
        ham = json_ayikla(g.tamamla(sahne_plani_istemi(konu, ara, adet, stil, bicim), "sahne_plani", {}))
    except Exception as e:   # noqa: BLE001
        if getattr(e, "sinif", None) == "kota":
            raise UretimHatasi("gemini", f"kota (429): {e}", 4) from e
        raise UretimHatasi("gorsel", f"sahne planı alınamadı: {type(e).__name__}: {str(e)[:200]}", 5) from e
    on = konu["kimlik"].rsplit("-oto", 1)[0] + "-oto" + ("" if bicim == "shorts" else "-uzun")
    sahneler = sahneleri_normalle(ham, on, adet)
    if not sahneler:
        raise UretimHatasi("gorsel", "sahne planı geçerli sahne içermiyor", 5)
    kabul, raporlar = ai_gorsel.toplu_uret(sahneler, stil, ai_gorsel.ORAN[bicim], uretici, hedef, bilgi,
                                           commons_yedegi(bilgi, topla, hedef))
    for r in raporlar:
        log("gorsel", f"{'✓' if r['durum'] == 'tamam' else '✗'} {r['gorsel_id']}: {r['kaynak'] or '-'} "
                      f"{r['model'] or ''} retry={r['retry']} {r['hata'] or ''}")
    olcek = {x["gorsel_id"]: x for x in sahneler}
    gorseller = [{"gorsel_id": k["gorsel_id"], "aciklama": olcek[k["gorsel_id"]]["aciklama"], "lisans": k["lisans_turu"],
                  "kaynak_url": k.get("kaynak_url"), "tur": k.get("gorsel_turu"), "sahne": olcek[k["gorsel_id"]]["sahne"],
                  "olcek": olcek[k["gorsel_id"]]["olcek"],
                  "kaynak": "commons" if k.get("lisans_turu") != ai_gorsel.LISANS else (
                      next(r["kaynak"] for r in raporlar if r["gorsel_id"] == k["gorsel_id"])),
                  **({"atif": k["atif"]} if k.get("atif") else {}),
                  **({"commons_baslik": (k.get("toplama") or {}).get("baslik")} if k.get("toplama") else {})}
                 for k in kabul]
    rapor = dict(ai_gorsel.rapor_ozeti(raporlar, uretici), bicim=bicim, oran=ai_gorsel.ORAN[bicim],
                 stil_kilidi=stil, sahne_plani=sahneler)
    return gorseller, rapor


ZOOM_HAREKETLERI = ("push_in", "zoom_in", "zoom_out")


def kamera_ata(sen: dict, gorseller: list[dict], benzer: set | None = None) -> dict:
    """Faz-67: 2.5D dönem sahnelerine anlatıya göre deterministik kamera hareketi (senaryo kopyası döner).
    Yakın plan görselde zoom yok (sabit kadraj); ardışık iki sahnede aynı hareket yok; harita kendi kamerasını kullanır.
    Hareket genliği render'da gorsel25d.yumusat ile 1.00–1.08 aralığında, titreşimsiz ve kenar taşmasız kalır.
    Faz-69: 'benzer' = görseli bir öncekine aşırı benzeyen (dHash/pHash/histogram > %90) gorsel_id'ler — bu sahnede
    kompozisyonu ayırmak için öncekinin TERSİ türde hareket (zoom ↔ pan) seçilir."""
    olcek = {g["gorsel_id"]: g.get("olcek") for g in gorseller}
    benzer = benzer or set()
    tercih = {"kanca": "push_in", "olay": "push_in", "gerilim": "zoom_in", "final": "zoom_out", "baglam": "pan_sag"}
    o = json.loads(json.dumps(sen))
    onceki, sira = None, 0
    for c in o.get("cumleler") or []:
        n = c.get("niyet") or {}
        if n.get("tur") != "gorsel25d" or not isinstance(n.get("gorsel25d"), dict):
            onceki = "harita" if n.get("tur") == "harita" else onceki
            continue
        if olcek.get(n["gorsel25d"].get("gorsel_id")) == "yakin":
            h = "sabit_kadraj"
            n["gorsel25d"]["hareket"] = {"bas": [0.5, 0.5, 1.0], "son": [0.5, 0.5, 1.0], "ease": "inout"}
        else:
            h = tercih.get(c.get("amac"), SINEMATIK_HAREKETLER[sira % len(SINEMATIK_HAREKETLER)])
            if n["gorsel25d"].get("gorsel_id") in benzer and onceki:
                zoom = onceki in ZOOM_HAREKETLERI or onceki == "sabit_kadraj"
                h = next(x for x in SINEMATIK_HAREKETLER if (x in ZOOM_HAREKETLERI) != zoom and x != onceki)
            if h == onceki:
                h = next(x for x in SINEMATIK_HAREKETLER if x != onceki)
            n["gorsel25d"]["hareket"] = h
            sira += 1
        onceki = h
    return o


# ------------------------------------------------------------------ Faz-68 stüdyo bağlantıları (hepsi hata yutmaz:
# kendi raporlarını yazar; üretimi yalnız gerçek kapılar durdurur)

def _tts_bicim(bicim: str, onceki: str | None) -> None:
    """Uzun biçimde HD seslendirme motoru (ElevenLabs / Chirp 3 HD → Edge → Piper); Shorts'ta MOTOR_TTS aynen."""
    from motor.uretim import seslendirme
    if bicim == "uzun":
        os.environ["MOTOR_TTS"] = seslendirme.uzun_tercihi()
    elif onceki is None:
        os.environ.pop("MOTOR_TTS", None)
    else:
        os.environ["MOTOR_TTS"] = onceki


def alinti_kartlari(sen: dict, ara: dict, konu: dict, bicim: str) -> tuple[dict, list[dict]]:
    from motor.studyo import alinti_karti
    on = konu["kimlik"]
    sen2, kayitlar = alinti_karti.uygula(sen, ara, on, bicim, GORSEL_KOK, log=lambda m: log("alinti", m))
    return sen2, [{"gorsel_id": x["gorsel_id"], "aciklama": x["eser_adi"], "lisans": x["lisans_turu"],
                   "kaynak_url": x["kaynak_url"], "tur": "alinti_karti", "sahne": "alinti", "olcek": "yakin",
                   "kaynak": "kod"} for x in kayitlar]


def studyo_klipleri(is_: Path, sen: dict, bicim: str, stil: dict | None) -> dict:
    from motor.studyo import ai_klip
    try:
        return ai_klip.planla_klipleri(is_, sen, bicim, lambda gid: GORSEL_KOK / f"{gid}.png", stil,
                                       log=lambda m: log("ai_klip", m))
    except Exception as e:   # noqa: BLE001
        return {"acik": ai_klip.acik(), "klipler": {}, "yedek": [], "neden": f"{type(e).__name__}: {str(e)[:200]}"}


def studyo_kapak(is_: Path, konu: dict, bicim: str, saglayici, kullanilan: list[str], stil, uretici) -> dict:
    """Uzun belgeselde (Shorts'ta KAPAK_SHORTS=1 ise) thumbnail.png. Sinematikte AI key art, değilse kullanılan ilk
    lisanslı görsel."""
    if bicim != "uzun" and os.environ.get("KAPAK_SHORTS") not in ("1", "true", "evet"):
        return {"durum": "atlandi", "neden": "Shorts kapak karesi istenmedi (KAPAK_SHORTS)"}
    from motor.studyo import kapak
    kok = GORSEL_KOK
    yedek = None
    stil_aktif = stil if uretici is not None else None
    if not stil_aktif and kullanilan:
        try:
            from motor.varlik import tarihi_gorsel
            yedek = tarihi_gorsel.dogrulanmis_dosya(kullanilan[0])[0]
        except Exception:   # noqa: BLE001
            yedek = None
    r = kapak.uret(is_, konu["baslik"], konu.get("ozet", ""), saglayici, uretici if stil_aktif else None,
                   stil_aktif, kok, log=lambda m: log("kapak", m), yedek=yedek)
    return {x: r.get(x) for x in ("durum", "neden", "baslik", "gorsel_kaynagi", "yukleme_dosyasi")}


def studyo_dublaj(is_: Path, saglayici) -> dict:
    """Faz-68: DILLER (tr dışı) için plan aşamasında çeviri + hedef dil seslendirmesi; hata üretimi durdurmaz."""
    from motor.studyo import cok_dilli
    try:
        diller = cok_dilli.istenen_diller()
    except cok_dilli.DublajHatasi as e:
        return {"durum": "hata", "neden": str(e)}
    return cok_dilli.hazirla(is_, diller, saglayici) if diller else {}


def benzer_gorseller(sen: dict, esik: float | None = None) -> set:
    """Faz-69: senaryo sırasında ardışık 2.5D görselleri bir öncekine aşırı benzeyen (> %90; dHash + pHash + renk
    histogramı, yerel) gorsel_id'ler — kamera_ata bunlarda karşıt hareketle kompozisyonu ayırır."""
    from motor.studyo import kalite
    esik = kalite.BENZER_ESIK if esik is None else esik
    out, onceki = set(), None
    for c in sen.get("cumleler") or []:
        n = c.get("niyet") or {}
        if n.get("tur") != "gorsel25d":
            onceki = None
            continue
        gid = (n.get("gorsel25d") or {}).get("gorsel_id")
        yol = GORSEL_KOK / f"{gid}.png"
        try:
            im = kalite.dosya_imzasi(yol) if yol.is_file() else None
        except OSError:
            im = None
        if im is not None and onceki is not None and kalite.benzerlik(onceki, im) > esik:
            out.add(gid)
        onceki = im
    return out


def analitik_kurali() -> str:
    """Faz-68: kanal performans özeti (analitik_geri_besleme) varsa senaryo istemine en iyi kanca/anlatım kalıpları."""
    from motor.studyo import analitik_geri_besleme
    return analitik_geri_besleme.istem_kurali()


def dinamik_sablon(konu: str, havuz: dict, is_kok: Path, bicimler: tuple, motor: str = "blender3d") -> tuple[Path, dict]:
    """Faz-66: pilotu olmayan konu için profil → hazırlık kapısı. Profil iş klasörüne yazılır (pilotlara değil);
    kapıdan geçmezse rapor yazılır ve üretim durur. Render/kurgu ile bağı yoktur."""
    from motor.uretim import konu_profili as kp
    try:
        k, meta, katalog = kp.olustur(konu, havuz, gorsel_motoru=motor)
    except kp.ProfilHatasi as e:
        raise UretimHatasi("profil", f"'{konu}' için konu profili kurulamadı: {e}", 2) from e
    rapor = kp.profil_denetle(k, meta, katalog, tuple(bicimler), gorsel_motoru=motor)
    d = is_kok / "_profil" / k["kimlik"]
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    for ad, v in (("konu.json", k), ("profil_meta.json", meta), ("uc_boyut_katalogu.json", katalog),
                  ("profil_raporu.json", rapor)):
        (d / ad).write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n")
    if not rapor["gecti"]:
        raise UretimHatasi("profil", f"'{konu}' otomatik konu profili üretim hazırlık kapısından geçmedi: "
                                     + "; ".join(rapor["hatalar"]) + f" (rapor: {d / 'profil_raporu.json'})", 2)
    log("profil", f"dinamik profil {k['kimlik']} kapıdan geçti; uyarılar: {rapor['uyarilar']}")
    return d, rapor


def maliyet_bicimi(bicim: str | None) -> None:
    from motor.orkestrasyon import maliyet
    maliyet.bicim_ayarla(bicim)


def butce_rezervasyonu(bicimler: list[str], gorsel_motoru: str) -> dict | None:
    """Araştırma + senaryo + planlanan yeni görsellerin tahmini maliyetini hesaplayıp rapora kaydeder.
    Bu tahmin bir harcama kilidi değildir; haftalık sınır yoktur ve üretim devam eder."""
    from motor.orkestrasyon import butce
    k = butce.aktif()
    if k is None:
        return None
    from motor.studyo import ai_klip
    from motor.uretim import seslendirme
    hd = {}
    for b in bicimler:
        try:
            m = seslendirme.uzun_tercihi() if b == "uzun" else seslendirme.tercih()
        except SystemExit:
            m = None
        hd[b] = m if m in ("chirp3hd", "elevenlabs") else None
    try:
        from motor.studyo import cok_dilli
        dil = 1 + len(cok_dilli.istenen_diller())
    except Exception:   # noqa: BLE001
        dil = 1
    klip = {b: ai_klip.EN_COK[b] for b in bicimler} if ai_klip.acik() else None
    toplam, kalem, bic = butce.on_tahmin(bicimler, gorsel_motoru, SINEMATIK_SAHNE, hd, klip, dil)
    log("maliyet", f"tahmini üretim maliyeti {toplam:.2f} TL ({', '.join(f'{x}: {v:.2f}' for x, v in kalem.items())}); "
                   "haftalık limit yok, üretim engellenmez")
    k.rezerve(toplam, kalem, bic)
    return {"tahmini_tl": toplam, "kalemler": kalem}


def planla(konu: str, mod: str, is_kok: Path, anahtar: str | None, parca_sayisi: int = 4,
           havuz_fn=None, saglayici_fn=None, topla=None, planla_fn=None, olc=None,
           gorsel_motoru: str = "sinematik", gorsel_uretici_fn=None) -> dict:
    """mod: shorts | uzun | her_ikisi. Araştırma ve görseller bir kez; her biçim kendi senaryosu ve planı.
    Dönüş: {'isler': [{biçim raporu}...], 'kimlik'(ilk), 'parcalar' (hepsi, kimlik etiketli)}."""
    if mod not in MODLAR:
        raise UretimHatasi("bicim", f"bilinmeyen biçim: {mod} (geçerli: {', '.join(MODLAR)})", 3)
    if not anahtar:
        raise UretimHatasi("anahtar", "GEMINI_API_KEY tanımlı değil; üretim yapılmadı (mock'a geçilmez)", 2)
    if gorsel_motoru not in GORSEL_MOTORLARI:
        raise UretimHatasi("bicim", f"bilinmeyen görsel motoru: {gorsel_motoru} (geçerli: {', '.join(GORSEL_MOTORLARI)})", 3)
    sinematik = gorsel_motoru == "sinematik"
    t0 = time.time()
    bicimler = MODLAR[mod]
    butce_rezervasyonu(bicimler, gorsel_motoru)   # Faz-71: sığmıyorsa hiçbir ücretli çağrı yapılmadan durur
    try:
        sablon, profil = sablon_bul(konu), None
    except UretimHatasi as e:   # Faz-66: pilot yok → araştırmadan sonra dinamik profil (kapıdan geçmezse kod 2)
        if e.asama != "sablon":
            raise
        sablon = profil = None
    log("arastirma", f"şablon {sablon.name if sablon else 'yok (dinamik profil kurulacak)'}; araştırma havuzu "
                     f"kuruluyor (biçimler: {', '.join(bicimler)})")
    devam = Devam(is_kok, konu, mod, gorsel_motoru)   # Faz-77b: kaldığı yerden devam
    havuz = devam.oku("havuz")
    if havuz is not None:
        log("arastirma", f"önceki koşunun araştırma havuzu kullanılıyor ({len(havuz.get('kayitlar', []))} kayıt; "
                         "yeniden indirilmedi)")
    else:
        havuz = devam.yaz("havuz", (havuz_fn or havuz_kur)(konu))
    if sablon is None:
        sablon, profil = dinamik_sablon(konu, havuz, is_kok, bicimler, gorsel_motoru)
    uzun_var = "uzun" in bicimler
    ara_tam, esleme_tam = kartlar_kur(havuz, "gecici", UZUN_KART if uzun_var else 30)
    g = (saglayici_fn or (lambda: gemini(anahtar, 2400.0 if uzun_var else 420.0)))()
    adet = EN_COK_GORSEL_UZUN if uzun_var else EN_COK_GORSEL
    taslak, taslak_gecmis = None, []
    havuzlar: dict[str, list[dict]] = {}
    gorsel_raporu: dict = {}
    if sinematik:   # Faz-67: stil kilitli AI dönem sahneleri senaryodan ÖNCE; senaryo yalnız başarılı görselleri kullanır
        from motor.varlik import ai_gorsel
        kj = json.loads((sablon / "konu.json").read_text())
        mj = sablon / "profil_meta.json"
        bilgi = stil_bilgisi(kj, json.loads(mj.read_text()) if mj.exists() else None)
        stil = ai_gorsel.stil_kilidi(bilgi["baslik"], bilgi["yil"], bilgi["yer"], bilgi["taraflar"], bilgi["olay_turu"])
        ai_gorsel_acik = os.environ.get("AI_GORSEL_URET", "1").strip().lower() in ("1", "true", "evet", "yes")
        if ai_gorsel_acik:
            try:
                uretici = (gorsel_uretici_fn or (lambda: ai_gorsel.Uretici(anahtar)))()
            except Exception as e:   # noqa: BLE001
                raise UretimHatasi("gorsel", f"görsel üretici kurulamadı: {type(e).__name__}: {str(e)[:200]}", 5) from e
        else:
            uretici = None
            log("gorsel", "AI görsel üretimi kapalı; yalnız önbellek + lisanslı Wikimedia Commons kullanılacak")
        for bicim in bicimler:
            maliyet_bicimi(bicim)
            kb = konu_kur(sablon, konu, bicim)
            gl, rp = sinematik_gorseller(g, kb, ara_tam, bicim, stil, bilgi, uretici, topla=topla)
            havuzlar[bicim], gorsel_raporu[bicim] = gl, rp
            eksik = gorsel_kapisi(bicim, gl)
            if eksik:
                raise UretimHatasi("gorsel", "; ".join(eksik) + f" — sinematik: {rp['basarisiz']} sahne başarısız "
                                             f"({rp['api_cagri']} API çağrısı, {rp['retry']} retry)", 5)
        maliyet_bicimi(None)
        if uzun_var:
            maliyet_bicimi("uzun")
            try:
                taslak, taslak_gecmis = uzun_taslak_uret(g, konu_kur(sablon, konu, "uzun"), ara_tam)
            except Exception as e:
                if isinstance(e, UretimHatasi):
                    raise
                raise UretimHatasi("gemini", f"{getattr(e, 'sinif', type(e).__name__)}: {str(e)[:300]}",
                                   4 if getattr(e, "sinif", None) == "kota" else 1) from e
        gorseller = [x for b in bicimler for x in havuzlar[b]]
    elif uzun_var:   # Faz-62d: önce bölüm taslağı → görsel sorguları sahne (bölüm) konularından türetilir
        try:
            taslak, taslak_gecmis = uzun_taslak_uret(g, konu_kur(sablon, konu, "uzun"), ara_tam)
        except Exception as e:
            if isinstance(e, UretimHatasi):
                raise
            raise UretimHatasi("gemini", f"{getattr(e, 'sinif', type(e).__name__)}: {str(e)[:300]}",
                               4 if getattr(e, "sinif", None) == "kota" else 1) from e
        sahneler = [f"{b['baslik']} ({', '.join(b['roller'])}): {b.get('ozet', '')}" for b in taslak["bolumler"]]
    else:
        sahneler = [c["iddia"] for c in ara_tam["kartlar"][:10]]
    if not sinematik:
        onceki_g = devam.oku("gorseller")
        if onceki_g and gorseller_gecerli(onceki_g):   # Faz-77b: aynı görseller yeniden aranmaz/indirilmez
            gorseller, sorgular = onceki_g, devam.oku("gorsel_sorgulari") or []
            log("gorsel", f"önceki koşunun {len(gorseller)} doğrulanmış görseli kullanılıyor (yeniden indirilmedi)")
        else:
            try:
                sorgular = json_ayikla(g.tamamla(gorsel_sorgu_istemi(konu, ara_tam, adet, sahneler), "gorsel_sorgu", {}))
            except Exception as e:   # noqa: BLE001 — görsel önerisi alınamazsa yerel şablon sorguları ya da 2.5D'siz
                yedek_s = yedek_gorsel_sorgulari(sablon)
                if yedek_s and _yedeklenebilir(e):   # Faz-77b: Gemini geçici hatası üretimi düşürmez
                    log("gorsel", f"görsel sorgusu Gemini'den alınamadı ({getattr(e, 'sinif', type(e).__name__)}); "
                                  f"yerel şablonun {len(yedek_s)} sorgusu kullanılıyor")
                    sorgular = yedek_s
                elif getattr(e, "sinif", None) == "kota":
                    raise UretimHatasi("gemini", f"kota (429): {e}", 4) from e
                else:
                    log("gorsel", f"görsel sorgusu alınamadı ({type(e).__name__}); 2.5D çekimsiz devam")
                    sorgular = []
            gorsel_on = konu_kur(sablon, konu, bicimler[0])["kimlik"].rsplit("-oto", 1)[0] + "-oto"
            gorseller = gorselleri_topla(gorsel_on, sorgular if isinstance(sorgular, list) else [], topla=topla, en_cok=adet)
            if gorseller:
                devam.yaz("gorsel_sorgulari", sorgular if isinstance(sorgular, list) else [])
                devam.yaz("gorseller", gorseller)
        eksik = [x for b in bicimler for x in gorsel_kapisi(b, gorseller)]
        if eksik:   # Faz-62d: yeterli benzersiz görsel yoksa senaryo/render'a hiç geçilmez
            raise UretimHatasi("gorsel", "; ".join(eksik) + f" — {len(sorgular) if isinstance(sorgular, list) else 0} "
                                         "sorgu denendi", 5)
        havuzlar = {b: gorseller for b in bicimler}
    r: dict = {"konu": konu, "mod": mod, "sablon": sablon.name, "gorseller": gorseller, "gorsel_motoru": gorsel_motoru,
               "profil": ({"dinamik": True, "dizin": str(sablon), "uyarilar": profil["uyarilar"]} if profil
                          else {"dinamik": False}),
               "arastirma": {"kayit": len(havuz["kayitlar"]), "kart": len(ara_tam["kartlar"]), "kaynak": len(ara_tam["kaynaklar"]),
                             "kesin": sum(c["guven"] == "kesin" for c in ara_tam["kartlar"]),
                             "makul": sum(c["guven"] == "makul" for c in ara_tam["kartlar"]),
                             "tartismali": sum(c["guven"] == "tartismali" for c in ara_tam["kartlar"])}, "isler": []}
    tts_onceki = os.environ.get("MOTOR_TTS")
    try:
        for bicim in bicimler:
            maliyet_bicimi(bicim)
            k = konu_kur(sablon, konu, bicim)
            _tts_bicim(bicim, tts_onceki)
            if sinematik and bicim == "shorts":   # Faz-67c: plan süre kapısı da (uretim_hatti) yalnız 60 sn üst sınırını uygular
                k["hedef_sure_sn"] = list(SINEMATIK_SHORTS_SURE)
            is_ = is_kok / k["kimlik"]
            shutil.rmtree(is_, ignore_errors=True)
            is_.mkdir(parents=True)
            taban, kart_gorselleri = havuzlar[bicim], []
            gorseller = taban
            (is_ / "uretim_ayari.json").write_text(json.dumps({"gorsel_motoru": gorsel_motoru}, ensure_ascii=False))
            (is_ / "arastirma_kartlari.json").write_text(json.dumps(   # Faz-69: kalite karnesi (harita gerekliliği)
                {"kartlar": [{x: c.get(x) for x in ("id", "iddia", "guven")} for c in ara_tam.get("kartlar", [])]},
                ensure_ascii=False))
            if sinematik:
                (is_ / "gorsel_raporu.json").write_text(json.dumps(gorsel_raporu[bicim], ensure_ascii=False, indent=1))
            # Shorts: Faz-62b ile aynı (ilk 30 kart; sıralama belirlenimci olduğundan aynı kartlar)
            ara, esleme = kartlar_kur(havuz, k["kimlik"], UZUN_KART if bicim == "uzun" else 30)
            plan_hatalari: list[str] = []
            for tur_no in range(1 + (PLAN_YENIDEN_DENEME if bicim == "shorts" else 0)):
                try:
                    if bicim == "uzun":
                        sen, gecmis = uzun_senaryo_uret(g, k, ara, gorseller, [] if sinematik else _sablon_katalog(sablon),
                                                        olc=olc, taslak=taslak, **({"tolerans": True} if sinematik else {}))
                        gecmis = taslak_gecmis + gecmis
                    elif sinematik:
                        sen, gecmis = senaryo_uret(g, k, ara, gorseller, olc=olc, ilk_hatalar=plan_hatalari,
                                                   onceki=sen if plan_hatalari else None,   # Faz-66b
                                                   motor=gorsel_motoru)
                    else:   # Faz-77b: başarılı senaryo yeniden üretilmez; Gemini düşerse yerel şablon (aynı kapılar)
                        onceki_s = devam.oku(f"senaryo_{bicim}") if not plan_hatalari else None
                        if onceki_s and onceki_s.get("gorseller") == [x["gorsel_id"] for x in gorseller]:
                            sen, ara = onceki_s["senaryo"], onceki_s["arastirma"]
                            gecmis = [{"kaynak": "devam", "not": "önceki koşuda plan kapısından geçmiş senaryo"}]
                            log("senaryo", "önceki koşuda plan kapısından geçmiş senaryo kullanılıyor (Gemini çağrılmadı)")
                        else:
                            sen, gecmis, ara = senaryo_veya_yedek(g, k, ara, gorseller, sablon, olc=olc,
                                                                 ilk_hatalar=plan_hatalari,
                                                                 onceki=sen if plan_hatalari else None)
                    if sinematik:   # Faz-68: doğrulanmış birincil kaynak alıntıları kart çekimine; sonra kamera
                        sen, kart_gorselleri = alinti_kartlari(sen, ara, k, bicim)
                        gorseller = taban + kart_gorselleri
                        sen = harita_olcekleri(sen, k)   # Faz-69: üç harita ölçeği
                        sen["tempo"] = "dinamik"          # Faz-69: dinamik tempo (Shorts'ta senaryo kapısında da)
                        sen = kamera_ata(sen, gorseller, benzer_gorseller(sen))
                        from motor.uretim import ses_yonetmeni   # Faz-70: Voice Director (Shorts + uzun)
                        sen = ses_yonetmeni.yonet(sen)
                except Exception as e:
                    if isinstance(e, UretimHatasi):
                        raise
                    raise UretimHatasi("gemini", f"{getattr(e, 'sinif', type(e).__name__)}: {str(e)[:300]}",
                                       4 if getattr(e, "sinif", None) == "kota" else 1) from e
                ri = {"bicim": bicim, "kimlik": k["kimlik"], "is": str(is_), "plan_turu": tur_no + 1,
                      "senaryo": {"cumle": len(sen["cumleler"]), "bolum": len(sen.get("bolumler", [])), "denemeler": gecmis,
                                  "turler": {t: sum(c["niyet"]["tur"] == t for c in sen["cumleler"])
                                             for t in ("harita", "gorsel25d", "3d")}}}
                kapi = gorsel_kapisi(bicim, gorseller, sen)
                if kapi:
                    raise UretimHatasi("gorsel", "; ".join(kapi), 5)
                tol_ = [u for x in gecmis if isinstance(x, dict) and x.get("tolere") for u in x.get("uyarilar", [])]   # Faz-70
                tol = {"uyarilar": tol_} if tol_ else None
                if tol:
                    ri["senaryo"]["tolere_uyarilar"] = tol_
                for ad, v in (("konu.json", k), ("arastirma.json", ara), ("senaryo.json", sen), ("kart_eslemesi.json", esleme),
                              ("senaryo_uyarilari.json", {"uyarilar": (tol or {}).get("uyarilar", []),
                                                          "not": "üslup/süre uyarıları; üretimi durdurmadı (Faz-70)"}),
                              # Faz-64: planlayıcı uzun 2.5D cümlenin ikinci çekimini yalnız bu havuzdaki kullanılmamış,
                              # ilgili görselle açar (yoksa tek çekim)
                              ("gorsel_havuzu.json", [{x: g_.get(x) for x in ("gorsel_id", "aciklama", "sahne")} for g_ in gorseller])):
                    (is_ / ad).write_text(json.dumps(v, ensure_ascii=False, indent=1))
                p = (planla_fn or uretim_hatti_planla)(is_)
                ri["plan"] = {"gecti": p["gecti"], "toplam_sure_sn": p.get("toplam_sure_sn"),
                              "hatalar": {a_: b_ for a_, b_ in p["hatalar"].items() if b_}}
                if p["gecti"]:
                    if not sinematik and bicim == "shorts":
                        devam.yaz(f"senaryo_{bicim}", {"senaryo": sen, "arastirma": ara,
                                                       "gorseller": [x["gorsel_id"] for x in gorseller]})
                    break
                devam.sil(f"senaryo_{bicim}")
                yeniden = set(ri["plan"]["hatalar"]) <= {"plan_denetimi", "cesitlilik", "uyum"}
                if bicim != "shorts" or not yeniden or tur_no == PLAN_YENIDEN_DENEME:
                    raise UretimHatasi("plan", f"{bicim} çekim planı kapıdan geçmedi: {ri['plan']['hatalar']}")
                plan_hatalari = plan_geri_beslemesi(ri["plan"]["hatalar"])   # Faz-66c: silmesiz düzeltme yönüyle
                log("plan", f"plan kapıdan geçmedi (tur {tur_no + 1}); hatalar senaryoya geri besleniyor: {plan_hatalari[:3]}")
            plan = json.loads((is_ / "cekim_plani.json").read_text())
            kullanilan = plan_gorselleri(plan)   # Faz-64: plandaki GERÇEK görseller (ikinci çekim görselleri dahil)
            kopya = ayni_dosya_kopyalari(kullanilan)
            if kopya:
                raise UretimHatasi("gorsel", f"aynı görsel dosyası farklı kimliklerle: {kopya}", 5)
            ri["gorseller"] = kullanilan
            for ad, v in (("gorsel_kapisi.json", {"bicim": bicim, "en_az": EN_AZ_GORSEL[bicim], "indirilen": len(gorseller),
                                                  "kullanilan": kullanilan}),
                          ("gorsel_atiflari.json", [g_ for g_ in gorseller if g_["gorsel_id"] in kullanilan])):
                (is_ / ad).write_text(json.dumps(v, ensure_ascii=False, indent=1))
            plan = json.loads((is_ / "cekim_plani.json").read_text())
            ri["cekimler"] = {t: [c["id"] for c in plan["cekimler"] if c["tur"] == t] for t in ("3d", "harita", "gorsel25d")}
            ri["parcalar"] = parcalara_bol(plan, max(parca_sayisi, 8) if bicim == "uzun" else parca_sayisi)
            if sinematik:   # Faz-67: 3D'siz Shorts'ta boş render parçası açılmaz (matris boşsa render işi atlanır)
                ri["parcalar"] = [p_ for p_ in ri["parcalar"] if p_["cekimler"]]
            (is_ / "parcalar.json").write_text(json.dumps(ri["parcalar"], ensure_ascii=False))
            if sinematik:   # Faz-68: kritik sahne AI video klipleri (varsayılan kapalı) — hata üretimi durdurmaz
                ri["ai_klip"] = {x: v for x, v in studyo_klipleri(is_, sen, bicim, gorsel_raporu[bicim].get("stil_kilidi"))
                                 .items() if x in ("acik", "klipler", "yedek", "neden")}
            ri["dublaj"] = studyo_dublaj(is_, g)
            ri["kapak"] = studyo_kapak(is_, k, bicim, g if sinematik else None, kullanilan, sinematik and gorsel_raporu.get(bicim, {}).get("stil_kilidi"),
                                       uretici if sinematik else None)
            if sinematik:
                ri["gorsel_raporu"] = {x: gorsel_raporu[bicim][x] for x in
                                       ("sahne", "ai", "cache", "commons", "basarisiz", "tekrar_denenen", "api_cagri", "retry", "modeller")}
            r["isler"].append(ri)
    finally:   # Faz-68: uzun biçimin HD ses motoru yalnız o biçim için
        maliyet_bicimi(None)
        if tts_onceki is None:
            os.environ.pop("MOTOR_TTS", None)
        else:
            os.environ["MOTOR_TTS"] = tts_onceki
    if sinematik:
        r["gorsel_raporu"] = {b: ri_["gorsel_raporu"] for b, ri_ in zip(bicimler, r["isler"])}
    r["gemini_cagri"] = getattr(g, "cagri_sayisi", None)
    r["model"] = getattr(g, "kullanilan_model", None)
    r["kimlik"] = r["isler"][0]["kimlik"]
    r["parcalar"] = [dict(p, kimlik=i["kimlik"]) for i in r["isler"] for p in i["parcalar"]]
    r["sure_sn"] = round(time.time() - t0, 1)
    for i in r["isler"]:   # Faz-67: üretim özeti için planlama süresi iş klasörüne
        (Path(i["is"]) / "uretim_ayari.json").write_text(json.dumps({"gorsel_motoru": gorsel_motoru,
                                                                     "planlama_sn": r["sure_sn"]}, ensure_ascii=False))
    return r


# ------------------------------------------------------------------ Faz-77b: yerel şablon senaryo + kaldığı yerden devam

YEDEK_SENARYO = "yedek_senaryo_shorts.json"
DEVAM_DIZINI = "_devam"


def yedek_gorsel_sorgulari(sablon: Path | None) -> list[dict]:
    p = Path(sablon) / YEDEK_SENARYO if sablon else None
    return list(json.loads(p.read_text()).get("gorsel_sorgulari") or []) if p and p.exists() else []


def yedek_senaryo(sablon: Path | None, k: dict, gorseller: list[dict]) -> tuple[dict, dict] | None:
    """(senaryo, araştırma) — pilotun yerel şablon senaryosu ve DOĞRULANMIŞ kartları; yoksa None. '@n' görsel yuvaları
    bu koşuda indirilmiş n. görselle doldurulur (görsel yetmezse None: uydurma yok)."""
    p = Path(sablon) / YEDEK_SENARYO if sablon else None
    if not p or not p.exists() or not (Path(sablon) / "arastirma.json").exists():
        return None
    sen = json.loads(p.read_text())["senaryo"]
    yuvalar = sorted({(c["niyet"].get("gorsel25d") or {}).get("gorsel_id") for c in sen["cumleler"]
                      if c["niyet"]["tur"] == "gorsel25d"} - {None})
    if len(gorseller) < len(yuvalar):
        return None
    esle = {y: gorseller[i] for i, y in enumerate(yuvalar)}
    for c in sen["cumleler"]:
        n = c["niyet"]
        if n["tur"] == "gorsel25d":
            g = esle[n["gorsel25d"]["gorsel_id"]]
            n["gorsel25d"]["gorsel_id"] = g["gorsel_id"]
            n["aciklama"] = str(g.get("aciklama") or g["gorsel_id"])
    ara = json.loads((Path(sablon) / "arastirma.json").read_text())
    sen["konu"] = ara["konu"] = k["kimlik"]
    return sen, ara


def _yedeklenebilir(e: Exception) -> bool:
    """Gemini geçici/kota/süre hatası ya da senaryo kapısı tükenmesi → yerel şablona geçilebilir.
    Eski sürümden gelebilecek ButceKilidiAsildi ve yetki/görsel/plan hataları geçilmez."""
    if type(e).__name__ == "ButceKilidiAsildi":
        return False
    if isinstance(e, UretimHatasi):
        return e.asama in ("senaryo", "gemini")
    return getattr(e, "sinif", None) not in ("yetki", "anahtar_yok")


def senaryo_veya_yedek(g, k: dict, ara: dict, gorseller: list[dict], sablon: Path | None, olc=None, **kw):
    """(senaryo, geçmiş, araştırma). Gemini senaryosu; Gemini geçici hatada ya da kapı tükendiğinde yerel şablon
    senaryo AYNI kapıdan (senaryo_denetle) geçerse o kullanılır ve raporlanır; geçmezse dürüst hata."""
    try:
        sen, gecmis = senaryo_uret(g, k, ara, gorseller, olc=olc, **kw)
        return sen, gecmis, ara
    except Exception as e:   # noqa: BLE001 — sınıfına göre ya yerel şablon ya da aynen yükselir
        if not _yedeklenebilir(e):
            raise
        neden = f"{getattr(e, 'sinif', None) or getattr(e, 'asama', None) or type(e).__name__}: {str(e)[:160]}"
        y = yedek_senaryo(sablon, k, gorseller)
        if y is None:
            log("senaryo", f"Gemini senaryosu alınamadı ({neden}); bu konu için yerel şablon senaryo yok")
            raise
        sen, ara_y = y
        h = senaryo_denetle(sen, ara_y, k, gorseller, olc=olc)
        if h:
            raise UretimHatasi("senaryo", f"Gemini senaryosu alınamadı ({neden}); yerel şablon senaryo da kapıdan "
                                          f"geçmedi: {'; '.join(h[:4])}") from e
        log("senaryo", f"Gemini senaryosu alınamadı ({neden}) → yerel şablon senaryo kullanıldı ({YEDEK_SENARYO}; "
                       "aynı kapılardan geçti)")
        return sen, [{"kaynak": "yerel_sablon", "neden": neden}], ara_y


class Devam:
    """Faz-77b: planlama yarıda kalırsa baştan başlamamak için <iş kökü>/_devam/ önbelleği — araştırma havuzu, görsel
    sorguları/indirilen görseller ve başarılı (plan kapısından geçmiş) senaryo. Anahtar: konu + mod + görsel motoru
    + 3D planlama modu; değişirse önbellek yok sayılır. MINI_DUNYA_DEVAM=0 kapatır."""

    def __init__(self, is_kok: Path, konu: str, mod: str, gorsel_motoru: str):
        from motor.sahne3d import yonlendirme
        self.kok = Path(is_kok) / DEVAM_DIZINI
        self.acik = os.environ.get("MINI_DUNYA_DEVAM", "1") != "0"
        self.anahtar = {"konu": konu, "mod": mod, "gorsel_motoru": gorsel_motoru,
                        "plan_3d": yonlendirme.plan_modu()["mod"]}
        a = self.kok / "anahtar.json"
        if self.acik and a.exists() and json.loads(a.read_text()) != self.anahtar:
            shutil.rmtree(self.kok, ignore_errors=True)
        if self.acik:
            self.kok.mkdir(parents=True, exist_ok=True)
            a.write_text(json.dumps(self.anahtar, ensure_ascii=False))

    def oku(self, ad: str):
        p = self.kok / f"{ad}.json"
        if not self.acik or not p.exists():
            return None
        try:
            return json.loads(p.read_text())
        except (OSError, json.JSONDecodeError):
            return None

    def yaz(self, ad: str, v):
        if self.acik:
            t = self.kok / f".{ad}.tmp"
            t.write_text(json.dumps(v, ensure_ascii=False, indent=1))
            t.replace(self.kok / f"{ad}.json")
        return v

    def sil(self, ad: str):
        (self.kok / f"{ad}.json").unlink(missing_ok=True)


def gorseller_gecerli(gorseller: list[dict]) -> bool:
    from motor.varlik import tarihi_gorsel
    try:
        for g in gorseller:
            tarihi_gorsel.dogrulanmis_dosya(g["gorsel_id"])
    except Exception:   # noqa: BLE001 — dosya/lisans kaydı yoksa önbellek geçersiz
        return False
    return bool(gorseller)


def uretim_hatti_planla(is_: Path) -> dict:
    from motor.uretim import uretim_hatti
    return uretim_hatti.planla(is_)


# ------------------------------------------------------------------ 4b) uzun senaryo (Faz-62c)

def _uzun_kural() -> dict:
    from motor.uretim import veri
    return veri.kural("uzun")


def taslak_istemi(konu: dict, ara: dict, hatalar: list[str]) -> str:
    k = _uzun_kural()["bolum"]
    kartlar = "\n".join(f"{c['id']} [{c['guven']}] {c['iddia']}" for c in ara["kartlar"])
    return f"""Sen titiz bir tarih belgeseli yazarısın. Konu: "{konu['baslik']}". Yaklaşık 15 dakikalık ({UZUN_PLAN_SN} sn)
yatay bir tarih belgeseli için BÖLÜM TASLAĞI çıkar. Yalnızca aşağıdaki DOĞRULANMIŞ kartlardaki bilgiler kullanılabilir.
KARTLAR:
{kartlar}
KURALLAR:
- {k['en_az']}–{k['en_cok']} ana bölüm (tercihen 7). Bölüm rolleri şu kronolojik sırayla, HER BİRİ en az bir bölümde:
  {', '.join(k['roller'])}. Bir bölüm ardışık birkaç rol taşıyabilir. İlk bölüm 'kanca' ile başlar, son bölüm 'kapanis' içerir.
- Her bölüm için hedef_sn ver; toplam ≈ {UZUN_PLAN_SN}. Bilgi az olan bölüme yapay süre verme.
- Aynı bilgiyi iki bölüme koyma; her bölümün kendi kartları olsun.
- {HIKAYE_UZUN} Bölüm özetinde bölümün sorusunu ve kırılma anını belirt.
- {KONUSMA_DILI}{chr(10) + '- ' + kunye_kurali(konu) if kunye_kurali(konu) else ''}
{"ÖNCEKİ DENEMENİN HATALARI (düzelt): " + "; ".join(hatalar) if hatalar else ""}
Yanıt YALNIZCA JSON: {{"baslik": "...", "bolumler": [{{"id": "B1", "baslik": "kısa bölüm başlığı", "roller": ["kanca", "baglam"],
"ozet": "2 cümle", "kartlar": ["C1"], "hedef_sn": 150}}]}}"""


def taslak_denetle(t, ara: dict) -> list[str]:
    k = _uzun_kural()["bolum"]
    if not isinstance(t, dict) or not isinstance(t.get("bolumler"), list):
        return ["yanıt {'bolumler': [...]} biçiminde değil"]
    h = []
    bs = t["bolumler"]
    if not k["en_az"] <= len(bs) <= k["en_cok"]:
        h.append(f"{len(bs)} bölüm; {k['en_az']}–{k['en_cok']} olmalı")
    gecerli = {c["id"] for c in ara["kartlar"]}
    onceki, kapsanan = -1, set()
    for i, b in enumerate(bs, 1):
        if not isinstance(b, dict) or not b.get("baslik") or not b.get("roller"):
            h.append(f"bölüm {i}: baslik/roller eksik")
            continue
        for r in b["roller"]:
            if r not in k["roller"]:
                h.append(f"bölüm {i}: bilinmeyen rol {r}")
            elif k["roller"].index(r) < onceki:
                h.append(f"bölüm {i}: '{r}' kronolojik sırayı bozuyor")
            else:
                onceki = k["roller"].index(r)
                kapsanan.add(r)
        bilinmeyen = [x for x in b.get("kartlar") or [] if x not in gecerli]
        if bilinmeyen:
            h.append(f"bölüm {i}: tanımsız kart {bilinmeyen}")
    eksik = [r for r in k["roller"] if r not in kapsanan]
    if eksik:
        h.append(f"eksik roller: {eksik}")
    if bs and "kanca" not in (bs[0].get("roller") or []):
        h.append("ilk bölüm 'kanca' içermeli")
    if bs and "kapanis" not in (bs[-1].get("roller") or []):
        h.append("son bölüm 'kapanis' içermeli")
    return h


def niyet_kurallari_uzun(konu: dict, gorseller: list[dict], katalog: list[dict], kullanim: dict) -> str:
    evreler = (konu.get("harita") or {}).get("evreler") or []
    satir = [
        "GÖRSEL NİYET: her cümleye anlatımla tam eşleşen bir görüntü seç. Sabit 3D dakika, cümle sayısı veya yüzde kotası YOK. "
        "Coğrafya/ordu hareketi için hareketli harita; dönemin gerçek arşiv/temsili görselleri için 2.5D; fiziksel aksiyonun "
        "izleyicide güçlü etki yaratacağı anlar için GERÇEK SİNEMATİK 3D kullan. 3D'yi sırf süre doldurmak için ekleme ama "
        "sahne katalogda destekleniyorsa savaşa hazırlık, yürüyüş, süvari hücumu, çarpışma, kuşatma, top/mancınık atışı, "
        "deniz manevrası ve sonuç gibi farklı anlatı anlarında 3D'yi cimrilikle sınırlama."
    ]
    if evreler:
        satir.append('harita: {"tur": "harita", "evre": <evre>, "metin": "<haritanın üstüne yazılacak BENZERSİZ kısa başlık>", '
                     '"metin_katmani": "<isteğe bağlı tarih/yer>", "olcek": <ölçek>} — evreler: '
                     + "; ".join(f"{e['id']} = {e.get('baslik', '')}" for e in evreler)
                     + ". Aynı evre başka cümlede ancak FARKLI 'metin' ile kullanılabilir. Haritayı YALNIZ coğrafi konum, "
                       "sınır değişimi, kuşatma ya da ordu hareketi anlatan cümlede kullan (biyografi, antlaşma, iç siyaset "
                       "cümlesinde harita koyma). " + HARITA_OLCEK_KURALI)
    bos = [g for g in gorseller if kullanim.get(g["gorsel_id"], 0) < GORSEL_EN_COK_KULLANIM]
    if bos:
        satir.append('gorsel25d: {"tur": "gorsel25d", "gorsel_id": <kimlik>, "aciklama": "<çekim tarifi, BENZERSİZ>", '
                     '"hareket": <' + "|".join(HAREKETLER) + '>} — ' + ACIKLAMA_KURALI + ' HER GÖRSEL BELGESEL BOYUNCA '
                     'EN ÇOK BİR KEZ; henüz kullanılmamış görseller: '
                     + "; ".join(f"{g['gorsel_id']} = {g['aciklama']}" + (f" [sahne: {g['sahne']}]" if g.get("sahne") else "")
                                 for g in bos))
    else:
        satir.append("Kullanılmamış tarihî görsel kalmadı: 'gorsel25d' kullanma.")
    if katalog:
        satir.append(
            '3d: {"tur": "3d", "katalog": <kimlik>, "aciklama": "<bu cümleye özel yeni ve somut sinematik çekim tarifi>"} — '
            + "; ".join(f"{x['katalog']} = {x['aciklama']} (önceden {kullanim.get(x['katalog'], 0)} kullanım)"
                        for x in katalog)
            + ". Katalog öğeleri yeniden kullanılabilir; HER kullanımda farklı tarihî an, aksiyonun devamı, "
              "kamera ölçeği/açısı ve kompozisyon tanımla. Aynı 3D çekimi kopyalama; aynı katalog öğesini art arda "
              "seçme. Açıklama, gerçek karakter/at hareketi ve kamera davranışını açıkça tarif etmeli."
              " Fotoğraf zoom'u, 2.5D pan/zoom'u veya sabit asker dizilişini 3D diye sunma."
              " Final sahnede gerçek rig'li model/animasyon ve PBR varlıklar kullanılmalı; yedek/ilkel/stilize model kullanma."
        )
    else:
        satir.append("Bu konu için doğrulanmış 3D sahne kataloğu yok; 3D uydurma, harita ve tarihî görsel/2.5D kullan.")
    satir.append("bilgi_karti KULLANMA.")
    return "\n".join(satir)


def bolum_istemi(konu: dict, ara: dict, taslak: dict, b: dict, onceki: list[dict], gorseller: list[dict],
                 katalog: list[dict], kullanim: dict, hedef_kelime: int, hatalar: list[str], ilk: bool, son: bool,
                 en_az_yeni: int = 0) -> str:
    from motor.uretim import veri
    kc = _uzun_kural()["cumle"]
    kartlar = "\n".join(f"{c['id']} [{c['guven']}]{' (' + c['not'] + ')' if c.get('not') else ''} {c['iddia']}"
                        for c in ara["kartlar"])
    anlatilan = "\n".join(f"- {c['metin']}" for c in onceki[-120:]) or "(henüz yok)"
    plan = "\n".join(f"{x['id']} {x['baslik']} ({', '.join(x['roller'])}): {x.get('ozet', '')}" for x in taslak["bolumler"])
    ek = []
    if ilk:
        ek.append("İLK CÜMLE açılış kancasıdır: en çok 12 sn (≈20 kelime), bir sayı, soru ya da şaşırtıcı bir karşıtlık içerir. "
                  "İLK 2.5 SANİYE GERİLİM/KARAR KANCASI: merak anı ilk 2.5 sn'de duyulmalı; kuru tarih/ansiklopedi "
                  "tanımıyla AÇMA ('1071 yılında...', 'X tarihinde doğdu' YASAK); kırılma anı, ikilem ya da çarpıcı sonuçla aç.")
    if son:
        ek.append("SON CÜMLE belgeseli kapatır: yalnız özet DEĞİL — izleyicinin aklında kalacak vurucu bir sonuç ya da "
                  "tarihî ironi (yeni bilgi eklemez; \"kısacası/özetle\" ile başlamaz).")
    else:
        ek.append("Bölümün SON cümlesi bir sonraki bölüme merak köprüsü kurar (soru ya da açık uç; yeni olgu uydurmaz).")
    ek.append(HIKAYE_UZUN)
    ek.append(KONUSMA_DILI)
    if en_az_yeni:
        ek.append(f"Bu bölümde EN AZ {en_az_yeni} farklı, daha önce kullanılmamış tarihî görsel (gorsel25d) kullan; "
                  "her biri anlatılan cümleyle ilgili olsun.")
    return f"""Sen titiz bir tarih belgeseli anlatıcısısın. Belgesel: "{konu['baslik']}" (Türkçe, 16:9, ≈15 dk).
BÖLÜM PLANI:
{plan}
ŞİMDİ YAZILACAK BÖLÜM: {b['id']} — {b['baslik']} (roller: {', '.join(b['roller'])}). Özet: {b.get('ozet', '')}
UZUNLUK: yaklaşık {hedef_kelime} kelime (cümle başına 12–28, en çok {kc['en_cok_kelime']} kelime). Yapay uzatma YASAK.
DOĞRULANMIŞ KARTLAR (yalnızca bunlardaki bilgiler anlatılır; tarih, kişi, sayı uydurma):
{kartlar}
KURALLAR:
- Her olgusal cümle dayandığı kart kimliklerini 'kartlar' alanında verir. Kartta olmayan bilgi kesin gerçek gibi anlatılmaz.
{kaynak_ihtiyati_kurali(ara)}{chr(10) + kunye_kurali(konu) if kunye_kurali(konu) else ""}
- Geçiş/yorum cümlesi (yeni bilgi içermeyen) "olgusal": false ile işaretlenir; bunlar bölümün %20'sini aşmaz.
- Daha önce anlatılanları TEKRAR ETME (aynı bilgiyi başka sözcüklerle söylemek de yasak). Önceki bölümlerde anlatılanlar:
{anlatilan}
- Yabancı ad/kısaltma/yıl okunuşu gerekiyorsa "okunus" alanı ekle (seslendirme metni).
{chr(10).join('- ' + x for x in ek)}
{niyet_kurallari_uzun(konu, gorseller, katalog, kullanim)}
{"ÖNCEKİ DENEMENİN HATALARI (hepsini düzelt): " + "; ".join(hatalar[:15]) if hatalar else ""}
Yanıt YALNIZCA JSON: {{"cumleler": [{{"metin": "...", "kartlar": ["C1"], "olgusal": true, "niyet": {{...}}}}]}}"""


def niyet_normalle(n, gorseller: list[dict], katalog: list[dict], konu: dict) -> tuple[dict | None, str | None]:
    """Gemini'nin sade niyetini şemaya çevirir; geçersizse (None, hata)."""
    if not isinstance(n, dict):
        return None, "niyet nesne değil"
    tur = n.get("tur")
    if tur == "harita":
        evreler = {e["id"] for e in (konu.get("harita") or {}).get("evreler") or []}
        if n.get("evre") not in evreler or not str(n.get("metin") or "").strip():
            return None, f"harita: geçerli evre ({sorted(evreler)}) ve benzersiz 'metin' gerekli"
        from motor.uretim.planlayici import HARITA_OLCEKLERI
        return {"tur": "harita", "evre": n["evre"], "metin": str(n["metin"]).strip()[:80],
                **({"metin_katmani": str(n["metin_katmani"])[:60]} if n.get("metin_katmani") else {}),
                **({"olcek": n["olcek"]} if n.get("olcek") in HARITA_OLCEKLERI else {})}, None
    if tur == "gorsel25d":
        gid = n.get("gorsel_id") or (n.get("gorsel25d") or {}).get("gorsel_id")
        if gid not in {g["gorsel_id"] for g in gorseller}:
            return None, f"gorsel25d: gorsel_id listede yok ({gid})"
        aciklama, _ = gorsel25d_aciklamasi(n, gorseller)   # Faz-63e: Shorts ile ortak, yalnız mevcut veriden
        if not aciklama:
            return None, "gorsel25d: 'aciklama' zorunlu"
        hareket = n.get("hareket") if n.get("hareket") in HAREKETLER else "zoom_in"
        return {"tur": "gorsel25d", "gorsel25d": {"gorsel_id": gid, "hareket": hareket},
                "aciklama": str(aciklama).strip()[:120]}, None
    if tur == "3d":
        x = next((x for x in katalog if x["katalog"] == n.get("katalog")), None)
        if not x:
            return None, f"3d: katalog kimliği geçersiz ({n.get('katalog')})"
        aciklama = " ".join(str(n.get("aciklama") or "").split())
        if len(aciklama) < 16:
            return None, "3d: bu cümleye özel, en az 16 karakterlik somut sinematik çekim açıklaması gerekli"
        niyet = json.loads(json.dumps(x["niyet"]))
        niyet["aciklama"] = aciklama[:240]
        # Şema ile uyumlu bir alanda katalog kimliğini tut: bu, farklı aksiyonların rotasyonunu
        # ve aynı aksiyonun yalnız yeni anlatı/kamera tarifiyle tekrar kullanılmasını denetler.
        niyet.setdefault("sahne3d", {})
        if isinstance(niyet["sahne3d"], dict):
            mevcut = niyet["sahne3d"].get("sahne")
            niyet["sahne3d"]["sahne"] = f"{x['katalog']}|{mevcut}" if mevcut else x["katalog"]
        return niyet, None
    return None, f"niyet türü '{tur}' kullanılamaz (harita, gorsel25d, 3d)"


def bolum_cumleleri(yanit, ara: dict, konu: dict, gorseller: list[dict], katalog: list[dict], kullanim: dict,
                    bolum_id: str, bas_no: int, onceki: list[dict], en_az_yeni: int = 0) -> tuple[list[dict], list[str]]:
    """Gemini bölüm yanıtı → şemaya uygun cümleler + yerel kapı hataları (kart, dil, uzunluk, niyet, tekrar)."""
    from motor.uretim import anlati, veri
    from motor.uretim.sozlesme import TEMKINLI_GUVEN
    kc = _uzun_kural()["cumle"]
    if not isinstance(yanit, dict) or not isinstance(yanit.get("cumleler"), list) or not yanit["cumleler"]:
        return [], ["yanıt {'cumleler': [...]} biçiminde değil"]
    kartlar = {c["id"]: c for c in ara["kartlar"]}
    temkin = veri.kural("dil_tr")["temkin_ifadeleri"]
    h, cs = [], []
    kul = dict(kullanim)
    onceki_g = (onceki[-1]["niyet"].get("gorsel25d") or {}).get("gorsel_id") if onceki else None
    imzalar = {(c["niyet"]["tur"], c["niyet"].get("evre") or (c["niyet"].get("gorsel25d") or {}).get("gorsel_id"),
                c["niyet"].get("metin") or c["niyet"].get("aciklama")) for c in onceki}
    for i, x in enumerate(yanit["cumleler"]):
        cid = f"S{bas_no + i}"
        if not isinstance(x, dict) or not str(x.get("metin") or "").strip():
            h.append(f"{cid}: metin yok")
            continue
        metin = " ".join(str(x["metin"]).split())
        olgusal = x.get("olgusal", True) is not False
        ks = [k for k in (x.get("kartlar") or []) if isinstance(k, str)]
        for k in ks:
            if k not in kartlar:
                h.append(f"{cid}: tanımsız kart {k}")
            elif kartlar[k]["guven"] in TEMKINLI_GUVEN and not any(t in metin.lower() for t in temkin):
                h.append(f"{cid}: '{kartlar[k]['guven']}' kart ({k}) kesin dille anlatılmış; temkin ifadesi kullan")
        if olgusal and not ks:
            h.append(f"{cid}: olgusal cümle karta dayanmıyor")
        n_k = len(re.findall(r"\w+", metin))
        if not kc["en_az_kelime"] <= n_k <= kc["en_cok_kelime"]:
            h.append(f"{cid}: {n_k} kelime ({kc['en_az_kelime']}–{kc['en_cok_kelime']})")
        niyet, hata = niyet_normalle(x.get("niyet"), gorseller, katalog, konu)
        if hata:
            h.append(f"{cid}: {hata}")
            niyet = None
        if niyet:
            if niyet["tur"] == "gorsel25d":
                gid = niyet["gorsel25d"]["gorsel_id"]
                kul[gid] = kul.get(gid, 0) + 1
                if kul[gid] > GORSEL_EN_COK_KULLANIM:
                    h.append(f"{cid}: {gid} görseli {GORSEL_EN_COK_KULLANIM} kereden fazla kullanıldı")
                if gid == onceki_g:
                    h.append(f"{cid}: {gid} görseli art arda kullanıldı")
                onceki_g = gid
            else:
                onceki_g = None
            if niyet["tur"] == "3d":
                kat = str((niyet.get("sahne3d") or {}).get("sahne") or "3d")
                kat = kat.split("|", 1)[0]
                aciklama = niyet["aciklama"].casefold()
                onceki_3d = [str((c["niyet"].get("sahne3d") or {}).get("sahne") or "").split("|", 1)[0]
                             for c in (onceki + cs) if c["niyet"].get("tur") == "3d"]
                onceki_aciklama = {c["niyet"].get("aciklama", "").casefold() for c in (onceki + cs)
                                   if c["niyet"].get("tur") == "3d"}
                if kat in onceki_3d[-1:]:
                    h.append(f"{cid}: aynı 3D aksiyon kataloğu art arda kullanılamaz; başka aksiyon/plan ekle")
                if aciklama in onceki_aciklama:
                    h.append(f"{cid}: aynı 3D çekim açıklaması tekrar edilmiş; yeni tarihî an/kamera tarifi yaz")
                kul[kat] = kul.get(kat, 0) + 1
            imza = (niyet["tur"], niyet.get("evre") or (niyet.get("gorsel25d") or {}).get("gorsel_id"),
                    niyet.get("metin") or niyet.get("aciklama"))
            if niyet["tur"] != "3d" and imza in imzalar:
                h.append(f"{cid}: aynı görsel aynı başlık/açıklamayla tekrar (metin/aciklama benzersiz olmalı)")
            imzalar.add(imza)
        c = {"id": cid, "metin": metin, "kartlar": ks, "olgusal": olgusal, "bolum": bolum_id,
             "niyet": niyet or {"tur": "harita"}}
        if x.get("okunus"):
            c["okunus"] = str(x["okunus"])
        cs.append(c)
    ids = {c["id"] for c in cs}
    yeni = {c["niyet"]["gorsel25d"]["gorsel_id"] for c in cs if c["niyet"]["tur"] == "gorsel25d"}
    if len(yeni) < en_az_yeni:
        h.append(f"bu bölümde {len(yeni)} farklı tarihî görsel kullanıldı; en az {en_az_yeni} farklı, daha önce "
                 "kullanılmamış görsel kullan (gorsel25d)")
    h += [e for e in anlati.tekrar_denetle(onceki + cs, _uzun_kural()["tekrar"]) if e.split(":")[0] in ids]
    kullanim.clear()
    kullanim.update(kul)
    return cs, h


def uzun_taslak_uret(saglayici, konu: dict, ara: dict, deneme: int = 3) -> tuple[dict, list[dict]]:
    """6–8 bölümlük taslak (kronolojik roller). planla bunu görsel sorgusundan ÖNCE çağırır (sahne konuları)."""
    hatalar: list[str] = []
    gecmis: list[dict] = []
    for d in range(1, deneme + 1):
        try:
            t = normalize_senaryo(json_ayikla(saglayici.tamamla(taslak_istemi(konu, ara, hatalar), "uzun_taslak",
                                                                {"bolum": "uzun_taslak", "yanit_semasi": TASLAK_API_SEMASI})))
        except (json.JSONDecodeError, TypeError) as e:
            hatalar = [f"yanıt JSON değil: {e}"]
            continue
        hatalar = taslak_denetle(t, ara)
        gecmis.append({"adim": "taslak", "deneme": d, "hatalar": hatalar[:10]})
        log("senaryo", f"taslak deneme {d}: {len(hatalar)} hata" + (f" — {hatalar[:3]}" if hatalar else ""))
        if not hatalar:
            for i, b in enumerate(t["bolumler"], 1):
                b["id"] = f"B{i}"
            return t, gecmis
    raise UretimHatasi("senaryo", f"bölüm taslağı kapıdan geçmedi: {hatalar[:6]}")


def uzun_senaryo_uret(saglayici, konu: dict, ara: dict, gorseller: list[dict], katalog: list[dict],
                      olc=None, deneme: int = 3, onarim: int = 2, taslak: dict | None = None,
                      tolerans: bool = False) -> tuple[dict, list[dict]]:
    """Taslak (6–8 bölüm) → bölüm bölüm yazım (her bölüm yerel kapılar + gerçek TTS süresi) → bütün senaryo kapıları
    (sozlesme, anlati.uzun_denetle, 15–20 dk zaman çizelgesi). Süre tutmazsa en sapan bölüm yeniden yazılır (en çok
    `onarim` kez); yine tutmazsa AÇIK HATA. Çağrı tavanı: EN_COK_GEMINI_CAGRI."""
    from motor.uretim import anlati, sahne_bolucu, seslendirme, sozlesme
    olc = olc or seslendirme.olc
    cagri = {"n": 0}
    gecmis: list[dict] = []

    def iste(istem: str, adim: str) -> object:
        if cagri["n"] >= EN_COK_GEMINI_CAGRI:
            raise UretimHatasi("senaryo", f"Gemini çağrı tavanı ({EN_COK_GEMINI_CAGRI}) aşıldı; üretim durdu")
        cagri["n"] += 1
        return normalize_senaryo(json_ayikla(saglayici.tamamla(istem, adim, {"bolum": adim, "yanit_semasi": BOLUM_API_SEMASI})),
                                 kanca_final=False)   # bölüm parçası: kanca/final bütün senaryoda (kur) belirlenir

    if taslak is None:
        taslak, g0 = uzun_taslak_uret(saglayici, konu, ara, deneme)
        cagri["n"] += len(g0)
        gecmis += g0
    bs = taslak["bolumler"]
    for i, b in enumerate(bs, 1):
        b["id"] = f"B{i}"
    toplam_h = sum(max(30.0, float(b.get("hedef_sn") or 0)) for b in bs) or 1.0
    for b in bs:   # hedefler toplamı UZUN_PLAN_SN'ye ölçeklenir (yerel, ek çağrı yok)
        b["hedef_sn"] = round(max(30.0, float(b.get("hedef_sn") or 0)) * UZUN_PLAN_SN / toplam_h, 1)
    hiz = {"kelime": 0, "sn": 0.0}

    def kelime_hizi() -> float:
        return hiz["kelime"] / hiz["sn"] if hiz["sn"] > 30 else KELIME_HIZI

    def bolum_yaz(bi: int, onceki: list[dict], kullanim: dict, hedef_sn: float,
                  ilk_hatalar: list[str] | None = None) -> tuple[list[dict], float]:
        b = bs[bi]
        en_iyi, en_iyi_fark, en_iyi_sure, en_iyi_kul = None, None, 0.0, None
        yumusak_adaylar: list[tuple] = []
        hh: list[str] = list(ilk_hatalar or [])
        bas_no = 1 + max((int(c["id"][1:]) for c in onceki), default=0)   # geçici kimlikler çakışmaz
        hedef_konusma = hedef_sn * 0.9    # ≈%10 duraklama payı (zaman çizelgesi)
        # Faz-62d görsel kotası: belgesel toplamında en az EN_AZ_GORSEL['uzun'] farklı görsel → kalan ihtiyaç bölümlere
        onceki_g = {c["niyet"]["gorsel25d"]["gorsel_id"] for c in onceki if c["niyet"]["tur"] == "gorsel25d"}
        sonrakiler = {x["id"] for x in bs[bi + 1:]}
        kalan = 1 if any(c.get("bolum") in sonrakiler for c in onceki) else len(bs) - bi
        gerek = max(0, EN_AZ_GORSEL["uzun"] - len(onceki_g))
        en_az_yeni = min(len(gorseller) - len(onceki_g), -(-gerek // kalan))
        for d in range(1, deneme + 1):
            kul = dict(kullanim)
            hedef_kelime = int(hedef_sn * 0.9 * kelime_hizi())
            try:
                y = iste(bolum_istemi(konu, ara, taslak, b, onceki, gorseller, katalog, kul, hedef_kelime, hh,
                                      bi == 0, bi == len(bs) - 1, en_az_yeni), f"uzun_{b['id']}")
            except (json.JSONDecodeError, TypeError) as e:
                hh = [f"yanıt JSON değil: {e}"]
                continue
            cs, hh = bolum_cumleleri(y, ara, konu, gorseller, katalog, kul, b["id"], bas_no, onceki, en_az_yeni)
            if hh and tolerans and cs and all(yumusak_mi(x) for x in hh):   # Faz-70: yalnız üslup/süre uyarısı
                yumusak_adaylar.append((len(hh), d, cs, kul, list(hh)))
            if hh:
                gecmis.append({"adim": b["id"], "deneme": d, "hatalar": hh[:10]})
                log("senaryo", f"{b['id']} deneme {d}: {len(hh)} hata — {hh[:3]}")
                continue
            sureler = olc(cs)
            sure = sum(v["sure_sn"] for v in sureler.values())
            hiz["kelime"] += sum(len(re.findall(r"\w+", c["metin"])) for c in cs)
            hiz["sn"] += sure
            fark = sure / hedef_konusma
            gecmis.append({"adim": b["id"], "deneme": d, "hatalar": [], "konusma_sn": round(sure, 1), "hedef_sn": hedef_sn})
            log("senaryo", f"{b['id']} deneme {d}: {len(cs)} cümle, konuşma {sure:.0f} sn (hedef {hedef_sn:.0f})")
            if en_iyi is None or abs(1 - fark) < abs(1 - en_iyi_fark):
                en_iyi, en_iyi_fark, en_iyi_sure, en_iyi_kul = cs, fark, sure, kul
            if 0.8 <= fark <= 1.25:
                break
            eksik = int((hedef_konusma - sure) * kelime_hizi())
            hh = [f"ölçülen konuşma {sure:.0f} sn, hedef {hedef_konusma:.0f} sn: " +
                  (f"yaklaşık {eksik} kelime daha yaz (yeni doğrulanmış bilgiyle, tekrar etmeden)" if eksik > 0 else
                   f"yaklaşık {-eksik} kelime kısalt")]
        if en_iyi is None and yumusak_adaylar:   # Faz-70: en az uyarılı deneme; uyarılar kalite raporuna
            n_, d_, cs_, kul_, h_ = sorted(yumusak_adaylar, key=lambda a: (a[0], a[1]))[0]
            en_iyi, en_iyi_kul = cs_, kul_
            en_iyi_sure = sum(v["sure_sn"] for v in olc(cs_).values())
            gecmis.append({"adim": b["id"], "tolere": True, "deneme": d_, "uyarilar": h_[:20]})
            log("senaryo", f"{b['id']}: yalnız üslup/süre uyarıları kaldı; deneme {d_} seçildi — üretim sürüyor")
        if en_iyi is None:
            raise UretimHatasi("senaryo", f"{b['id']} bölümü kapıdan geçmedi: {hh[:6]}")
        kullanim.clear()
        kullanim.update(en_iyi_kul)
        return en_iyi, en_iyi_sure

    def kur(bolum_cs: list[list[dict]]) -> dict:
        cs, no = [], 1
        for grup in bolum_cs:
            for c in grup:
                cs.append(dict(c, id=f"S{no}"))
                no += 1
        return {"surum": 1, "konu": konu["kimlik"], "format": "uzun", "baslik": taslak.get("baslik") or konu["baslik"],
                "bolumler": [{"id": b["id"], "baslik": str(b["baslik"])[:60], "roller": list(b["roller"])} for b in bs],
                "cumleler": cs, "kanca": cs[0]["id"], "final": cs[-1]["id"]}

    bolum_cs: list[list[dict]] = []
    kullanim: dict = {}
    for bi in range(len(bs)):
        onceki = [c for g in bolum_cs for c in g]
        cs, _ = bolum_yaz(bi, onceki, kullanim, bs[bi]["hedef_sn"])
        bolum_cs.append(cs)
    a, b_ = konu["hedef_sure_sn"]
    for tur in range(onarim + 1):
        s = normalize_senaryo(kur(bolum_cs))   # Shorts ile ortak adaptör (kanca/final = ilk/son cümle kimliği)
        h = sozlesme.senaryo_denetle(s, ara)
        sureler = olc(s["cumleler"])
        if not h:
            h, _ = anlati.uzun_denetle(s, sureler)
        toplam = sahne_bolucu.toplam_sure(sahne_bolucu.zaman_cizelgesi(s, sureler))
        if not a <= toplam <= b_:
            h.append(f"ölçülen toplam süre {toplam:.0f} sn ({toplam / 60:.1f} dk); hedef {a}–{b_} sn")
        gecmis.append({"adim": "butun", "tur": tur, "toplam_sn": toplam, "hatalar": h[:10]})
        log("senaryo", f"bütün senaryo (tur {tur}): {len(s['cumleler'])} cümle, {toplam / 60:.1f} dk, {len(h)} hata")
        if not h:
            return s, gecmis
        if tur == onarim:
            break
        yapisal = [e for e in h if not e.startswith("ölçülen toplam süre")]
        gerek = UZUN_PLAN_SN - toplam if not a <= toplam <= b_ else 0.0
        bolum_of = {c["id"]: c["bolum"] for c in s["cumleler"]}
        konusma = {x["id"]: sum(sureler[c["id"]]["sure_sn"] for c in s["cumleler"] if c["bolum"] == x["id"]) for x in bs}
        if yapisal:   # hatanın geçtiği ilk bölüm, hatalar geri beslenerek yeniden yazılır
            adlar = [bolum_of[i] for e in yapisal for i in re.findall(r"\bS\d+\b", e) if i in bolum_of]
            if not adlar and any("kanca" in e for e in yapisal):
                adlar = [bs[0]["id"]]
            if not adlar:
                break   # bölüme bağlanamayan yapısal hata (ör. bölüm sayısı) → açık hata
            bi = next(i for i, x in enumerate(bs) if x["id"] == adlar[0])
            geri = [e for e in yapisal if any(i in e for i, bb in bolum_of.items() if bb == bs[bi]["id"])] or yapisal
        else:         # süre onarımı: hedefinden en çok sapan bölüm
            bi = max(range(len(bs)), key=lambda i: (bs[i]["hedef_sn"] * 0.9 - konusma[bs[i]["id"]]) * (1 if gerek > 0 else -1))
            geri = []
        hedef = max(30.0, (konusma[bs[bi]["id"]] + gerek) / 0.9) if gerek else bs[bi]["hedef_sn"]
        onceki = [c for j, g in enumerate(bolum_cs) if j != bi for c in g]
        kullanim = {}
        for c in onceki:
            n = c["niyet"]
            if n["tur"] == "gorsel25d":
                kullanim[n["gorsel25d"]["gorsel_id"]] = kullanim.get(n["gorsel25d"]["gorsel_id"], 0) + 1
        for c in onceki:
            if c["niyet"]["tur"] == "3d":
                kat = str((c["niyet"].get("sahne3d") or {}).get("sahne") or "").split("|", 1)[0]
                if kat:
                    kullanim[kat] = kullanim.get(kat, 0) + 1
        log("senaryo", f"onarım: {bs[bi]['id']} yeniden yazılıyor (hedef {hedef:.0f} sn; {len(geri)} hata geri beslendi)")
        bolum_cs[bi], _ = bolum_yaz(bi, onceki, kullanim, hedef, geri)
    if tolerans and h and all(yumusak_mi(x) for x in h):   # Faz-70: bütün senaryoda yalnız üslup/süre uyarısı kaldı
        gecmis.append({"adim": "butun", "tolere": True, "uyarilar": h[:20]})
        log("senaryo", f"uzun senaryo: yalnız üslup/süre uyarıları kaldı ({len(h)}) — üretim sürüyor")
        return s, gecmis
    raise UretimHatasi("senaryo", f"uzun senaryo kapılardan geçmedi: {h[:8]}")


def dogrulama_plani(fikstur: Path, is_kok: Path, parca_sayisi: int = 4, topla=None, planla_fn=None) -> dict:
    """CI doğrulaması (Gemini YOK). Çıktılar açıkça 'dogrulama_fiksturu' olarak işaretlenir; üretim değildir.
    - shorts: pilot şablonun kendi araştırma + senaryosu, fikstürdeki niyet değişiklikleriyle (harita, Commons 2.5D).
    - uzun (fikstürde 'uzun' varsa): aynı pilot cümleleri 16:9 bölümlü plana döner; YALNIZCA MOTOR doğrulanır
      (16:9 harita / 2.5D / 3D render, paralel parçalar, uzun kurgu, SRT, loudnorm, QA). 15–20 dk anlatı kapısı
      (anlati) bu fikstürde ölçülür ama atlanır ve raporda açıkça yazılır; hedef süre fikstürün kendi aralığıdır."""
    f = json.loads(Path(fikstur).read_text())
    sablon = PILOTLAR / f["sablon"]
    gorseller = gorselleri_topla(json.loads((sablon / "konu.json").read_text())["kimlik"] + "-dogrulama",
                                 f.get("gorseller", []), topla=topla)
    r: dict = {"dogrulama_fiksturu": True, "gorseller": gorseller, "isler": []}
    for bicim in ["shorts"] + (["uzun"] if f.get("uzun") else []):
        k = json.loads((sablon / "konu.json").read_text())
        ek = f.get("uzun") if bicim == "uzun" else {}
        k = dict(k, kimlik=f"{k['kimlik']}-dogrulama" + ("-uzun" if bicim == "uzun" else ""))
        if bicim == "uzun":
            k.update(format="uzun", hedef_sure_sn=ek["hedef_sure_sn"])
        is_ = is_kok / k["kimlik"]
        shutil.rmtree(is_, ignore_errors=True)
        is_.mkdir(parents=True)
        ara = json.loads((sablon / "arastirma.json").read_text())
        sen = json.loads((sablon / "senaryo.json").read_text())
        ara["konu"] = sen["konu"] = k["kimlik"]
        degisiklik = (ek.get("niyet_degisiklikleri") if bicim == "uzun" else f.get("niyet_degisiklikleri")) or {}
        degisen = []
        for c in sen["cumleler"]:
            d = degisiklik.get(c["id"])
            if bicim == "uzun":
                c["bolum"] = ek["cumle_bolumleri"][c["id"]]
            if not d:
                continue
            if d["tur"] == "gorsel25d":
                if d["gorsel_sira"] >= len(gorseller):
                    log("dogrulama", f"{c['id']}: 2.5D görsel toplanamadı; cümle 3D kalır")
                    continue
                g = gorseller[d["gorsel_sira"]]
                c["niyet"] = {"tur": "gorsel25d", "gorsel25d": {"gorsel_id": g["gorsel_id"], **({"hareket": d["hareket"]}
                              if d.get("hareket") else {})}, "aciklama": d.get("aciklama") or g["aciklama"]}
            else:
                c["niyet"] = {x: v for x, v in d.items()}
            degisen.append(c["id"])
        if bicim == "uzun":
            sen.update(format="uzun", bolumler=ek["bolumler"])
            sen.pop("ana_fikir", None)
        kullanilan = sorted({c["niyet"]["gorsel25d"]["gorsel_id"] for c in sen["cumleler"] if c["niyet"]["tur"] == "gorsel25d"})
        for ad, v in (("konu.json", k), ("arastirma.json", ara), ("senaryo.json", sen),
                      ("gorsel_kapisi.json", {"bicim": bicim, "dogrulama": True, "en_az": EN_AZ_GORSEL[bicim],
                                              "kullanilan": kullanilan,
                                              "not": "doğrulama fikstürü: en az görsel kapısı uygulanmaz; tekrar yasağı uygulanır"}),
                      ("gorsel_atiflari.json", [g_ for g_ in gorseller if g_["gorsel_id"] in kullanilan])):
            (is_ / ad).write_text(json.dumps(v, ensure_ascii=False, indent=1))
        p = (planla_fn or uretim_hatti_planla)(is_)
        hatalar = {a: b for a, b in p["hatalar"].items() if b}
        atlanan = {"anlati": hatalar.pop("anlati")} if bicim == "uzun" and "anlati" in hatalar else {}
        ri = {"bicim": bicim, "kimlik": k["kimlik"], "is": str(is_), "degisen": degisen,
              "plan": {"gecti": not hatalar, "toplam_sure_sn": p.get("toplam_sure_sn"), "hatalar": hatalar}}
        if atlanan:
            ri["anlati_kapisi_atlandi"] = "yalnızca motor doğrulaması (fikstür 15–20 dk anlatı değildir)"
            ri["atlanan_hatalar"] = atlanan
        if hatalar:
            raise UretimHatasi("plan", f"doğrulama planı ({bicim}) kapıdan geçmedi: {hatalar}")
        plan = json.loads((is_ / "cekim_plani.json").read_text())
        ri["cekimler"] = {t: [c["id"] for c in plan["cekimler"] if c["tur"] == t] for t in ("3d", "harita", "gorsel25d")}
        ri["parcalar"] = parcalara_bol(plan, parca_sayisi)
        (is_ / "parcalar.json").write_text(json.dumps(ri["parcalar"], ensure_ascii=False))
        r["isler"].append(ri)
    r["kimlik"] = r["isler"][0]["kimlik"]
    r["parcalar"] = [dict(p, kimlik=i["kimlik"]) for i in r["isler"] for p in i["parcalar"]]
    return r


# ------------------------------------------------------------------ render / kurgu

def plan_gorselleri(plan: dict) -> list[str]:
    return sorted({c["gorsel25d"]["gorsel_id"] for c in plan["cekimler"] if c.get("tur") == "gorsel25d" and c.get("gorsel25d")})


def gorsel_sha(gid: str) -> str | None:
    try:
        from motor.varlik import tarihi_gorsel
        return tarihi_gorsel.bul(gid).get("sha256")
    except Exception:   # noqa: BLE001 — kaydı olmayan görsel zaten lisans kapısında durur
        return None


def ayni_dosya_kopyalari(ids: list[str]) -> list[list[str]]:
    """Faz-64: farklı kimlikle kaydedilmiş AYNI dosya (SHA-256) — kimlik farklı olsa da görsel tekrarıdır."""
    gruplar: dict = {}
    for i in ids:
        sha = gorsel_sha(i)
        if sha:
            gruplar.setdefault(sha, []).append(i)
    return [sorted(v) for v in gruplar.values() if len(v) > 1]


def render_kapisi(is_: Path) -> dict:
    """Faz-62d: render/kurgu, planla'nın yazdığı görsel kapısı kaydı ve çekim planı tutarlı değilse başlamaz:
    her tarihî görsel en çok bir çekimde, en az EN_AZ_GORSEL[biçim] farklı görsel. Doğrulama fikstürü açıkça muaf."""
    f = is_ / "gorsel_kapisi.json"
    if not f.exists():
        raise UretimHatasi("gorsel", "gorsel_kapisi.json yok: plan görsel kapısından geçmemiş; render yapılmaz", 5)
    k = json.loads(f.read_text())
    if k.get("dogrulama"):
        log("gorsel", "doğrulama fikstürü: en az görsel kapısı uygulanmaz (üretim değildir)")
        return k
    plan = json.loads((is_ / "cekim_plani.json").read_text())
    ids = [c["gorsel25d"]["gorsel_id"] for c in plan["cekimler"] if c["tur"] == "gorsel25d" and c.get("gorsel25d")]
    tekrar = sorted({x for x in ids if ids.count(x) > 1})
    kopya = ayni_dosya_kopyalari(sorted(set(ids)))
    if tekrar or kopya or len(set(ids)) < k["en_az"]:
        raise UretimHatasi("gorsel", f"çekim planında {len(set(ids))} farklı tarihî görsel (en az {k['en_az']})"
                                     + (f"; tekrar eden: {tekrar}" if tekrar else "")
                                     + (f"; aynı dosyanın kopyaları: {kopya}" if kopya else "") + "; render yapılmaz", 5)
    return k


def parca_render(is_: Path, parca: int) -> dict:
    from motor.uretim import render
    render_kapisi(is_)
    parcalar = json.loads((is_ / "parcalar.json").read_text())
    ids = next((p["cekimler"] for p in parcalar if p["parca"] == parca), [])
    sonuc, basarisiz = {}, []
    for cid in ids:   # Faz-77c: bir çekim düşse de diğerleri render edilir (önbelleğe girer); hata sonda, ayrıntılı
        t = time.time()
        o = render.render(str(is_ / "cekim_plani.json"), cid)
        sonuc[cid] = {"durum": o.get("durum"), "sure_sn": round(time.time() - t, 1), "onbellekten": o.get("onbellekten", False)}
        log("render", f"{cid}: {o.get('durum')} ({sonuc[cid]['sure_sn']} sn)")
        if o.get("durum") != "TAMAM":
            neden = f"{cid}: {o.get('durum')} {str(o.get('neden') or o.get('hatalar'))[:1200]}"
            log("render", f"✗ {neden}")
            sonuc[cid]["neden"] = neden
            basarisiz.append(neden)
    (is_ / f"render_parca_{parca}.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1))
    if basarisiz:
        raise UretimHatasi("render", f"{len(basarisiz)}/{len(ids)} çekim render edilemedi (bitmiş kareler ve çekimler "
                                     "önbellekte; aynı hücre yeniden çalışınca kaldığı yerden devam eder): "
                                     + " ‖ ".join(basarisiz))
    return {"parca": parca, "cekimler": sonuc, "gecti": True}


def ffprobe(yol: Path) -> dict:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size:stream=codec_type,width,height",
                        "-of", "json", str(yol)], capture_output=True, text=True, check=True)
    d = json.loads(p.stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), {})
    return {"sure_sn": round(float(d["format"]["duration"]), 2), "boyut_mb": round(int(d["format"]["size"]) / 1e6, 2),
            "cozunurluk": [v.get("width"), v.get("height")], "ses": any(s["codec_type"] == "audio" for s in d["streams"])}


def uretim_ozeti(is_: Path, r: dict) -> dict:
    """Faz-67 üretim özeti: sahne sayıları (AI / cache / Commons / başarısız / yeniden denenen), API çağrısı ve retry,
    planlama + kurgu süresi, video süresi, çözünürlük, dosya boyutu. Başarısızlık asla başarı olarak raporlanmaz."""
    ayar_ = json.loads((is_ / "uretim_ayari.json").read_text()) if (is_ / "uretim_ayari.json").exists() else {}
    motor = ayar_.get("gorsel_motoru", "blender3d")
    gr = json.loads((is_ / "gorsel_raporu.json").read_text()) if (is_ / "gorsel_raporu.json").exists() else None
    mp4 = r.get("mp4") or {}
    o = {"gorsel_motoru": motor, "planlama_sn": ayar_.get("planlama_sn"), "kurgu_sn": r.get("sure_sn"),
         "uretim_sn": round((ayar_.get("planlama_sn") or 0) + (r.get("sure_sn") or 0), 1),
         "video_sn": mp4.get("sure_sn"), "cozunurluk": mp4.get("cozunurluk"), "boyut_mb": mp4.get("boyut_mb"),
         "gecti": bool(r.get("gecti"))}
    hatalar = []
    if motor == "sinematik":
        if gr is None:
            hatalar.append("sinematik üretimde gorsel_raporu.json yok")
        else:
            o["sahne"] = {x: gr.get(x) for x in ("sahne", "ai", "cache", "commons", "basarisiz", "tekrar_denenen")}
            o["api_cagri"], o["retry"], o["modeller"] = gr.get("api_cagri"), gr.get("retry"), gr.get("modeller")
            o["basarisiz_sahneler"] = [{"gorsel_id": x["gorsel_id"], "hata": x.get("hata")}
                                       for x in gr.get("sahneler", []) if x.get("durum") != "tamam"]
    if not r.get("gecti"):
        hatalar.append(f"kurgu başarısız: durum={r.get('durum')}")
    if hatalar:
        o["gecti"] = False
        o["hatalar"] = hatalar
    return o


def kurgu_yap(is_: Path, cikti: Path) -> dict:
    from motor import ayar
    from motor.uretim import kurgu
    render_kapisi(is_)
    t = time.time()
    k = kurgu.uret(is_)
    konu = json.loads((is_ / "konu.json").read_text())["kimlik"]
    atif = is_ / "gorsel_atiflari.json"
    if atif.exists():   # Faz-62d: kullanılan her görselin kaynağı; CC-BY/CC-BY-SA için yazar + lisans (yayında zorunlu)
        cikti.mkdir(parents=True, exist_ok=True)
        satir = []
        for g in json.loads(atif.read_text()):
            a = g.get("atif") or {}
            satir.append(f"- {g.get('commons_baslik') or g['gorsel_id']} — lisans: {g.get('lisans')}"
                         + (f" — yazar: {a.get('yazar')} — {a.get('lisans')}" if a else "") + f" — {g.get('kaynak_url')}")
        (cikti / f"{konu}_gorsel_atiflari.txt").write_text(
            "Tarihî görseller (Wikimedia Commons). CC-BY / CC-BY-SA görseller yayında atıf ister.\n" + "\n".join(satir) + "\n",
            encoding="utf-8")
    r = {"durum": k.get("durum"), "format": k.get("format", "shorts"), "sure_sn": round(time.time() - t, 1),
         "onbellekten_3d": sum(1 for c in k.get("cekimler", []) if c.get("onbellekten")),
         **{x: k[x] for x in ("hatalar", "neden", "eksik", "cekim", "render", "olculen", "kalite_kontrol", "bolumler", "srt",
                        "altyazi_gomulu") if x in k}}
    mp4 = ayar.ONBELLEK / "kurgu" / konu / f"{konu}.mp4"
    if mp4.exists():
        cikti.mkdir(parents=True, exist_ok=True)
        hedef = cikti / f"{konu}.mp4"
        shutil.copy2(mp4, hedef)
        for ek in ("uretim_raporu.json", "altyazi.json", f"{konu}.srt"):
            if (mp4.parent / ek).exists():
                shutil.copy2(mp4.parent / ek, cikti / (f"{konu}_{ek}" if not ek.endswith(".srt") else ek))
        r["mp4"] = {"yol": str(hedef), **ffprobe(hedef)}
    srt = cikti / f"{konu}.srt"
    if r.get("format") == "uzun":
        r["srt_dosyasi"] = str(srt) if srt.exists() else None
    r["gecti"] = bool(r.get("mp4")) and k.get("durum") == "TAMAM" and (r.get("format") != "uzun" or srt.exists())
    r["uretim_ozeti"] = uretim_ozeti(is_, r)   # Faz-67
    r["gecti"] = r["gecti"] and r["uretim_ozeti"]["gecti"]
    cikti.mkdir(parents=True, exist_ok=True)
    r.update(studyo_sonrasi(is_, cikti, konu, r, mp4.parent))   # Faz-68: kapak, uzundan Shorts kesitleri, dublaj
    kalite_kapisi_uygula(r, kalite_karnesi(is_, cikti, r, mp4))   # Faz-69: ölçülebilir karne + kritik kapı
    (cikti / f"{konu}_uretim_ozeti.json").write_text(json.dumps(r["uretim_ozeti"], ensure_ascii=False, indent=1))
    return r


def kalite_kapisi_uygula(r: dict, k: dict) -> dict:
    """Kritik kalite hatası üretimi başarısız yapar (rapor ve üretim özeti); başarı asla uydurulmaz."""
    r["kalite"] = k
    if not k.get("gecti"):
        r["gecti"] = False
        oz = r.setdefault("uretim_ozeti", {})
        oz["gecti"] = False
        oz.setdefault("hatalar", []).extend(f"kalite: {x}" for x in k.get("kritik_hatalar") or ["kalite raporu yok"])
    return r


def kalite_karnesi(is_: Path, cikti: Path, r: dict, mp4: Path) -> dict:
    """Faz-69: kalite_raporu.json + kalite_gecmisi.json (motor.studyo.kalite). Dönüş: özet (ayrıntı dosyada)."""
    from motor.studyo import kalite
    kp = is_ / "arastirma_kartlari.json"
    ara = json.loads(kp.read_text()) if kp.exists() else None
    sen = json.loads((is_ / "senaryo.json").read_text()) if (is_ / "senaryo.json").exists() else {}
    k = kalite.uret(is_, mp4, mp4.parent, cikti, ara, anlati=anlati_kontrolu(sen))
    return {x: k.get(x) for x in ("gecti", "kritik_hatalar", "uyarilar", "puanlar", "toplam", "not", "gecmis")}


def studyo_sonrasi(is_: Path, cikti: Path, konu: str, r: dict, kurgu_dizini: Path) -> dict:
    """Ana video kapıdan geçtiyse ek çıktılar. Hiçbiri ana videonun 'gecti' sonucunu değiştirmez; her biri kendi
    durumunu raporlar (kapak yok / kesit penceresi yok / dil hatası açıkça yazılır)."""
    ek: dict = {}
    kapak_ = next((p for p in (is_ / "thumbnail.png",) if p.exists()), None)
    if kapak_:
        shutil.copy2(kapak_, cikti / f"{konu}_thumbnail.png")
        if (is_ / "thumbnail.jpg").exists():
            shutil.copy2(is_ / "thumbnail.jpg", cikti / f"{konu}_thumbnail.jpg")
        ek["kapak"] = str(cikti / f"{konu}_thumbnail.png")
    if not r.get("gecti"):
        return ek
    video = Path((r.get("mp4") or {}).get("yol") or "")
    if r.get("format") == "uzun" and os.environ.get("SHORTS_KESIT", "1") not in ("0", "false", "hayir"):
        from motor.studyo import shorts_kesit
        try:
            ek["kesitler"] = shorts_kesit.uret(is_, video, cikti)
        except Exception as e:   # noqa: BLE001
            ek["kesitler"] = {"durum": "hata", "neden": f"{type(e).__name__}: {str(e)[:200]}"}
    from motor.studyo import cok_dilli
    try:
        diller = cok_dilli.istenen_diller()
    except cok_dilli.DublajHatasi as e:
        return dict(ek, dublaj={"durum": "hata", "neden": str(e)})
    if diller:   # çeviri + seslendirme plan aşamasında hazırlanır (anahtar yalnız orada); burada yalnız karışım + video
        ek["dublaj"] = cok_dilli.uret(is_, kurgu_dizini, cikti, diller, gomulu=bool(r.get("altyazi_gomulu")))
    return ek


# ------------------------------------------------------------------ maliyet fişi

def butce_bilgisi(komut: str, plan_butce: dict | None = None) -> dict | None:
    """Haftalık gerçekleşen/tahmini maliyet özeti; hiçbir limit içermez. Kurgu, planın maliyet fişini devralır."""
    from motor.orkestrasyon import butce
    k = butce.aktif()
    if k is not None:
        return k.ozet()
    try:
        o = butce.haftalik_ozet(butce.defter_oku())
    except Exception:   # noqa: BLE001
        return plan_butce
    if plan_butce and plan_butce.get("hafta") == o["hafta"] and o["kosu_sayisi"] == 0:
        o = dict(plan_butce)   # defter bu işe taşınmadıysa planın anlık görüntüsü
    if plan_butce:
        o["kosu"] = plan_butce.get("kosu")
    return o


def maliyet_fisi_yaz(komut: str, r: dict, cikti: Path, is_kok: Path, kimlik: str | None = None,
                     plan_butce: dict | None = None) -> dict:
    """Koşu sonu (başarı ya da hata): aşama bazlı + toplam tahmini USD/TL fişi → rapor, maliyet_fisi.json,
    uretim_raporu.json, log ve GitHub Actions özeti. Planda ham kayıtlar iş klasörlerine yazılır (kurgu devralır).
    Haftalık maliyet toplamı raporlanır; üretim limiti uygulanmaz."""
    from motor.orkestrasyon import butce, maliyet
    fis = maliyet.aktif()
    oz = fis.ozet()
    bo = butce_bilgisi(komut, plan_butce)
    kosu = (bo or {}).get("kosu") or {}
    oz["tahmini_tl"] = kosu.get("tahmini_tl")             # ön rezervasyon (koşu başı tahmin)
    oz["gerceklesen_tl"] = oz["toplam"]["tl"]            # fişten (başarısız denemeler dahil)
    r["maliyet"] = oz
    if bo:
        r["butce"] = bo
    paket = {"komut": komut, "ozet": oz, "kayitlar": fis.kayitlar, "butce": bo}
    cikti.mkdir(parents=True, exist_ok=True)
    (cikti / "maliyet_fisi.json").write_text(json.dumps(paket, ensure_ascii=False, indent=1))
    if komut == "planla":
        dizinler = [is_kok] + [Path(i["is"]) for i in r.get("isler") or [] if i.get("is")]
        for d in dizinler:
            if d.is_dir():
                (d / "maliyet_fisi.json").write_text(json.dumps(paket, ensure_ascii=False, indent=1))
        if not r.get("gecti", True):   # durduysa kurgu hiç çalışmaz: fiş yine uretim_raporu.json'a
            (cikti / "uretim_raporu.json").write_text(json.dumps(
                {"gecti": False, "durum": r.get("durum"), "asama": r.get("asama"), "hata": r.get("hata"), "maliyet": oz,
                 "butce": bo}, ensure_ascii=False, indent=1))
    elif komut == "kurgu":
        yollar = sorted((cikti / "video").glob(f"{kimlik}_uretim_raporu.json")) if kimlik else []
        if not yollar:
            yollar = [cikti / "video" / f"{kimlik or 'kosu'}_uretim_raporu.json"]
        for y in yollar:
            try:
                ur = json.loads(y.read_text()) if y.exists() else {"gecti": False, "asama": r.get("asama"),
                                                                     "hata": r.get("hata")}
            except ValueError:
                ur = {}
            ur["maliyet"] = oz
            if bo:
                ur["butce"] = bo
            y.parent.mkdir(parents=True, exist_ok=True)
            y.write_text(json.dumps(ur, ensure_ascii=False, indent=1))
    md = maliyet.markdown(oz, f"Maliyet fişi (tahmini) — {komut}{f' · {kimlik}' if kimlik else ''}")
    if bo:
        md += ("\n" + (f"**Bu koşu — tahmini (rezervasyon): {kosu.get('tahmini_tl') or 0:.2f} TL · gerçekleşen: "
                       f"{oz['gerceklesen_tl']:.2f} TL** · durum: {kosu.get('durum') or '-'}\n\n" if kosu else "")
               + butce.markdown(bo))
    log("maliyet", f"toplam ${oz['toplam']['usd']:.4f} ≈ {oz['toplam']['tl']:.2f} TL; "
                   + "; ".join(f"{k}: ${v['usd']:.4f}" for k, v in oz["asamalar"].items()))
    print(md, file=sys.stderr, flush=True)
    ozet_yolu = os.environ.get("GITHUB_STEP_SUMMARY")
    if ozet_yolu:
        try:
            with open(ozet_yolu, "a", encoding="utf-8") as f:
                f.write(md + "\n")
        except OSError:
            pass
    return oz


def _fis_guvenli(a, r: dict, cikti: Path, plan_butce: dict | None = None) -> None:
    if a.komut not in ("planla", "kurgu", "uret"):
        return
    try:
        maliyet_fisi_yaz(a.komut, r, cikti, Path(a.is_kok), a.kimlik, plan_butce)
    except Exception as e:   # noqa: BLE001 — fiş yazılamaması üretim sonucunu değiştirmez
        log("maliyet", f"fiş yazılamadı: {type(e).__name__}: {str(e)[:200]}")



def tek_komut_uret(konu: str, mod: str, is_kok: Path, cikti: Path, anahtar: str | None,
                   parca_sayisi: int = 4, gorsel_motoru: str = "sinematik",
                   planla_fn=None, render_fn=None, kurgu_fn=None) -> dict:
    """Tek komutla konu → araştırma/senaryo/plan → bütün render parçaları → final kurgu.
    Alt aşamalar mevcut doğrulama kapılarını ve devam/önbellek mekanizmasını aynen kullanır.
    Bir aşama başarısızsa sonraki aşamaya geçmez; kısmi çıktıları ve iş klasörlerini korur.
    """
    # One-command mode is free-first: Commons/cache visuals and free/local TTS by default.
    # Explicit environment values remain opt-ins (e.g. ElevenLabs/Chirp or AI image generation).
    os.environ.setdefault("AI_GORSEL_URET", "0")
    os.environ.setdefault("MOTOR_TTS", "piper")
    os.environ.setdefault("MOTOR_TTS_UZUN", "edge")
    planla_fn = planla_fn or planla
    render_fn = render_fn or parca_render
    kurgu_fn = kurgu_fn or kurgu_yap
    log("uret", f"tek komut üretimi başladı: {konu!r} ({mod}, {gorsel_motoru})")
    plan = planla_fn(konu, mod, is_kok, anahtar, parca_sayisi, gorsel_motoru=gorsel_motoru)
    isler = plan.get("isler") or []
    if not isler:
        raise UretimHatasi("plan", "planlama tamamlandı ancak üretilecek iş paketi oluşmadı")
    tamamlanan = []
    for is_bilgisi in isler:
        kimlik = is_bilgisi.get("kimlik")
        is_yolu = Path(is_bilgisi.get("is") or "")
        if not kimlik or not is_yolu.is_dir():
            raise UretimHatasi("plan", f"iş klasörü veya kimliği eksik: {is_bilgisi}")
        parcalar = is_bilgisi.get("parcalar")
        if parcalar is None:
            p = is_yolu / "parcalar.json"
            if not p.is_file():
                raise UretimHatasi("render", f"{kimlik}: parcalar.json bulunamadı")
            parcalar = json.loads(p.read_text(encoding="utf-8"))
        render_raporlari = []
        for parca in sorted(parcalar, key=lambda x: int(x.get("parca", 0))):
            no = int(parca["parca"])
            log("uret", f"{kimlik}: render parçası {no + 1}/{len(parcalar)}")
            sonuc = render_fn(is_yolu, no)
            if not sonuc.get("gecti"):
                raise UretimHatasi("render", f"{kimlik} parça {no} başarısız; kısmi renderlar korundu")
            render_raporlari.append(sonuc)
        hedef = cikti / "video" / kimlik
        hedef.mkdir(parents=True, exist_ok=True)
        log("uret", f"{kimlik}: ses, altyazı, kurgu ve kalite kapısı")
        final = kurgu_fn(is_yolu, hedef)
        if not final.get("gecti"):
            raise UretimHatasi("kurgu", f"{kimlik}: final kurgu/kalite kapısı başarısız; rapor: {hedef}")
        tamamlanan.append({"kimlik": kimlik, "bicim": is_bilgisi.get("bicim"),
                           "render_parcalari": render_raporlari, "final": final})
    rapor = {"gecti": len(tamamlanan) == len(isler), "konu": konu, "mod": mod,
             "gorsel_motoru": gorsel_motoru, "kimlik": plan.get("kimlik"),
             "isler": tamamlanan, "planlama": {k: plan.get(k) for k in ("arastirma", "profil", "gemini_cagri", "model")},
             "yayinlama": "YouTube'a otomatik yükleme yapılmadı."}
    cikti.mkdir(parents=True, exist_ok=True)
    (cikti / "otonom_uret_raporu.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1) + "\n",
                                                    encoding="utf-8")
    return rapor


# ------------------------------------------------------------------ CLI

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Konu bazlı otonom video üretimi — planla/render/kurgu veya tek komut uret (YouTube yüklemesi yapmaz)")
    ap.add_argument("komut", choices=("planla", "dogrula", "render", "kurgu", "uret"))
    ap.add_argument("--fikstur", help="dogrula: CI doğrulama fikstürü (Gemini kullanılmaz)")
    ap.add_argument("--konu")
    ap.add_argument("--mod", choices=tuple(MODLAR), default="shorts", help="shorts | uzun | her_ikisi")
    ap.add_argument("--is", dest="is_kok", default="/tmp/otonom_is")
    ap.add_argument("--kimlik", help="render/kurgu: planla çıktısındaki konu kimliği")
    ap.add_argument("--parca", type=int, default=0)
    ap.add_argument("--parca-sayisi", type=int, default=4)
    ap.add_argument("--cikti", default="/tmp/otonom_cikti")
    ap.add_argument("--diller", help="kurgu: ek dublaj dilleri (ör. tr,en,es,ar); DILLER ortam değişkenine yazılır")
    ap.add_argument("--gorsel-motoru", choices=GORSEL_MOTORLARI,
                    default=os.environ.get("GORSEL_MOTORU"),
                    help="planla/uret: sinematik (AI dönem sahnesi + harita, 3D yok; varsayılan) | blender3d")
    a = ap.parse_args(argv)
    if not a.gorsel_motoru:
        a.gorsel_motoru = "sinematik" if a.komut == "uret" else VARSAYILAN_GORSEL_MOTORU
    if a.komut == "uret":
        os.environ.setdefault("AI_GORSEL_URET", "0")
    if a.diller:
        os.environ["DILLER"] = a.diller
    cikti = Path(a.cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    ek = (f"_{a.kimlik}" if a.kimlik else "") + (f"_{a.parca}" if a.komut == "render" else "")
    rapor_yolu = cikti / f"otonom_{a.komut}{ek if a.komut in ('render', 'kurgu') else ''}.json"
    from motor.orkestrasyon import maliyet
    onceki = []
    if a.komut == "kurgu" and a.kimlik:   # planın fişi devralınır (kurgudaki olası çağrılar üstüne eklenir)
        mf = Path(a.is_kok) / a.kimlik / "maliyet_fisi.json"
        try:
            onceki = json.loads(mf.read_text()).get("kayitlar") or [] if mf.exists() else []
        except ValueError:
            onceki = []
    maliyet.baslat(onceki)
    from motor.orkestrasyon import butce
    plan_butce = None
    if a.komut == "kurgu" and a.kimlik:
        try:
            plan_butce = json.loads((Path(a.is_kok) / a.kimlik / "maliyet_fisi.json").read_text()).get("butce")
        except (OSError, ValueError):
            plan_butce = None
    kilit = None
    if a.komut in ("planla", "uret"):   # Maliyet takip oturumu; harcama sınırı uygulanmaz
        Path(a.is_kok).mkdir(parents=True, exist_ok=True)
        kosu_id = (f"{os.environ['GITHUB_RUN_ID']}-{os.environ.get('GITHUB_RUN_ATTEMPT', '1')}"
                   if os.environ.get("GITHUB_RUN_ID") else f"yerel-{int(time.time())}")
        kilit = butce.baslat(kosu_id, a.mod, list(MODLAR.get(a.mod, ())))
    try:
        if a.komut in ("planla", "dogrula"):
            if a.komut == "planla":
                if not a.konu:
                    raise UretimHatasi("arguman", "--konu gerekli", 3)
                r = planla(a.konu, a.mod, Path(a.is_kok), (os.environ.get("GEMINI_API_KEY") or "").strip() or None,
                           a.parca_sayisi, gorsel_motoru=a.gorsel_motoru)
            else:
                r = dogrulama_plani(Path(a.fikstur), Path(a.is_kok), a.parca_sayisi)
            gh = os.environ.get("GITHUB_OUTPUT")
            if gh:
                matris = [{"kimlik": p["kimlik"], "parca": p["parca"]} for p in r["parcalar"]]
                with open(gh, "a") as f:
                    f.write(f"kimlik={r['kimlik']}\nkimlikler={json.dumps([i['kimlik'] for i in r['isler']])}\n"
                            f"matris={json.dumps(matris)}\n")
        elif a.komut == "render":
            r = parca_render(Path(a.is_kok) / a.kimlik, a.parca)
        elif a.komut == "uret":
            if not a.konu:
                raise UretimHatasi("arguman", "--konu gerekli (ör. --konu \"Malazgirt Savaşı\")", 3)
            r = tek_komut_uret(a.konu, a.mod, Path(a.is_kok), cikti,
                               (os.environ.get("GEMINI_API_KEY") or "").strip() or None,
                               a.parca_sayisi, a.gorsel_motoru)
        else:
            r = kurgu_yap(Path(a.is_kok) / a.kimlik, cikti / "video")
        kod = 0 if r.get("gecti", True) else 1
    except UretimHatasi as e:
        r, kod = {"gecti": False, "asama": e.asama, "hata": str(e)}, e.kod
        log(e.asama, f"DURDU: {e}")
    except butce.ButceKilidiAsildi as e:   # Eski bir eklenti bu eski tipi yükseltirse hatayı dürüstçe raporla
        r, kod = {"gecti": False, "durum": butce.DURUM, "asama": e.asama, "hata": str(e),
                  "harcanan_tl": round(e.harcanan_tl, 2), "istenen_tl": round(e.istenen_tl, 2),
                  "limit_tl": None}, 1
        log("maliyet", f"Eski bütçe kilidi istisnası alındı (yeni motor bu istisnayı üretmez): {e}")
    except BaseException as e:   # beklenmeyen çöküş: fiş yine yazılır, hata aynen yükseltilir
        if kilit is not None:
            kilit.bitir("hata")
        _fis_guvenli(a, {"gecti": False, "asama": "beklenmeyen", "hata": f"{type(e).__name__}: {str(e)[:300]}"}, cikti)
        butce.kapat()
        raise
    if kilit is not None:
        kilit.bitir(r.get("durum") or ("tamam" if r.get("gecti", True) else "hata"))
    _fis_guvenli(a, r, cikti, plan_butce)
    if kilit is not None:
        butce.kapat()
    rapor_yolu.write_text(json.dumps(r, ensure_ascii=False, indent=1))
    print(json.dumps(r, ensure_ascii=False, indent=1)[:8000])
    return kod


if __name__ == "__main__":
    sys.exit(main())
