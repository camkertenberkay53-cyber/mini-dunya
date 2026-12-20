"""Faz-75 — altyazıda vurgu: gerçek zamanlı kelime karaokesi YA DA statik tarihî anahtar kelime vurgusu.

Kural (senkron güvenliği):
  * Kelime bazlı karaoke yalnız TTS motorunun verdiği GERÇEK kelime zaman damgaları varsa kurulur
    (seslendirme kaydında 'kelimeler': [{'kelime','bas','son'}] + 'kelime_kaynagi': 'tts'; sayı, sıra ve süre denetlenir).
  * Gerçek zaman damgası yoksa kelimeler cümle süresine bölünerek SAHTE/yaklaşık karaoke KURULMAZ. Altyazı satırlarının
    zamanı hiç değişmez; yalnız satır içindeki kritik anahtar kelimeler (yıllar, savaş adları, komutan adları) statik
    altın/kehribar renkle (#FFD166) boyanır, diğer kelimeler stilin temiz beyazında kalır.
Satır içi ASS etiketleri ({...}) ve satır kırılımları (\\N) korunur."""
from __future__ import annotations

import re

from motor.studyo.atmosfer import ass_rengi

_ETIKET = re.compile(r"(\{[^}]*\})")
_AYIRAC = re.compile(r"(\\N|\\n|\s+)")
_YIL = re.compile(r"^[\(\"“'‘]*(\d{3,4})(?:['’][a-zçğıöşüâîû]+)?[\)\"”'’.,;:!?…]*$", re.IGNORECASE)
# unvanın hemen yanındaki büyük harfli ad komutan/hükümdar sayılır (Sultan Alparslan, Uzun Hasan Bey, Şah İsmail)
UNVANLAR = ("sultan", "sah", "han", "bey", "pasa", "imparator", "kral", "hukumdar", "kagan", "hakan", "emir", "halife",
            "komutan", "general", "serasker", "beylerbeyi", "basileus")
AYLAR = ("ocak", "subat", "mart", "nisan", "mayis", "haziran", "temmuz", "agustos", "eylul", "ekim", "kasim", "aralik")
_KATLA = str.maketrans("çğıöşüâîûÇĞIİÖŞÜÂÎÛ", "cgiosuaiuCGIIOSUAIU")


def katla(w: str) -> str:
    """Türkçe katlanmış, kesme ekli ve noktalamasız küçük harf kök: "Malazgirt'te," → "malazgirt"."""
    w = re.split(r"['’]", w.strip("()\"“”‘’[]"), maxsplit=1)[0]
    return re.sub(r"[^\w]", "", w.translate(_KATLA).lower())


def _buyuk_harfli(w: str) -> bool:
    w = w.lstrip("(\"“‘'")
    return bool(w) and w[0].isupper()


def anahtarlar(konu=None, turler=("yil", "savas", "komutan")) -> dict:
    """{'savas': [[sözcük,...]], 'komutan': [[sözcük,...]]} — kesin künyeden (motor/uretim/kunye) ve konu başlığından.
    Yıllar metinden ayrıca bulunur (liste gerektirmez)."""
    from motor.uretim import kunye
    if isinstance(konu, dict):
        metinler = [str(konu.get(a) or "") for a in ("baslik", "kimlik", "konu")]
    else:
        metinler = [str(konu or "")]
    k = kunye.bul(*metinler) if any(metinler) else None
    out = {"savas": [], "komutan": []}
    if k and "savas" in turler:
        out["savas"] += [[katla(e)] for e in k.get("eslesme") or []]
    if k and "komutan" in turler:
        out["komutan"] += [[katla(w) for w in ad.split()] for ad in k.get("komutanlar") or []]
    return out


def _ifadeler(a: dict, turler) -> list[tuple[list[str], str]]:
    ifade = [(x, t) for t in ("komutan", "savas") if t in turler for x in a.get(t) or [] if x]
    return sorted(ifade, key=lambda x: -len(x[0]))   # uzun ifade önce (Romen Diyojen > Diyojen)


def _isaretle(sozcukler: list[str], a: dict, turler) -> list[bool]:
    """Her sözcük vurgulanacak mı (yalnız metin sözcükleri; ayraçlar hariç)."""
    n = len(sozcukler)
    k = [katla(w) for w in sozcukler]
    isaret = [False] * n
    ifade = _ifadeler(a, turler)
    i = 0
    while i < n:
        bulundu = False
        for parca, _ in ifade:
            L = len(parca)
            if k[i:i + L] == parca or (L == 1 and k[i] and k[i].startswith(parca[0]) and len(parca[0]) >= 5
                                       and _buyuk_harfli(sozcukler[i])):
                for j in range(i, min(n, i + L)):
                    isaret[j] = True
                i += L
                bulundu = True
                break
        if bulundu:
            continue
        if "yil" in turler:
            m = _YIL.match(sozcukler[i])
            if m and 300 <= int(m.group(1)) <= 2100:
                isaret[i] = True
                if i >= 1 and k[i - 1] in AYLAR:   # tam tarih: "26 Ağustos 1071'de"
                    isaret[i - 1] = True
                    if i >= 2 and re.fullmatch(r"\d{1,2}", k[i - 2]):
                        isaret[i - 2] = True
        if "komutan" in turler and k[i] in UNVANLAR:   # unvan + komşu büyük harfli ad(lar)
            j = i + 1
            while j < n and _buyuk_harfli(sozcukler[j]) and katla(sozcukler[j]) not in UNVANLAR and j - i <= 2:
                isaret[j] = True
                j += 1
            j = i - 1
            while j >= 0 and _buyuk_harfli(sozcukler[j]) and i - j <= 2 and j != 0:
                isaret[j] = True
                j -= 1
            if any(isaret[max(0, i - 2):i]) or (i + 1 < n and isaret[i + 1]):
                isaret[i] = True
        i += 1
    return isaret


