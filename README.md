# Ortak motor (Harp Sineması + Bilgi Topu)

İki kanal da bu dalı okur: `git clone -b ortak-motor <depo> /content/ortak`. Kanala ait film, klip, metin buraya konmaz.

| Dosya | İş |
|---|---|
| `sahne_sesi.py` | Replik seslerinden tek sahne sesi + kim ne zaman konuşuyor çizelgesi |
| `konusma.py` | Dudağı sese uyan diyalog ve 60 saniyeye kadar kesintisiz sahne (LTX-2.5 ses→video) |
| `dudak_denetim.py` | Konuşanın ağzı oynuyor mu, dinleyeninki kapalı mı: ölçer, geçmeyeni eler |
| `DERSLER.json` | İki kanalın hata ve çözüm defteri |
| `saydam_bilgi.py` | Kutusuz, saydam, sayan bilgi ekranı |

Çalışma sırası: replik sesleri → `sahne_sesi.py` → kareler (yüzler kameraya dönük) → `konusma.py` → `dudak_denetim.py` → kurgu.

Durum (30 Aralık 2026): `konusma.py` LTX-2.5'in resmî ses→video hattı üstüne yazıldı, henüz ekran kartında sınanmadı. İlk sınav: 27 saniyelik balkon diyaloğu, sonra 50 saniyelik yürüyüş.
