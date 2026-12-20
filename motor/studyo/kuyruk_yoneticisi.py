"""Faz-68 — haftalık yayın kuyruğu yöneticisi (yayin_takvimi.yaml + yayin/durum.json).

Takvim insan tarafından düzenlenir; durum (bekliyor → uretilen → yuklendi | hata) bot tarafından ayrı bir JSON'da
tutulur (workflow 'yayin-durumu' dalına yazar; main'e otomatik commit yok). Sıradaki görev: durumu 'bekliyor' (ya da
deneme hakkı kalmış 'hata') olan, yayın saati üretim ön süresi içinde ya da geçmiş, EN ERKEN yayın saatli görev.

python3 -m motor.studyo.kuyruk_yoneticisi denetle [--takvim yayin_takvimi.yaml]
python3 -m motor.studyo.kuyruk_yoneticisi siradaki [--durum yayin/durum.json] [--simdi ISO]   (GITHUB_OUTPUT'a yazar)
python3 -m motor.studyo.kuyruk_yoneticisi guncelle --kimlik K --yeni-durum uretilen|yuklendi|hata [--ek JSON]
"""
from __future__ import annotations

import re

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

DURUMLAR = ("bekliyor", "uretilen", "yuklendi", "hata")
GECISLER = {"bekliyor": {"uretilen", "hata"}, "uretilen": {"uretilen", "yuklendi", "hata"}, "hata": {"bekliyor", "uretilen", "hata"},
            "yuklendi": set()}
MODLAR = ("shorts", "uzun")
DILLER = ("tr", "en", "es", "ar")
EN_COK_DENEME = 3
EN_COK_DENEME_UZUN = 2   # Faz-131: başarısız uzun deneme pahalı (10-100 TL); en çok 2 deneme
KACAN_SAAT = 6.0   # Faz-80: yayın saati bundan fazla geçmiş 'bekliyor' görev atlanır (eski görevler birden yüklenmez)
TR = timezone(timedelta(hours=3))


class KuyrukHatasi(Exception):
    pass


def takvim_oku(yol: Path) -> dict:
    t = yaml.safe_load(Path(yol).read_text(encoding="utf-8")) or {}
    h = takvim_denetle(t)
    if h:
        raise KuyrukHatasi("; ".join(h))
    return t


def takvim_denetle(t: dict) -> list[str]:
    h, gor = [], set()
    for i, g in enumerate(t.get("gorevler") or []):
        ad = g.get("kimlik") or f"#{i + 1}"
        if not g.get("kimlik"):
            h.append(f"{ad}: kimlik yok")
        elif g["kimlik"] in gor:
            h.append(f"{ad}: kimlik tekrar ediyor")
        gor.add(g.get("kimlik"))
        if not str(g.get("konu") or "").strip():
            h.append(f"{ad}: konu boş")
        if g.get("mod") not in MODLAR:
            h.append(f"{ad}: mod {g.get('mod')!r} (geçerli: {', '.join(MODLAR)})")
        try:
            if datetime.fromisoformat(str(g.get("yayin_tarihi_saati"))).tzinfo is None:
                h.append(f"{ad}: yayin_tarihi_saati saat dilimi içermeli (ör. +03:00)")
        except ValueError:
            h.append(f"{ad}: yayin_tarihi_saati ISO 8601 değil ({g.get('yayin_tarihi_saati')!r})")
        d = g.get("diller", ["tr"])
        if not isinstance(d, list) or not d or "tr" not in d or any(x not in DILLER for x in d):
            h.append(f"{ad}: diller {d!r} (tr zorunlu; geçerli: {', '.join(DILLER)})")
        if g.get("durum", "bekliyor") not in DURUMLAR:
            h.append(f"{ad}: durum {g.get('durum')!r}")
    return h


def haftalik_ozet(t: dict) -> dict:
    """ISO haftası → {shorts, uzun}; plana göre eksik/fazla uyarıları."""
    plan = t.get("hafta_plani") or {"shorts": 7, "uzun": 2}
    haftalar: dict[str, dict] = {}
    for g in t.get("gorevler") or []:
        y, w, _ = datetime.fromisoformat(g["yayin_tarihi_saati"]).isocalendar()
        haftalar.setdefault(f"{y}-H{w:02d}", {"shorts": 0, "uzun": 0})[g["mod"]] += 1
    uyari = [f"{h}: {m} {n}/{plan[m]}" for h, x in sorted(haftalar.items()) for m, n in x.items() if n != plan.get(m)]
    return {"plan": plan, "haftalar": haftalar, "uyarilar": uyari}