def vurgula(metin: str, a: dict, turler=("yil", "savas", "komutan"), renk: str = "#FFD166",
            ana_renk: str = "&HFFFFFF&") -> str:
    """ASS satır metni → anahtar kelimeler renkli. Etiket blokları ve \\N aynen kalır; zaman bilgisine dokunulmaz."""
    parcalar = _ETIKET.split(metin)
    duz = [(i, p) for i, p in enumerate(parcalar) if p and not p.startswith("{")]
    # bütün düz metin sözcükleri tek sırada (çok sözcüklü ad bir etiketin iki yanına düşse de bulunur)
    jetonlar = []
    for i, p in duz:
        for j, s in enumerate(_AYIRAC.split(p)):
            jetonlar.append((i, j, s))
    sozcuk_yeri = [(n, s) for n, (_, _, s) in enumerate(jetonlar) if s and not _AYIRAC.fullmatch(s)]
    isaret = _isaretle([s for _, s in sozcuk_yeri], a, turler)
    vurgulu = {n for (n, _), v in zip(sozcuk_yeri, isaret) if v}
    if not vurgulu:
        return metin
    c = ass_rengi(renk)
    yeni: dict[int, list[str]] = {}
    for n, (i, _, s) in enumerate(jetonlar):
        yeni.setdefault(i, []).append("{\\c" + c + "}" + s + "{\\c" + ana_renk + "}" if n in vurgulu else s)
    return "".join("".join(yeni[i]) if i in yeni else p for i, p in enumerate(parcalar))


# ------------------------------------------------------------------ gerçek kelime zamanı → karaoke

def gercek_kelime_zamanlari(kayit: dict | None, metin: str, ses_sure: float | None = None) -> list[dict] | None:
    """Seslendirme kaydında TTS motorunun verdiği gerçek kelime zamanları (cümle başına göre, sn) geçerliyse liste;
    yoksa ya da tutarsızsa None (asla tahmin edilmez)."""
    if not isinstance(kayit, dict) or kayit.get("kelime_kaynagi") != "tts":
        return None
    k = kayit.get("kelimeler")
    sozcuk = metin.split()
    if not isinstance(k, list) or len(k) != len(sozcuk) or not k:
        return None
    onceki = -1e-9
    for x, s in zip(k, sozcuk):
        try:
            b, e = float(x["bas"]), float(x["son"])
        except (KeyError, TypeError, ValueError):
            return None
        if b < onceki - 1e-6 or e < b or (ses_sure is not None and e > ses_sure + 0.05):
            return None
        if katla(str(x.get("kelime", ""))) != katla(s):
            return None
        onceki = b
    return k


def karaoke_olaylari(kelimeler: list[dict], metin: str, cumle_bas: float, a: dict, turler, renk: str = "#FFD166",
                     en_cok: int = 5) -> list[tuple[float, float, str]]:
    """Gerçek zamanlı kelime vurgusu: her kelimenin KENDİ konuşma aralığında o kelime altın renkte; satır grupları
    (en çok 'en_cok' kelime ya da noktalama) da gerçek zamanlardan kurulur. Anahtar kelimeler grup boyunca altın kalır."""
    sozcuk = metin.split()
    gruplar, cur = [], []
    for i, w in enumerate(sozcuk):
        cur.append(i)
        if len(cur) >= en_cok or w[-1:] in ".!?,;:…":
            gruplar.append(cur)
            cur = []
    if cur:
        gruplar.append(cur)
    anahtar = _isaretle(sozcuk, a, turler)
    c = ass_rengi(renk)
    out = []
    for gi, g in enumerate(gruplar):
        son_grup = gruplar[gi + 1][0] if gi + 1 < len(gruplar) else None
        for j, i in enumerate(g):
            bas = cumle_bas + float(kelimeler[i]["bas"])
            if j + 1 < len(g):
                son = cumle_bas + float(kelimeler[g[j + 1]]["bas"])
            elif son_grup is not None:
                son = cumle_bas + float(kelimeler[son_grup]["bas"])
            else:
                son = cumle_bas + float(kelimeler[i]["son"])
            metin_ = " ".join(("{\\c" + c + "}" + sozcuk[x] + "{\\c&HFFFFFF&}") if (x == i or anahtar[x]) else sozcuk[x]
                              for x in g)
            out.append((round(bas, 3), round(max(son, bas + 0.04), 3), metin_))
    return out
