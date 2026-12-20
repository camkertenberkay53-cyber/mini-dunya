"""Faz-157 — kullanıcı kuralı: Türkiye'yi herhangi bir ülkeyle savaş / askerî güç / "kim kazanırdı" karşılaştırmasına
sokan konu ÜRETİLMEZ (kanal güvenliği, tartışma riski). Havuz, takvim, gündem ve senaryo istemleri bu kuralla süzülür."""
from __future__ import annotations

import re

_TR = r"(türkiye|turkiye|türk ordusu|turk ordusu|türk silahlı|tsk\b|türk donanma|türk hava kuvvet)"
_SAVAS = (r"(savaş|savas|askerî güç|askeri güç|askerî gücü|askeri gücü|askeri guc|ordu(su|ları)? karşılaştır|güç karşılaştır|"
          r"kim kazan|\bvs\.?\b|karşı karşıya gelse|saldırsa|işgal ets|çatışma|cephe)")
_GECMIS = r"(kurtuluş savaşı|kurtulus savasi|çanakkale|canakkale|osmanli|kore savaşı|i\. dünya|ii\. dünya|birinci dünya|ikinci dünya|osmanlı)"


def _k(m: str) -> str:
    return str(m or "").replace("I", "ı").replace("İ", "i").lower()


def hassas(konu: str) -> bool:
    """Türkiye + (varsayımsal/karşılaştırmalı) savaş-güç konusu mu? Tarihî olay anlatımı (Çanakkale, Kurtuluş
    Savaşı, Osmanlı) yasak değil; günümüz Türkiye'sini bir ülkeyle kapıştıran konu yasak."""
    m = _k(konu)
    if not re.search(_TR, m) or not re.search(_SAVAS, m):
        return False
    return not re.search(_GECMIS, m)


ISTEM_KURALI = ("YASAK KONU (kullanıcı kuralı): günümüz Türkiye'sini herhangi bir ülkeyle savaş, askerî güç, "
                "'kim kazanırdı' ya da 'savaşsalar ne olurdu' biçiminde karşılaştırma; Türk ordusunu başka bir orduyla "
                "kapıştırma. Böyle bir sahne, cümle ya da başlık YAZMA.")