def durum_oku(yol: Path) -> dict:
    p = Path(yol)
    return json.loads(p.read_text()) if p.exists() else {}


# ------------------------------------------------------------------ Faz-80: kendini dolduran takvim

def _slug(m: str) -> str:
    tr = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiucgiosuaiu")
    import re
    return re.sub(r"[^a-z0-9]+", "-", m.translate(tr).lower()).strip("-")[:48]


def havuz_oku(yol: Path | None) -> dict:
    p = Path(yol) if yol else Path("konu_havuzu.yaml")
    return (yaml.safe_load(p.read_text(encoding="utf-8")) or {}) if p.exists() else {}


def konular(havuz: dict, mod: str) -> list[tuple[str | None, str]]:
    """Havuzdaki (tema, konu) çiftleri, dosyadaki sırayla. Faz-83: tema sözlüğü; eski düz liste de desteklenir."""
    from motor.studyo.konu_kurali import hassas   # Faz-157: Türkiye-savaş karşılaştırması konusu üretilmez
    v = havuz.get(mod) or []
    if isinstance(v, dict):
        return [(k, x) for k, xs in v.items() for x in xs or [] if not hassas(str(x))]
    return [(None, x) for x in v if not hassas(str(x))]


def aday_sirasi(havuz: dict, mod: str, tarih, kullanilan: set | None = None,
                en_iyi: bool = False) -> list[tuple[str | None, str]]:
    """O günün teması önce (haftalik_tema), sonra diğer temalar sırayla (tema boşalırsa yayın aksamaz).
    Faz-122: uzun videolarda SERİLER önce — başlanmış serinin sıradaki bölümü, sonra sıradaki seri (izleyici seriyi
    sırayla izler, oynatma listesi dolar)."""
    tema = ((havuz.get("haftalik_tema") or {}).get(mod) or {}).get(tarih.isoweekday())
    if en_iyi and mod == "shorts":   # Faz-123: günün ikinci Shorts'u en çok izlenen temadan (veri varsa)
        tema = en_iyi_tema(havuz, tarih) or tema
    hepsi = konular(havuz, mod)
    sira = [c for c in hepsi if c[0] == tema] + [c for c in hepsi if c[0] != tema]
    if mod != "uzun" or not havuz.get("seriler"):
        return sira
    kul = kullanilan or set()
    once = []
    sl = seriler(havuz)
    basli = [x for x in sl if any(_slug(k) in kul for k in x[1])]
    for _, ks in basli + [x for x in sl if x not in basli]:
        for k in ks:
            c = next((c for c in hepsi if c[1] == k), None)
            if c and c not in once:
                once.append(c)
    return once + [c for c in sira if c not in once]


def en_iyi_tema(havuz: dict, tarih) -> str | None:
    """Faz-123: performans özetine göre (havuz['_tema_puan']: {tema: ort_izlenme}) en iyi iki Shorts temasından biri
    (gün sırasına göre dönüşümlü — tek temaya kilitlenip tekdüzeleşmesin). Günün kendi teması zaten öyleyse None."""
    puan = havuz.get("_tema_puan") or {}
    gecerli = {k for k, _ in konular(havuz, "shorts")}
    iyi = sorted((t for t in puan if t in gecerli), key=lambda t: -puan[t])[:2]
    if not iyi:
        return None
    return iyi[tarih.toordinal() % len(iyi)]


def performans_oku(yol: Path | None) -> dict:
    """kanal_performans_ozeti(.json) → {tema: ort_izlenme}; yoksa {}."""
    try:
        o = json.loads(Path(yol).read_text()) if yol and Path(yol).exists() else {}
    except (OSError, ValueError):
        return {}
    return {t: float(v.get("ort_izlenme") or 0) for t, v in (o.get("temalar") or {}).items()}


