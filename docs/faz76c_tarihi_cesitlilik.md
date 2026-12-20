# Faz-76C — Tarihî varlık paketi, coğrafya/iklim çeşitliliği, üretim hattı yönlendirmesi

## 1. Tarihî varlık paketi (`scripts/otomatik_varlik_indir.py`)

- **Modeller (CC0):** GitHub raw üzerinden iniyor.
  - Quaternius — `trebeljahr/quaternius-showcase`, lisanslar `LICENSES.md`'de:
    - zırhlı şövalye (rig + 12 animasyon),
    - maceracı, köylü-asker, kral ve Orta Çağ kadın figürü (rig'li, animasyonsuz),
    - iki rig'li at (Gallop/Walk/Idle…),
    - kılıç, mızrak, iki kalkan, miğfer,
    - kuleli sur + kapı, sur parçası, büyük kule.
  - Kenney Survival Kit kanvas çadırı (otağ), `Textures/colormap.png` dokusuyla birlikte.
- **Temizlik:** Modern Soldier/Xbot/CesiumMan ve köşeli three.js Horse kütüphaneden ve kayıttan çıkarıldı (`eskiyi_temizle`). `--eskiyi-koru` bayrağıyla korunabilir.
- **Animasyon aktarımı:** Animasyonsuz modüler karakterlere, aynı adlandırmalı (Quaternius) şövalye iskeletinden Idle/Walking/Run aktarılıyor (`blender_sahne.animasyon_aktar`).
  - Yöntem: dinlenme pozunu hesaba katan dünya-uzayı delta. Yerel dönüş `L = R_c⁻¹·R_p·P_p⁻¹·P_c`.
- **Ekipman:** Piyade dik mızrak taşır (iskelet nesnesine bağlı; T-pozlu el kemiği yürüyüşte 90° döndüğü için ele bağlanmıyor). Kalkan göğüs/gövde kemiğine bağlı. Süvaride ekipman yok, süvari sancak taşıyor.
- **PBR dokular:** 6 coğrafya rolü: `bozkir_topragi`, `islak_camur`, `kar`, `col_kumu`, `kale_tasi`, `koyu_ahsap`. Hepsi Poly Haven API'sinden 2K iner.
  - Bulutta Poly Haven kapalı. Dört rol depodaki Poly Haven önbelleğinden (1K) geldi.
  - `kar` ve `islak_camur` önbellekte yok, bu yüzden açıkça **RED** raporlanıyor (sahte doku yok). Kendi makinende betik bunları indirir.

## 2. Çeşitlilik motoru (`motor/sahne3d/cesitlilik.py`)

Beş profil `sahne_yonetmeni.yaml → cesitlilik` altında tanımlı:

| Profil | Anahtar ışık | Zemin | Sis | Yağış / özel |
| --- | --- | --- | --- | --- |
| `bozkir_safak` | alçak altın güneş | bozkır toprağı | altın tozlu pus | — |
| `kusatma_firtina` | soğuk gri güneş, koyu gök | ıslak çamur (yoksa toprak + ıslaklık gölgelendiricisi) | gri | yağmur, güçlü rüzgâr |
| `kis_seferi` | soğuk beyaz güneş | kar (yoksa toprak + kar örtüsü) | soğuk mavi | kar yağışı |
| `col_seferi` | kızıl güneş | çöl kumu | kızıl pus | kumtaşı tonu |
| `gece_baskini` | ay ışığı (mavi, ters ışık) | toprak | koyu mavi | meşale taşıyan askerler (titrek nokta ışık + alev) |

- **Profil seçimi:**
  - Senaryo metnindeki iklim/yer ipucu önce gelir (Sarıkamış → kış, Ridaniye → çöl, gece baskını → gece…).
  - İpucu yoksa tohumla seçilir; son kullanılan profiller tekrar edilmez.
  - Aralıklar tohumla örneklenir; Anti-Warband sınırları `cesitlilik.denetle` ile denetlenir.
- **Object Info → Random gölgelendirici çeşitlemesi** (`blender_sahne.cesitlilik_golgelendirici`):
  - Malzeme paylaşılır, rastgele değer nesne başına değişir:
    - at tüyü: yağız, kır, doru, al (sabit renk rampası);
    - giysi/pelerin: ton kayması + parlaklık;
    - zırh/metal: pas-kir karışımı + pürüz (`zirh_yipranma`);
    - sancaklar: profil paletinden.

## 3. Üretim hattı yönlendirmesi (`motor/sahne3d/yonlendirme.py`)

- **Korunan modüller dokunulmadı:** `plan_denetim.py` ve çekim planı değişmiyor.
- **Planlama:** `uretim_hatti.planla` planın yanına `sahne3d_yonlendirme.json` yazar.
  - Çekim başına set (kuşatma → `kale_surlari`, saray/divan → `saray_salonu`, savaş/meydan → `acik_arazi`) ve video başına tek atmosfer profili.
  - Rapora `rapor["sahne3d"]` eklenir.
- **Render:** `render.render` kancası (`yonlendirme.render_et`):
  - Mod `final` ise yönlendirilmiş çekim, plan çözünürlüğü ve fps'iyle sahne yönetmeninde final render edilir.
  - Hata olursa `HATA` döner; sessiz geri düşüş yok.
- **Mod:**
  - `MINI_DUNYA_SAHNE3D=final|kapali|otomatik` (varsayılan otomatik).
  - Otomatikte GPU + Blender varsa final; CPU'da ve test ortamında kapalı. Kapalıyken mevcut hızlı akış (2.5D/harita…) bayt bayt aynı kalır.

## Doğrulama

- `pytest motor/testler/test_faz76c_tarihi_cesitlilik.py` sonucu:
  - Object Info Random'ın nesne başına farklı renk verdiği küçük bir EEVEE render'ıyla ölçüldü.
  - Gerçek tarihî varlıklarla 6 karelik `kis_seferi` önizlemesi QA'dan geçti.
- Kontak sayfaları: `docs/faz76c/*.jpg`.
