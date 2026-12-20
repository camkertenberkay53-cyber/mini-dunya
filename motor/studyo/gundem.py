"""Faz-96 — gündem: Türkiye'nin o günkü ilgisini yakalayan konu seçimi ("Dünyanın En / Ya Olsaydı?" kanalı).

Kaynaklar (ücretsiz, anahtarsız):
  - Google Trends günlük trendler RSS (geo=TR): son 24 saatin aranan konuları + ilgili haber başlıkları
  - Wikimedia: tr.wikipedia dünün en çok okunan maddeleri
Gemini bu adaylardan, uydu haritası üstünde anlatılabilecek, siyaset/ölüm/skandal/magazin OLMAYAN, şaşırtıcı bir
'dünyanın en… / ya olsaydı? / sıralama / karşılaştırma' konusu türetir. Uygun aday yoksa havuzdan evergreen konu.
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

TRENDS_RSS = "https://trends.google.com/trending/rss?geo=TR"
WIKI_TOP = "https://wikimedia.org/api/rest_v1/metrics/pageviews/top/tr.wikipedia/all-access/{y}/{m:02d}/{d:02d}"
UA = {"User-Agent": "Mozilla/5.0 (compatible; mini-dunya-gundem/1.0; +https://github.com/camkertenberkay53-cyber/mini-dunya)",
      "Accept": "*/*"}
HATALAR: list[str] = []   # son denemenin kaynak hataları (rapora/loga yazılır)


def _get(url: str, zaman_asimi: float = 20) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=zaman_asimi) as r:
        return r.read()


def trendler(getir=_get) -> list[dict]:
    try:
        kok = ET.fromstring(getir(TRENDS_RSS))
    except Exception as e:   # noqa: BLE001
        HATALAR.append(f"trends: {type(e).__name__}: {str(e)[:120]}")
        return []
    ns = {"ht": "https://trends.google.com/trending/rss"}
    out = []
    for it in kok.iter("item"):
        baslik = (it.findtext("title") or "").strip()
        trafik = (it.findtext("ht:approx_traffic", namespaces=ns) or "").strip()
        haber = [(n.findtext("ht:news_item_title", namespaces=ns) or "").strip()
                 for n in it.findall("ht:news_item", ns)][:2]
        if baslik:
            out.append({"kaynak": "trends", "baslik": baslik, "trafik": trafik, "haber": [h for h in haber if h]})
    return out


def wiki_en_cok(getir=_get, simdi: datetime | None = None) -> list[dict]:
    g = (simdi or datetime.now(timezone.utc)) - timedelta(days=1)
    d = None
    for gun in (g, g - timedelta(days=1)):   # dünün verisi henüz yayımlanmadıysa bir önceki gün
        try:
            d = json.loads(getir(WIKI_TOP.format(y=gun.year, m=gun.month, d=gun.day)))
            break
        except Exception as e:   # noqa: BLE001
            HATALAR.append(f"wikipedia {gun.date()}: {type(e).__name__}: {str(e)[:120]}")
    if not d:
        return []
    out = []
    for a in (d.get("items") or [{}])[0].get("articles", [])[:60]:
        ad = a.get("article", "").replace("_", " ")
        if ad and ":" not in ad and ad != "Anasayfa":
            out.append({"kaynak": "wikipedia", "baslik": ad, "trafik": str(a.get("views", ""))})
    return out[:40]


def kullanilmis(durum_yolu: str | None = None) -> list[str]:
    yol = Path(durum_yolu or os.environ.get("YAYIN_DURUM") or "yayin/durum_yo.json")
    try:
        d = json.loads(yol.read_text(encoding="utf-8"))
    except Exception:   # noqa: BLE001
        return []
    return [str(v.get("gercek_konu") or v.get("konu") or "") for v in d.values() if v.get("konu") or v.get("gercek_konu")]


ISTEM = """Sen Türkçe bir YouTube Shorts kanalının ("Dünyanın En / Ya Olsaydı?": uydu haritası üstünde animasyonlu,
şaşırtıcı bilgiler) konu editörüsün. Aşağıda Türkiye'de bugün çok aranan / okunan başlıklar var.

GÖREV: Bunlardan birinden yola çıkarak, DÜNYA HARİTASI üstünde anlatılabilecek, izleyiciyi şaşırtacak bir video konusu
türet. Biçimlerden biri olsun: "Dünyanın en … …", "Ya … olsaydı?", "En … 5 ülke/şehir", "X ile Y'nin gerçek
büyüklüğü", "… nasıl oldu?". Gündemle bağ açık olsun (ör. gündemde 'Japonya' → 'Japonya aslında ne kadar uzun';
gündemde bir deprem → 'En çok deprem yaşanan 5 ülke' — kurbanlardan söz etmeden, bilimsel açıdan).

YASAK: güncel siyaset, seçim, savaş/terör, suç, ölüm/kaza haberi, skandal, magazin/ünlü özel hayatı, spor maç sonucu,
din/etnik tartışma, fiyat/zam haberleri; Türkiye'yi herhangi bir ülkeyle savaş / askerî güç / "kim kazanırdı"
karşılaştırması. Uygun aday yoksa "konu": null.
Daha önce yapılanları TEKRARLAMA: {kullanilmis}

ADAYLAR:
{adaylar}

YANIT yalnız JSON: {{"konu": "Türkçe video konusu (en çok 70 karakter)" ya da null, "gundem": "hangi başlıktan",
"neden": "1 cümle"}}"""


def konu_sec(g, kullanilan: list[str] | None = None, getir=_get, simdi: datetime | None = None) -> dict:
    """Gündemden konu (dict: konu, gundem, neden) ya da {"konu": None} döner."""
    from motor.anlatim.uretim import _gemini_json
    adaylar = trendler(getir)[:25] + wiki_en_cok(getir, simdi)[:25]
    if not adaylar:
        return {"konu": None, "neden": "gündem kaynaklarına ulaşılamadı: " + " | ".join(HATALAR[-3:])}
    satir = "\n".join(f"- [{a['kaynak']}] {a['baslik']}" + (f" ({a['trafik']})" if a.get("trafik") else "")
                      + (f" — {' / '.join(a['haber'])}" if a.get("haber") else "") for a in adaylar)
    y = _gemini_json(g, ISTEM.format(kullanilmis="; ".join((kullanilan or [])[-60:]) or "-", adaylar=satir),
                     "gundem_konu", {})
    konu = (y or {}).get("konu")
    from motor.studyo.konu_kurali import hassas
    if isinstance(konu, str) and konu.strip() and not hassas(konu):
        konu = re.sub(r"\s+", " ", konu).strip()[:80]
        if not any(konu.lower() == k.lower() for k in kullanilan or []):
            return {"konu": konu, "gundem": y.get("gundem"), "neden": y.get("neden")}
    return {"konu": None, "neden": (y or {}).get("neden") or "uygun gündem konusu yok"}


def yedek_konu(havuz_yolu: str | None = None, kullanilan: list[str] | None = None) -> str:
    """Gündem uygun değilse havuzdan kullanılmamış ilk konu (sabit sıra değil: güne göre döner)."""
    from motor.studyo import kuyruk_yoneticisi as kq
    havuz = kq.havuz_oku(Path(havuz_yolu or os.environ.get("KONU_HAVUZU") or "kanallar/yo/konu_havuzu.yaml"))
    hepsi = [x for _, x in kq.konular(havuz, "shorts")]
    kul = {k.lower() for k in kullanilan or []}
    bos = [x for x in hepsi if x.lower() not in kul] or hepsi
    return bos[datetime.now(timezone.utc).toordinal() % len(bos)]