def _tr_saat(v: dict) -> str | None:
    try:
        t = datetime.fromisoformat(str(v.get("publishAt")).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t.astimezone(TR).strftime("%H:%M")


def slot_eslestir(durum: dict, tarih, slotlar: list) -> dict:
    """Faz-126: o günün durum kayıtları slotlara önce YAYIN SAATİYLE eşlenir (gün ortasına yeni saat eklenince kayıtlar
    kaymasın); saati olmayan/eşleşmeyen kayıtlar kalan slotlara sırayla. Dönüş: {(mod, slot sırası): kimlik}."""
    out = {}
    for mod, kisa in (("shorts", "s"), ("uzun", "u")):
        saatler = [sl[2] for sl in slotlar if sl[0] == mod]
        on = f"{kisa}-{tarih.isoformat()}-"
        kayit = sorted((k for k in durum if k.startswith(on)),
                       key=lambda k: (str(durum[k].get("publishAt") or "~"), k))
        bos = list(range(len(saatler)))
        kalan = []
        for k in kayit:
            sa = _tr_saat(durum[k])
            i = next((i for i in bos if saatler[i] == sa), None)
            if i is None:
                kalan.append(k)
            else:
                out[(mod, i)] = k
                bos.remove(i)
        for k, i in zip(kalan, list(bos)):
            out[(mod, i)] = k
    return out


def seriler(havuz: dict) -> list[tuple[str, list[str]]]:
    """Faz-122: konu_havuzu.yaml 'seriler': {seri adı: [konu, ...]} (sıralı)."""
    return [(str(ad), [str(k) for k in ks or []]) for ad, ks in (havuz.get("seriler") or {}).items()]


def seri_bul(havuz: dict, konu_ya_da_slug: str) -> dict | None:
    """Konunun serisi: {"ad", "no" (1'den), "toplam", "konular"}; seride değilse None."""
    s = _slug(konu_ya_da_slug)
    for ad, ks in seriler(havuz):
        for i, k in enumerate(ks):
            if _slug(k) == s:
                return {"ad": ad, "no": i + 1, "toplam": len(ks), "konular": ks}
    return None


PARCA_ON = "@parca:"   # Faz-126: iki bölümlü Shorts — konu '@parca:<1|2>:<konu>'


def gercek_konu(konu: str) -> str:
    return konu.split(":", 2)[2] if str(konu).startswith(PARCA_ON) else konu


def parca2_adayi(durum: dict, out: list, tarih, saat: str, havuz: dict | None = None) -> tuple[str, str] | None:
    """Dün aynı saatteki iki bölümlü slot 1. bölümse (durumda ya da bu koşuda üretilen görevlerde) bugün 2. bölüm."""
    dun = (tarih - timedelta(days=1)).isoformat()
    on = f"s-{dun}-p1-"
    for g in out:
        if g["kimlik"].startswith(on) and g["yayin_tarihi_saati"].startswith(f"{dun}T{saat}"):
            return f"{PARCA_ON}2:{gercek_konu(g['konu'])}", "p2-" + g["kimlik"][len(on):]
    for k, v in durum.items():
        if k.startswith(on) and v.get("durum") != "hata":
            sl = k[len(on):]
            g = next((x for _, x in konular(havuz or {}, "shorts") if _slug(x) == sl), None) \
                or gercek_konu(str(v.get("konu") or sl))
            return f"{PARCA_ON}2:{g}", "p2-" + sl
    return None


TUREV_ON = "@uzun:"   # Faz-122: uzun videodan türeyen Shorts — konu '@uzun:<uzun görev kimliği>:<açı no>'


def turev_adayi(durum: dict, kullanilan: set) -> tuple[str, str] | None:
    """Yüklenmiş uzun videolardan (durum 'turev': açı sayısı) henüz Shorts'a çevrilmemiş ilk açı → (konu, slug).
    En yeni uzun önce (izleyiciyi taze belgesele yönlendirir)."""
    uzunlar = sorted((k for k, v in durum.items() if k.startswith("u-") and v.get("durum") == "yuklendi"
                      and int(v.get("turev") or 0) > 0), reverse=True)
    for u in uzunlar:
        for i in range(int(durum[u]["turev"])):
            slug = f"t{i + 1}-{u[13:]}"[:48]
            if slug not in kullanilan:
                return f"{TUREV_ON}{u}:{i + 1}", slug
    return None


def yildonumleri(havuz: dict) -> dict[str, tuple[str, int]]:
    """{konu: ("AA-GG", yıl)} — konu_havuzu.yaml 'yildonumleri'."""
    out = {}
    for konu, v in (havuz.get("yildonumleri") or {}).items():
        try:
            ag, yil = str(v).split()
            out[konu] = (ag, int(yil))
        except ValueError:
            continue
    return out


AYLAR = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")


def anma_metni(ag: str, yil: int) -> str:
    ay, gun = (int(x) for x in ag.split("-"))
    return f"{gun} {AYLAR[ay - 1]} {yil}"


def yildonumu_adayi(havuz: dict, mod: str, tarih, haric: set, pencere: int = 0) -> tuple[str, str] | None:
    """Bu tarihte (uzunda ±pencere gün) yıldönümü olan, kullanılmamış konu → (konu, '6 Nisan 1326')."""
    yd = yildonumleri(havuz)
    gunler = {(tarih + timedelta(days=d)).strftime("%m-%d"): abs(d) for d in range(-pencere, pencere + 1)}
    adaylar = [(gunler[ag], x, anma_metni(ag, yil)) for _, x in konular(havuz, mod)
               for ag, yil in [yd.get(x, (None, 0))] if ag in gunler and _slug(x) not in haric]
    if not adaylar:
        return None
    adaylar.sort(key=lambda a: a[0])
    return adaylar[0][1], adaylar[0][2]


def kategori(havuz: dict, mod: str, konu_ya_da_slug: str) -> str | None:
    s = _slug(konu_ya_da_slug)
    return next((k for k, x in konular(havuz, mod) if _slug(x) == s), None)


def _cekirdek(slug: str) -> str:
    """Faz-133: iki bölümlü görevlerin 'p1-'/'p2-' öneki konu tekrarını engellemiyordu (Akıncılar hem iki bölüm hem
    tek Shorts olarak çıktı)."""
    return slug[3:] if slug[:3] in ("p1-", "p2-") else slug


def havuz_durumu(havuz: dict, durum: dict) -> dict:
    """Tema başına kalan (kullanılmamış) konu sayısı — azalınca uyarı için."""
    kullanilan = {_cekirdek(k[13:]) for k in durum if k[:2] in ("s-", "u-") and len(k) > 13}
    out = {}
    for mod in MODLAR:
        for k, x in konular(havuz, mod):
            out.setdefault(f"{mod}/{k}", 0)
            if _slug(x) not in kullanilan:
                out[f"{mod}/{k}"] += 1
    return out


def otomatik_gorevler(t: dict, durum: dict, havuz: dict, simdi: datetime) -> list[dict]:
    """takvim.otomatik.acik ise önümüzdeki günlerin Shorts/uzun görevlerini konu havuzundan üretir. Kimlik
    '<s|u>-<tarih>-<konu-slug>': bir slot bir kez kullanıldıysa (durum.json'da) konusu ondan okunur; konu kimliklerden
    'kullanılmış' sayılır, iki kez yayınlanmaz. Havuz biterse görev üretilmez (konu uydurulmaz)."""
    o = t.get("otomatik") or {}
    if not o.get("acik"):
        return []
    kullanilan = {m: set() for m in MODLAR}
    elle = {(g["mod"], datetime.fromisoformat(g["yayin_tarihi_saati"]).astimezone(TR).date().isoformat())
            for g in t.get("gorevler") or []}
    for g in t.get("gorevler") or []:
        kullanilan[g["mod"]].add(_slug(gercek_konu(g["konu"])))
    for k, v in durum.items():
        if k[:2] in ("s-", "u-") and len(k) > 13:
            kullanilan["shorts" if k[0] == "s" else "uzun"].add(_cekirdek(k[13:]))
    bugun = simdi.astimezone(TR).date()
    out = []
    for gun in range(-1, int(o.get("ileri_gun", 3)) + 1):
        tarih = bugun + timedelta(days=gun)
        # Faz-89: günde birden çok Shorts (shorts_saatleri: ["17:00", "23:00"]); slot sırası saat sırası
        # Faz-91: bir Shorts saati {"saat": "18:00", "tarz": "harita", "baslangic": "2026-12-07"} olabilir —
        # o slot kanalın tarzı yerine kendi tarzıyla üretilir; 'baslangic'tan önceki günlerde slot yoktur.
        slotlar = []
        for sa in (o.get("shorts_saatleri") or [o.get("shorts_saati", "15:00")]):
            sa = sa if isinstance(sa, dict) else {"saat": sa}
            if sa.get("baslangic") and tarih.isoformat() < str(sa["baslangic"]):
                continue
            kay = sa.get("konu_kaynagi")
            if sa.get("iki_parca") and tarih.isoformat() >= str(sa["iki_parca"]):
                kay = "iki_parca"   # Faz-126: iki bölümlü hikâye (1. bölüm merakta bırakır → takip)
            slotlar.append(("shorts", "s", sa["saat"], sa.get("tarz"), kay))
        slotlar.append(("uzun", "u", o.get("uzun_saati", "19:00"), o.get("uzun_tarz"), None))
        sayac = {}
        eslesme = slot_eslestir(durum, tarih, slotlar)
        for mod, kisa, saat, slot_tarz, kaynak in slotlar:
            if mod == "uzun" and tarih.isoweekday() not in o.get("uzun_gunler", [3, 7]):
                continue
            # Faz-119: uzun video 2 haftada bir (uzun_hafta_araligi: 2) — Shorts öncelikli dönem
            if mod == "uzun" and tarih.isocalendar()[1] % int(o.get("uzun_hafta_araligi", 1)) \
                    != int(o.get("uzun_hafta_kalani", 0)) % int(o.get("uzun_hafta_araligi", 1)):
                continue
            if (mod, tarih.isoformat()) in elle:
                continue
            on = f"{kisa}-{tarih.isoformat()}-"
            si = sayac[mod] = sayac.get(mod, -1) + 1
            mevcut = eslesme.get((mod, si))
            yd = None
            hepsi = set().union(*kullanilan.values())
            tv = turev_adayi(durum, hepsi) if kaynak == "uzun_turev" and not mevcut else None
            p2 = parca2_adayi(durum, out, tarih, saat, havuz) if kaynak == "iki_parca" and not mevcut else None
            if kaynak == "gundem" and not mevcut:   # Faz-96: konu üretim anında gündemden seçilir (gundem.py)
                konu, slug = GUNDEM_KONU, "gundem"
            elif p2:   # Faz-126: dünkü 1. bölümün devamı
                konu, slug = p2
            elif tv:   # Faz-122: uzun belgeselin bir anı Shorts olur (araştırma hazır, maliyet düşük)
                konu, slug = tv
                kullanilan[mod].add(slug)
            elif mevcut:
                slug = mevcut[len(on):]
                konu = next((x for _, x in konular(havuz, mod) if _slug(x) == slug), durum[mevcut].get("konu") or slug)
                if re.match(r"t\d+-", slug):   # türev Shorts: konu uzun görevinden yeniden kurulur
                    i, uz = slug[1:].split("-", 1)
                    u = next((k for k in durum if k.startswith("u-") and k[13:].startswith(uz)), None)
                    konu = f"{TUREV_ON}{u}:{i}" if u else konu
                m_ = re.match(r"p([12])-(.+)", slug)
                if m_:   # iki bölümlü hikâye: konu havuzdan yeniden kurulur
                    gk = next((x for _, x in konular(havuz, mod) if _slug(x) == m_.group(2)), m_.group(2))
                    konu = f"{PARCA_ON}{m_.group(1)}:{gk}"
            else:
                # Faz-83: bir konu Shorts'ta ya da uzunda kullanıldıysa diğerinde de tekrar edilmez (art arda aynı konu yok)
                hepsi = set().union(*kullanilan.values())
                # Faz-85: o gün (uzunda ±3 gün) yıldönümü olan konu önce; yıldönümlü konular başka günde seçilmez
                yd = yildonumu_adayi(havuz, mod, tarih, hepsi, 3 if mod == "uzun" else 0)
                ayrilan = {_slug(x) for x in yildonumleri(havuz)}
                konu = yd[0] if yd else next((x for _, x in aday_sirasi(havuz, mod, tarih, hepsi, en_iyi=(si == 1))
                                              if _slug(x) not in hepsi and _slug(x) not in ayrilan), None)
                if konu is None:
                    continue
                slug = _slug(konu)
                kullanilan[mod].add(slug)
                if kaynak == "iki_parca" and not yd:   # 1. bölüm: yarın aynı saatte 2. bölüm
                    konu, slug = f"{PARCA_ON}1:{konu}", f"p1-{slug}"[:60]
            out.append({"kimlik": on + slug, "konu": konu, "mod": mod, "diller": ["tr"], "durum": "bekliyor",
                        **({"tarz": slot_tarz} if slot_tarz else {}),
                        "yayin_tarihi_saati": f"{tarih.isoformat()}T{saat}:00+03:00",
                        "gorsel_motoru": o.get("gorsel_motoru", "sinematik"), "otomatik": True,
                        "kategori": kategori(havuz, mod, gercek_konu(konu)),
                        "yildonumu": (yd[1] if yd else
                                      next((anma_metni(*v) for k_, v in yildonumleri(havuz).items()
                                            if _slug(k_) == slug), ""))})
    return out


GUNDEM_KONU = "@gundem"   # Faz-96: üretimde Google Trends / Wikipedia gündeminden gerçek konuya çevrilir


def birlestir(t: dict, durum: dict, havuz: dict | None = None, simdi: datetime | None = None) -> list[dict]:
    out = []
    gorevler = list(t.get("gorevler") or [])
    if havuz is not None:
        gorevler += otomatik_gorevler(t, durum, havuz, simdi or datetime.now(timezone.utc))
    for g in gorevler:
        d = durum.get(g["kimlik"], {})
        out.append({"diller": ["tr"], "gorsel_motoru": "sinematik", **g, **d,
                    "kimlik": g["kimlik"],   # Faz-126: durum kaydındaki boş 'kimlik' görev kimliğini ezmesin
                    "durum": d.get("durum", g.get("durum", "bekliyor")), "deneme": d.get("deneme", 0)})
    return out


def siradaki(t: dict, durum: dict, simdi: datetime | None = None, havuz: dict | None = None) -> dict | None:
    simdi = simdi or datetime.now(timezone.utc)
    on = timedelta(hours=float(t.get("uretim_on_suresi_saat", 30)))
    kacan = timedelta(hours=KACAN_SAAT)
    from motor.studyo.konu_kurali import hassas
    aday = [g for g in birlestir(t, durum, havuz, simdi)
            if not hassas(str(g.get("konu") or g.get("baslik") or g["kimlik"].replace("-", " ")))
            and (g["durum"] == "bekliyor" or (g["durum"] == "hata" and g["deneme"] < (EN_COK_DENEME_UZUN if str(g["kimlik"]).startswith("u-")
                                                                 else EN_COK_DENEME)))
            and -kacan <= datetime.fromisoformat(g["yayin_tarihi_saati"]) - simdi <= on]
    aday.sort(key=lambda g: (datetime.fromisoformat(g["yayin_tarihi_saati"]), g["kimlik"]))
    return aday[0] if aday else None


def guncelle(yol: Path, kimlik: str, yeni: str, ek: dict | None = None, simdi: datetime | None = None) -> dict:
    if yeni not in DURUMLAR:
        raise KuyrukHatasi(f"bilinmeyen durum {yeni!r}")
    d = durum_oku(yol)
    eski = d.get(kimlik, {}).get("durum", "bekliyor")
    if yeni not in GECISLER[eski]:
        raise KuyrukHatasi(f"{kimlik}: '{eski}' → '{yeni}' geçişi geçersiz")
    k = dict(d.get(kimlik, {}), **(ek or {}), durum=yeni,
             guncelleme=(simdi or datetime.now(timezone.utc)).isoformat(timespec="seconds"))
    if yeni == "hata":
        k["deneme"] = int(k.get("deneme", 0)) + 1
    d[kimlik] = k
    Path(yol).parent.mkdir(parents=True, exist_ok=True)
    Path(yol).write_text(json.dumps(d, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    return k


def yukleme_siniri_bekle(durum: dict, simdi: datetime | None = None, saat: float = 24.0) -> bool:
    """Son 24 saatte 'exceeded the number of videos' (YouTube günlük yükleme sınırı) hatası alındıysa True: o kanal
    için video üretilmez — yoksa her otonom koşu videoyu baştan üretip (para) yine yükleyemiyordu."""
    simdi = simdi or datetime.now(timezone.utc)
    for v in (durum or {}).values():
        if isinstance(v, dict) and v.get("durum") == "hata" and "exceeded the number of videos" in str(v.get("neden")):
            try:
                t = datetime.fromisoformat(str(v.get("guncelleme")))
            except ValueError:
                continue
            if t.tzinfo is None:
                t = t.replace(tzinfo=timezone.utc)
            if (simdi - t).total_seconds() < saat * 3600:
                return True
    return False


# Faz-129: Gemini bakiyesi bitince (402) ya da kota dolunca (429) her koşu yine para harcayıp düşüyordu (9 Aralık'ta
# 21 başarısız koşu, ~250 TL). Bu hatalardan sonra TÜM kanallarda üretim bir süre durur (bakiye kanallar arası ortak).
GEMINI_BEKLE = (("402", 6.0), ("bakiyesi bitti", 6.0), ("prepayment", 6.0), ("429", 1.0), ("kotası", 1.0))


def gemini_bekle(durumlar: list[dict], simdi: datetime | None = None) -> str | None:
    """Son bakiye/kota hatası bekleme süresi içindeyse nedeni döndürür (üretme), değilse None."""
    simdi = simdi or datetime.now(timezone.utc)
    for durum in durumlar:
        for v in (durum or {}).values():
            if not (isinstance(v, dict) and v.get("durum") == "hata"):
                continue
            neden = str(v.get("neden") or "")
            saat = max((s for anahtar, s in GEMINI_BEKLE if anahtar in neden), default=0)
            if not saat:
                continue
            try:
                t = datetime.fromisoformat(str(v.get("guncelleme")))
            except ValueError:
                continue
            if t.tzinfo is None:
                t = t.replace(tzinfo=timezone.utc)
            if (simdi - t).total_seconds() < saat * 3600:
                return neden
    return None


# Faz-135: kullanıcı bütçesi — iki kanal toplam haftalık 500-700 TL. Varsayılan 650 TL (HAFTALIK_LIMIT_TL ile
# değişir). Harcama, durum kayıtlarındaki gerçek maliyet + başarısız denemelerin parası (bosa_tl); hafta pazartesi
# 00:00 (TR) başlar. Kalan bütçe uzun video için yetmezse yalnız Shorts üretilir; bitince üretim durur.
VARSAYILAN_HAFTALIK_TL = 650.0
UZUN_AYRILAN_TL = 120.0   # uzun video başlamadan en az bu kadar bütçe kalmalı


def haftalik_limit() -> float:
    try:
        return float(os.environ.get("HAFTALIK_LIMIT_TL") or VARSAYILAN_HAFTALIK_TL)
    except ValueError:
        return VARSAYILAN_HAFTALIK_TL


def haftalik_harcama(durumlar: list[dict], simdi: datetime | None = None) -> float:
    simdi = (simdi or datetime.now(timezone.utc)).astimezone(TR)
    bas = (simdi - timedelta(days=simdi.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    top = 0.0
    for durum in durumlar:
        for v in (durum or {}).values():
            if not isinstance(v, dict):
                continue
            try:
                t = datetime.fromisoformat(str(v.get("guncelleme")))
            except ValueError:
                continue
            if t.tzinfo is None:
                t = t.replace(tzinfo=timezone.utc)
            if t >= bas:
                top += float((v.get("maliyet") or {}).get("tl") or 0) + float(v.get("bosa_tl") or 0)
    return round(top, 2)


def siradaki_coklu(kayit: dict, simdi: datetime | None = None) -> dict | None:
    """Faz-89: kanallar.yaml'daki her açık kanalın sıradaki görevi; yayın saati en erken olan seçilir. Görev kanal,
    tarz, dil ve durum dosyası bilgisini taşır."""
    adaylar = []
    tum = [durum_oku(Path(k["durum"])) for k in (kayit or {}).values() if Path(k["durum"]).exists()]
    if gemini_bekle(tum, simdi):   # Faz-129: bakiye/kota hatasından sonra üretim bekler (boşa koşu yok)
        return None
    for kod, k in (kayit or {}).items():
        t = takvim_oku(Path(k["takvim"]))
        if not (t.get("otomatik") or {}).get("acik") and not t.get("gorevler"):
            continue
        dp = Path(k["durum"])
        durum = durum_oku(dp) if dp.exists() else {}
        if yukleme_siniri_bekle(durum, simdi):   # Faz-105: YouTube yükleme sınırı — 24 saat üretme (boşa maliyet)
            continue
        havuz = havuz_oku(Path(k["havuz"]))
        havuz["_tema_puan"] = performans_oku(Path(k["performans"])) if k.get("performans") else {}
        g = siradaki(t, durum, simdi, havuz)
        if g:
            adaylar.append(dict(g, kanal=kod, tarz=g.get("tarz") or k.get("tarz", "karma"), dil=k.get("dil", "tr"),
                                durum_dosyasi=str(dp)))
    kalan = haftalik_limit() - haftalik_harcama(tum, simdi)   # Faz-135: haftalık bütçe kapısı
    if kalan <= 0:
        print(f"[kuyruk] haftalık bütçe doldu ({haftalik_limit():.0f} TL) — üretim pazartesiye kadar durur", file=sys.stderr, flush=True)
        return None
    if kalan < UZUN_AYRILAN_TL:
        adaylar = [g for g in adaylar if g.get("mod") != "uzun"]
    adaylar.sort(key=lambda g: (datetime.fromisoformat(g["yayin_tarihi_saati"]), g["kanal"]))
    return adaylar[0] if adaylar else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("komut", choices=("denetle", "siradaki", "guncelle", "siradaki-coklu"))
    ap.add_argument("--kanallar", default="kanallar.yaml")
    ap.add_argument("--takvim", default="yayin_takvimi.yaml")
    ap.add_argument("--durum", default="yayin/durum.json")
    ap.add_argument("--simdi")
    ap.add_argument("--havuz", default="konu_havuzu.yaml")
    ap.add_argument("--kimlik")
    ap.add_argument("--yeni-durum")
    ap.add_argument("--ek", default="{}")
    a = ap.parse_args(argv)
    simdi = datetime.fromisoformat(a.simdi) if a.simdi else None
    try:
        if a.komut == "denetle":
            t = takvim_oku(Path(a.takvim))
            o = haftalik_ozet(t)
            print(json.dumps(o, ensure_ascii=False, indent=1))
            return 0
        if a.komut in ("siradaki", "siradaki-coklu"):
            if a.komut == "siradaki-coklu":
                g = siradaki_coklu(yaml.safe_load(Path(a.kanallar).read_text()) or {}, simdi)
            else:
                g = siradaki(takvim_oku(Path(a.takvim)), durum_oku(Path(a.durum)), simdi, havuz_oku(Path(a.havuz)))
            print(json.dumps(g, ensure_ascii=False))
            gh = os.environ.get("GITHUB_OUTPUT")
            if gh:
                with open(gh, "a") as f:
                    f.write(f"var={'true' if g else 'false'}\n")
                    if g:
                        f.write(f"kimlik={g['kimlik']}\nkonu={g['konu']}\nmod={g['mod']}\n"
                                f"yayin_tarihi_saati={g['yayin_tarihi_saati']}\ndiller={','.join(g['diller'])}\n"
                                f"gorsel_motoru={g.get('gorsel_motoru', 'sinematik')}\n"
                                f"yildonumu={g.get('yildonumu', '')}\n"
                                f"kanal={g.get('kanal', 'tr')}\ntarz={g.get('tarz', 'karma')}\ndil={g.get('dil', 'tr')}\n")
            return 0
        if not (a.kimlik and a.yeni_durum):
            raise KuyrukHatasi("--kimlik ve --yeni-durum gerekli")
        print(json.dumps(guncelle(Path(a.durum), a.kimlik, a.yeni_durum, json.loads(a.ek), simdi), ensure_ascii=False))
        return 0
    except KuyrukHatasi as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
